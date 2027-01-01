from pydantic import BaseModel, ConfigDict


class DevelopmentConfig(BaseModel):
    """The `[apps.development]` table of `config.toml`.

    `models` names the model for a kind of Step and `lens_models` for a review
    lens; a kind or lens that neither names runs on Core's `pi_model`. Setting
    `models` replaces its default as a whole. `setup`
    names, per repo, the command every Session runs in its worktree first; a
    repo it does not name has none. `stack_depth` is how many Tasks of a Project
    may be in flight at once, each built on the one before: 1 switches stacking
    off, and only 2 is built.
    """

    model_config = ConfigDict(extra="forbid")

    repos: list[str] = ["robbie-sp/robot"]
    validate_max_rounds: int = 1
    base_branch: str = "main"
    stack_depth: int = 2
    models: dict[str, str] = dict.fromkeys(
        ("manage", "design", "plan"), "anthropic/claude-opus-5-6"
    )
    lens_models: dict[str, str] = {}
    setup: dict[str, list[str]] = {"robbie-sp/robot": ["platform/setup"]}
