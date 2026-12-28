---
description: Records the numbers of a published video and says what to test in the next one.
argument-hint: "[video and numbers copied from the platform]"
---

Data of the owner: $ARGUMENTS

1. Identify the video in `videos/` and the numbers. A number that is missing stays empty: do not estimate. Ask only what is needed to know which video it is.
2. Record (use only the fields you have):

   ```
   python tools/results/summary.py --record video=NNN-name impressions=... ctr=... views_48h=... views_7d=... retention_30s=... retention_avg=... chose_to_view_pct=... "ab_winner=..."
   ```

3. Run `python tools/results/summary.py` and explain in up to 5 lines:
   - Low click with good retention: title or thumbnail.
   - Good click with a drop before 30 seconds: the opening does not keep the promise.
   - Both low: the subject. Both good: repeat the combination.
   - Vertical video with low "chose to view": the first second. Good entry with low retention: the middle drags.
4. Give **one** change to test in the next video. With fewer than 5 videos of the format, call it a hint, not a conclusion.

Compare a video only with others of the same format. In promo and lesson, ask for the result that matters (sales, contacts, completed exercises) and write it in `notes`.
