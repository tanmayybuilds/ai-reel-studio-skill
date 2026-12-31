# 02 Cartoon City News

The news, told inside a colourful 3D toon city. The subject is a building, a sign or a machine in the street, and the camera flies to each fact.

**Good for:** news recaps, money, product launches, "what just happened". **Length:** 35 to 60 s. **Pace:** about 3 words a second, one fact every 2 s.

## Look
- **World:** `S.world(i, {"set": "city", ...})`: blue sky, chunky towers. Interiors: `office`, `factory`. The hero object is a tower or sign in the brand colour with the subject's name on it.
- **Props tell the story:** coins for money, a cracked `crate` for a failed launch, a `flag` or `trophy` for a win, a `chart` for growth.
- **Colours:** sky blue and candy buildings from the engine, the brand colour on the hero object, headline with one brand-coloured line, green for up, red for down.

## Captions and labels
- `S.cap(i, keys)`: lower middle (y 1290), 3 words, white rounded letters with a dark outline, the keyword in a brand-coloured box.
- **Headline** on the hook, the turn and the question: `S.lab(i, "BIG NEWS|IN 5 WORDS", 70, 250, at_, kind="headline")`.
- **Source tag for every number or claim:** `S.lab(i, "SOURCE NAME", 70, 190, at_, kind="source", sub="12 March")`. This is what makes the video believable. Use only sources you really read.
- **Signs and stamps:** `kind="sign"`, `kind="stamp"`.

## Motion and pace
One slow camera move per beat: `push-in`, `crane-up`, `orbit`, `fly-in`. Never two of the same in a row. `events` such as coins land on the number.

## Beat pattern
1 headline · 2 what happened, with source · 3 to 6 the numbers · 7 the twist · 8 what it means for the viewer · 9 an open question and the end card.

```python
S.beat("beat-01", [
    S.lab("beat-01", "THE BAKERY|THAT BEAT AMAZON", 70, 250, 0.1, kind="headline"),
    *S.cap("beat-01", ["bakery"]),
], "The camera flies down to a bakery between towers.", base=S.world("beat-01", {
    "set": "city", "camera": "fly-in", "wide": 9,
    "props": [{"model": "tower", "text": "BAKERY", "color": "brand", "pos": [0, 0, 0]}],
    "events": [{"type": "coins", "at": 1.2, "pos": [0, 6, 0]}]}))
```

## Sound and music
Deep whoosh on each camera flight, a hit on every headline, coins on money. Bed: `upbeat` or `tense`.

## Honesty
Cartoon scenes are clearly illustrations. No drawn or generated likeness of a real person. No invented numbers, quotes or logos.

## When the user is on camera
The user is the presenter. Put headline and source labels over the camera, and cut to the city for each number.
