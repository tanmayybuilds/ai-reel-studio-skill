"""Mode "idea": make the voiceover from script.json, then time every word for the captions.

Replaces prepare.py / list_takes.py / cut_audio.py. From the edit folder:
  studio.py run voice_beats [--only beat-03,beat-05] [--redo]

For each beat in script.json it:
  1. speaks `tts` (or `spoken`) with project.json voice.engine: kokoro (ready-made local voices), clone (the user's own
     voice, Chatterbox in Tools/voice-venv), system (the computer's built-in voice) or recorded
     (Raw/<Video>/Voice/<beat-id>.*). Lines whose text and settings didn't change are reused from media/vo/.
  2. shortens pauses inside a line to voice.maxPause (if set), trims silence at both ends, applies `speed` (beat) or
     voice.speed, and pads to a whole frame plus voice.gap.
  3. joins the beats into media/dialogue-master.wav at the studio loudness.
  4. re-transcribes every beat with whisper into analysis/speech-evidence/ and prints it. READ IT: it is the only
     proof the voice said the line. Hindi comes back in Devanagari, so read it by sound.
  5. times each caption word of `spoken` across the voiced parts of the beat (syllable-weighted, silences skipped)
     into analysis/words.json, and writes start/end/duration into edit-plan.json and storyboard.json.
"""
import argparse, hashlib, json, math, re, subprocess, sys
from pathlib import Path

import numpy as np

from project import ANALYSIS, CONFIG, EDIT, FPS, MEDIA, MODEL, SKILL, STUDIO, WHISPER, load, save
from timing import heard_words, read_wav, time_words, voiced

VOICE = CONFIG.get("voice", {})
VO = MEDIA / "vo"
SR = 48000


def sh(*args, quiet=True):
    return subprocess.run([str(a) for a in args], check=True, capture_output=quiet, text=True)


def voice_python():
    paths = STUDIO / "Tools" / "paths.json"
    p = json.loads(paths.read_text(encoding="utf8")).get("voicePython") if paths.exists() else None
    p = Path(p) if p else STUDIO / "Tools" / "voice-venv" / "bin" / "python"
    if not p.exists():
        raise SystemExit("own-voice cloning is not installed: run install_tools.py --with voice-clone (see references/voice.md)")
    return p


def reference():
    """A clean 24 kHz mono reference from the voice sample (the first 30 s are plenty for cloning)."""
    ref = ANALYSIS / "voice-ref.wav"
    src = Path(VOICE["sample"])
    if not ref.exists() or ref.stat().st_mtime < src.stat().st_mtime:
        sh("ffmpeg", "-y", "-i", src, "-ac", "1", "-ar", "24000", "-t", VOICE.get("sampleSeconds", 30),
           "-af", "highpass=f=70,afftdn=nf=-30,loudnorm=I=-18:TP=-2", ref)
    return ref


def babble_cut(path, gap=0.25, silence_db=-50, drop_db=7):
    """Where the cloned voice keeps murmuring after the line ends, return the time to cut at, else None.
    Chatterbox sometimes adds 1-3 s of quiet gibberish after the last word:
    real speech, then >= `gap` s below `silence_db`, then sound that never gets within `drop_db` dB of the speech level.
    A real second sentence after a pause comes back at full speech level, so it is kept."""
    x, sr = read_wav(path)
    hop = sr // 50  # 20 ms frames
    n = len(x) // hop
    if n < 10:
        return None
    db = 20 * np.log10(np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12))
    loud = db[db > -35]
    if not len(loud):
        return None
    level = float(np.median(loud))
    quiet = db < silence_db
    need = int(round(gap / 0.02))
    i = 0
    while i < n:
        if not quiet[i]:
            i += 1
            continue
        j = i
        while j < n and quiet[j]:
            j += 1
        after = db[j:]
        if i > 0 and j - i >= need and len(after) and after.max() < level - drop_db and (db[:i] > level - drop_db).any():
            return round((i + 2) * 0.02, 3)  # keep 40 ms of the gap for a clean release
        i = j
    return None


def words_end(path, beat_id):
    """(end of the last word Whisper hears, number of words heard) for a raw clone line."""
    tmp = ANALYSIS / "tail-check"
    tmp.mkdir(parents=True, exist_ok=True)
    wav = tmp / f"{beat_id}.wav"
    sh("ffmpeg", "-y", "-i", path, "-ar", 16000, "-ac", 1, wav)
    sh(WHISPER, "-m", MODEL, "-f", wav, "-l", CONFIG.get("language", "auto"), "-ojf", "-of", tmp / beat_id, "-np", "-t", 6)
    segs = json.loads((tmp / f"{beat_id}.json").read_text(encoding="utf8", errors="replace"))["transcription"]
    segs = [x for x in segs if x["text"].strip()]
    if not segs:
        return None, 0
    return segs[-1]["offsets"]["to"] / 1000, len(" ".join(x["text"] for x in segs).split())


def tail_cut(path, beat):
    """Where to cut gibberish after the line, else None. Two checks:
    1. Whisper: the words end at E; the first pause (>= 80 ms below -45 dB) from E - 0.15 s on is the cut, but only when
       Whisper heard at least 75% of the expected words (so a missed last word never cuts real speech).
    2. Energy (babble_cut): a long pause followed only by quiet murmur.
    The earlier of the two wins."""
    found = []
    energy = babble_cut(path)
    if energy is not None:
        found.append(energy)
    end_at, heard = words_end(path, beat["id"])
    expected = len(text_for(beat).split())
    if end_at is not None and heard >= 0.75 * expected:
        x, sr = read_wav(path)
        hop = sr // 50
        n = len(x) // hop
        db = 20 * np.log10(np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12))
        start = max(0, int((end_at - 0.15) / 0.02))
        run = 0
        for i in range(start, n):
            run = run + 1 if db[i] < -45 else 0
            if run >= 4:
                cut = (i - run + 1) * 0.02 + 0.04
                if (db[i:] > -45).sum() * 0.02 >= 0.15:  # only if something audible follows
                    found.append(round(cut, 3))
                break
    return min(found) if found else None


def text_for(beat):
    return beat.get("tts") or beat["spoken"]


def key_for(beat):
    k = {"t": text_for(beat), "e": VOICE.get("engine"), "s": VOICE.get("sample"), "x": VOICE.get("exaggeration"),
         "c": VOICE.get("cfg"), "T": VOICE.get("temperature"), "v": beat.get("voice") or VOICE.get("voice"), "seed": beat.get("seed", 1)}
    return hashlib.sha1(json.dumps(k, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def speak(beats, redo):
    VO.mkdir(parents=True, exist_ok=True)
    todo = [b for b in beats if redo or not (VO / f"{b['id']}.raw.wav").exists() or not (VO / f"{b['id']}.key").exists()
            or (VO / f"{b['id']}.key").read_text() != key_for(b)]
    engine = VOICE.get("engine", "kokoro")
    if not todo:
        print("voice: every line unchanged, reusing media/vo/")
        return
    print(f"voice: speaking {len(todo)} line(s) with {engine}")
    lexicon = STUDIO / "Brand Kit" / "pronunciations.json"
    if lexicon.exists():
        # The studio's pronunciation list: a name in `spoken` must be spelled the approved way in `tts`.
        lex = {k: v for k, v in json.loads(lexicon.read_text(encoding="utf8")).items() if not k.startswith("_")}
        wrong = []
        for b in todo:
            for word, say in lex.items():
                if re.search(rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])", b["spoken"], re.I) and say not in text_for(b):
                    wrong.append(f"  {b['id']}: '{word}' must be '{say}' in tts")
        if wrong:
            raise SystemExit("fix the pronunciation (pronunciations.json):\n" + "\n".join(wrong))
    if VOICE.get("nativeScript", VOICE.get("language") == "hi" and engine in ("clone", "kokoro")):
        # In a Hindi line, English in Latin letters comes out with a foreign accent or is skipped. Spell it in Devanagari.
        latin = {b["id"]: re.findall(r"[A-Za-z][A-Za-z.'-]*", text_for(b)) for b in todo}
        latin = {k: v for k, v in latin.items() if v}
        if latin:
            raise SystemExit("write these English words in Devanagari in `tts` (e.g. phone -> फ़ोन):\n"
                             + "\n".join(f"  {k}: {' '.join(v)}" for k, v in latin.items()))
    if engine == "clone":
        spec = {"sample": str(reference()), "language": VOICE.get("language", "en"), "exaggeration": VOICE.get("exaggeration", 0.6),
                "cfg": VOICE.get("cfg", 0.5), "temperature": VOICE.get("temperature", 0.8),
                "jobs": [{"text": text_for(b), "out": str(VO / f"{b['id']}.gen.wav"), "seed": b.get("seed", 1)} for b in todo]}
        jobs = ANALYSIS / "voice-jobs.json"
        jobs.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf8")
        subprocess.run([str(voice_python()), str(SKILL / "scripts" / "voice_clone.py"), str(jobs)], check=True)
        sources = {b["id"]: VO / f"{b['id']}.gen.wav" for b in todo}
    elif engine in ("kokoro", "system"):
        sys.path.insert(0, str(SKILL / "scripts"))
        from local_voice import speak_line
        sources = {}
        for b in todo:
            wav = VO / f"{b['id']}.gen.wav"
            speak_line(STUDIO, engine, b.get("voice") or VOICE.get("voice"), text_for(b), wav)
            sources[b["id"]] = wav
    elif engine == "recorded":
        folder = EDIT.parent / "Voice"
        sources = {}
        for b in todo:
            found = sorted(folder.glob(f"{b['id']}.*"))
            if not found:
                raise SystemExit(f"no recording for {b['id']} in {folder}")
            sources[b["id"]] = found[0]
    else:
        raise SystemExit(f"unknown voice engine {engine}")
    for b in todo:
        sh("ffmpeg", "-y", "-i", sources[b["id"]], "-ac", "1", "-ar", SR, VO / f"{b['id']}.raw.wav")
        (VO / f"{b['id']}.key").write_text(key_for(b))


def finish(beat):
    """Trim, speed, pad to whole frames. Returns the beat's processed wav and its duration."""
    raw, out = VO / f"{beat['id']}.raw.wav", VO / f"{beat['id']}.wav"
    cut = tail_cut(raw, beat) if VOICE.get("engine") == "clone" else None
    if cut is not None:
        clean = VO / f"{beat['id']}.clean.wav"
        sh("ffmpeg", "-y", "-i", raw, "-af", f"atrim=0:{cut},afade=t=out:st={max(0, cut - 0.04):.3f}:d=0.04", "-ar", SR, "-ac", "1", clean)
        print(f"{beat['id']}: cut {read_wav(raw)[0].size / read_wav(raw)[1] - cut:.2f} s of gibberish after the line (at {cut:.2f} s)")
        raw = clean
    pause = beat.get("maxPause", VOICE.get("maxPause"))
    if pause:  # a cloned voice breathes longer than a person does: shorten every pause inside the line to `pause` s
        tight = VO / f"{beat['id']}.tight.wav"
        sh("ffmpeg", "-y", "-i", raw, "-af", f"silenceremove=stop_periods=-1:stop_duration={pause}:stop_silence={pause}"
           ":stop_threshold=-42dB:detection=rms:window=0.02", "-ar", SR, "-ac", "1", tight)
        raw = tight
    spans = voiced(raw)
    if not spans:
        raise SystemExit(f"{beat['id']}: the voice file is silent")
    head = max(0, spans[0][0] - 0.03)
    tail = spans[-1][1] + 0.06
    speed = beat.get("speed", VOICE.get("speed", 1.0))
    natural = (tail - head) / speed
    target = beat.get("maxSeconds")
    if target and natural > target:  # squeeze only up to voice.maxSpeed, never into chipmunk territory
        speed = min(VOICE.get("maxSpeed", 1.12), speed * natural / target)
    gap = beat.get("gap", VOICE.get("gap", 0.12))
    spoken = (tail - head) / speed
    frames = math.ceil((spoken + gap) * FPS)
    dur = frames / FPS
    chain = f"atrim={head:.3f}:{tail:.3f},asetpts=PTS-STARTPTS"
    if abs(speed - 1) > 1e-3:
        chain += f",atempo={speed:.4f}"
    chain += f",afade=t=in:d=0.01,afade=t=out:st={max(0, spoken - 0.03):.3f}:d=0.03,apad=whole_dur={dur:.4f},atrim=0:{dur:.4f}"
    sh("ffmpeg", "-y", "-i", raw, "-af", chain, "-ar", SR, "-ac", "1", out)
    return out, dur, speed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated beat ids to re-speak (others are reused)")
    ap.add_argument("--redo", action="store_true", help="re-speak every line")
    args = ap.parse_args()

    script = load("script.json")
    beats = script["beats"]
    if not beats:
        raise SystemExit("script.json has no beats")
    ids = [b["id"] for b in beats]
    if len(set(ids)) != len(ids):
        raise SystemExit("beat ids in script.json must be unique")
    only = set(args.only.split(",")) if args.only else None
    speak([b for b in beats if only is None or b["id"] in only] if only else beats, args.redo or bool(only))

    parts, plan, words, t = [], [], {}, 0.0
    for b in beats:
        wav, dur, speed = finish(b)
        plan.append({"id": b["id"], "segments": [[round(t, 3), round(t + dur, 3)]], "start": round(t, 3),
                     "end": round(t + dur, 3), "duration": round(dur, 3), "speed": round(speed, 3)})
        parts.append(wav)
        t += dur

    listing = VO / "concat.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf8")
    loud = CONFIG.get("loudness", -14)
    sh("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listing, "-af",
       f"loudnorm=I={loud}:TP=-1.5:LRA=7,aresample={SR}", "-ar", SR, "-ac", "2", MEDIA / "dialogue-master.wav")

    evidence = ANALYSIS / "speech-evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    for p in plan:
        wav = evidence / f"{p['id']}.wav"
        sh("ffmpeg", "-y", "-i", VO / f"{p['id']}.wav", "-ar", 16000, "-ac", 1, wav)
        sh(WHISPER, "-m", MODEL, "-f", wav, "-l", CONFIG.get("language", "auto"), "-ml", "1", "-sow", "-ojf", "-of", evidence / p["id"], "-np", "-t", 6)
        heard = json.loads((evidence / f"{p['id']}.json").read_text(encoding="utf8", errors="replace"))["transcription"]
        spoken = next(b["spoken"] for b in beats if b["id"] == p["id"])
        words[p["id"]] = time_words(spoken, voiced(VO / f"{p['id']}.wav"), heard_words(heard))
        print(f"{p['id']} {p['start']:.2f}-{p['end']:.2f} x{p['speed']}  heard: {' '.join(s['text'].strip() for s in heard)}")

    save("edit-plan.json", {"beats": plan})
    (ANALYSIS / "words.json").write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf8")

    board = load("storyboard.json")
    known = {b["id"]: b for b in board.get("beats", [])}
    timing = {p["id"]: p for p in plan}
    out = []
    for b in beats:
        beat = known.get(b["id"], {"id": b["id"], "title": b.get("title", b["id"]), "scene": "made", "camera": [[0, 1, 0]],
                                   "cameraNote": "", "graphics": [], "assets": [], "overlays": []})
        beat.update({k: v for k, v in b.items() if k in ("title", "spoken", "base")})
        p = timing[b["id"]]
        beat.update(start=p["start"], end=p["end"], duration=p["duration"], segments=p["segments"], syncOffset=0)
        out.append(beat)
    board["beats"] = out
    board["duration"] = round(t, 3)
    save("storyboard.json", board)
    print(f"total {t:.2f}s, {len(beats)} beats. Word times: analysis/words.json")


if __name__ == "__main__":
    main()
