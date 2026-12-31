"""Choose the studio's voice: hear samples, pick one, or clone the user's own voice. Everything runs on this computer.

Run with the studio's Python (install_tools.py prints it), from anywhere:
  voices.py list   [--language en]                     every ready-made voice for the language
  voices.py sample [--language en] [--text "..."] [--voices af_heart,am_michael]
                                                       speaks one line in up to 8 voices -> <studio>/Voices/*.wav + voices.html
  voices.py choose <voice> [--engine kokoro|system]    saves the choice in studio.json
  voices.py clone  <recording> --mine --language en    clones the USER'S OWN voice and speaks a test line
  voices.py speed  1.05
--mine is the user's confirmation that the recording is their own voice (or that the speaker agreed). Ask first; never pass
it for a celebrity, a client or anybody who hasn't agreed.
"""
import argparse, html, json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from local_voice import FOR_LANGUAGE, describe, kokoro_voices, speak_line, system_voices  # noqa: E402
from studio_config import load_studio, save_studio, skill_root, studio_folder  # noqa: E402

LINES = {"en": "Here is the thing nobody tells you. It takes ten seconds, it costs nothing, and you will use it every day.",
         "es": "Esto es lo que nadie te cuenta. Tardas diez segundos, no cuesta nada y lo usarás todos los días.",
         "fr": "Voici ce que personne ne vous dit. Dix secondes suffisent, c'est gratuit, et ça change tout.",
         "hi": "ये बात आपको कोई नहीं बताता। सिर्फ़ दस सेकंड लगते हैं, और ये बिल्कुल मुफ़्त है।",
         "it": "Ecco quello che nessuno ti dice. Bastano dieci secondi, non costa nulla e lo userai ogni giorno.",
         "pt": "Isto é o que ninguém te conta. Leva dez segundos, não custa nada e você vai usar todo dia."}
CLONE_LANGS = "ar da de el en es fi fr he hi it ja ko ms nl no pl pt ru sv sw tr zh".split()


def pick(voices, n=8):
    """A spread of female and male voices rather than the first n names."""
    f, m = [v for v in voices if v[1] == "f"], [v for v in voices if v[1] == "m"]
    best = [v for v in ("af_heart", "af_bella", "bf_emma", "am_michael", "am_fenrir", "bm_george") if v in voices]
    mixed = best + [v for pair in zip(f, m) for v in pair] + f + m
    return list(dict.fromkeys(mixed))[:n]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["list", "sample", "choose", "clone", "speed"])
    ap.add_argument("value", nargs="?")
    ap.add_argument("--language")
    ap.add_argument("--text")
    ap.add_argument("--voices")
    ap.add_argument("--engine", default="kokoro", choices=["kokoro", "system"])
    ap.add_argument("--mine", action="store_true")
    a = ap.parse_args()
    studio, cfg = studio_folder(), load_studio()
    lang = (a.language or cfg.get("whisperLanguage") or "en").split("-")[0].lower()
    lang = "en" if lang == "auto" else lang
    voice_cfg = cfg.setdefault("voice", {})

    if a.command == "list":
        if a.engine == "system" or lang not in FOR_LANGUAGE:
            if lang not in FOR_LANGUAGE:
                print(f"no ready-made neural voice for '{lang}'. Options: the built-in system voices below"
                      + (", or cloning the user's own voice, which does support it" if lang in CLONE_LANGS else ""))
            for name, code in system_voices():
                if code.lower().startswith(lang):
                    print(f"{name:24} system voice, {code}")
            return
        for v in kokoro_voices(studio, lang):
            print(f"{v:16} {describe(v)}")
    elif a.command == "sample":
        if lang not in FOR_LANGUAGE and not a.voices:
            raise SystemExit(f"no ready-made neural voice for '{lang}': run voices.py list --language {lang}")
        text = a.text or LINES.get(lang, LINES["en"])
        chosen = a.voices.split(",") if a.voices else pick(kokoro_voices(studio, lang))
        out = studio / "Voices"
        out.mkdir(exist_ok=True)
        cards = []
        for i, v in enumerate(chosen, 1):
            wav = out / f"{v}.wav"
            speak_line(studio, a.engine, v, text, wav)
            label = describe(v) if a.engine == "kokoro" else v
            cards.append(f"<li><b>{i}. {html.escape(label)}</b> <code>{html.escape(v)}</code><br><audio controls src='{html.escape(wav.name)}'></audio></li>")
            print(f"{i}. {v:16} {label:44} {wav}")
        (out / "voices.html").write_text("<!doctype html><meta charset=utf-8><title>Choose a voice</title><style>body{font:18px/1.6 system-ui;max-width:640px;"
                                         "margin:40px auto;padding:0 20px}li{margin:0 0 22px;list-style:none}ul{padding:0}audio{width:100%;margin-top:6px}</style>"
                                         f"<h1>Choose a voice</h1><p>{html.escape(text)}</p><ul>{''.join(cards)}</ul>", encoding="utf8")
        print("open for the user:", out / "voices.html")
    elif a.command == "choose":
        known = kokoro_voices(studio) if a.engine == "kokoro" else [n for n, _ in system_voices()]
        if a.value not in known:
            raise SystemExit(f"unknown voice {a.value!r}; see voices.py list")
        voice_cfg.update(engine=a.engine, voice=a.value, language=lang)
        voice_cfg.pop("sample", None)
        save_studio(cfg)
        print(f"voice saved: {describe(a.value) if a.engine == 'kokoro' else a.value}")
    elif a.command == "speed":
        voice_cfg["speed"] = max(.8, min(1.25, float(a.value)))
        save_studio(cfg)
        print("speed saved:", voice_cfg["speed"])
    elif a.command == "clone":
        if not a.mine:
            raise SystemExit("ask the user first: is this recording their own voice, or did the speaker agree to it being cloned? Then add --mine")
        if lang not in CLONE_LANGS:
            raise SystemExit(f"the clone model does not speak '{lang}' (it speaks: {' '.join(CLONE_LANGS)})")
        src = Path(a.value or "").expanduser().resolve()
        if not src.is_file():
            raise SystemExit(f"recording not found: {src}")
        paths = json.loads((studio / "Tools" / "paths.json").read_text(encoding="utf8"))
        if not paths.get("voicePython"):
            raise SystemExit("voice cloning is not installed: install_tools.py install --with voice-clone")
        out = studio / "Voices"
        out.mkdir(exist_ok=True)
        ref, test, jobs = out / "my-voice.wav", out / "my-voice-test.wav", out / "test-job.json"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "24000", "-t", "30",
                        "-af", "highpass=f=70,afftdn=nf=-30,loudnorm=I=-18:TP=-2", str(ref)], check=True)
        jobs.write_text(json.dumps({"sample": str(ref), "language": lang, "jobs": [{"text": a.text or LINES.get(lang, LINES["en"]), "out": str(test)}]},
                                   ensure_ascii=False), encoding="utf8")
        subprocess.run([paths["voicePython"], str(skill_root() / "scripts" / "voice_clone.py"), str(jobs)], check=True)
        voice_cfg.update(engine="clone", voice="my-voice", sample=str(ref), language=lang)
        save_studio(cfg)
        print("listen to it with the user:", test)


if __name__ == "__main__":
    main()
