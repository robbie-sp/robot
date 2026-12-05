"""The capability broker: how a Session reaches Core.

A Session calls Tools over its own socket; each call becomes a Request from
`session:<app>` on the ordinary route, so Policy decides it and History records
it. Importing this package registers the broker's Facts.
"""

from core.broker.client import BrokerClient, BrokerError
from core.broker.dispatch import ToolResult, UnknownToolError, dispatch
from core.broker.facts import (
    DeliverableStaged,
    DeliverableStageRequested,
    DomainRequestPublished,
    DomainRequestPublishRequested,
    SessionTrustLowered,
    ToolCalled,
)
from core.broker.handlers import BROKER_PRINCIPAL, register
from core.broker.server import Broker
from core.broker.session import BrokerSession, load_session
from core.broker.tools import TOOLS, Tool

__all__ = [
    "BROKER_PRINCIPAL",
    "TOOLS",
    "Broker",
    "BrokerClient",
    "BrokerError",
    "BrokerSession",
    "DeliverableStageRequested",
    "DeliverableStaged",
    "DomainRequestPublishRequested",
    "DomainRequestPublished",
    "SessionTrustLowered",
    "Tool",
    "ToolCalled",
    "ToolResult",
    "UnknownToolError",
    "dispatch",
    "load_session",
    "register",
]
