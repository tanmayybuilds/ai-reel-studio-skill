# 04 Dark UI Walkthrough

A product shown screen by screen: tilted devices float in the dark with the real screens inside, small glowing tags, calm confident captions.

**Good for:** apps, websites, AI tools, tutorials, software demos. **Length:** 35 to 75 s. **Pace:** 2.6 to 3 words a second.

## Look
- **Background:** near-black with a slow glow in the brand colour and drifting dust. `S.backdrop()` draws it. No grid.
- **Devices:** `S.dev(i, "shot.png", ...)`, a browser window (`kind="dash"`) or a phone (`kind="phone"`), tilted 5 to 10 degrees, with **real screenshots only**. Capture them with `capture.cjs`.
- **Tag on every beat:** `S.tags = ["PROBLEM", "THE TOOL", ...]`, one short word per beat, set once before the first beat.
- **Colours:** black, white, the brand colour for keywords, chips and rings.

## Captions
`S.cap(i, keys)`: low (y 1440 zone), 2 to 4 words, white, keywords in the brand colour, words fade in as they are spoken.

## Motion and pace
- Devices glide in and keep drifting. A ring marks the button being described: `marks=[{"x":, "y":, "w":, "h":, "at":}]`, in pixels of the screenshot file (a `--width 1280` capture is 2560 pixels wide, a `--mobile` one 1170). Long pages: `scroll={"at": 1, "to": 1800, "dur": 2}`. Clicks: `taps=[{"x":, "y":, "at":}]`.
- One step per sentence, 3 to 7 s. Change the layout every beat: device, chips, terminal, device closer.

## Building blocks
`S.chips(i, [{"text": "Free", "icon": "check", "at": t, "hot": True}], y)` · `S.term(i, [{"text": "npm i thing", "at": t, "kind": "cmd"}, {"text": "done", "at": t2, "kind": "ok"}])` · `{"type": "s4gauge", "y":, "size":, "value":, "suffix":, "label":, "at":, "dur":, "in":, "out":}` · `{"type": "s4cta", ...}` for a comment call to action.

## Beat pattern
1 hook with the result on screen · 2 the problem · 3 the tool's name and page · 4 to 8 the steps · 9 price or limit, honestly · 10 result · 11 end card or comment call.

```python
S.tags = ["RESULT", "PROBLEM", "THE TOOL"]
S.beat("beat-03", [*S.cap("beat-03", ["open", "free"]),
    S.dev("beat-03", "home.png", y=300, h=700, title="example.com", marks=[{"x": 120, "y": 300, "w": 420, "h": 90, "at": at("beat-03", "free")}]),
], "The real page glides in, a ring lands on the price.")
```

## Sound and music
Soft whoosh and landing for devices, keys for typing, clicks on taps, a chime when something works. Bed: `corporate` or `calm`.

## When the user is on camera
Camera for the hook and opinions, device beats for every screen. Keep the tag top left in both, so it feels like one video.
