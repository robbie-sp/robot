"""Names a framework reads by convention, which vulture cannot see used.

`platform/check deep` passes this file to vulture, which reads it as code, so a
name read here counts as a use. Only a name some framework reads by convention
belongs here. Anything else vulture reports is review input to answer, not to
silence.
"""

from typing import Any

_framework: Any = None

# `ConfigDict` on every pydantic model, read by pydantic and never by us.
_ = _framework.model_config

# The `TypeDecorator` contract SQLAlchemy calls (`core/history/models.py`).
_ = _framework.impl
_ = _framework.cache_ok
_ = _framework.process_bind_param
_ = _framework.process_result_value
_ = _framework.dialect
