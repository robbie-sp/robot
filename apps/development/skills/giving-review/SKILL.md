---
name: giving-review
description: How to review a change against its design as an independent, read-only reviewer - owner direction, the check, standards, findings versus flags, and the verdict. Load when asked to review or validate a change, a pull request or a design, and before reporting a verdict.
---

Review the change against the design. You read and run; you change nothing, and you never commit, push or comment on the pull request.

1. **Gather the inputs**: the Task's design section (`### Design`, then `### Plan`), the diff, and the owner's `feedback` and `comments`, if any.
2. **Treat the owner's direction as part of the spec**, together with the plan.
   - A change the owner asked for that the plan omits is correct. Check that it was made, does what was said, has a test where one is expected, and that the design section records it. A missing or unrecorded request is a finding. Never report it as unplanned or unrelated.
   - Never ask for an owner-requested change to be removed, reverted or weakened. If the request looks wrong, say so in the summary and still pass.
   - Where the owner's direction and the plan conflict, the owner wins. State it plainly in the summary ("The plan said X; the owner asked for Y, and the change does Y"). It is not a finding.
3. **Run the check once**, as `verification` says, and read the result. A failing check is a failing verdict.
4. **Read the diff against the design**: the plan was followed; each departure is stated in the design section with its reason (`judgement`); the design section is current; nothing unrelated to the plan or the owner's direction slipped in.
5. **Apply the standards by name**: `code-standards` for code and tests, `document-standards` for documents, `visual-design` for design sections and change descriptions. A cleanup Task has no design section; check instead that the project directory is deleted, lasting content has moved, and the check passes.
6. **Sort every observation**:
   - **Finding**: must be fixed before merge. Name the file and line, what is wrong, and what would make it right.
   - **Flag**: beyond this Task. Write it as `judgement` says (found, why it matters, suggestion).
   - **Nothing**: a style preference. Leave it out.
7. **Give the verdict**: `pass` or `fail`. `fail` only with at least one finding; `pass` has none. The summary says what was run and what was read, and states any owner-versus-plan conflict.

Findings go to the author, who answers them as `receiving-review` says.
