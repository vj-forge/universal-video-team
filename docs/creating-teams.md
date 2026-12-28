# Creating another team from this one

```
python tools/derive.py ../cooking-team --formats tutorial,list,short
```

The copy has the agents, tools, formats and tests, and **does not have** videos, results, downloaded media, keys or `channel.md`. Open the new folder in Claude Code and run `/specialize cooking`.

## Where each thing goes
| What changes | Where |
|---|---|
| Name, voice, colors, tone | `channel.md` |
| How one kind of video is told | `formats/<name>.md` |
| What the team knows of the niche (sources, serious mistakes, formulas that worked) | the agent of that work |
| Objects that always appear | `tools/animation/packs/<niche>.js` |
| Order of the stages | `stages()` in `tools/project.py` **and** `.claude/commands/new-video.md` |

If a rule is in two places, one of them will get old. Write it once.

## The contract between the agents
Agents do not talk to each other: they leave files. These shapes can gain fields, but not lose or rename them, because the tools read them.

| File | Written by | Read by |
|---|---|---|
| `project.json` | `project.py` | everyone |
| `brief.md` | strategist | researcher, titles, scriptwriter |
| `dossier.md` | researcher | titles, scriptwriter, reviewer, animator, media |
| `titles.md` | titles, owner | scriptwriter, thumbnails |
| `narration.txt`, `cue_sheet.json` | scriptwriter (or `cut.py`) | voice, media, animator, editor |
| `cuts.json` | scriptwriter | `cut.py` |
| `review.md`, `final_review.md` | reviewer | coordinator, scriptwriter, editor |
| `audio/narration.wav`, `audio/timings.json` | voice | animator, editor |
| `media_manifest.json`, `credits.txt` | media | animator, editor, reviewer |
| `scenes.js` | animator | editor |
| `sound.json` | editor | `mix.py` |
| `render/publish.mp4`, `qa_report.md` | editor | reviewer, owner |

## A new agent
Create one only when there is a separate product to deliver (a file), or when somebody needs to check without having made it. Otherwise it is one more rule in an existing agent.

```
---
name: name-of-the-file
description: What it delivers. When to use it.
tools: Read, Write
model: sonnet
---
```

Then add it to `stages()` and to `/new-video`.

## Before calling it ready
1. `python tests/run.py --video`
2. One short video, from start to finish, with the owner watching it.
3. Write down what the agents did wrong in that video, and turn it into a rule or, better, into a check in `check.py`.
