"""Modes "record" and "voice": cut the spoken audio from edit-plan.json, prove what it says, and time every caption word.

edit-plan.json: {"beats": [{"id": "beat-01", "title": "Hook", "spoken": "exact caption text", "segments": [[in, out], ...],
                            "base": {...} (optional: a made picture instead of the camera)}]}
Segments are in dialogue seconds: voiceover time when there is a voiceover, otherwise camera time.
Camera time = dialogue time + syncOffset, cut on whole frames so picture and sound stay locked.
Writes media/dialogue-master.wav, analysis/speech-evidence/, analysis/words.json, and the timing in storyboard.json
(beats missing there are added). Read the printed line of every beat: it is the only proof no word was lost or doubled.
"""
import json

from project import ANALYSIS, CONFIG, FPS, MEDIA, MODEL, WHISPER, dialogue_wav, load, resolve, run, save
from timing import heard_words, time_words, voiced

plan = load("edit-plan.json")
if not plan["beats"]:
    raise SystemExit("edit-plan.json has no beats: write the take map first (references/record.md)")
offset = CONFIG.get("syncOffset", 0)
evidence = ANALYSIS / "speech-evidence"
evidence.mkdir(parents=True, exist_ok=True)
MEDIA.mkdir(exist_ok=True)

chain, labels, output = [], [], 0.0
for b, beat in enumerate(plan["beats"]):
    beat["start"] = round(output, 3)
    beat["frames"] = []
    shift = beat.get("syncOffset", offset)  # a per-beat override, only when the recorders drift
    for s, (vo_in, vo_out) in enumerate(beat["segments"]):
        src_in = round((vo_in + shift) * FPS)
        frames = round((vo_out - vo_in) * FPS)
        if frames < 1:
            raise SystemExit(f"{beat['id']}: segment {vo_in}-{vo_out} is empty")
        beat["frames"].append([src_in, frames])
        a, d = max(0, (src_in / FPS) - shift), frames / FPS
        label = f"s{b}_{s}"
        # 8 ms fades stop clicks at every join.
        chain.append(f"[0:a]atrim={a:.4f}:{a + d:.4f},asetpts=PTS-STARTPTS,apad=whole_dur={d:.4f},afade=t=in:d=0.008,afade=t=out:st={d - 0.008:.4f}:d=0.008[{label}]")
        labels.append(f"[{label}]")
        output += d
    beat["end"] = round(output, 3)
    beat["duration"] = round(beat["end"] - beat["start"], 3)

loud = CONFIG.get("loudness", -14)
clean = "highpass=f=70,afftdn=nr=10:nf=-38," if CONFIG.get("denoise") else ""
graph = ";".join(chain) + ";" + "".join(labels) + f"concat=n={len(labels)}:v=0:a=1,{clean}loudnorm=I={loud}:TP=-1.5:LRA=7,aresample=48000[out]"
run("ffmpeg", "-y", "-i", dialogue_wav(), "-filter_complex", graph, "-map", "[out]", "-ar", "48000", "-ac", "2", MEDIA / "dialogue-master.wav")

times = {}
for beat in plan["beats"]:
    wav = evidence / f"{beat['id']}.wav"
    run("ffmpeg", "-y", "-ss", beat["start"], "-t", beat["duration"], "-i", MEDIA / "dialogue-master.wav", "-ar", "16000", "-ac", "1", wav)
    run(WHISPER, "-m", MODEL, "-f", wav, "-l", CONFIG.get("language", "auto"), "-ml", "1", "-sow", "-ojf", "-of", evidence / beat["id"], "-np", "-t", "6")
    # whisper.cpp can split a multibyte character across tokens, so decode leniently.
    heard = heard_words(json.loads((evidence / f"{beat['id']}.json").read_text(encoding="utf8", errors="replace"))["transcription"])
    print(beat["id"], f"{beat['start']:.2f}-{beat['end']:.2f}  heard:", " ".join(f"{w}@{a:.2f}" for w, a, _ in heard))
    spoken = beat.get("spoken") or " ".join(w for w, _, _ in heard)
    times[beat["id"]] = time_words(spoken, voiced(wav), heard)
(ANALYSIS / "words.json").write_text(json.dumps(times, ensure_ascii=False, indent=1), encoding="utf8")

save("edit-plan.json", plan)

board = load("storyboard.json")
known = {b["id"]: b for b in board["beats"]}
out = []
for t in plan["beats"]:
    beat = known.get(t["id"], {"id": t["id"], "title": t["id"], "scene": "aroll", "camera": [[0, 1, 0]], "cameraNote": "",
                               "graphics": [], "assets": [], "overlays": []})
    beat.update({k: t[k] for k in ("title", "spoken", "base") if k in t})
    beat.setdefault("spoken", " ".join(w for w, _, _ in times[t["id"]]))
    beat.update(start=t["start"], end=t["end"], duration=t["duration"], segments=t["segments"], syncOffset=t.get("syncOffset", offset))
    out.append(beat)
board["beats"] = out
board["duration"] = plan["beats"][-1]["end"]
board["sourceName"] = resolve(CONFIG.get("source") or CONFIG["voiceover"]).name
save("storyboard.json", board)
print("total", plan["beats"][-1]["end"], "s. Word times: analysis/words.json")
