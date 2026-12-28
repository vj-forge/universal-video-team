---
description: Produces a video of any format from start to finish, stopping only for the owner to approve title, script and look.
argument-hint: "[subject, format and length, all optional; or the number of a video to continue]"
---

Produce a video with the team. Request of the owner: $ARGUMENTS

You coordinate: call each agent by name, give them the folder of the video, and check that the files exist before going on. Do not do their work and do not skip a stage. Read `channel.md` first (if it does not exist, suggest `/setup`, and go on with `channel.example.md` if they prefer).

**Continue:** if the request is the number or name of a video, run `python tools/project.py status videos/NNN-name` and start at "Next". This command also shows, at any moment, what is missing.

## Stages

1. **Format and folder.** `python tools/project.py formats`. If the owner did not say the format, choose by the subject and say why in one line; if there is no subject, ask the **strategist** for 3 finalists first. Create it with `python tools/project.py new "subject" --format X` (plus `--aspect`, `--seconds`, `--voice` or `--visual` if the owner asked for something different from the card). Recorded material goes to `footage/`: ask for it now.
2. **strategist**: `brief.md`.
3. **researcher**: `dossier.md`, unless the card says `research: none`. If the dossier knocks down the promise, go back to 2 with the new angle.
4. **titles** (pass 1).

   **STOP 1.** Show the finalists, the 3 titles with the thumbnail idea, and the recommendation. Write the answer in `titles.md`, line `Chosen:`.

5. **scriptwriter**: script and cue sheet, or `cuts.json`.
6. **reviewer** (review 1). ADJUST returns to the scriptwriter. At most 2 rounds.

   **STOP 2.** Show the verdict, facts not confirmed, estimated length, the text of the first 30 seconds, and what the owner needs to record. Wait for the ok.

7. **voice**.
8. In parallel: **media** (visual `media` or `mixed`) and **titles** (pass 2).
9. **animator** (visual `animated` or `mixed`), after the media.
10. **thumbnails**, if the card says `thumbnail: yes`.

    **STOP 3.** Show the thumbnails with `comparison.png` and the sample of the first 30 seconds. Wait for the ok.

11. **editor**: final video, captions, sound and `qa_report.md`.
12. **reviewer** (review 2). ADJUST returns to whoever it points out. At most 2 rounds.
13. **`publish.md`**, written by you, with the model below.
14. Record it, with the exact names of the tables of the agents:

    ```
    python tools/results/summary.py --record video=NNN-name "title=..." "topic=..." "title_formula=..." "thumb_concept=..." "script_version=..." minutes=8
    ```

Stops exist because the next stage is expensive to redo. If the owner says "go straight through", skip them and list the decisions you made at the end.

## Cost
Image or video generation by paid service only with the approval of the owner **for that video**, with the estimated cost. Only then write `PAID IMAGE APPROVED` in the request to the agent.

## `publish.md`
```
# Publish: NNN-name
File, subtitles, thumbnails (which one first)

## Title
Chosen one, and 2 variations for the A/B test

## Description
2 sentences with the promise, chapters, sources, credits (credits.txt and music)

## Chapters
0:00 ... (at least 3, of 10 seconds or more; use the beats and timings.json)

## Tags, first comment

## Before publishing
- [ ] Watch it whole, with sound (minutes pointed out: ...)
- [ ] Declare realistic content made or changed with AI, including the voice, where the platform asks
- [ ] Declare sponsorship, received product or affiliate link
- [ ] Decide the media of medium or high risk: ...
- [ ] News: check again if it is still true
```
Leave out what does not apply (a promo has no chapters).

You do not publish or send anything. Say where `publish.md` is, what depends on the owner, and that `/results` waits for the numbers after 7 days.
