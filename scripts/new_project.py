"""Make the edit folder of a video. studio.py calls this once every question of the video is answered, so the style can't be skipped.

<studio>/Raw/<Title>/          the user's material (their originals are linked by path or copied, never changed)
<studio>/Raw/<Title>/Edit/     the engine for this one video: scripts, storyboard page, project.json, STYLE.md (never overwritten: Edit-v2, ...)
Plain Python 3.8+, no packages.
"""
import os, re, shutil, socket, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brand_colors import css, variants  # noqa: E402
from studio_config import read_json, skill_root, write_json  # noqa: E402

SKILL = skill_root()


def port_is_free(port):
    with socket.socket() as s:
        if os.name == "nt":  # Windows also reserves ports nobody uses, so only a real bind tells (and a connect waits 2 seconds)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                s.bind(("127.0.0.1", port))
                return True
            except OSError:
                return False
        return bool(s.connect_ex(("127.0.0.1", port)))


def free_port(studio, start=4320):
    """A port nothing uses now and no other video was given."""
    taken = {(read_json(f, {}) or {}).get("port") for f in (studio / "Raw").glob("*/Edit*/project.json")}
    for port in range(start, start + 500):
        if port not in taken and port_is_free(port):
            return port
    raise SystemExit("no free port found")


def find_style(studio, sid):
    for s in read_json(SKILL / "styles" / "styles.json")["styles"]:
        if s["id"] == sid:
            return {"id": sid, "name": s["name"], "skin": sid, "folder": None, "mood": s["mood"], "guide": SKILL / "styles" / s["file"]}
    folder = studio / "Styles" / sid
    s = read_json(folder / "style.json")
    if not s or not s.get("ready"):
        raise SystemExit(f"unknown or unfinished style: {sid}")
    return {"id": sid, "name": s["name"], "skin": s["skin"], "folder": folder, "mood": s.get("mood"), "guide": folder / "style.md"}


def apply_style(studio, edit, config, sid):
    s = find_style(studio, sid)
    config.update(style=s["id"], styleName=s["name"], skin=s["skin"])
    if s["mood"] and (config.get("music") or {}).get("mood"):
        config["music"] = {"mood": s["mood"]}
    shutil.copy2(s["guide"], edit / "STYLE.md")
    if s["folder"]:
        for name in ("custom.css", "custom.js"):
            if (s["folder"] / name).exists():
                shutil.copy2(s["folder"] / name, edit / "storyboard" / name)
        if (s["folder"] / "assets").is_dir():
            shutil.copytree(s["folder"] / "assets", edit / "storyboard" / "assets", dirs_exist_ok=True)


def apply_brand(cfg, edit):
    brand = cfg["brand"]
    v = variants(brand["color"])
    logo = Path(brand["logo"]) if brand.get("logo") else None
    entry = None
    if logo and logo.exists():
        entry = f"assets/brand-logo{logo.suffix.lower()}"
        shutil.copy2(logo, edit / "storyboard" / entry)
    name = brand.get("name", "")
    initial = (name or brand.get("handle", "").lstrip("@") or "•")[0].upper()
    write_json(edit / "storyboard" / "brand.json", {"name": name, "handle": brand.get("handle", ""), "initial": initial, "logo": entry, **v})
    (edit / "storyboard" / "brand.css").write_text(css(v), encoding="utf8")
    subprocess.run([sys.executable, str(SKILL / "scripts" / "set_accent.py"), "--hex", v["onDark"], "--name", "brand", "--force", "--target", str(edit)],
                   check=True, stdout=subprocess.DEVNULL)


def gather(items, folder):
    """Copy the user's extra files in, and list links for capture.cjs."""
    links = []
    for item in items if isinstance(items, list) else []:
        if re.match(r"https?://", item):
            links.append(item)
            continue
        src = Path(item)
        folder.mkdir(parents=True, exist_ok=True)
        if folder.resolve() in [src.resolve(), *src.resolve().parents]:
            continue
        if src.is_dir():
            shutil.copytree(src, folder / src.name, dirs_exist_ok=True)
        else:
            shutil.copy2(src, folder / src.name)
    return links


def create(studio, cfg, draft):
    title, mode = draft["title"], draft["mode"]
    a = cfg["answers"]
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title).strip(" .")[:60].strip(" .") or "Video"
    if re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name, re.I):  # names Windows keeps for itself
        name = "Video " + name
    folder = studio / "Raw" / name
    edit, n = folder / "Edit", 1
    while edit.exists():
        n += 1
        edit = folder / f"Edit-v{n}"
    shutil.copytree(SKILL / "template", edit, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("analysis", "media/vo", "storyboard/assets"):
        (edit / name).mkdir(parents=True, exist_ok=True)
    links = gather(draft.get("assets"), folder / "Assets")
    paths = read_json(studio / "Tools" / "paths.json", {}) or {}
    voice = dict(cfg.get("voice") or {})
    voice.setdefault("gap", .12)
    if voice.get("engine") == "clone":
        voice.setdefault("maxPause", .18)
    music = {"made": {"mood": "calm"}, "own": {"mood": "calm"}}.get(a.get("music"))
    if draft.get("track") not in (None, "none"):
        music = {"src": draft["track"], "from": 0, "under": 15}
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "video"
    done = studio / "Exports" / folder.name
    version = 1
    while (done / f"{slug}-v{version}.mp4").exists():
        version += 1
    mic = draft.get("micFile")
    config = {"title": title, "mode": mode, "studio": studio.as_posix(), "skill": SKILL.as_posix(), "source": draft.get("source"),
              "voiceover": draft.get("voiceover") or (mic if mic not in (None, "none") else None),
              "assets": (folder / "Assets").as_posix() if (folder / "Assets").is_dir() else None, "links": links,
              "fps": 30, "width": 1080, "height": 1920, "language": cfg.get("whisperLanguage", "auto"), "captions": a.get("captions", "same"),
              "loudness": cfg.get("loudness", -14), "sfxVolume": cfg.get("sfxVolume", .5), "voice": voice, "music": music,
              "bgMode": a.get("background", "plain"), "denoise": mode in ("voice", "record"), "port": free_port(studio), "chrome": paths.get("chrome"),
              "export": (done / f"{slug}-v{version}.mp4").as_posix()}
    if mode == "record":
        config["matte"] = "v3"
    apply_style(studio, edit, config, draft["style"])
    apply_brand(cfg, edit)
    write_json(edit / "project.json", config)
    goal = draft.get("goal")
    brief = {"idea": draft.get("idea"), "goal": a.get("cta") if goal in (None, "usual") else goal, "about": a.get("topic"), "length": a.get("length"), "spoken": a.get("language"),
             "captions": a.get("captions"), "avoid": a.get("avoid"), "cutaways": a.get("cutaways"), "platforms": a.get("platforms"), "links": links}
    write_json(edit / "brief.json", {k: v for k, v in brief.items() if v})
    write_json(edit / ("script.json" if mode == "idea" else "edit-plan.json"), {"beats": []})
    write_json(edit / "storyboard.json", {"title": title, "video": "media/rough-cut.mp4", "styleLine": f"Style: {config['styleName']}", "note": "", "duration": 0,
                                          "captionLang": cfg.get("captionLang", "en"), "beats": []})
    return edit


def relink(studio, edit, config):
    """A video whose studio or skill folder was moved, or came from another computer: point its paths to where things are now."""
    old = str(config.get("studio", "")).rstrip("/")
    if old == studio.as_posix() and config.get("skill") == SKILL.as_posix():
        return
    missing = []

    def find(v):
        p = str(v).replace("\\", "/")
        return (studio / p[len(old) + 1:]).as_posix() if old and p.lower().startswith(old.lower() + "/") else v
    for d, key in ((config, "source"), (config, "sourceOriginal"), (config, "voiceover"), (config, "assets"), (config, "export"),
                   (config.get("music") or {}, "src"), (config.get("voice") or {}, "sample")):
        if d.get(key):
            d[key] = find(d[key])
            if key != "export" and not (edit / d[key]).exists():
                missing.append(f"{key}: {d[key]}")
    config.update(studio=studio.as_posix(), skill=SKILL.as_posix(), chrome=(read_json(studio / "Tools" / "paths.json", {}) or {}).get("chrome"))
    write_json(edit / "project.json", config)
    if missing:
        print("These files of the video are not on this computer. Ask the user for them and put the new paths into project.json:\n- " + "\n- ".join(missing) + "\n")


def open_project(studio, cfg, draft):
    edit = Path(draft["project"])
    config = read_json(edit / "project.json")
    relink(studio, edit, config)
    if draft["style"] != config.get("style"):
        apply_style(studio, edit, config, draft["style"])
        write_json(edit / "project.json", config)
        board = read_json(edit / "storyboard.json")
        board["styleLine"] = f"Style: {config['styleName']}"
        write_json(edit / "storyboard.json", board)
        print("The style changed: build_storyboard.py has to be rewritten for it, then the previews rendered again.")
    return edit


def next_steps(edit, me):
    config = read_json(edit / "project.json")
    mode, ref = config["mode"], SKILL / "references"
    print(f"STEP: edit \"{config['title']}\"\nedit folder: {edit}\nstyle: {config['styleName']}, the guide is {edit / 'STYLE.md'}\nthe user's brief: {edit / 'brief.json'}\n")
    guide = {"idea": "idea.md", "voice": "voice.md", "record": "record.md"}[mode]
    print(f"READ NOW: {ref / guide}, then {ref / 'storyboard.md'} and {edit / 'STYLE.md'}")
    print({"idea": f"Then research, write script.json, and run: {me} run voice_beats",
           "voice": f"Then run: {me} run prepare   and: {me} run list_takes vo",
           "record": f"Then run: {me} run prepare   and: {me} run list_takes {'vo' if config['voiceover'] else 'cam'}"}[mode])
