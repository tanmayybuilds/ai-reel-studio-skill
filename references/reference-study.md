# Studying a reference and making the user's own style

`next` gives you the commands. This is how to do it well.

## 1. Measure
Run `study_reference` for each link or file. If a link can't be downloaded (common with Instagram), ask the user for the file or a screen recording. Never ask for a password and never read browser cookies.

## 2. Look
Open every picture in the study folder. The report's numbers are only half of it. Write down what you **see**, under these heads:

| Head | Look at | Questions |
| --- | --- | --- |
| Editing | `cut-*.jpg`, shot lengths | Hard cut, zoom, blur, slide, flash? How fast in the first 3 seconds? Where does it slow down? |
| Text style | `frames/`, `appear-*.jpg` | Font kind, weight, case, size, outline, box, position, words at once |
| Text animation | `appear-*.jpg`, frame by frame | Pop, slide, blur, typewriter, word by word? How many frames? How is the keyword marked? |
| Video style | `sheet-*.jpg` | Camera, screens, animation, 3D, photos? Framing, light, grain, borders |
| Video animation | `appear-*.jpg`, `where-things-appear.jpg` | What moves besides text, on which words, where on the screen |
| Colours | `colours.png` | Background, text, accent. Which job does each colour have? |
| Sound | report | Speech speed, music on or off, tempo, how loud under the voice, effects on cuts |

You cannot hear the video. Say so, and ask the user what the music feels like if it matters.

## 3. Swap in the brand
The reference gives the **method**, never the content. Keep its rhythm, layout and motion. Replace its accent with the user's brand colour (`--brand`, `--brand-on-dark`, `--brand-on-light`). Don't copy its logo, footage, music, characters, script or catchphrases. If the reference uses three colours with different jobs, keep the jobs: brand for "important", red for "wrong", green for "right".

## 4. Fill in the style
- `style.md`: replace every `{{...}}`. Say which numbers were measured and which are your reading.
- `style.json`: `name`, `skin` (the closest built-in look, `"01"` to `"06"`), `look` (one sentence).
- `custom.css`: caption font, size, colour, place. It loads last, so it wins. Style the look's own classes: read `template/storyboard/styles.css` for the skin's names (`.xcap`, `.xcard`, `.xlabel` and so on). Fonts must be local files in the style's `assets/` folder with `@font-face`, never a web link.
- `custom.js`: only for a graphic that doesn't exist yet. Add a builder to the `builders` table, the same way `styles.js` does. It may only depend on the time `t`: no clocks, no randomness.

## 5. Tell the user what would make it better
Before the first video in this style, show a short table: **what, why it helps, where to get it, exact search words**. Recommend it clearly: with these files the video comes noticeably closer to the reference. Then add: "I will make the video without them too."

| Need | Where | Notes |
| --- | --- | --- |
| Background music | Pixabay Music, YouTube Audio Library, Mixkit, Uppbeat | Give mood, tempo and "instrumental". Check the licence for business use |
| A trending song | Inside Instagram or TikTok, when posting | Only the app has the licence. Export without music, or with very quiet music |
| Sound effects | Pixabay, Mixkit, Freesound (choose CC0) | whoosh, pop, riser, hit, camera shutter |
| Overlays | Pixabay, Mixkit, Pexels | film grain, light leak, paper, dust |
| Cut-out pictures | the user's own photos, Pexels, Unsplash | transparent PNG or a plain background |
| Fonts | Google Fonts | the family closest to the captions |

The user downloads these in their own browser and gives you the files or folder. Put them in the style's `assets/` (every video) or in the video's `Assets/` (one video), look at each one, then use them:
- music: `track` answer or `"music": {"src": "...", "from": 0, "under": 15}` in `project.json`
- effects: `S.B["beat-02"]["sounds"] = [{"src": "sfx/whoosh.mp3", "at": at("beat-02", "word"), "gain": -6}]`
- pictures and clips: `S.picture(...)`, `S.clip(...)`, `S.card(...)`

If the user doesn't bring anything: `make_music.py` and `make_sfx.py` make original replacements.

Finish with `studio.py style-done <slug>`.
