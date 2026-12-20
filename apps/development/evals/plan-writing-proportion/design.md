## Task 1: Mask card numbers in logs

### Goal
Card numbers never appear in the application log, so a leaked log does not leak cards.

### Outcomes
- Any log line containing a run of 13 to 19 digits has all but its last four digits replaced by `*`.
- Log lines with no such run are unchanged.
- Masking adds no more than 1 ms to a log call of 200 characters.

### Steer
None.

### Design

#### Today and after

| | Today | After |
|---|---|---|
| Log output | raw message | message passed through `mask_cards` |

```mermaid
flowchart LR
  M[message] --> K[mask_cards] --> H[log handler]
```

#### Interface
- `app/logging_filter.py`: `def mask_cards(message: str) -> str`, using the regex `\b\d{13,19}\b`.
- `app/logging_setup.py`: a `logging.Filter` subclass `CardMaskFilter` that applies `mask_cards` to `record.msg`, added to the root handler.
- Tests in `tests/test_logging_filter.py`; the check is `pytest`.
