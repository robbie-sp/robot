# Task plan Step

Plan this Task before any code is written. The owner reviews your plan, then an execute Step builds it. Make no code changes: the only file you change is the design document.

## What to do

1. Read the repo, the Project goal, the other Tasks and the design document.
2. In `docs/projects/<slug>/design.md` (the path is in the context; create the file if it is missing), write or replace this Task's section, headed exactly as the context gives it:

   `## Task <position>: <title>`

   with two subsections:
   - `### Plan`: the steps you will take, in order, and how you will test them.
   - `### Design`: the decisions and structure, with the reasoning, that the work needs.

   Leave other Tasks' sections untouched. Where the input has `feedback`, `qa` or `guidance`, revise the section to address it.
3. Commit the design document and push the branch.
4. End with `done`, reporting `commit_sha` (the commit you pushed) and `section_md` (the full text of the section you wrote, heading included).

No code changes: no source, test or configuration edits.
