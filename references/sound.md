# Sound and music

**Effects** are made by `make_sfx.py` from the storyboard: each graphic type has its own sound at the exact time, so nothing has to be placed by hand. The user's answer sets the strength (`sfxVolume` in `project.json`: 0.5 full, 0.28 light, 0 off).

**The user's or downloaded sounds:** `S.B["beat-02"]["sounds"] = [{"src": "sfx/whoosh.mp3", "at": 1.2, "gain": -6}]`, file in `storyboard/assets/sfx/`.

**Music**, `"music"` in `project.json`:
- `{"mood": "calm"}`: made on this computer, free to use. Moods: `calm upbeat corporate elegant tense playful`. Take the one `STYLE.md` names.
- `{"src": "/path/track.mp3", "from": 12.5, "under": 15}`: the user's track. `from` is the second it starts (choose a part with a clear beat), `under` how far below the voice (12 loud, 15 normal, 20 quiet).
- `null`: none. Right when the user will add a trending song in the app.

The music dips under the voice automatically and the whole mix is set to -14 LUFS.

**Licences:** use only music the user made, bought or got from a free library. Not a song ripped from a video: the post can be muted or removed. Write needed credits into the hand-over message.

**You can't hear it.** Always ask the user to listen once on phone speakers and once with headphones.
