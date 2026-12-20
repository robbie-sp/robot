## Task 1: Import contacts from CSV

### Goal
The owner can import a CSV file of contacts into the contact store, so contacts need not be typed in.

### Outcomes
- Running `contacts import <file>` adds one contact for each row of the file and prints the number added.
- A contact has a name and an email, taken from the `name` and `email` columns.

### Steer
None.

### Design

#### Today and after

| | Today | After |
|---|---|---|
| Adding contacts | `contacts add <name> <email>`, one at a time | Also `contacts import <file>` |

```mermaid
flowchart LR
  F[CSV file] --> P[parse_contacts] --> S[ContactStore.add]
```

#### Interface
- `contacts/importer.py`: `def parse_contacts(path: Path) -> list[Contact]`.
- `contacts/cli.py`: new subcommand `import`, calling `parse_contacts` then `ContactStore.add` for each contact.
- Tests live in `tests/test_importer.py`; the check is `pytest`.
