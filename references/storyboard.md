# Storyboard, review and export

The words and their times are fixed now. This part makes the picture.

## 1. Plan the pictures
Read `STYLE.md` and `brief.json` fully. For each beat decide: the picture, the one graphic, its trigger word.
- **A graphic appears on a spoken word**, never at random. `at("beat-03", "word")` gives the time.
- **Real beats invented.** Screens come from the user's files or real pages. Nothing on screen that nobody said or that you can't prove.
- **One idea on screen at a time.** At most 6 words on a card.
- **Colour:** graphics use the brand colour. Red means wrong, green means right, nothing else.
- **Safe area:** x 70 to 1010, y 180 to 1440. The app's buttons and text cover the rest.
- **First 0.3 s already move.** The hook, the main reveal and the end get the richest pictures.
- Neighbouring beats differ in layout.

## 2. Collect real screens
```
studio.py run capture shot   https://example.com home.png --mobile
studio.py run capture shot   https://example.com page.png --mobile --full
studio.py run capture scroll https://example.com scroll.mp4 --mobile --secs 6 --to 2600
```
Public pages only, never signed in. Look at each capture: no cookie banner, no private data, readable on a phone. Copy the user's own files into `storyboard/assets/`.

## 3. Write `scripts/build_storyboard.py` in the edit folder
```python
from xhelp import S, at, end, words

S.beat("beat-01", [*S.cap("beat-01", ["blurry"]), S.lab("beat-01", "STOP", 380, 560, at("beat-01", "Stop"))], "what the viewer sees")
S.beat("beat-02", [*S.cap("beat-02", ["75"]), S.card("beat-02", "photo.jpg")], "the small photo", base=S.world("beat-02", {...}))
S.beat("beat-09", [*S.cap("beat-09", []), S.endcard("beat-09", 0.2, "Follow for one tool a day")], "logo and handle")
S.save()
```
All helpers are listed at the top of `scripts/xhelp.py`. 3D scenes: `worlds.md`. Further ready graphics (counter, chart, browser, typer, timeline, compare, progress and more) are builders in `storyboard/motion.js`: add them as plain `{"type": ..., "in": ..., "out": ..., ...}`; each builder's comment lists its fields.

## 4. Preview and check
```
studio.py run make preview
studio.py board
studio.py run qa_frames
```
**Look at `analysis/qa/frames.jpg` before the user sees anything.** Check each beat: text overlaps, text outside the safe area, a covered face, an empty picture, an unreadable screen, a wrong colour, two beats that look the same. Fix and repeat with `make preview --only beat-03`.

## 5. The user's review
Give the page's address from `studio.py board`. Each beat has Approve, Reject and a feedback box, saved in `reviews.json`. Ask the user to listen as well: you can't hear the voice, the sync or the balance. Then read **every** note, also on approved beats, change `build_storyboard.py`, preview again and say what changed.

If the user chose to see only the final video (approval = final), skip the page, not the check.

## 6. Export
Only after a clear yes to the storyboard:
```
studio.py run make final --approved
```
Run it in the background. It makes 1080 x 1920, 30 frames a second, -14 LUFS, plus subtitles, and prints its checks. Read them and look at `analysis/export-sheet.jpg`. Exports are never overwritten: `-v2`, `-v3`.

## 7. Hand over
Give the user the video and tell them: length, what is on screen that they should double-check, credits that are needed, what you couldn't check (sound). If a trending song fits, tell them to add it in the app when posting. After "approved", copy the file and its subtitles to `Approved Videos/<Title>/`. Never post it yourself unless the user asks for that.
