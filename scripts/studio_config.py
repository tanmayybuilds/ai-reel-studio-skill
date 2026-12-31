"""Where the skill and the user's studio folder are, and the studio profile (studio.json). Standard library only."""
import json, os
from pathlib import Path

POINTER = Path.home() / ".ai-reel-studio.json"  # remembers the studio folder, so a new chat finds it


def skill_root():
    return Path(__file__).resolve().parents[1]


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    tmp.replace(path)


def find_studio():
    """The studio folder, or None before setup. REEL_STUDIO wins, then the current folder, then the saved pointer."""
    env = os.environ.get("REEL_STUDIO")
    for p in ([Path(env).expanduser()] if env else []) + [Path.cwd(), *Path.cwd().parents]:
        if (p / "studio.json").is_file():
            return p.resolve()
    saved = (read_json(POINTER, {}) or {}).get("studio")
    return Path(saved) if saved and (Path(saved) / "studio.json").is_file() else None


def studio_folder():
    s = find_studio()
    if s is None:
        raise SystemExit("no studio yet: run studio.py next and follow the setup")
    return s


def load_studio():
    return read_json(studio_folder() / "studio.json", {}) or {}


def save_studio(cfg):
    write_json(studio_folder() / "studio.json", cfg)
