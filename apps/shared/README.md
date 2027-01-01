# apps/shared

What apps share. It is not a Python package and not a workspace member.

- `domain-requests.yaml`: the vocabulary of domain requests. A publishing app and a handling app both read it, so a need has one wording ([domain requests across apps](../../docs/architecture/route.md#domain-requests-across-apps)). Each entry has a `name`, a `meaning` and a `payload` of fields (`type`, `required`, `meaning`; a `list` carries `items`). Types: `text`, `date`, `datetime`, `integer`, `boolean`, `list`.
- `tests/`: checks the file's shape and the mechanical parts of the rule below.

Nothing reads the file yet; the typed models Core will need are for the Task that publishes the first request.

## Adding an entry

1. Add it in the pull request of the Task that first publishes or handles it, never speculatively.
2. Name the need in domain terms: not an act (`create_…`, `send_…`, `add_…`) and not an app.
3. Describe only the content a handler needs; no field exists for one particular handler.
4. Change an existing entry only by adding optional fields. A rename, a removed field or a newly required field is a new entry, and the old one is retired once no manifest names it.
5. Review it as shared capability, since it affects several apps; it ratchets like an app change ([changing an app](../../docs/architecture/apps.md#changing-an-app)).
