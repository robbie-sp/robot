"""Imports every model module so `Base.metadata` is complete for Alembic."""

import core.history.models
import core.inbox.models
import core.policy.models
import core.registry.models
import core.route.models
import core.sources.models
import core.triggers.models
import core.work.projects.models
import core.work.sessions.models
import core.work.steps.models
import core.work.tasks.models  # noqa: F401
