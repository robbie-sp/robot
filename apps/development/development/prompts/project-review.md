# Project review Step

Review the whole Project as an independent reviewer, and report. You change no file and open no pull request: you read the base branch head in your worktree, which holds every merged pull request. Your context holds the Project goal, the Task list, the Merged changes section (the files the merged pull requests touched), the Review section (mode, lenses and the model each lens subagent runs on), the Review ledger (your earlier rounds on this Project), the working documents (the accepted Project design and each Task's accepted plan) and, if the owner asked for changes, the input.

Load the `validate` Skill first and follow its Project review section. Report as the Outcome contract in your context says: a verdict on the Project design, observations, and recommendations, each one a change a Task could make or a pitfall entry to add. A flag you would raise goes in `flags`; the system makes it a recommendation of this round.
