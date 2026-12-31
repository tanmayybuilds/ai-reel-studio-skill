# Mode: the user recorded a video

## 1. Prepare
`studio.py run prepare`: working copy, sound, face position, sync with a separate microphone file, contact sheets in `analysis/`. **Look at the sheets**: light, framing, what is behind the user, when they leave the frame.

If it prints a sync `spread` above 0.04 s, the two recordings drift. Give the affected beats their own `"syncOffset"` in `edit-plan.json`, from the nearest window in `analysis/sync.json`.

## 2. Choose the takes
`studio.py run list_takes cam` (or `vo` with a separate microphone, then both). Write a take map in `analysis/take-map.md`: each line, all its takes with times, and the one you use. Choose by:
1. Every word right.
2. Confident delivery that doesn't trail off. Later takes are usually better.
3. A clean start and end.
4. A complete thought.

Never cut inside a sentence unless there is a real pause. Never join words into something that wasn't said.

## 3. edit-plan.json, then cut
Same format as in `voice.md`; times are microphone seconds when there is a microphone file, camera seconds otherwise. Put the strongest line first. Then `studio.py run cut_audio` and read every printed line.

A beat can leave the camera: give it a `base` in the storyboard (`S.backdrop()`, `S.world(...)`, `S.clip(...)`, `S.picture(...)`). `brief.json` has the user's wish for cutaways: `rare` about 1 beat in 6, `balanced` 1 in 3, `often` every second beat. The hook and the last line normally stay on the face.

## 4. Camera moves
`S.beat(i, overlays, note, camera=[[0, 1.0, 0], [1.4, 1.18, 0.25]])`: keys of `[second, zoom, seconds the move takes]`.
- Punch in on the important word (`0.2` to `0.3` s), slow push through a tense line (2 to 3 s), hold when a graphic needs attention.
- `bgMode: "plain"`: zoom 1.0 to 1.3. `"room"` (blurred) and `"set"`: the person is cut out, zoom 0.62 (wide) to 1.0 (close).
- Neighbouring beats never have the same framing. `S.B[i]["faceY"] = 1010` puts the face low, to make room on top.

## 5. Background
`bgMode` in `project.json`: `plain` keeps the real background, `room` blurs it, `set` replaces it with a dark studio. Look at hair, hands and glasses in the QA frames. If the edge looks bad, use `room` or `plain`. `set` needs three seconds of the empty room at the start or end of the recording; without them `prepare` uses `room`. `bgBlur` sets the blur (4 light, 9 normal, 16 strong).

## 6. Keep the face free
Captions sit under the chin automatically. Graphics go above the head, on the chest or beside the face, never over eyes or mouth.

The user's face and body are never altered. Only crop, zoom, light and colour.

Continue with `storyboard.md`.
