"""The model gateway: how a Session reaches the model provider.

A Session's pi calls the gateway with a per-Session token; the gateway holds the
provider credential, forwards the call and records what it used against the
Session. Importing this package registers its Facts and projector.
"""

from core.gateway import models as _models  # noqa: F401 (registers the projector)
from core.gateway.facts import ModelUsageRecordRequested, ModelUsed
from core.gateway.handlers import GATEWAY_PRINCIPAL, register
from core.gateway.server import (
    Gateway,
    GatewayNotConfiguredError,
    check_credential_file,
)

__all__ = [
    "GATEWAY_PRINCIPAL",
    "Gateway",
    "GatewayNotConfiguredError",
    "ModelUsageRecordRequested",
    "ModelUsed",
    "check_credential_file",
    "register",
]
