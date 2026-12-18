[![make.fun bounty](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7?utm_source=github&utm_medium=readme&utm_campaign=u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7) [![rank](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/Hagai17/cat-keyboard-dec17/rank.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7) [![reward](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/Hagai17/cat-keyboard-dec17/reward.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7?utm_source=github&utm_medium=readme&utm_campaign=u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)

# It Wasn't Me (The Paw Is Still On The Keys)

One picture: a big orange tabby caught sitting on a computer keyboard.
One paw is raised in denial, pink palm to the viewer, huge green eyes
pleading innocence, tiny "o" mouth mid-protest — while the other paw
is still planted on the keys, mashing the red ones flat, a keycap
popped clean off. Behind it the glowing monitor shows the evidence:
lines of paw-typed gibberish, including one incriminating red line,
`asdfMEOW;;`, and a paw print smudged on the screen.

## How it works

`main.py` is pure Python standard library. The scene is rasterised by
hand on a 2x supersampled canvas (gradients, ellipses, polygons,
capsule strokes, a tiny bitmap font for the gibberish), box-downsampled
to 1024x1024 for anti-aliasing, and encoded as PNG with `zlib` +
`struct`. Deterministic: no randomness, no wall clock, no network —
two runs are byte-identical.

## Run

```sh
python3 main.py            # writes /output/entry.png
ENTRY_OUTPUT=out.png python3 main.py
```

Output: 1024x1024 PNG, well under the 1 MiB cap.
