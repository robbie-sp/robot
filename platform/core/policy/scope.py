SCOPE: dict[str, frozenset[str]] = {
    "NoteRaiseRequested": frozenset({"owner", "manager:*"}),
    "NoteAnswerRequested": frozenset({"owner"}),
    "NoteClearRequested": frozenset({"manager:*"}),
    "NoteForwardRequested": frozenset({"manager:*"}),
    "ProjectCreateRequested": frozenset({"manager:*"}),
    "TaskCreateRequested": frozenset({"manager:*"}),
    "StepStartRequested": frozenset({"manager:*", "core:sequencer"}),
    "ProjectPlanChangeRequested": frozenset({"manager:*"}),
    "StepAcceptRequested": frozenset({"manager:*", "core:sequencer"}),
    "PrMergeRequested": frozenset({"manager:*"}),
    "PrCloseRequested": frozenset({"manager:*"}),
    "RequestWithdrawRequested": frozenset({"manager:*"}),
    "TaskBlockRequested": frozenset({"manager:*"}),
    "TaskUnblockRequested": frozenset({"manager:*"}),
    "TaskAbandonRequested": frozenset({"owner", "manager:*"}),
    "TaskCompleteRequested": frozenset({"manager:*"}),
    "ProjectAbandonRequested": frozenset({"owner", "manager:*"}),
    "ProjectReviseRequested": frozenset({"owner"}),
    "ProjectCompleteRequested": frozenset({"manager:*"}),
    "SweepRequested": frozenset({"owner", "core:sources"}),
    "ItemsMarkHandledRequested": frozenset({"manager:*"}),
    "CoreRestartRequested": frozenset({"owner"}),
    "SubscriberSkipRequested": frozenset({"owner"}),
}

# The Request types a Note response may carry; answering submits them as the owner.
NOTE_CARRIED_REQUESTS: frozenset[str] = frozenset({"CoreRestartRequested"})

MANAGER_WILDCARD = "manager:*"


class ScopeDenied(Exception):  # noqa: N818
    """The principal may not make this type of Request."""


def in_scope(principal: str, request_type: str) -> bool:
    """Whether `principal` may make `request_type`; an unknown type raises KeyError."""
    allowed = SCOPE[request_type]
    return principal in allowed or (
        MANAGER_WILDCARD in allowed and principal.startswith("manager:")
    )
