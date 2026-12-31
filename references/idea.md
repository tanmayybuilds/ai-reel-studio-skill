# Mode: the user gives only an idea

You do everything: research, script, voice, picture, sound.

## 1. Find the one thing worth sharing
Read `brief.json`. If there is a link, open it and read it. Facts, prices, numbers and names must come from a page you read or from the user. Write the source next to each one. If you can't confirm it, leave it out.

Look for one concrete thing a viewer can't unsee: a number, a before and after, a mistake most people make. Then ask: who would send this to a friend, and why?

## 2. Write the script
- **Hook:** at most 8 words, spoken in the first 2 seconds. Write three, choose the strongest. Patterns that work: a command ("Don't delete your blurry photos"), a surprising number, the result first, a named mistake, "X replaced Y".
- **Second line:** why it matters, with a number if there is a real one.
- **Body:** one idea per sentence. Cause leads to effect. No list without a reason to keep watching.
- **Honest catch:** one limit or price. It builds trust.
- **End:** the goal in `brief.json`, one action only. If it fits, a last line that leads back to the hook.
- **Sound:** short spoken sentences, mixed lengths, the words the audience really uses, in the language from `brief.json`. No "game-changer", "unlock", "dive in", no dashes.
- **Length:** 2.7 words a second. 30 s is about 80 words, 45 s about 120, 60 s about 160.

If the user wants to approve the script (`studio.py summary`, scriptApproval), show it as a table with the beat, the spoken line and the picture, then wait for a yes.

## 3. script.json
One beat is one sentence or one thought, 1.5 to 6 s.

```json
{"beats": [
  {"id": "beat-01", "title": "Hook", "spoken": "Stop deleting your blurry photos."},
  {"id": "beat-02", "title": "The number", "spoken": "This one was 75 pixels wide.", "tts": "This one was seventy five pixels wide.", "gap": 0.25}
]}
```

- `spoken` is the caption, letter for letter. `tts` is optional: what the voice reads. Use it for numbers, abbreviations and names it says wrongly.
- Mixed languages: give `tts` in the script the voice knows. Hinglish captions with a Hindi voice need Devanagari in `tts`.
- Optional: `speed` (0.9 to 1.12), `gap` (pause after the line), `seed` (clone only, re-rolls a bad reading).

## 4. Make the voice
`studio.py run voice_beats`, or `--only beat-03` after a change. **Read every `heard:` line.** A missing, doubled or wrong word means: change `tts`, run that beat again. You can't hear it, so ask the user to listen to names and brand words on the storyboard page.

Then continue with `storyboard.md`.
