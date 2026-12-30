## Task 3: List entries since a date

### Goal
The owner can list only the journal entries written on or after a given day, so a week's review does not scroll the whole journal.

### Outcomes
- `python cli.py list --since 2024-05-02` prints only the entries dated 2024-05-02 or later, in file order.
- `python cli.py list` prints every entry, as today.
- A `--since` value that is not a `YYYY-MM-DD` day ends with argparse's usage error and exit code 2.
- No new security, performance or observability outcome: the value reaches no file path or command.

### Steer
- **Judgement call (technical): dates are compared as text.** `add` writes every date with `date.isoformat()`, so text order is date order. Rejected: parsing each stored date, which adds a failure mode for no gain.
- **Judgement call (technical): the filter lives in `cli.py`.** `journal.load` stays a plain reader. Rejected: a `since` parameter on `load`, which has no second caller.

### Design

| | Today | After |
|---|---|---|
| `list` | every entry | every entry, or those on or after `--since` |

`cli.py` gains `--since` on the `list` command. Its argparse `type` accepts a value only if `date.fromisoformat(value).isoformat() == value`, so only a `YYYY-MM-DD` day passes, and keeps it as text. `journal.py` is unchanged.

```mermaid
flowchart LR
  A[cli list --since D] --> B[journal.load] --> C[keep date >= D] --> E[print]
```
