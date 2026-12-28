# Universal Video Team

A team of 10 AI agents for [Claude Code](https://code.claude.com/docs) that takes a video from the idea to the finished file: research, title, script, voice, pictures, animation, editing, sound, thumbnail and review. It works for **many kinds of video**, and it is made to be copied and turned into specialized teams.

You approve the title, the script and the look. Nothing is published without you.

![Excerpts of a video about why ice floats: ice cubes, molecules, an iceberg and a frozen lake](docs/demo.webp)

*Excerpts of [`examples/why_ice_floats`](examples/why_ice_floats/scenes.js). Every frame is drawn by code, without a key or a paid service.*

## Kinds of video
| Format | For | Shape |
|---|---|---|
| `explainer` | answering a question | 16:9 |
| `documentary` | investigating a real subject | 16:9 |
| `story` | real or fictional stories | 16:9 |
| `tutorial` | teaching a task | 16:9 |
| `lesson` | classes and training | 16:9 |
| `list` | rankings and collections | 16:9 |
| `review` | evaluating and comparing | 16:9 |
| `news` | recent facts | 16:9 |
| `promo` | product, company, cause | 16:9 |
| `short` | Shorts, Reels, TikTok | 9:16 |
| `interview`, `vlog` | editing what you recorded | 16:9 |
| `ambient` | without voice: music, text, loop | 16:9 |

All of them accept another aspect ratio (`16:9`, `9:16`, `1:1`, `4:5`) and another length. Missing one? `/new-format`.

## Start
You need [Claude Code](https://code.claude.com/docs), Python 3.10 or newer, and Edge, Chrome or Chromium.

**Windows:** open `INSTALL.bat`.

**Mac and Linux:**
```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tools/check_setup.py
```

Test without any key (makes the video above, 20 seconds, in `videos/`):
```
python tools/demo.py
python tools/demo.py --aspect 9:16
```

Then open this folder in Claude Code:

| Command | What it does |
|---|---|
| `/setup` | asks about your channel and writes `channel.md` |
| `/new-video why ice floats` | makes a video from start to finish |
| `/new-video 003` | continues video 003 where it stopped |
| `/results` | records the numbers and says what to test next |
| `/new-format` | teaches the team a new kind of video |
| `/specialize` | turns a copy into a team for one niche |

## How it works
```
 strategist -> researcher -> titles -> [you] -> scriptwriter <-> reviewer -> [you]
                                                                    |
      publish.md <- reviewer <- editor <- [you] <- thumbnails <- animator <- media <- voice
```

| Agent | Delivers |
|---|---|
| strategist | subject and angle, with real numbers of public videos |
| researcher | facts with source and degree of certainty |
| titles | the promise, before the script |
| scriptwriter | narration and cue sheet, or the selection of your footage |
| reviewer | checks facts and script, and then the finished video |
| voice | AI voice, your recording, or the original sound, with the time of each scene |
| media | free pictures and clips, with license |
| animator | scenes drawn in code, in time with the words |
| thumbnails | 3 concepts, compared with the competitors |
| editor | assembly, captions, music, quality report |

Three layers keep it universal:
- **Agents** know the craft. They are the same for any video.
- **`formats/`** know each kind of video: beats, length, aspect, what blocks it.
- **`channel.md`** knows you: subject, voice, colors, tone.

## Create other teams
```
python tools/derive.py ../cooking-team --formats tutorial,list,short
```
Then open the new folder and run `/specialize`. Guide: [docs/creating-teams.md](docs/creating-teams.md).

## Voice, media and costs
- **Voice:** AI (Gemini, needs a key in `keys/gemini.txt`), your own recording, the sound of the footage, or none.
- **Media:** Wikimedia and NASA work without a key; Pexels and Pixabay with a free one.
- **Costs:** the use of Claude, and the paid services you turn on. The agents ask before spending. Details in [docs/integrations.md](docs/integrations.md).

## Limits, honestly
- The agents see frames but **do not hear** and do not see movement. Watch the whole video before publishing.
- The structures and formulas in the format cards are craft starting points, **not measured results**. Replace them with your own numbers, using `/results`.
- There is no automatic transcription: interviews need a `.srt`.
- Animation is 2D. It does not generate realistic video.
- A free license can be wrong at the source. The manifest says where each file came from: check what matters.
- Rules of platforms change. Read the official ones about [monetization](https://support.google.com/youtube/answer/1311392) and [AI disclosure](https://support.google.com/youtube/answer/14328491).

## For those who will change it
```
python tests/run.py            seconds
python tests/run.py --video    makes small videos of every kind, a few minutes
```
[Animation guide](docs/animation.md) · [Integrations](docs/integrations.md) · [Creating teams](docs/creating-teams.md)

## Authors
[@zerobertoq26](https://github.com/zerobertoq26) and [@Vinicius-4747](https://github.com/Vinicius-4747)

## License
MIT. The caption font (Anton, SIL Open Font License) is downloaded on first use and is not in this repository.
