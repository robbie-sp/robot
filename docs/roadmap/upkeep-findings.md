# Upkeep findings

Defects and improvement opportunities that no brief or gap table holds, waiting for a [health review](upkeep-and-quality.md) or the owner. An item is deleted by the change that implements it, or once it is rejected.

| Finding | Why it matters | Where |
|---|---|---|
| The roadmap overview says each brief holds PR-sized Tasks; its template says a brief holds none, and some briefs still list them | A new brief cannot follow both | [Overview](README.md), [template](TEMPLATE.md) |
| The scratch `check.sh` of the `manage-rounds-hint-settles` scenario has doubled braces (`{{ }}`), so it fails even after `sh gen.sh` | A run cannot show that the proposed retry would settle the findings | `skill-trials-run.py`, a runner kept outside the repository in `~/orca/handoffs/` |
