SESSION_WILDCARD = "session:*"

SCOPE: dict[str, frozenset[str]] = {
    "NoteRaiseRequested": frozenset({"owner", "manager:*"}),
    "NoteAnswerRequested": frozenset({"owner"}),
    "NoteClearRequested": frozenset({"manager:*"}),
    "NoteForwardRequested": frozenset({"manager:*"}),
    "ProjectCreateRequested": frozenset({"manager:*"}),
    "TaskCreateRequested": frozenset(
        {"owner", "manager:*", SESSION_WILDCARD, "core:scheduler"}
    ),
    "StepStartRequested": frozenset({"manager:*", "core:sequencer", "core:scheduler"}),
    "ProjectPlanChangeRequested": frozenset({"manager:*"}),
    "StepAcceptRequested": frozenset({"manager:*", "core:sequencer"}),
    "PrMergeRequested": frozenset({"manager:*"}),
    "PrCloseRequested": frozenset({"manager:*"}),
    "PrApprovalDropRequested": frozenset({"manager:*"}),
    "RequestWithdrawRequested": frozenset({"manager:*"}),
    "TaskBlockRequested": frozenset({"manager:*"}),
    "TaskUnblockRequested": frozenset({"manager:*"}),
    "TaskAbandonRequested": frozenset({"owner", "manager:*"}),
    "TaskCompleteRequested": frozenset({"manager:*"}),
    "ProjectAbandonRequested": frozenset({"owner", "manager:*"}),
    "ProjectReviseRequested": frozenset({"owner"}),
    "ProjectRankRequested": frozenset({"owner"}),
    "ProjectPauseRequested": frozenset({"owner"}),
    "ProjectUnpauseRequested": frozenset({"owner"}),
    "ProjectCompleteRequested": frozenset({"manager:*"}),
    "SweepRequested": frozenset({"owner", "core:sources", SESSION_WILDCARD}),
    "ItemsMarkHandledRequested": frozenset({"manager:*"}),
    "OriginatorTrustRequested": frozenset({"owner"}),
    "CoreRestartRequested": frozenset({"owner"}),
    "SubscriberSkipRequested": frozenset({"owner"}),
    "DomainRequestPublishRequested": frozenset({SESSION_WILDCARD}),
    "DeliverableStageRequested": frozenset({SESSION_WILDCARD}),
    "TriggerCreateRequested": frozenset({"owner", "manager:*", "core:registry"}),
    "TriggerUpdateRequested": frozenset({"core:registry"}),
    "TriggerRemoveRequested": frozenset({"owner", "manager:*", "core:registry"}),
    "TriggerFireRequested": frozenset({"owner", "manager:*"}),
}

# The Request types a Note response may carry; answering submits them as the owner.
NOTE_CARRIED_REQUESTS: frozenset[str] = frozenset(
    {"CoreRestartRequested", "OriginatorTrustRequested"}
)

MANAGER_WILDCARD = "manager:*"


class ScopeDenied(Exception):  # noqa: N818
    """The principal may not make this type of Request."""


def in_scope(principal: str, request_type: str) -> bool:
    """Whether `principal` may make `request_type`; an unknown type raises KeyError.

    An entry ending in `:*` matches every principal with that prefix.
    """
    allowed = SCOPE[request_type]
    return principal in allowed or any(
        entry.endswith(":*") and principal.startswith(entry[:-1]) for entry in allowed
    )


def may_read_history(principal: str, app: str | None, fact_app: str | None) -> bool:
    """Whether `principal`, acting for `app`, may read a Fact of `fact_app`.

    A Session reads the Facts of its own app and Core's own (no app), not another
    app's. Any other principal is not decided here and may not.
    """
    if not principal.startswith("session:") or app is None:
        return False
    return fact_app is None or fact_app == app
