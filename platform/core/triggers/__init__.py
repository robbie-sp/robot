"""triggers: the standing rules by which work arises, held as rows in `core.db`.

An app declares Triggers in its manifest; install makes them rows, and Requests
make more. Core's Scheduler fires them: schedule Triggers by a tick, event
Triggers as a subscriber of the Fact log, on-request Triggers by a Request.

This package's `__init__` imports nothing: the manifest imports `core.triggers.spec`,
and re-exporting the rest here would make `core.registry` and this package import
each other. Import from the submodules.

Importing `core.triggers.models` registers the projectors of every Trigger Fact.
"""
