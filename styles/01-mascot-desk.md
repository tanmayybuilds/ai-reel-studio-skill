# 01 Mascot Desk

A friendly cartoon character stands on warm paper and explains a problem, then the fix, with little cards popping up around it. Warm, simple, helpful.

**Good for:** tips, "you are doing this wrong", small-business services, one problem and one solution. **Length:** 25 to 45 s. **Pace:** 2.8 to 3.2 words a second.

## Look
- **Background:** warm off-white paper with faint grain. Never dark. `S.backdrop()` draws it.
- **Character:** drawn by the engine in the brand colour. Poses: `point facepalm shrug wow think thumbs laptop`. The user's own mascot replaces it: save `storyboard/assets/mascot-<pose>.png` (transparent).
- **Cards:** white, rounded, thin dark outline, soft shadow. Icons: `tab copy robot list lock send globe check x star search`.
- **Colours:** paper, dark ink text, the brand colour (its darker version) for keywords, red only for "wrong".

## Captions
`S.cap(i, keys)`: top of the picture (y 190), 3 words, dark ink, keywords in the brand colour. Two or three keywords a beat.

## Motion and pace
- The character changes pose on every beat and enters with a small hop. Cards land one by one on their spoken word.
- Hard cuts, one picture per sentence, 2 to 4 s each. Thin connector lines draw from the character to the card it talks about.

## Beat pattern
1 hook: facepalm or wow plus the problem · 2 to 4 the pain, one card each · 5 the turn: point · 6 to 9 the fix as steps · 10 result: thumbs · 11 end card.

```python
S.beat("beat-02", [
    *S.cap("beat-02", ["copy", "paste"]),
    S.mascot("beat-02", "facepalm"),
    S.icard("beat-02", "copy", "Copy", 90, 470, at("beat-02", "copy")),
    S.icard("beat-02", "tab", "Paste", 640, 470, at("beat-02", "paste"), tone="red"),
    S.connect("beat-02", [[540, 860, 260, 720, at("beat-02", "copy")]]),
], "The character facepalms between two cards.")
```

## Sound and music
Light pops, paper swishes, a soft bell on the fix. Bed: `calm` or `playful`, quiet (`under` 17).

## When the user is on camera
Keep the user full screen for the hook, the turn and the last line. Use the mascot page as a full cutaway for the steps. Labels: `S.lab(i, text, x, y, at_, kind="tag")`.
