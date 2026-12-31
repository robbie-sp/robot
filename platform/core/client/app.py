from pathlib import Path
from typing import TYPE_CHECKING, Literal, NoReturn
from urllib.parse import urlsplit

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from core.client import queries
from core.client.requests import CoreRestartRequested
from core.client.schemas import (
    AbandonIn,
    AnswerNoteIn,
    AppOut,
    CreateTaskIn,
    HealthOut,
    NoteOut,
    ProjectDetailOut,
    ProjectOut,
    ProjectRankIn,
    ProjectReviseIn,
    RaiseNoteIn,
    RepositoryOut,
    SessionLogEntry,
    SkipIn,
    StoppedOut,
    SweepHealthOut,
    SweepOut,
    TaskDetailOut,
    TaskOut,
)
from core.client.session_log import condense
from core.history import FactContext, FactRow, payload_of
from core.history.skip import SubscriberNotStoppedAt, SubscriberSkipRequested
from core.inbox import (
    InvalidNoteResponse,
    InvalidOwnerNote,
    NoteAnswerRequested,
    NoteNotOpen,
    NoteRaised,
    NoteRaiseRequested,
    NoteRow,
)
from core.policy import ScopeDenied
from core.registry import DocumentOut, DocumentSource
from core.route import RequestNotHeld
from core.sources import run_sweep
from core.tools.github import GitHubError
from core.work import (
    PlanChangeInvalid,
    ProjectAbandonRequested,
    ProjectNotActive,
    ProjectPauseRequested,
    ProjectRankRequested,
    ProjectReviseInvalid,
    ProjectReviseRequested,
    ProjectRow,
    ProjectUnpauseRequested,
    SessionRow,
    TaskAbandonRequested,
    TaskCreateRequested,
    TaskNotOpen,
    TaskRow,
    TaskWithoutProject,
    noteable_project_app,
)

if TYPE_CHECKING:
    import os
    from collections.abc import Awaitable, Callable, Mapping
    from os import PathLike

    from sqlalchemy.orm import Session
    from starlette.types import Scope

    from core.history import Stopped
    from core.notifier import Notifier
    from core.registry import InstalledApp
    from core.services import Services

UI_DIST = Path(__file__).resolve().parents[2] / "ui" / "dist"
HASHED_ASSETS_DIR = "assets"
OWNER = "owner"
ABANDONED_BY_OWNER = "Abandoned by the owner"

HELLO = {"fact_type": "Hello"}
READ_ONLY_METHODS = ("GET", "HEAD", "OPTIONS")
LOCAL_HOSTS = ("localhost", "127.0.0.1")
WS_POLICY_VIOLATION = 1008

ERROR_STATUS: dict[type[Exception], int] = {
    InvalidNoteResponse: 400,
    InvalidOwnerNote: 400,
    ScopeDenied: 403,
    NoteNotOpen: 409,
    TaskNotOpen: 409,
    PlanChangeInvalid: 409,
    ProjectNotActive: 422,
    ProjectReviseInvalid: 422,
    RequestNotHeld: 409,
    SubscriberNotStoppedAt: 409,
    GitHubError: 502,
}


def _error_handler(status: int):  # noqa: ANN202
    async def handle(_request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=status)

    return handle


def _host_is_allowed(host: str | None, port: int) -> bool:
    """Whether a request's Host header names this Core on loopback.

    Core binds 127.0.0.1, so any other Host is a DNS-rebinding attempt.
    """
    return host is not None and host.lower() in {f"{h}:{port}" for h in LOCAL_HOSTS}


def _origin_is_allowed(origin: str, host: str | None, port: int) -> bool:
    """Whether a browser page at `origin` may talk to this Core."""
    parts = urlsplit(origin)
    if parts.netloc == host:
        return True
    return parts.hostname in LOCAL_HOSTS and parts.port == port


def _not_found(what: str, entity_id: int) -> NoReturn:
    detail = f"{what} {entity_id} does not exist"
    raise HTTPException(404, detail)


def _project(
    db: Session, apps: Mapping[str, InstalledApp], project_id: int
) -> ProjectDetailOut:
    project = queries.project_detail(db, apps, project_id)
    if project is None:
        _not_found("Project", project_id)
    return project


def _task(db: Session, apps: Mapping[str, InstalledApp], task_id: int) -> TaskDetailOut:
    task = queries.task_detail(db, apps, task_id)
    if task is None:
        _not_found("Task", task_id)
    return task


def _document_source(
    db: Session, apps: Mapping[str, InstalledApp], project_id: int
) -> DocumentSource:
    """Return the Project's app's document source; 404 if it has none."""
    project = db.get(ProjectRow, project_id)
    if project is None:
        _not_found("Project", project_id)
    runtime = apps[project.app].runtime
    if not isinstance(runtime, DocumentSource):
        raise HTTPException(404, f"{project.app} keeps no documents")
    return runtime


def _raised_note_id(db: Session) -> int:
    """Return the id of the Note this transaction just raised.

    The transaction holds SQLite's write lock once it has written, so the
    newest NoteRaised Fact is the one its own submit appended.
    """
    fact = db.scalars(
        select(FactRow).where(FactRow.type == "NoteRaised").order_by(FactRow.id.desc())
    ).first()
    if fact is None:
        msg = "submitting a Note raised no NoteRaised Fact"
        raise RuntimeError(msg)
    payload = payload_of(fact)
    if not isinstance(payload, NoteRaised):
        msg = f"Fact {fact.id} is a {fact.type}, not a NoteRaised"
        raise TypeError(msg)
    return payload.note_id


class UiFiles(StaticFiles):
    """The built UI: the shell is revalidated on every load; hashed assets never.

    Vite names everything under `assets/` by content hash, so a cached copy is
    always right. `index.html` and the manifest keep their names across builds,
    so a browser must check them each time, or after a Core update it would load
    an old shell pointing at assets the rebuild deleted.
    """

    def file_response(
        self,
        full_path: PathLike[str] | str,
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        """Serve the file with the cache policy for its kind."""
        response = super().file_response(full_path, stat_result, scope, status_code)
        hashed = Path(full_path).parent.name == HASHED_ASSETS_DIR
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if hashed else "no-cache"
        )
        return response


def _note_routes(app: FastAPI, services: Services) -> None:
    router = services.router

    @app.get("/api/notes")
    def list_notes(state: Literal["open", "all"] = "open") -> list[NoteOut]:
        with services.transaction() as db:
            return queries.notes(db, state)

    @app.get("/api/notes/{note_id}")
    def get_note(note_id: int) -> NoteOut:
        with services.transaction() as db:
            note = db.get(NoteRow, note_id)
            if note is None:
                _not_found("Note", note_id)
            return queries.note_out(db, note)

    @app.post("/api/notes")
    def raise_note(body: RaiseNoteIn) -> NoteOut:
        text = body.text.strip()
        if not text:
            raise HTTPException(400, "A Note needs some text")
        with services.transaction(immediate=True) as db:
            router.submit(
                db,
                NoteRaiseRequested(
                    kind=None,
                    title=text.splitlines()[0],
                    body_md=body.text,
                    subject=body.subject,
                    target_project_id=body.project_id,
                ),
                FactContext(principal=OWNER),
            )
            return queries.note_out(db, db.get_one(NoteRow, _raised_note_id(db)))

    @app.post("/api/notes/{note_id}/answer")
    def answer_note(note_id: int, body: AnswerNoteIn) -> NoteOut:
        with services.transaction(immediate=True) as db:
            if db.get(NoteRow, note_id) is None:
                _not_found("Note", note_id)
            router.submit(
                db,
                NoteAnswerRequested(
                    note_id=note_id, response=body.response, text=body.text
                ),
                FactContext(principal=OWNER),
            )
            return queries.note_out(db, db.get_one(NoteRow, note_id))


def _project_routes(app: FastAPI, services: Services) -> None:
    @app.get("/api/projects")
    def list_projects() -> list[ProjectOut]:
        with services.transaction() as db:
            return queries.projects(db, services.apps)

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: int) -> ProjectDetailOut:
        with services.transaction() as db:
            return _project(db, services.apps, project_id)

    @app.get("/api/projects/{project_id}/documents")
    def list_documents(project_id: int) -> list[DocumentOut]:
        with services.transaction() as db:
            source = _document_source(db, services.apps, project_id)
            return source.list_documents(db, project_id)

    @app.get("/api/projects/{project_id}/documents/{doc_id}")
    def get_document(project_id: int, doc_id: int) -> Response:
        with services.transaction() as db:
            source = _document_source(db, services.apps, project_id)
            text = source.read_document(db, project_id, doc_id)
        if text is None:
            _not_found("Document", doc_id)
        return Response(text, media_type="text/markdown; charset=utf-8")


def _project_change_routes(app: FastAPI, services: Services) -> None:
    router = services.router

    @app.post("/api/projects/{project_id}/abandon")
    def abandon_project(project_id: int, body: AbandonIn) -> ProjectDetailOut:
        with services.transaction(immediate=True) as db:
            project = db.get(ProjectRow, project_id)
            if project is None:
                _not_found("Project", project_id)
            router.submit(
                db,
                ProjectAbandonRequested(
                    project_id=project_id, reason=body.reason or ABANDONED_BY_OWNER
                ),
                FactContext(principal=OWNER, app=project.app, project_id=project_id),
            )
            return _project(db, services.apps, project_id)

    @app.post("/api/projects/{project_id}/revise")
    def revise_project(project_id: int, body: ProjectReviseIn) -> ProjectDetailOut:
        with services.transaction(immediate=True) as db:
            project = db.get(ProjectRow, project_id)
            if project is None:
                _not_found("Project", project_id)
            router.submit(
                db,
                ProjectReviseRequested(
                    project_id=project_id,
                    title=project.title if body.title is None else body.title,
                    goal=project.goal if body.goal is None else body.goal,
                ),
                FactContext(principal=OWNER, app=project.app, project_id=project_id),
            )
            return _project(db, services.apps, project_id)

    @app.post("/api/projects/{project_id}/rank")
    def rank_project(project_id: int, body: ProjectRankIn) -> ProjectDetailOut:
        with services.transaction(immediate=True) as db:
            project = db.get(ProjectRow, project_id)
            if project is None:
                _not_found("Project", project_id)
            router.submit(
                db,
                ProjectRankRequested(project_id=project_id, rank=body.rank),
                FactContext(principal=OWNER, app=project.app, project_id=project_id),
            )
            return _project(db, services.apps, project_id)


def _project_pause_routes(app: FastAPI, services: Services) -> None:
    def submit(
        project_id: int,
        request_type: type[ProjectPauseRequested | ProjectUnpauseRequested],
    ) -> ProjectDetailOut:
        with services.transaction(immediate=True) as db:
            project = db.get(ProjectRow, project_id)
            if project is None:
                _not_found("Project", project_id)
            services.router.submit(
                db,
                request_type(project_id=project_id),
                FactContext(principal=OWNER, app=project.app, project_id=project_id),
            )
            return _project(db, services.apps, project_id)

    @app.post("/api/projects/{project_id}/pause")
    def pause_project(project_id: int) -> ProjectDetailOut:
        return submit(project_id, ProjectPauseRequested)

    @app.post("/api/projects/{project_id}/unpause")
    def unpause_project(project_id: int) -> ProjectDetailOut:
        return submit(project_id, ProjectUnpauseRequested)


def _checked_new_task(apps: Mapping[str, InstalledApp], body: CreateTaskIn) -> str:
    """Return the new Task's trimmed title, or raise a 400 if it cannot be made."""
    title = body.title.strip()
    if not title:
        raise HTTPException(400, "A Task needs a title")
    installed = apps.get(body.app)
    if installed is None:
        raise HTTPException(400, f"{body.app} is not an installed app")
    if body.task_type not in installed.manifest.task_types:
        declared = list(installed.manifest.task_types)
        detail = f"{body.app} has no task type {body.task_type!r}: {declared}"
        raise HTTPException(400, detail)
    return title


def _check_task_project(db: Session, body: CreateTaskIn) -> None:
    """Raise a 400 if the Task names a Project abandoned, missing or not of its app.

    A Task with no Project passes; the app decides whether it may have none.
    """
    if body.project_id is None:
        return
    if noteable_project_app(db, body.project_id) != body.app:
        detail = (
            f"Project {body.project_id} is not an active or done {body.app} Project"
        )
        raise HTTPException(400, detail)


def _task_routes(app: FastAPI, services: Services) -> None:
    router = services.router

    @app.post("/api/tasks")
    def create_task(body: CreateTaskIn) -> TaskDetailOut:
        title = _checked_new_task(services.apps, body)
        with services.transaction(immediate=True) as db:
            _check_task_project(db, body)
            try:
                router.submit(
                    db,
                    TaskCreateRequested(
                        project_id=body.project_id,
                        task_type=body.task_type,
                        title=title,
                        description=body.description,
                    ),
                    FactContext(
                        principal=OWNER, app=body.app, project_id=body.project_id
                    ),
                )
            except TaskWithoutProject as error:
                raise HTTPException(400, str(error)) from error
            # The owner's Request is never held and its handler appends one
            # TaskCreated; the write took the lock, so the newest Task is ours.
            task_id = db.scalars(
                select(TaskRow.id).order_by(TaskRow.id.desc()).limit(1)
            ).one()
            return _task(db, services.apps, task_id)

    @app.get("/api/tasks")
    def list_tasks(state: str | None = None) -> list[TaskOut]:
        with services.transaction() as db:
            return queries.tasks(db, services.apps, state)

    @app.get("/api/tasks/{task_id}")
    def get_task(task_id: int) -> TaskDetailOut:
        with services.transaction() as db:
            return _task(db, services.apps, task_id)

    @app.post("/api/tasks/{task_id}/abandon")
    def abandon_task(task_id: int, body: AbandonIn) -> TaskDetailOut:
        with services.transaction(immediate=True) as db:
            task = db.get(TaskRow, task_id)
            if task is None:
                _not_found("Task", task_id)
            router.submit(
                db,
                TaskAbandonRequested(
                    task_id=task_id, reason=body.reason or ABANDONED_BY_OWNER
                ),
                FactContext(
                    principal=OWNER,
                    app=task.app,
                    project_id=task.project_id,
                    task_id=task_id,
                ),
            )
            return _task(db, services.apps, task_id)

    @app.get("/api/sessions/{session_id}/log")
    def get_session_log(session_id: int) -> list[SessionLogEntry]:
        with services.transaction() as db:
            session = db.get(SessionRow, session_id)
            if session is None:
                _not_found("Session log", session_id)
            run_id = session.run_id
        events = (
            services.config.runtime_dir
            / "artifacts"
            / "sessions"
            / run_id
            / "events.jsonl"
        )
        if not events.exists():
            _not_found("Session log", session_id)
        return condense(events)


def _repository_route(app: FastAPI, services: Services) -> None:
    @app.get("/api/repository")
    def get_repository() -> RepositoryOut:
        config = services.config
        url = f"https://github.com/{config.core_repo}"
        return RepositoryOut(url=url, ref=config.core_ref)


def _core_routes(
    app: FastAPI,
    services: Services,
    notifier: Notifier,
    stopped_subscribers: Mapping[str, Stopped],
) -> None:
    @app.get("/api/apps")
    def list_apps() -> list[AppOut]:
        return queries.apps(services.apps, services.front_door)

    @app.get("/api/health")
    def get_health() -> HealthOut:
        with services.transaction() as db:
            sessions = queries.running_sessions(db)
            queued = queries.queued_steps(
                db,
                services.apps,
                services.config.max_sessions,
                draining=services.restart.draining,
            )
        sweep_health = services.sweep_health
        return HealthOut(
            stopped={
                name: StoppedOut(error=stopped.error, fact_id=stopped.fact_id)
                for name, stopped in dict(stopped_subscribers).items()
            },
            sweep=SweepHealthOut(
                last_ok_at=sweep_health.last_ok_at,
                last_error=sweep_health.last_error,
                last_error_at=sweep_health.last_error_at,
                failing_since=sweep_health.failing_since,
            ),
            sessions=sessions,
            max_sessions=services.config.max_sessions,
            queued=queued,
            draining=services.restart.draining,
        )

    @app.post("/api/subscribers/{name}/skip")
    def skip_fact(name: str, body: SkipIn) -> None:
        with services.transaction(immediate=True) as db:
            services.router.submit(
                db,
                SubscriberSkipRequested(subscriber=name, fact_id=body.fact_id),
                FactContext(principal=OWNER),
            )

    @app.post("/api/sources/github/sweep")
    def sweep() -> SweepOut:
        with services.transaction() as db:
            result = run_sweep(db, services, FactContext(principal=OWNER), None)
        return SweepOut(new_items=result.new_items, errors=result.errors)

    @app.post("/api/core/restart")
    def restart() -> None:
        with services.transaction(immediate=True) as db:
            services.router.submit(
                db, CoreRestartRequested(), FactContext(principal=OWNER)
            )

    port = services.config.port

    @app.websocket("/api/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        host = websocket.headers.get("host")
        origin = websocket.headers.get("origin")
        if not _host_is_allowed(host, port) or (
            origin is not None and not _origin_is_allowed(origin, host, port)
        ):
            await websocket.close(code=WS_POLICY_VIOLATION)
            return
        await websocket.accept()
        await websocket.send_json(HELLO)
        notifier.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            notifier.disconnect(websocket)


def create_app(
    services: Services,
    notifier: Notifier,
    stopped_subscribers: Mapping[str, Stopped],
    ui_dist: Path = UI_DIST,
) -> FastAPI:
    """Build the HTTP API, the WebSocket and, if built, the UI.

    `stopped_subscribers` is the live map of subscribers that stopped, by name,
    reported by `GET /api/health` with `services.sweep_health`.

    Handlers are plain functions, which FastAPI runs on its thread pool, so
    SQLite never blocks the event loop. Each command submits a Request from
    the owner in one transaction.
    """
    app = FastAPI(title="Core")

    @app.middleware("http")
    async def reject_foreign_hosts_and_origins(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        port = services.config.port
        host = request.headers.get("host")
        if not _host_is_allowed(host, port):
            return JSONResponse({"detail": "Foreign host"}, status_code=403)
        origin = request.headers.get("origin")
        if (
            origin is not None
            and request.method not in READ_ONLY_METHODS
            and not _origin_is_allowed(origin, host, port)
        ):
            return JSONResponse({"detail": "Foreign origin"}, status_code=403)
        return await call_next(request)

    for error, status in ERROR_STATUS.items():
        app.add_exception_handler(error, _error_handler(status))
    _core_routes(app, services, notifier, stopped_subscribers)
    _repository_route(app, services)
    _note_routes(app, services)
    _project_routes(app, services)
    _project_change_routes(app, services)
    _project_pause_routes(app, services)
    _task_routes(app, services)
    if ui_dist.is_dir():
        app.mount("/", UiFiles(directory=ui_dist, html=True), name="ui")
    return app
