"""Where the skill and the user's studio folder are, and the studio profile (studio.json). Standard library only."""
import json, os
from pathlib import Path

from studio_paths import replace_file

POINTER = Path.home() / ".ai-reel-studio.json"  # remembers the studio folder, so a new chat finds it
MADE_BY = "ai-reel-studio-skill"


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
    replace_file(tmp, path)


def is_ours(cfg):
    """Other programs use the name studio.json too. Theirs is never read as a studio and never written to.
    The first version of this skill had no madeBy, its files are known by their parts."""
    if not isinstance(cfg, dict):
        return False
    if "madeBy" in cfg:
        return cfg["madeBy"] == MADE_BY
    return cfg.get("version") == 1 and isinstance(cfg.get("answers"), dict) and isinstance(cfg.get("modes"), list)


def is_studio(folder):
    return is_ours(read_json(Path(folder) / "studio.json"))


def save_profile(folder, cfg):
    """The only way studio.json is written."""
    f = Path(folder) / "studio.json"
    if f.exists() and not is_studio(folder):
        raise SystemExit(f"{f} belongs to another program, so it was not changed. Ask the user for another studio folder")
    cfg["madeBy"] = MADE_BY
    write_json(f, cfg)


def find_studio():
    """The studio folder, or None before setup. REEL_STUDIO wins, then the current folder, then the saved pointer."""
    env = os.environ.get("REEL_STUDIO")
    for p in ([Path(env).expanduser()] if env else []) + [Path.cwd(), *Path.cwd().parents]:
        if is_studio(p):
            return p.resolve()
    saved = (read_json(POINTER, {}) or {}).get("studio")
    return Path(saved) if saved and is_studio(saved) else None


def studio_folder():
    s = find_studio()
    if s is None:
        raise SystemExit("no studio yet: run studio.py next and follow the setup")
    return s


def load_studio():
    return read_json(studio_folder() / "studio.json", {}) or {}


def save_studio(cfg):
    save_profile(studio_folder(), cfg)
