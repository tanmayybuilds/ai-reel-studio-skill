# 3D worlds

`S.world("beat-02", {...})` describes a small toon 3D scene, `render_world.py` films it. No AI credits and no stock footage. Units are metres, y is up, the camera looks from +z. Times are seconds in the beat; use `at(...)`.

```python
S.world("beat-02", {
  "set": "stage", "time": "night", "wide": 6.5, "focus": [0, 1.2, 0],
  "camera": "push-in",
  "props":  [{"model": "phone", "pos": [0, 1, 0], "color": "brand", "text": "NEW", "at": 0.4, "anim": "drop", "spin": 0.3}],
  "people": [{"pos": [-1.6, 0, 0.5], "pose": "point", "mood": "happy", "color": "brand", "item": "cap"}],
  "events": [{"type": "confetti", "at": 1.5, "pos": [0, 3, 0]}]})
```

| Part | Values |
| --- | --- |
| `set` | `city street office factory stage space moon studio` |
| `time` | leave out for day, `night`, `dusk` |
| `wide` | how many metres fit across the picture. 3 is close, 6.5 normal, 12 a wide view |
| `camera` | `push-in pull-back orbit crane-up crane-down low-hero track fly-in hold` |
| `model` | `tower server tree cloud lamp car suitcase laptop phone screen sign rocket globe chart coins bulb desk chair door trophy gear flag crate clock shape` |
| prop options | `pos`, `rot` (degrees), `scale`, `color`, `text`, `at`, `out`, `anim` (`pop drop grow slide`), `spin`, `float`, `moveTo` + `moveAt` + `moveFor`, `growTo` + `growAt` |
| `focus` | the point the camera looks at, default `[0, 1.6, 0]`. Put it at the height of the main subject |
| own camera | instead of a name: `[{"at": 0, "pos": [0, 3, 9], "look": [0, 1, 0]}, {"at": 2, ...}]` |
| special props | `rocket`: `launchAt` · `chart`: `values`, `at` |
| `pose` | `stand point wave cheer shrug think sit walk carry` |
| `mood` | `happy sad wow` |
| `item` | `cap crown helmet tie glasses case phone` |
| more people options | `pos`, `rot`, `scale`, `at`, `color` |
| walking | `walkTo`, `walkAt`, `walkFor` |
| `events` | `coins confetti smoke shake`, with `at` and `pos` |
| colours | `brand brandLight brandDark white ink grey dark red green yellow blue teal purple orange pink wood sky cream` or `#hex` |
| `seed` | another number gives another arrangement of the background |

**Sizes, for placing things** (metres, width x height, everything stands on y = 0 at its `pos`): person 0.9 x 2.5 · desk 3 x 1.16 (put things on it at y 1.16) · chair 0.9 x 1.9 · laptop 2 x 1.4 (`scale` 0.6 on a desk) · phone 1 x 2 · screen 4 x 3.1 (`w`, `h`) · sign 2.4 x 3 · server 1.2 x 2.4 (`w`, `h`) · car 2.2 x 1.2 · suitcase 1.1 x 2.4 · crate 1 x 1 (`s`) · trophy 1.2 x 1.9 · rocket 1.6 x 4.4 · globe 2.8 x 3.3 (`r`) · bulb 1.2 x 1.9 · clock 2.2 x 2.4 · chart 3.4 high whatever the numbers are (`h`) · gear 1.7 x 1.9 · flag 1.6 x 2.6 · door 1.9 x 3.1 · lamp (street) 1 x 3 · tower: give `w` and `h`, `text` is the sign on its roof. `text` also works on laptop, phone, screen, sign, door and flag; `|` starts a new line.

**Check before filming:** `studio.py run render_world --only beat-02 --still 1.5` makes one picture in about 2 seconds. Look at it. Subject too small: lower `wide`. Hidden behind captions: raise `focus`' height or move the subject. Use stills for all scenes first, then film.

**Make it good:** one clear subject, two or three helpers, not ten. Something moves on the spoken word. Main thing in the brand colour, the rest in quiet colours. Same character, same colour and same item through the whole video.
