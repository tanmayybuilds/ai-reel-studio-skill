"""Ready-made local voices: Kokoro (neural, free, offline) and the computer's own built-in voice.

Used by template/scripts/voice_beats.py and scripts/voices.py. Runs in the studio's Python environment.
"""
import os, re, shutil, subprocess, sys, tempfile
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


def powershell(script, **values):
    """Run a script in the PowerShell every Windows has. The values travel as environment variables, never inside the script text."""
    exe = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    done = subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", "$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; " + script],
                          env={**os.environ, **values}, stdin=subprocess.DEVNULL, capture_output=True)
    if done.returncode:
        raise SystemExit("the Windows voice did not work: " + done.stderr.decode("utf8", "replace")[-600:])


# Windows has two sets of voices: the older desktop ones, and the newer ones that come with each language in the settings.
PS_OLD = "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
PS_NEW = "$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]; "
PS_LIST = (PS_OLD + "$v = @($s.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name }); "
           "try { " + PS_NEW + "$v += @([Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | ForEach-Object { $_.DisplayName + '|' + $_.Language }) } catch { } "
           "[IO.File]::WriteAllLines($env:REEL_OUT, [string[]]$v)")
PS_SAY = (PS_OLD + "$text = [IO.File]::ReadAllText($env:REEL_TEXT); $old = @($s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }); "
          "if ($env:REEL_VOICE -eq 'default' -or $old -contains $env:REEL_VOICE) { "
          "if ($env:REEL_VOICE -ne 'default') { $s.SelectVoice($env:REEL_VOICE) }; $s.SetOutputToWaveFile($env:REEL_OUT); $s.Speak($text); $s.Dispose() } else { "
          + PS_NEW + "Add-Type -AssemblyName System.Runtime.WindowsRuntime; $w = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer; "
          "$w.Voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -eq $env:REEL_VOICE } | Select-Object -First 1; "
          "$wait = [WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and "
          "$_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1; "
          "$task = $wait.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($w.SynthesizeTextToStreamAsync($text))); $task.Wait(); "
          "$from = [IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($task.Result); $to = [IO.File]::Create($env:REEL_OUT); $from.CopyTo($to); $to.Close() }")


JOKE_VOICES = set("Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Good News|Jester|Junior|Organ|Superstar|Trinoids|Whisper|Wobble|Zarvox".split("|"))


def system_voices():
    if sys.platform == "darwin":
        lines = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.splitlines()
        return [(m.group(1).strip(), m.group(2)) for m in (re.match(r"(.+?)\s{2,}([a-z]{2,3}[_-]\w+)", l) for l in lines) if m and m.group(1).strip() not in JOKE_VOICES]
    if sys.platform == "win32":
        folder = Path(tempfile.mkdtemp())
        powershell(PS_LIST, REEL_OUT=str(folder / "voices.txt"))
        lines = (folder / "voices.txt").read_text(encoding="utf-8-sig").splitlines()
        shutil.rmtree(str(folder), ignore_errors=True)
        return [tuple(l.split("|", 1)) for l in dict.fromkeys(lines) if "|" in l]
    return [("default", "en")]


def system_say(voice, text, out):
    if sys.platform == "darwin":
        aiff = Path(out).with_suffix(".aiff")
        subprocess.run(["say", *(["-v", voice] if voice and voice != "default" else []), "-o", str(aiff), text], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(aiff), str(out)], check=True)
        aiff.unlink()
    elif sys.platform == "win32":
        words = Path(out).with_suffix(".txt")
        words.write_text(text, encoding="utf8")
        powershell(PS_SAY, REEL_TEXT=str(words), REEL_VOICE=voice or "default", REEL_OUT=str(out))
        words.unlink()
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
