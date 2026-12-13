## Project goal
Let the owner see which reminders are overdue on the noticeboard.

## Tasks
1. Overdue flag: store `overdue` on each reminder (done)
2. Overdue banner: show a banner on the board when any reminder is overdue (this Task)
3. Reminder sorting: `apps/noticeboard/board.py` becomes the one place that orders cards; Task 3 rewrites it (ready, owned by Task 3)

## This Task
Show a red banner at the top of the noticeboard when at least one reminder is overdue, naming how many. The board is rendered by `apps/noticeboard/board.py`, which already builds the list of cards; the quickest build adds the banner code in that file's `render_board` function.
