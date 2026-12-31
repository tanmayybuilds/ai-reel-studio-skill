"""Settings shared by every script: project.json in the Edit folder, plus the studio's tool paths."""
import ctypes, json, os, subprocess
from pathlib import Path

from studio_paths import replace_file, seconds_label, whisper  # noqa: F401 - a copy lives in every project, so old projects keep working if the skill moves

EDIT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((EDIT / "project.json").read_text(encoding="utf-8-sig"))
STUDIO = Path(CONFIG["studio"])
SKILL = Path(CONFIG["skill"])

MODEL = STUDIO / "Tools" / "models" / CONFIG.get("whisperModel", "ggml-small-q5_1.bin")
FPS = CONFIG["fps"]
ANALYSIS = EDIT / "analysis"
MEDIA = EDIT / "media"


def resolve(value):
    """Paths in project.json are relative to the Edit folder unless absolute."""
    return None if value is None else (EDIT / value).resolve()


def save_config():
    (EDIT / "project.json").write_text(json.dumps(CONFIG, indent=2, ensure_ascii=False), encoding="utf8")


def load(name):
    return json.loads((EDIT / name).read_text(encoding="utf-8-sig"))


def save(name, value):
    (EDIT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf8")


def dialogue_wav():
    """Full-rate dialogue: the separate voiceover when there is one, otherwise the camera audio."""
    return ANALYSIS / ("vo-full.wav" if CONFIG.get("voiceover") else "cam-full.wav")


def hear(wav, *flags, out=None):
    """Speech recognition with this video's model: whisper-cli flags in, printed text out, files at `out` + .json/.srt."""
    return whisper(STUDIO, wav, *flags, out=out, weights=MODEL)


def run(*args):
    done = subprocess.run([str(a) for a in args], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if done.returncode:
        raise SystemExit(f"{args[0]} failed ({done.returncode}):\n{done.stderr.decode('utf8', 'replace')[-900:]}")


def workers(gb_each=2.0, most=4):
    """How many renders to run at once: limited by memory first, then by processor cores."""
    system = 5 if os.name == "nt" else 4  # GB the computer needs for itself; Windows 11 takes more
    try:
        if os.name == "nt":
            class Mem(ctypes.Structure):
                _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "tp ap tf af tv av ax".split()]
            m = Mem(size=ctypes.sizeof(Mem))
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            total = m.tp
        else:
            total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        total = 8e9
    return max(1, min(most, int((total / 1e9 - system) / gb_each), (os.cpu_count() or 2) // 2))


def style_id():
    """The style whose look (skin, backdrop) this project uses. A custom style borrows one through its `skin`."""
    return str(CONFIG.get("skin") or CONFIG.get("style") or "04")[:2]


def is_camera(beat):
    """True when the beat shows the filmed speaker; a beat with a `base` shows a made picture instead."""
    return bool(CONFIG.get("source")) and not beat.get("base")


def scene_encoder(beat, w, h, height):
    """One ffmpeg encoder for camera and made scenes alike, so they join without re-encoding."""
    out = MEDIA / f"{beat['id']}-scene.mp4"
    audio = ["-ss", str(beat["start"]), "-t", str(beat["duration"]), "-i", str(MEDIA / "dialogue-master.wav")]
    quality = ["-preset", "medium", "-crf", "17"] if height >= 1920 else ["-preset", "veryfast", "-crf", "21"]
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
                             *audio, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", *quality, "-pix_fmt", "yuv420p", "-video_track_timescale", "90000",
                             "-movflags", "+faststart", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", str(out)], stdin=subprocess.PIPE)
    return proc, out


def concat_scenes():
    """Join the rendered beat scenes, in storyboard order, into media/rough-cut.mp4."""
    beats = load("storyboard.json")["beats"]
    scenes = [MEDIA / f"{b['id']}-scene.mp4" for b in beats]
    missing = [s.name for s in scenes if not s.exists()]
    if missing:
        print("rough cut skipped, scenes missing:", ", ".join(missing))
        return None
    listing = MEDIA / "concat.txt"
    listing.write_text("".join("file '%s'\n" % s.name.replace("'", "'\\''") for s in scenes), encoding="utf8")
    out = MEDIA / "rough-cut.mp4"
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", "-movflags", "+faststart", out)
    return out
