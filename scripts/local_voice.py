"""Ready-made local voices: Kokoro (neural, free, offline) and the computer's own built-in voice.

Used by template/scripts/voice_beats.py and scripts/voices.py. Runs in the studio's Python environment.
"""
import json, re, shutil, subprocess, sys
from pathlib import Path

# The first letter of a Kokoro voice is its language, the second is f (female) or m (male).
LANGS = {"a": ("en-us", "English (American)"), "b": ("en-gb", "English (British)"), "e": ("es", "Spanish"), "f": ("fr-fr", "French"),
         "h": ("hi", "Hindi"), "i": ("it", "Italian"), "p": ("pt-br", "Portuguese (Brazil)")}
FOR_LANGUAGE = {"en": "ab", "es": "e", "fr": "f", "hi": "h", "it": "i", "pt": "p"}
_model = {}


def kokoro(studio):
    if "k" not in _model:
        from kokoro_onnx import Kokoro
        folder = Path(studio) / "Tools" / "models" / "kokoro"
        _model["k"] = Kokoro(str(folder / "kokoro-v1.0.int8.onnx"), str(folder / "voices-v1.0.bin"))
    return _model["k"]


def kokoro_voices(studio, language=None):
    keep = FOR_LANGUAGE.get((language or "").split("-")[0].lower(), "") if language else "".join(LANGS)
    return [v for v in sorted(kokoro(studio).get_voices()) if v[0] in keep and v[0] in LANGS]


def describe(voice):
    return f"{voice[3:].replace('_', ' ').title()}, {LANGS[voice[0]][1]}, {'female' if voice[1] == 'f' else 'male'}"


def kokoro_say(studio, voice, text, out):
    import soundfile as sf
    k = kokoro(studio)
    lang = LANGS[voice[0]][0]
    if voice[0] == "h" and re.search(r"[A-Za-z]", text):
        # Mixed Hindi and English: each script goes through its own pronunciation rules.
        parts = re.findall(r"[A-Za-z][A-Za-z0-9 ,.'!?-]*|[^A-Za-z]+", text)
        phonemes = " ".join(k.tokenizer.phonemize(p, "en-gb" if re.match(r"[A-Za-z]", p) else "hi").strip() for p in parts if p.strip())
        samples, rate = k.create(phonemes, voice=voice, speed=1.0, is_phonemes=True)
    else:
        samples, rate = k.create(text, voice=voice, speed=1.0, lang=lang)
    sf.write(str(out), samples, rate)


JOKE_VOICES = set("Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Good News|Jester|Junior|Organ|Superstar|Trinoids|Whisper|Wobble|Zarvox".split("|"))


def system_voices():
    if sys.platform == "darwin":
        lines = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.splitlines()
        return [(m.group(1).strip(), m.group(2)) for m in (re.match(r"(.+?)\s{2,}([a-z]{2,3}[_-]\w+)", l) for l in lines) if m and m.group(1).strip() not in JOKE_VOICES]
    if sys.platform == "win32":
        ps = ("Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | "
              "ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture }")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
        return [tuple(l.split("|")) for l in out.splitlines() if "|" in l]
    return [("default", "en")]


def system_say(voice, text, out):
    if sys.platform == "darwin":
        aiff = Path(out).with_suffix(".aiff")
        subprocess.run(["say", *(["-v", voice] if voice and voice != "default" else []), "-o", str(aiff), text], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(aiff), str(out)], check=True)
        aiff.unlink()
    elif sys.platform == "win32":
        # The voice name and the path travel as arguments, never inside the script text.
        ps = ("param($voice, $file) Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "if ($voice -and $voice -ne 'default') { $s.SelectVoice($voice) }; [Console]::InputEncoding = [Text.Encoding]::UTF8; "
              "$s.SetOutputToWaveFile($file); $s.Speak([Console]::In.ReadToEnd()); $s.Dispose()")
        script = Path(out).with_suffix(".ps1")
        script.write_text(ps, encoding="utf-8-sig")
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), voice or "default", str(out)], input=text, text=True, encoding="utf-8", check=True)
        script.unlink()
    else:
        exe = shutil.which("espeak-ng") or shutil.which("espeak")
        if not exe:
            raise SystemExit("this computer has no built-in voice (install espeak-ng), choose a Kokoro voice instead")
        subprocess.run([exe, *(["-v", voice] if voice and voice != "default" else []), "-w", str(out), text], check=True)


def speak_line(studio, engine, voice, text, out):
    if engine == "kokoro":
        if not voice:
            raise SystemExit("no voice chosen yet: run scripts/voices.py sample, let the user pick, then voices.py choose <voice>")
        kokoro_say(studio, voice, text, out)
    else:
        system_say(voice, text, out)
