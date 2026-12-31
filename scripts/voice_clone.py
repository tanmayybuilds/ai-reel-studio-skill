"""Speak lines in the user's own voice with a local voice-clone model (Chatterbox Multilingual).

Runs inside Tools/voice-venv (made by install_tools.py), never the vision venv: torch versions differ.
  <voice python> voice_clone.py jobs.json
jobs.json: {"sample": "voice.wav", "language": "hi", "exaggeration": 0.6, "cfg": 0.5, "temperature": 0.8,
            "jobs": [{"text": "...", "out": "media/vo/beat-01.wav", "seed": 1}]}
The model (about 3 GB) downloads from Hugging Face on first use. Everything runs on this computer.
"""
import json, os, socket, sys, time
from pathlib import Path

HOME = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface")
READY = HOME / "chatterbox-ready"  # written after the first complete load: from then on nothing goes online
os.environ["HF_HOME"] = str(HOME)
os.environ.setdefault("PKUSEG_HOME", str(HOME / "pkuseg"))  # a small word list the library fetches too
socket.setdefaulttimeout(60)  # a stalled download fails with a message instead of waiting forever
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # Windows copies the files instead, that is fine
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # plain downloads time out and resume, the Xet client could hang
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "30")
if READY.exists():
    os.environ["HF_HUB_OFFLINE"] = "1"

import torch
import torchaudio as ta
from chatterbox.mtl_tts import ChatterboxMultilingualTTS


def device():
    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


def load():
    dev = device()
    try:
        return ChatterboxMultilingualTTS.from_pretrained(device=dev), dev
    except Exception as error:  # some ops are missing on MPS in some torch builds
        if dev == "cpu":
            raise
        print(f"{dev} failed ({error.__class__.__name__}: {error}); falling back to cpu", flush=True)
        return ChatterboxMultilingualTTS.from_pretrained(device="cpu"), "cpu"


def main():
    spec = json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))
    if not READY.exists():
        print("getting the voice model, about 3 GB, only this once", flush=True)
    model, dev = load()
    READY.touch()
    print("voice model on", dev, flush=True)
    for job in spec["jobs"]:
        started = time.time()

        def say():
            torch.manual_seed(job.get("seed", 1))
            return model.generate(job["text"], language_id=spec.get("language", "hi"), audio_prompt_path=spec["sample"], exaggeration=spec.get("exaggeration", 0.6),
                                  cfg_weight=spec.get("cfg", 0.5), temperature=spec.get("temperature", 0.8))
        try:
            wav = say()
        except torch.cuda.OutOfMemoryError:
            print("the graphics card has too little memory, using the processor", flush=True)
            del model
            torch.cuda.empty_cache()
            model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
            wav = say()
        out = Path(job["out"])
        out.parent.mkdir(parents=True, exist_ok=True)
        ta.save(str(out), wav.cpu(), model.sr)
        print(f"{out.name}  {wav.shape[-1] / model.sr:.2f}s audio in {time.time() - started:.1f}s", flush=True)


if __name__ == "__main__":
    main()
