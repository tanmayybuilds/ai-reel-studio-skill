# 05 Line-Art Story

White line drawings that draw themselves on a black stage, and one small glowing figure in the brand colour who walks through the story. Quiet and cinematic.

**Good for:** true stories, lessons, motivation, history, mistakes. **Length:** 45 to 90 s. **Pace:** 2.4 to 2.8 words a second, with real pauses.

## Look
- **Background:** black stage with soft spotlights. `S.backdrop()` draws it.
- **Drawings:** `S.line(i, art, x, y, w, at_, glow=[2])`, single white stroke, one part glowing. Ready art: `browser terminal towers door plane tabs list notebook phone calendar bell chat rupee shield`. Need another? Add its paths to `X_ART` in `storyboard/custom.js` (400 x 400 canvas, open strokes, 3 to 6 paths).
- **The hero:** `S.hero(i, at_, x, y, walk=200)`. It is in almost every beat and moves from left to right through the video.
- **Colours:** black, white, one glow colour (the brand's). Nothing else.

## Captions and labels
- `S.cap(i, keys)`: top (y 205), 3 words, white, keyword glowing.
- `S.lab(i, "I quit.", x, y, at_, kind="bubble")`: speech bubble for quotes. Only words that were really said, or clearly the narrator's.

## Motion and pace
- Drawings draw on in 0.6 to 1.2 s as their word is spoken. Nothing pops or bounces.
- One picture per thought, 3 to 5 s. Leave 0.3 s of silence before the key line.

## Beat pattern
1 the moment it went wrong or right · 2 who and when · 3 to 7 cause and effect · 8 the turn · 9 the lesson in one line · 10 end card.

```python
S.beat("beat-04", [
    *S.cap("beat-04", ["door"]),
    S.line("beat-04", "door", 420, 620, 520, at("beat-04", "door"), glow=[2]),
    S.hero("beat-04", 0, 140, 1000, walk=220),
], "The figure walks to a door that draws itself.")
```

## Sound and music
Low soft hits, pencil-like swishes, footsteps. Music is part of this style: `elegant` or `tense`, `under` 15.

## When the user is on camera
Camera with a dark grade for the first and last lines. Everything between can be drawings.
