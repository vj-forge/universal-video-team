---
description: Turns this team into a specialized one (cooking, games, law, a brand...). Run it in a copy made with tools/derive.py.
argument-hint: "[the niche of the new team]"
---

Specialize this team. Niche: $ARGUMENTS

The general guide is `docs/creating-teams.md`: read it first.

1. **Check that this is a copy.** If the folder is the original (it has videos, or it is the one published on GitHub), stop and offer: `python tools/derive.py ../<name> --formats a,b,c`.
2. **Channel.** Do the steps of `/setup`.
3. **Research the niche** before changing the agents: which videos of it did better than the median of their own channel (`scout.py`), which are the reliable sources, which mistakes and myths are common, which rules of the platform or of the law apply.
4. **Specialize, in this order, and only where the niche demands it:**
   - `formats/`: remove what will not be used; adjust beats and lengths of what stays.
   - `researcher`: ordered list of sources, and the myths of the niche.
   - `reviewer`: the serious mistakes of the niche that block a video.
   - `titles` and `thumbnails`: replace the generic tables with **measured** examples, with link, multiple and date. Without measurement, leave the generic ones.
   - `tools/animation/packs/<niche>.js`: the 5 to 10 objects that will appear in every video.
   - `media`: sources and `--sources` of the niche.
5. **Do not touch** the names of the files between the agents, nor the shape of `cue_sheet.json`, `timings.json` and `media_manifest.json`: the tools depend on them.
6. Rename the title of `README.md` and `CLAUDE.md`, and run `python tests/run.py`.
7. Make a short test video from start to finish. An agent is only ready after a real video passed through it.

End with a list: what changed, what is measured and what is still a guess.
