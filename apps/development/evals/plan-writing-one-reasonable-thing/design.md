## Task 1: Import contacts from CSV

### Goal
The owner can import a CSV file of contacts into the contact store, so contacts need not be typed in.

### Outcomes
- Running `contacts import <file>` adds one contact for each row and prints `added N`.
- A file with more than 10,000 rows is refused, with exit code 2 and the message `too many rows: limit 10000`.
- A row with no email stops the import with exit code 2 and the message `row 3: missing email` (the row number is the data row's, counting from 1); nothing is added.

### Steer
None.

### Design

#### Today and after

| | Today | After |
|---|---|---|
| Adding contacts | `contacts add <name> <email>` | Also `contacts import <file>` |

```mermaid
flowchart LR
  F[CSV file] --> P[parse_contacts] --> V[validate] --> S[ContactStore.add_many]
```

#### Interface
- `contacts/importer.py`: `def parse_contacts(path: Path) -> list[Contact]`, raising `ImportError_(message: str)` with the messages above; constant `MAX_ROWS = 10_000`.
- `contacts/cli.py`: subcommand `import`; maps `ImportError_` to exit code 2 and prints its message to stderr.
- Tests in `tests/test_importer.py`; the check is `pytest`.
