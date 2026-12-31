"""Make a background music bed on this computer (no licence needed), for when the user has not given a track.

Usage, from the edit folder:  make_music.py [calm|upbeat|corporate|elegant|tense|playful]    (default: music.mood in project.json)
Writes media/music.wav as long as the video and sets project.json "music": {"mood": ...}. assemble.py mixes it under the voice.
For a real track instead, set "music": {"src": "../Assets/track.mp3", "from": 12.5, "under": 15} and skip this script:
`from` = second to start at, `under` = how far below the voice it sits (12 loud, 15 normal, 20 quiet).
"""
import argparse, wave

import numpy as np
from scipy import signal

from project import CONFIG, MEDIA, load, save_config

SR = 48000
MOODS = {  # tempo, chords (MIDI notes), notes per beat, drums, pad level
    "calm": (84, [[57, 60, 64, 67, 71], [53, 57, 60, 64, 69], [48, 52, 55, 59, 64], [55, 59, 62, 67, 69]], 2, None, 1.0),
    "upbeat": (116, [[60, 64, 67, 71, 74], [57, 60, 64, 67, 72], [53, 57, 60, 64, 69], [55, 59, 62, 67, 71]], 4, "full", .7),
    "corporate": (100, [[60, 64, 67, 72, 76], [55, 59, 62, 67, 71], [57, 60, 64, 69, 72], [53, 57, 60, 65, 69]], 2, "light", .9),
    "elegant": (70, [[53, 57, 60, 64, 67], [50, 53, 57, 60, 64], [46, 50, 53, 57, 60], [48, 52, 55, 58, 62]], 1, None, 1.25),
    "tense": (92, [[45, 48, 52, 57, 60], [45, 48, 53, 57, 60], [43, 46, 50, 55, 58], [44, 47, 52, 56, 59]], 2, "pulse", 1.1),
    "playful": (124, [[60, 64, 67, 69, 72], [62, 65, 69, 72, 74], [55, 59, 62, 65, 67], [60, 64, 67, 69, 76]], 2, "light", .4),
}
ap = argparse.ArgumentParser()
ap.add_argument("mood", nargs="?", choices=MOODS)
mood = ap.parse_args().mood or (CONFIG.get("music") or {}).get("mood") or "calm"
bpm, chords, density, drums, pad = MOODS[mood]
total = load("storyboard.json").get("duration") or 30
n = int((total + 1) * SR)
beat, bar = 60 / bpm, 240 / bpm
out = np.zeros((n, 2), np.float32)
rng = np.random.default_rng(11)


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def place(sound, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    k = min(len(sound), n - i)
    if k > 0 and i >= 0:
        angle = (pan + 1) * np.pi / 4
        out[i:i + k] += (sound[:k, None] * np.array([np.cos(angle), np.sin(angle)]) * 1.414 * gain).astype(np.float32)


def decay(seconds, rate):
    t = np.arange(int(seconds * SR)) / SR
    return t, np.exp(-t * rate) * np.minimum(1, t / .003)


def band(x, low, high):
    return signal.sosfilt(signal.butter(2, [low, high], "bandpass", fs=SR, output="sos"), x)


for c in range(int(total / bar) + 1):  # a warm pad under everything
    t = np.arange(int((bar + .6) * SR)) / SR
    chord = sum(signal.sawtooth(2 * np.pi * hz(m - 12 + d) * t) for m in chords[c % 4] for d in (-.08, .08))
    place(chord * np.minimum(1, t / .5) * np.minimum(1, (t[-1] - t) / .6), c * bar, .02 * pad)
out = signal.sosfilt(signal.butter(2, 1500, fs=SR, output="sos"), out, axis=0).astype(np.float32)

t, e = decay(.5, 7 if density < 4 else 11)
for k in range(int(total / (beat / density))):  # plucked notes over the chord
    at = k * beat / density
    f = hz(chords[int(at / bar) % 4][[0, 2, 4, 2, 1, 3, 4, 3][k % 8]] + 12)
    if mood == "playful" and k % 4 == 3:
        continue
    place((np.sin(2 * np.pi * f * t) + .3 * np.sin(4 * np.pi * f * t)) * e, at, .07, .35 if k % 2 else -.35)

tk, ek = decay(.32, 9)
kick = np.sin(2 * np.pi * 52 * tk * (1 + .6 * np.exp(-tk * 30))) * ek
th, eh = decay(.05, 60)
hat = band(rng.standard_normal(len(th)), 7000, 14000) * eh
tc, ec = decay(.16, 22)
clap = band(rng.standard_normal(len(tc)), 1000, 2600) * ec
tb, eb = decay(beat * .45, 6)
for k in range(int(total / beat) if drums else 0):
    at, root = k * beat, chords[int(k * beat / bar) % 4][0] - 24
    if drums == "full" or (drums == "light" and k % 2 == 0) or (drums == "pulse" and k % 4 == 0):
        place(kick, at, .6 if drums == "full" else .35)
    if drums == "full":
        place(hat, at + beat / 2, .12, .25)
        if k % 2:
            place(clap, at, .3, -.1)
    if drums in ("full", "pulse"):
        for half in (0, .5):
            place(np.sin(2 * np.pi * hz(root) * tb) * eb, at + half * beat, .16)

out *= .5 / max(float(np.abs(out).max()), 1e-6)
MEDIA.mkdir(exist_ok=True)
with wave.open(str(MEDIA / "music.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((out[:int(total * SR)] * 32767).astype(np.int16).tobytes())
CONFIG["music"] = {"mood": mood, **{k: v for k, v in (CONFIG.get("music") or {}).items() if k == "under"}}
save_config()
print(f"media/music.wav: {mood}, {bpm} bpm, {total:.1f}s")
