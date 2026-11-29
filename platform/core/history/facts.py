from typing import ClassVar, Unpack

from pydantic import BaseModel, ConfigDict

FACT_TYPES: dict[str, type[FactPayload]] = {}


class FactPayload(BaseModel):
    """Base of every Fact's typed payload; frozen.

    Each concrete subclass is registered in `FACT_TYPES` under its class name, and a
    duplicate name raises `ValueError`. A subclass that exists only to be subclassed
    further (for example the Request base) is declared `class X(FactPayload,
    abstract=True)` and is not registered; the keyword is not inherited.
    """

    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)

    def __init_subclass__(
        cls, *, abstract: bool = False, **kwargs: Unpack[ConfigDict]
    ) -> None:
        super().__init_subclass__(**kwargs)
        if abstract:
            return
        if cls.__name__ in FACT_TYPES:
            msg = f"duplicate Fact type name: {cls.__name__}"
            raise ValueError(msg)
        FACT_TYPES[cls.__name__] = cls


class FactContext(BaseModel):
    """Who and what a Fact is about: the principal plus the ids it relates to."""

    principal: str
    app: str | None = None
    project_id: int | None = None
    task_id: int | None = None
    step_id: int | None = None
    request_id: int | None = None
