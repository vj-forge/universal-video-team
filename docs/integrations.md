# Integrations

The team works with Python and a browser. The rest is optional: when something is missing, the agents go on without it.

| What | For | Key | Cost |
|---|---|---|---|
| Edge, Chrome or Chromium | draws the animations | no | free |
| ffmpeg (comes with `requirements.txt`) | cuts, joins, captions, sound | no | free |
| yt-dlp | numbers of public videos, in `scout.py` | no | free |
| Wikimedia Commons, NASA | photos and clips | no | free |
| Pexels, Pixabay | more photos and clips | free key | free |
| Gemini TTS | AI voice | yes | see the current price and free quota at Google |

## Skills and other agents of Claude Code
They are not in this repository, because they have their own authors and licenses. If you have them installed, the agents know how to use them:

| Skill | Agent | Use |
|---|---|---|
| `kaizen` | animator, editor | care before changing code |
| image generation, such as `imagen` | thumbnails, media | only with the approval of the cost in that video |

To connect another one: put `Skill` in the `tools` of the agent and write in it when to use it, **and what to do if it does not exist**.

## Another AI voice
`tools/voice/narrator.py` only needs to deliver `audio/narration.wav` and `audio/timings.json`. With a service that is not connected, generate the audio of `narration.txt` there and use:

```
python tools/project.py new "subject" --format explainer --voice recorded
python tools/voice/narrator.py videos/NNN-name --import file.wav
```

## Transcript of recordings
The team does not transcribe. Export a `.srt` from any program or service, and save it next to the video with the same name.
