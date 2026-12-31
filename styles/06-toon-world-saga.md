# 06 Toon World Saga

A miniature animated film. Small round-headed characters live the story in a chain of 3D places: an office, a factory, a stage, the moon.

**Good for:** how something started, science, big ideas, "imagine if". **Length:** 45 to 90 s. **Pace:** 2.6 to 3 words a second.

## Look
- **Worlds:** `S.world(i, {...})` on every beat. Sets: `city street office factory stage space moon studio`, `time: "night"` or `"dusk"` for mood. Change the place when the story moves.
- **Characters:** `people`: 1 to 5 small figures. The main one always has the brand colour and the same item (`cap`, `tie`, `glasses`), so viewers recognise it everywhere.
- **Colours:** soft pastel places from the engine. Brand colour on the main character and the key object only.

## Captions
`S.cap(i, keys)`: lower middle (y 1300), 2 words, the keyword in a brand-coloured box. Almost no other text: `S.lab(..., kind="tag")` for a year or a place name.

## Motion and pace
- The camera is always travelling: `fly-in`, `track`, `crane-up`, `low-hero`, `orbit`. `focus` follows the character.
- Something happens in every beat: a character walks, points, cheers, an object drops, a rocket launches. A still world is boring.
- 2.5 to 4.5 s a beat.

## Beat pattern
1 the strangest moment of the story · 2 back to the start: who, where, when · 3 to 8 cause leads to effect, new place each time · 9 the big moment · 10 what it means · 11 end card.

```python
S.beat("beat-02", S.cap("beat-02", ["garage"]), "The founder carries a box into the office.", base=S.world("beat-02", {
    "set": "office", "camera": "track", "wide": 6,
    "people": [{"pos": [-2, 0, 0], "pose": "carry", "color": "brand", "item": "cap", "walkTo": [1, 0, 0], "walkAt": 0, "walkFor": 2.5}],
    "props": [{"model": "desk", "pos": [2, 0, -1]}]}))
```

All models, poses and events: `references/worlds.md`.

## Sound and music
Whoosh on camera flights, footsteps, soft pops, a big hit on the big moment. Music carries it: `playful`, `elegant` or `upbeat`.

## Honesty
Characters stand for people, they are not portraits. Real events need a real source.

## When the user is on camera
The user is the narrator: camera for the hook, one reaction in the middle and the end, worlds for the story.
