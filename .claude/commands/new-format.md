---
description: Creates a new format card (podcast cut, recipe, trailer, debate...) that the whole team starts to understand.
argument-hint: "[the kind of video, and links of examples if you have them]"
---

Create a new format. Request: $ARGUMENTS

1. Read `formats/_template.md`, and the two existing cards that are closest. If one of them already solves it with `--aspect`, `--seconds`, `--voice` or `--visual`, say so and do not create another.
2. Study 3 to 5 good examples: what opens the video, how it advances, how it ends, length of the scenes. Structure can be learned; sentences and pictures are not copied.
3. Write `formats/<name>.md`. Percentages in the beats, at least 2 versions, and in "Reviewer looks for" the mistakes that **only** this format has.
4. Run `python tests/run.py` (it validates the header) and `python tools/project.py formats`.
5. Show the owner the beats and offer to make a test video.
