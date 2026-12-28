# Writing `scenes.js`

`tools/animation/engine.js` draws every frame in an invisible browser, in time with the voice. A scene is a list of shots:

```js
S('c001',
  [0, (t, d, q) => {                              // first shot: starts with the scene
    background('base', t);
    big('70%', W / 2, H * .45, 300, t - q('seventy'));   // enters when the voice says "seventy"
  }],
  ['but the rest', (t, d, q) => {                 // second shot: starts at this phrase
    photo('c001_a.jpg', t, d, { z1: 1.2, dark: .4 });
  }, 'left']);                                    // transition into the shot
```

- `t`: seconds since the shot began. `d`: length of the shot. `q('phrase')`: second when the phrase is said.
- The phrase must be **exactly as in the narration** of that scene (accents and punctuation do not matter).
- Without voice, use numbers: `[2.5, (t, d) => {...}]`.
- Transitions: `left`, `right`, `up`, `zoom`, `fade`, `cut`.

## Any aspect ratio
`W` and `H` are the size of the video; `U` is 1 in a 1080 px frame; `VERTICAL` says if it is taller than wide. Positions with `W * .5`, thickness with `6 * U`. Text sizes are already multiplied by `U`.

## Functions
| Group | Functions |
|---|---|
| Time | `prog`, `easeOut`, `easeInOut`, `spring`, `mix`, `countTo`, `thousands`, `rnd` |
| Background | `background(tone, t)`: `base`, `accent`, `calm`, `alert`, `plain`; `particles`, `gridLines` |
| Text | `text`, `caption`, `paragraph`, `big`, `tag`, `quote`, `lowerThird` |
| Media | `photo`, `clip` (full screen); `framed` (card, `browser`, `phone`) |
| Information | `bar`, `barChart`, `lineChart`, `timeline`, `list`, `card`, `versus`, `gauge`, `code` |
| Pointing | `arrow`, `focusRing`, `cursor`, `check`, `cross`, `waves`, `route` |
| Objects | `person`, `clock`, `calendar`, `bulb`, `glow` |
| Basic shapes | `box`, `circle`, `poly`, `at`, `withAlpha` |

The comments of `engine.js` explain each argument, and `examples/demo/scenes.js` uses many of them. Anything the canvas can do also works, through `g`: `examples/why_ice_floats/scenes.js` draws its own water, molecules, iceberg and fish.

## Colors
`COLOR.background`, `primary`, `secondary`, `accent`, `text` come from `channel.md`. There are also `panel`, `muted`, `good`, `bad`, `white` and `black`. Your own colors must be `#rrggbb`.

## Packs
A pack is a `.js` file in `tools/animation/packs/` with extra drawings, turned on in `channel.md` (`- packs: space`). `space.js` is an example.
