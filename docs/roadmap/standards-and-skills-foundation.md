# Standards and Skills foundation

**Status: built.** Step Skill loading in a Session is unproven until the first Task after merge (no model session was available to test it). `publish.sh` prints URLs only for a github.com remote. The Playwright harness location `platform/ui` was never confirmed by the owner.

## Outcome

The owner's pi sessions and Development's Sessions follow one written process: the Step Skills, the discipline Skills and the standards of [Development specification §7](../../context/development/specification.md). The repository describes itself lightly (`AGENTS.md`, a README), every pull request is checked automatically, and a UI change carries a visual record. Step prompts shrink to framing, which the Development app project does (Task 11 is moved there).

This project lands before any other. Every later project is built by Development Steps and the owner's sessions, so building it to these standards means fewer fixes afterwards. As it stood before the project (platform architecture §24):

- Step prompts in `apps/development/development/prompts/` carry the whole procedure, and Sessions load no Skills.
- The standards exist only as prose.
- The repository had `CLAUDE.md`, no root README and a leftover `docs/superpowers/`.
- `platform/check` exists, but nothing runs it on a pull request and there is no test gate before deploy.

## Scope

**In:**
- `AGENTS.md` replaces `CLAUDE.md`; a root README says how to build and check (implementation decisions §5).
- `docs/superpowers/` is removed after its desktop-UI design notes move beside `design/desktop-ui.html` or into platform architecture §13, and §13's link follows.
- Discipline Skills, trimmed from superpowers and rewritten to the specification (decisions §2): test-driven development, debugging, verification, giving review (the core of `validate`), receiving review, writing plans, writing Skills.
- New discipline Skills for visual design, judgement, code standards, document standards, and pull-request management (the yolo `git-*` skills as starting points).
- Step Skills `project-design`, `project-design-plan`, `task-design`, `task-design-plan`, `execute` and `validate` in `apps/development/`. They call discipline Skills and do not restate them.
- Retiring the superpowers package from the owner's pi setup once its useful parts are copied (decisions §2). It is not a repository file: it sits in the owner's user-level pi settings, so the owner removes it.
- Thin Step prompts (decisions §1) are not built here: see Task 11.
- The owner's pi sessions load the same Skills from `apps/development/` (decisions §3).
- A minimal Playwright harness and the visual-record convention for UI changes (decisions §4); the PWA project's Task 1 extends the harness.
- A CI workflow running the check script on pull requests, with a test gate on it.

**Out:**
- The new Steps' behaviour in Core and the manifest (Project design, Task design, Project validate; flags in outcomes): the Development app project. This brief delivers the Skills those Steps will name.
- Restricting a Session to exactly Development's Skills: Core completion (architecture §4, §9), whose Task 1 builds the Session profile.
- Thin Step prompts (unattended rules, Step context, outcome contract and the Step Skill's name): [Development app](development-app.md) Task 11, which wires the Skills into Sessions and cuts the prompts.
- Platform-tier Skills in `apps/shared/`, evals for Skills and the Ratchet: Knowledge, Evals, Ratchet and Learnings.
- Migrating the existing domain Skills under `.claude/skills/`: the migration project.
- Gating deploy on checks: Operations. This project provides the gate (the check script).

## Depends on

Nothing. It is the first project.

## Can run in parallel with

Nothing that is built by Steps. Once Tasks 1–4 land, design work on Core completion and Operations can begin. Standards-only Tasks (1–3) do not conflict with Skill-writing Tasks (4–10).

## Proposed Tasks

Each one pull request, in order.

1. **`AGENTS.md` and README.** `AGENTS.md` replaces `CLAUDE.md`; a root README gives build and check. References to `CLAUDE.md` are updated repo-wide. Cheap, and every later PR benefits.
2. **Retire `docs/superpowers/`.** Move the desktop-UI design notes, remove the folder, fix platform architecture §13's link.
3. **CI and test gate.** Run `platform/check` on pull requests; a failing check blocks a passing status. Includes the UI check, since `platform/ui` exists.
4. **Skill layout and loading.** `apps/development/skills/<name>/SKILL.md`; pi settings in the repo so owner sessions find them; proof that a fresh session lists them. This is the seam Core's Session profile later reuses, and it precedes every Skill so each is written once.
5. **Standards Skills.** Code standards, document standards, judgement and visual design. The Skills hold the standards; the specification refers to them.
6. **Process discipline Skills.** Test-driven development, debugging, verification, writing plans, writing Skills.
7. **Review Skills.** Giving review and receiving review.
8. **Pull-request management Skill.** Creating and updating a pull request, reading checks and feedback, responding, rebasing a stacked branch.
9. **Step Skills for today's layers.** `task-design-plan`, `execute`, `validate`, `project-design-plan`. They follow 5–8 because they call them. Tasks 5–8 are independent and may be done in any order or stacked.
10. **Step Skills for layers not yet in the manifest.** `project-design`, `task-design`, and Project validate as a mode of `validate`. The owner uses them in pi at once.
11. **Moved to Development app Task 11.** Thin Step prompts need Sessions to load Skills, which is Core completion Task 1 (the Session profile). One project owns the wiring and the cut: [Development app](development-app.md) Task 11. The number stays so references hold; nothing is built here.
12. **Playwright visual record.** A minimal harness under `platform/ui` (one config, one fixture-app test, screenshot capture), the screenshot storage convention, and the before-and-after pattern added to the pull-request Skill. First exercised on the existing `platform/ui`. Last because it needs the pull-request Skill. [Client UI: PWA](client-ui-pwa-views-linux.md) Task 1 extends this harness with fixture apps, traces and the `platform/check` wiring and does not replace it.
13. **Retire superpowers from owner sessions.** Done after Tasks 5–10 prove every kept skill has a copy in `apps/development/skills/` (a checklist against the table in decisions §2, including the skills it drops). Then the owner removes the user-level package (`git:github.com/obra/superpowers` in pi settings) so a session loads only the repo's Skills, and the Task confirms that a fresh session lists no superpowers skill and still works. Until then it stays, so owner work is not left without a process. Nothing in the repository depends on it.

## Done when

- A fresh pi session in the repository lists and uses every Skill above.
- A Step on a UI change yields before-and-after screenshots from Playwright, and the Step Skills exist for Development's Sessions to name.
- A pull request cannot show a passing status unless `platform/check` passes.
- The superpowers package is no longer loaded in owner sessions, and `CLAUDE.md` and `docs/superpowers/` are gone, with no dangling links.
- A search finds no standard stated in two places.

## Risks and open questions

- **Skill quality is unverified.** Skills are verified work (specification §8), but evals arrive with Knowledge, Evals, Ratchet and Learnings. Mitigation: owner review of each Skill PR, and a first real Project run as a trial.
- **Step Skills for absent Steps.** `project-design` and `task-design` are written before the manifest has those Steps, so they may drift. Mitigation: the owner uses them at once; the Development app project may revise them.
- **Loading from `apps/development/`.** pi is 0.x and its Skill discovery paths may change. Keep the dependency in one settings file.
- **CI host.** GitHub Actions or a runner on rob-mini. The check script needs `uv` and Node, and Core's tests may need the host. Choose the simplest in Task 3.
- **Playwright's home.** Proposed: `platform/ui`, because it tests that UI and the PWA project extends it. Answered in Task 12: it lives in `platform/ui`; the owner may still move it (a directory move).
- **The name `AGENTS.md`.** Claude Code reads `CLAUDE.md` for the legacy routines, so Task 1 needs a compatibility symlink or a decision on those routines. Settle it before starting Task 1.
