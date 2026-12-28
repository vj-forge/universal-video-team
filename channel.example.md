# Channel identity

Copy this file to `channel.md`, or run `/setup`. Every agent reads it before working. The lines `- key: value` are also read by the tools: keep their shape.

## Basics
- channel: Everyday Science
- language: en
- default_format: explainer

**Subject:** how ordinary things work.
**Audience:** curious adults, without technical background, watching on the phone.
**Tone:** clear, light and precise. Humor comes from the fact, never at the expense of someone.
**Never:** fear as bait, politics, jokes about accidents.

## Voice
`voice_mode`: gemini (AI) | recorded (you read) | original (sound of the footage) | none

- voice_mode: gemini
- voice:
- voice_style: clear, warm and curious, natural pace, not theatrical
- voice_model: gemini-3.8-flash-tts
- words_per_minute: 145

## Look
Colors as #rrggbb. `font` is the name of a font installed on the computer (empty = system font). `packs` turns on extra drawings of `tools/animation/packs/`, for example `space`.

- color_background: #0e1420
- color_primary: #2f7bff
- color_secondary: #7a4dff
- color_accent: #ffc64a
- color_text: #ffffff
- font:
- packs:

**Style:** flat shapes, large numbers, little text, one subject per screen.

## Subject search
Terms used by `scout.py`, separated by `;`, with the language in front.

- search_terms: en=how things work explained; en=everyday science; es=como funciona explicado; pt=como funciona explicado

## What the owner can record
Screen of the computer and hands, with a phone. Does not appear on camera.

## Decisions of the owner
Write here, with the date, what was approved or refused. The agents follow it as a rule.
