# Mode: the user gives only their voice

The voice is the actor. There is no camera, so every beat needs a made picture and more motion than usual.

## 1. Prepare and read
`studio.py run prepare` makes a clean copy and lowers steady noise. `studio.py run list_takes vo` writes `analysis/takes-vo.txt`: every spoken piece with its time.

- One clean take: keep the order, remove long pauses and slips.
- Several takes: make a take map and choose the best one, as in `record.md`.

## 2. edit-plan.json
```json
{"beats": [
  {"id": "beat-01", "title": "Hook", "spoken": "Exactly what is said, spelled as the caption should read", "segments": [[12.40, 15.10]]},
  {"id": "beat-02", "title": "Why", "spoken": "...", "segments": [[18.02, 20.5], [20.9, 22.3]]}
]}
```
`segments` are seconds in the voice file. Keep whole sentences. The strongest line may move to the front as the hook, if it makes sense alone. Never rearrange words to say something the user didn't say.

`studio.py run cut_audio`, then read the printed line of every beat against `spoken`. A clipped first word: start 0.05 to 0.1 s earlier. A cut last word: end later. A doubled phrase: segments overlap.

## 3. Picture for a voice
- One picture idea per beat, and something moving in it at least every 1.5 s.
- Show what is said: name a number, show the number. Tell a story, show the place and a character.
- 3D scenes (`worlds.md`) work with every style as a cutaway, not only 02, 03 and 06.
- Never two neighbouring beats with the same layout.

Continue with `storyboard.md`.
