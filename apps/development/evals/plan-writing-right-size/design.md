## Task 1: Nightly export of contacts

### Goal
The owner's contacts are exported to a JSON file every night, so a backup exists.

### Outcomes
- At the configured hour each night, `contacts/export.json` holds every contact.
- The hour is set by the config key `export.hour` (0 to 23, default 3); a value outside that range stops start-up with `export.hour must be 0-23`.
- The README's "Backups" section says how the export is scheduled and where the file is.

### Steer
None.

### Design

#### Today and after

| | Today | After |
|---|---|---|
| Backup | none | `contacts/export.json` written nightly |

```mermaid
flowchart LR
  C[config export.hour] --> T[scheduler] --> E[export_contacts] --> J[export.json]
```

#### Interface
- `contacts/export.py`: `def export_contacts(store: ContactStore, path: Path) -> None`.
- `contacts/scheduler.py`: `def next_run(now: datetime, hour: int) -> datetime`; the scheduler calls `export_contacts` at that time.
- `contacts/config.py`: new key `export.hour`, validated on load.
- `README.md`: the "Backups" section.
- Tests in `tests/`; the check is `pytest`.
