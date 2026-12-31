"""Layer the user's own or downloaded sound files onto media/sfx.wav. Optional. Run after make_sfx.py, before assemble.py.

storyboard.json field (S.B["beat-02"]["sounds"] = [...] in build_storyboard.py):
  beat  "sounds": [{"src": "sfx/whoosh.mp3", "at": 1.2, "gain": -6, "trim": 2.0}]
         at = beat seconds (use words.at() for a spoken trigger), gain in dB, trim = max seconds kept
Music is not set here: see make_music.py and "music" in project.json.
Paths are relative to storyboard/assets/. The generated SFX are kept: the result replaces media/sfx.wav, and the
original stays as media/sfx-generated.wav, so re-running never stacks layers twice.
"""
import json, shutil, subprocess

from project import EDIT, MEDIA, load

board = load("storyboard.json")
assets = EDIT / "storyboard" / "assets"
base, stamp, sfx = MEDIA / "sfx-generated.wav", MEDIA / "sfx-layered.stamp", MEDIA / "sfx.wav"


def signature(path):
    st = path.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


# sfx.wav is either our own last output (stamp matches) or a fresh make_sfx.py track, which becomes the new base.
if not base.exists() or not stamp.exists() or stamp.read_text() != signature(sfx):
    shutil.copy2(sfx, base)

inputs, chains = ["-i", str(base)], []
n = 1
for beat in board["beats"]:
    for s in beat.get("sounds", []):
        src = assets / s["src"]
        if not src.exists():
            raise SystemExit(f"{beat['id']}: sound not found: {src}")
        inputs += ["-i", str(src)]
        delay = int(round((beat["start"] + s.get("at", 0)) * 1000))
        trim = f"atrim=0:{s['trim']}," if s.get("trim") else ""
        chains.append(f"[{n}:a]{trim}aformat=sample_rates=48000:channel_layouts=stereo,volume={s.get('gain', -6)}dB,adelay={delay}|{delay}[s{n}]")
        n += 1
if n == 1:
    shutil.copy2(base, sfx)
    print("no sound files in the storyboard; media/sfx.wav is the generated track")
else:
    mix = ";".join(chains) + ";[0:a]" + "".join(f"[s{i}]" for i in range(1, n)) + f"amix=inputs={n}:duration=first:normalize=0,alimiter=limit=0.9:level=disabled[m]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", mix, "-map", "[m]", "-ar", "48000", "-ac", "2",
                    str(sfx)], check=True)
    print(f"layered {n - 1} sound file(s) onto media/sfx.wav")
stamp.write_text(signature(sfx))
