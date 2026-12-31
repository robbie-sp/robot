---
name: project-design-plan
description: How to propose changes to a Project's plan (its ordered Tasks), keeping them consistent with the Project design - size Tasks, say which may change, and state "no change" when the plan stands. Load when asked to plan a Project, break a goal into Tasks, or review the plan.
---

The Project has a design, and an execution plan that carries it out: the ordered list of Tasks. The project design and plan step maintains that list. It proposes; the owner approves, and only then are Tasks changed. The worktree is read-only: edit, commit and push nothing.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

1. **Read** the repo, the Project goal, the Project design among the working documents if there is one, and the current Task list with their states. Tasks must fit the design; if a change would contradict it, say so in the summary.
2. **Follow the input.** On the first plan, break the goal into Tasks and propose a title and goal for the Project. Follow the owner's steer. Address `feedback` and `qa` on an earlier proposal. When the input holds `recommendations`, the owner approved a Project review's: plan a Task for each one worth making, a pitfall entry and a lasting fact to move included, and in the summary say why for each you leave out. No Task for any of them is a valid answer only if every one is wrong. The Task's description holds the recommendation's problem and fix, so a later Session needs no review. When the owner asked for this plan, the summary answers them directly, even if nothing changes.
3. **Size each Task to one pull request**: small enough to review, with a title and description that tell a later Session what to build and why.
   - A Task is one capability a reviewer can hold in mind at once, in one component. It may touch many files; do not size by file count. Its description fits a short paragraph.
   - Split by capability, not by technical layer; two parts that can ship separately are two Tasks.
   - Put the riskiest Task first, and any Task that would be harder to reverse later.
   - Mark the Tasks that can stack, in their descriptions.
   - When the owner's Note ends in a *Feedback context (sent from the client)* block, copy the block unchanged to the end of the description of each Task you create from it.

   Load `document-standards` for the text.
4. **Respect the rules for change.**
   - A Project begun before the Project review may have a closing Task: leave it untouched and last. A new Project has none.
   - Only Ready Tasks may be edited, moved or abandoned. Leave active, blocked, done and abandoned Tasks alone, even if the plan moved around them.
   - Kinds of change: create a Task, edit a title or description, move a Task, abandon a Task (with a reason), revise the Project's title and goal.
   - "No change" is a valid answer, often the right one. State it; do not invent changes.
5. **Report** as the outcome contract in your context says; it defines how changes are encoded, including how to say "no change". Refer to Tasks by the ids in the context.
