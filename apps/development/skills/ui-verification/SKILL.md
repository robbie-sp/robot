---
name: ui-verification
description: How to judge a UI change from its screenshots. Load after a UI change, before claiming how it looks, and when writing the before-and-after images into a pull request.
---

A clean run does not show a good UI. Read the images the run captured.

1. **Capture** the images as the repository's visual record instructions say (its README routes to them). A missing browser or harness fails the Step; never skip it. The run fails on a console or page error: read the message and fix its cause.
2. **Read each image captured this round.** Look for overlapping or clipped elements, broken images, placeholder text, and text that does not fit.
3. **A claim about the UI names the image and what it shows.** "`raise-note-phone.png` shows the Raise button fully inside the dialog", not "the dialog looks fine".
4. **Capture fresh each round.** Never reuse an earlier image.
5. **At most two rounds** of fix and re-capture. Then flag what remains, as `judgement` says.
