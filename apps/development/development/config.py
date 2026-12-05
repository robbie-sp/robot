from pydantic import BaseModel, ConfigDict


class DevelopmentConfig(BaseModel):
    """The `[apps.development]` table of `config.toml`.

    `models` names the model for a kind of Step and `lens_models` for a review
    lens; a kind or lens that neither names runs on Core's `pi_model`. `setup`
    names, per repo, the command every Session runs in its worktree first; a
    repo it does not name has none.
    """

    model_config = ConfigDict(extra="forbid")

    repos: list[str] = ["robbie-sp/robot"]
    validate_max_rounds: int = 2
    base_branch: str = "main"
    models: dict[str, str] = {}
    lens_models: dict[str, str] = {}
    setup: dict[str, list[str]] = {"robbie-sp/robot": ["platform/setup"]}
