# 03 Build-Up 3D

One ordinary thing on a street. Every sentence adds one more upgrade to it, until it is absurd. The viewer stays to see how far it goes.

**Good for:** funny escalation, feature lists, before and after, "how to turn X into Y". **Length:** 30 to 50 s. **Pace:** about 3 words a second.

## Look
- **World:** `S.world(i, {"set": "street", ...})`, bright daylight. The same object stands in the same place in every beat, and keeps everything it already has. Copy the last beat's props and add one.
- **One hero:** a car, a shop (`crate` plus `sign`), a phone, a desk. Brand colour on the newest part only, so the eye goes there.
- **Text:** white, thin outline, small labels with a line to the new part.

## Captions and labels
- `S.cap(i, keys)`: under the object (y 1270), 3 words, one in a brand-coloured box.
- `S.lab(i, "+ TURBO", 640, 520, at_, kind="callout", to=[520, 760])`: a callout whose line ends on the new part.

## Motion and pace
- New parts drop or pop on their spoken word (`anim: "drop"`, `at`), with a `smoke` or `shake` event.
- Camera: a small orbit that continues from beat to beat, closer on detail, wide (`pull-back`) for the final reveal.
- Steps get bigger each time. The last one is ridiculous. Then one second of quiet.

## Beat pattern
1 the plain object and a bold promise · 2 to 8 one upgrade each · 9 full reveal · 10 the joke or the real lesson · 11 end card.

```python
base = [{"model": "car", "color": "red", "pos": [0, 0, 0]}]
S.beat("beat-03", [*S.cap("beat-03", ["rocket"]), S.lab("beat-03", "ROCKET", 660, 560, at("beat-03", "rocket"), kind="callout", to=[560, 820])],
       "A rocket drops onto the car.", base=S.world("beat-03", {
           "set": "street", "camera": "orbit", "wide": 7,
           "props": [*base, {"model": "rocket", "pos": [0, 1.4, 0], "scale": .6, "at": at("beat-03", "rocket"), "anim": "drop"}],
           "events": [{"type": "smoke", "at": at("beat-03", "rocket") + .3, "pos": [0, 1, 0]}, {"type": "shake", "at": at("beat-03", "rocket") + .3}]}))
```

## Sound and music
A heavy landing sound for every part, a riser before the reveal, silence after it. Bed: `playful` or `upbeat`.

## When the user is on camera
The user says the line, the picture cuts to the object at the moment the part lands. Never put the 3D object over the face.
