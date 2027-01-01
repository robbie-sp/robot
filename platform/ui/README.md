# Web client

The TypeScript client Core serves from `dist/`. Its design is [architecture: client](../../docs/architecture/client.md).

## Developing

```sh
npm ci
npm run dev      # Vite, proxying /api to Core on port 8765
npm run build
npm run check    # API types, tsc, vitest, build
```

API types are generated from Core's OpenAPI schema by `npm run gen-api`; the check fails when they are stale.

## Visual record

A Playwright harness captures screenshots and a trace of the UI against fixture data, with no Core, database or Python. It is a Session tool, not part of the check.

```sh
npx playwright install chromium            # once per machine
VISUAL_LABEL=before npm run e2e            # on the unchanged base
VISUAL_LABEL=after npm run e2e             # on the change (the default label)
e2e/publish.sh <slug>                      # slug: [a-z0-9-]+
```

`npm run e2e` writes PNGs to `visual-record/<label>/` (gitignored) and a trace per test under `visual-record/<label>/trace/`, and fails a test whose page logs a console error or throws; open a trace with `npx playwright show-trace <trace.zip>`. Fixtures are in [`e2e/fixtures.ts`](e2e/fixtures.ts), typed from the API types, so a schema change breaks `tsc`.

[`publish.sh`](e2e/publish.sh) commits the files to the orphan branch `visual-record` under `<slug>/before|after/`, so images are kept per pull request without entering `main` or the diff, and prints their URLs for the pull request description. The URLs work only for a github.com remote.
