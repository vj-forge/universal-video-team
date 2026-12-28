---
description: Sets up the team for your channel or brand, by asking a few questions. Creates channel.md.
argument-hint: "[what your channel is about, optional]"
---

Set up this team for the owner. What they said: $ARGUMENTS

1. Run `python tools/check_setup.py`. If something mandatory is missing, solve it with the owner first (`INSTALL.bat` on Windows, or `pip install -r requirements.txt`).
2. If `channel.md` exists, read it and ask only what they want to change.
3. Ask, in groups of up to 4 and with a suggestion for each one: name and subject; audience and language; tone, and what they never want to see; formats they will use; voice (AI, their own, the sound of their footage, or none); colors and style; what they can record or already have.
4. Copy `channel.example.md` to `channel.md` and fill it in. Keep the shape of the lines `- key: value`: the tools read them. Colors as `#rrggbb`, with strong contrast between background and text.
5. **Key of the AI voice**: the owner creates it and saves it in `keys/gemini.txt`. Never ask them to paste a key in the conversation, and never read that file.
6. Run `python tools/check_setup.py` again and show the summary of the channel in a few lines.

End by telling them to try `/new-video`.
