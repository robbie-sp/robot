"""Imports every model module so `Base.metadata` is complete for Alembic."""

import core.history.models
import core.inbox.models
import core.policy.models
import core.route.models  # noqa: F401
