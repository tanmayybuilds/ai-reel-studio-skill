"""Where the studio's tools live on this machine (Windows, macOS or Linux).

The installer (scripts/install_tools.py) writes Tools/paths.json. Every script reads it through
these helpers and falls back to the usual install locations when a key is missing, so nothing hardcodes
`.exe` names or `C:/` paths.
"""
import json, os, platform, shutil, subprocess, tempfile, time
from pathlib import Path

WINDOWS = platform.system() == "Windows"
MAC = platform.system() == "Darwin"


def studio_root(start=None):
    """The studio folder: the nearest parent that has both Tools/ and Raw/."""
    here = Path(start or Path.cwd()).resolve()
    for p in [here, *here.parents]:
        if (p / "Tools").is_dir() and (p / "Raw").is_dir():
            return p
    return None


def _paths_json(studio):
    f = Path(studio) / "Tools" / "paths.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8-sig"))
        except ValueError:
            return {}
    return {}


def _first(candidates):
    for c in candidates:
        if c and Path(c).exists():
            return Path(c)
    return None


def whisper_cli(studio):
    p = _paths_json(studio).get("whisper")
    tools = Path(studio) / "Tools"
    return _first([
        p,
        tools / "whisper.cpp" / "Release" / "whisper-cli.exe",       # Windows release zip
        tools / "whisper.cpp" / "build" / "bin" / "whisper-cli",     # Linux/macOS source build
        shutil.which("whisper-cli"),                                  # Homebrew (macOS) or on PATH
    ]) or (tools / "whisper.cpp" / "Release" / ("whisper-cli.exe" if WINDOWS else "whisper-cli"))


def model(studio, name="ggml-small-q5_1.bin"):
    return Path(studio) / "Tools" / "models" / name


def venv_python(studio):
    v = Path(studio) / "Tools" / "vision-venv"
    return v / "Scripts" / "python.exe" if WINDOWS else v / "bin" / "python"


def chrome(studio=None):
    p = _paths_json(studio).get("chrome") if studio else None
    local = os.environ.get("LOCALAPPDATA", "")
    found = _first([
        p,
        os.environ.get("CHROME_PATH"),
        *[f"{os.environ[k]}/Google/Chrome/Application/chrome.exe" for k in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)") if os.environ.get(k)],
        "C:/Program Files/Google/Chrome/Application/chrome.exe",
        "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
        f"{local}/Google/Chrome/Application/chrome.exe" if local else None,
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome"), shutil.which("google-chrome-stable"),
        shutil.which("chromium"), shutil.which("chromium-browser"),
    ])
    return found  # Chrome for Testing installed by the setup script is recorded in Tools/paths.json


def font_dirs():
    home = Path.home()
    return [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
            Path(os.environ.get("LOCALAPPDATA", home)) / "Microsoft" / "Windows" / "Fonts",
            Path("/System/Library/Fonts/Supplemental"), Path("/System/Library/Fonts"), Path("/Library/Fonts"), home / "Library" / "Fonts",
            Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), home / ".fonts", home / ".local" / "share" / "fonts"]


def replace_file(src, dst):
    """os.replace, but patient: on Windows a virus scanner, a sync app or a player can hold a file for a moment."""
    for left in range(40, -1, -1):
        try:
            return os.replace(str(src), str(dst))
        except PermissionError:
            if not WINDOWS or not left:
                raise
            time.sleep(.1)


def whisper(studio, wav, *flags, out=None, weights=None):
    """Run speech recognition on a wav and return what it printed. `out`: result files, as a path without the ending.

    whisper-cli for Windows can't open paths with letters outside the PC's own alphabet (a video called "मेरा वीडियो"),
    so in that case it works on a copy inside Tools, with short plain names."""
    weights, tools = Path(weights or model(studio)), Path(studio) / "Tools"
    cmd, cwd, tmp = [str(whisper_cli(studio))], None, None
    source, result = str(wav), str(out) if out else None
    if WINDOWS and not f"{weights}{wav}{out}".isascii():
        (tools / "tmp").mkdir(exist_ok=True)
        tmp, cwd = Path(tempfile.mkdtemp(dir=str(tools / "tmp"))), str(tools)
        shutil.copyfile(str(wav), str(tmp / "a.wav"))
        source, weights = f"tmp/{tmp.name}/a.wav", os.path.relpath(str(weights), str(tools))
        result = f"tmp/{tmp.name}/out" if out else None
    try:
        done = subprocess.run([*cmd, "-m", str(weights), "-f", source, *map(str, flags), *(["-of", result] if out else []), "-t", str(min(6, os.cpu_count() or 4))],
                              cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True)
        if done.returncode:
            raise SystemExit(f"speech recognition failed ({done.returncode}):\n{done.stderr.decode('utf8', 'replace')[-900:]}")
        for made in tmp.glob("out.*") if tmp and out else []:
            shutil.copyfile(str(made), f"{out}{made.suffix}")
    finally:
        if tmp:
            shutil.rmtree(str(tmp), ignore_errors=True)
    return done.stdout.decode("utf8", "replace")


def seconds_label(size, at):
    """FFmpeg filter text that prints the time on contact sheets, or nothing when this FFmpeg can't write text."""
    if " drawtext " not in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], stdin=subprocess.DEVNULL, capture_output=True).stdout.decode("utf8", "replace"):
        return ""
    font = ""
    if WINDOWS:  # Windows has no default font for FFmpeg, so name one. The colon of the drive needs escaping
        found = _first(d / n for d in font_dirs()[:2] for n in ("arial.ttf", "segoeui.ttf", "tahoma.ttf", "verdana.ttf"))
        font = "fontfile='" + found.as_posix().replace(":", "\\:") + "':" if found else ""
    return ",drawtext=" + font + "text='%{eif\\:t\\:d}s':x=" + f"{at}:y={at}:fontsize={size}:fontcolor=white:box=1:boxcolor=black@0.6"


# OpenCV on Windows can't open picture paths with letters outside the PC's own alphabet, so Python opens the file instead.
def read_image(path, flags=1):
    import cv2
    import numpy as np
    try:
        data = np.fromfile(str(path), np.uint8)
    except OSError:
        return None
    return cv2.imdecode(data, flags) if len(data) else None


def write_image(path, picture, options=()):
    import cv2
    ok, data = cv2.imencode(Path(path).suffix, picture, list(options))
    if not ok:
        raise SystemExit(f"could not write the picture {path}")
    data.tofile(str(path))
