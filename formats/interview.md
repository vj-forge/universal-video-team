---
description: Edits a recorded conversation: interview, podcast or testimony
origin: footage
aspect: 16:9
seconds: 900
seconds_min: 60
seconds_max: 5400
scene_min_s: 1
scene_max_s: 120
opening_max_words: 60
visual: media
voice: original
research: light
thumbnail: yes
captions: srt
ai_max_pct: 0
---

# Interview

## When to use
There is already a recording. The work is choosing, ordering and cleaning, without changing what the person said.

## Beats
| % of the video | Beat | What to choose |
|---|---|---|
| 0 | hook | The strongest sentence of the conversation, up to 20 seconds |
| 3 | who is it | Name, and why this person deserves to be heard |
| 8 | theme 1 | The easiest subject to follow |
| ... | theme N | Each theme starts at the question or at the sentence that opens it |
| 60 | peak | The most personal or most unexpected passage |
| 92 | close | A sentence that sounds like an ending, not a farewell |

## Versions
- **Conversation:** questions and answers.
- **Monologue:** only the guest; the questions disappear.
- **By themes:** order by subject, not by time.

## Picture
The recording itself. Name and role in `on_screen_text` at the first appearance. For animation over the footage, change `visual` to `mixed` in project.json.

## Sound
Same volume between voices. Leave the breathing between thoughts: cutting everything sounds artificial.

## Reviewer looks for
- **Cut that changes the meaning.** Compare each cut with the original passage, including the sentences before and after.
- Joining halves of different answers as if they were one: not allowed.
- Authorization of the guest, and passages they asked to remove.
