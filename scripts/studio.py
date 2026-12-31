#!/usr/bin/env python3
"""The studio's guide: it always knows the next step, so any agent can follow it. Plain Python 3.8+, no packages.

  studio.py next                      what to do now (a question for the user, or a command to run). Start every chat with this
  studio.py answer <id> "<answer>"    save the user's answer (option numbers, option names or free text), then print the next step
  studio.py change <id>               ask one question again
  studio.py summary                   everything chosen so far
  studio.py new-video "<title>"       start a video: it asks the style and what you need for this video
  studio.py open-video <edit folder>  continue an older video (asks its style again first)
  studio.py styles                    the built-in and custom styles
  studio.py style-done <slug>         check a custom style and make it selectable
  studio.py run <script> [args]       run any script of the skill or of the current video with the right tools on the path
  studio.py board [stop]              open or stop the storyboard page of the current video
"""
import ctypes, json, os, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import computer  # noqa: E402
from studio_config import POINTER, find_studio, is_studio, read_json, save_profile, skill_root, write_json  # noqa: E402

SKILL = skill_root()
WINDOWS = os.name == "nt"


def launcher():
    """How the agent can start this file again. On Windows the words have to work in PowerShell, cmd and Git Bash alike: a plain
    word first, then a quoted path with forward slashes. `python` there is often only a link to the Microsoft Store, so try it."""
    if not WINDOWS:
        return f'python3 "{Path(__file__).resolve()}"'
    me = f'"{Path(__file__).resolve().as_posix()}"'
    for word in ("python", "py"):
        exe = shutil.which(word)
        try:
            if exe and (os.path.normcase(exe) == os.path.normcase(sys.executable) or subprocess.run(
                    [exe, "-c", "import sys; sys.exit(sys.version_info < (3, 8))"], stdin=subprocess.DEVNULL, capture_output=True, timeout=20).returncode == 0):
                return f"{word} {me}"
        except (OSError, subprocess.TimeoutExpired):
            pass
    if "MSYSTEM" in os.environ:  # Git Bash
        return f'"{Path(sys.executable).as_posix()}" {me}'
    short = ctypes.create_unicode_buffer(1024)  # Python was just installed and this window doesn't know it yet: its path, without spaces
    ctypes.windll.kernel32.GetShortPathNameW(sys.executable, short, 1024)
    exe = short.value or sys.executable
    return f'{exe} {me}' if " " not in exe else f'& "{exe}" {me}'  # (& is PowerShell's way to start a quoted path)


ME = launcher()
LANGUAGES = {"english": "en", "hindi": "hi", "hinglish": "hi", "spanish": "es", "french": "fr", "german": "de", "italian": "it", "portuguese": "pt",
             "arabic": "ar", "russian": "ru", "japanese": "ja", "korean": "ko", "chinese": "zh", "mandarin": "zh", "dutch": "nl", "polish": "pl",
             "turkish": "tr", "swedish": "sv", "danish": "da", "norwegian": "no", "finnish": "fi", "greek": "el", "hebrew": "he", "malay": "ms",
             "swahili": "sw", "urdu": "ur", "bengali": "bn", "tamil": "ta", "telugu": "te", "marathi": "mr", "gujarati": "gu", "punjabi": "pa",
             "kannada": "kn", "malayalam": "ml", "indonesian": "id", "vietnamese": "vi", "thai": "th", "ukrainian": "uk", "persian": "fa", "farsi": "fa"}


# ---------------------------------------------------------------- state
class State:
    """Before the studio folder exists the answers live in the home pointer file, afterwards in <studio>/studio.json."""

    def __init__(self):
        self.studio = find_studio()
        if self.studio:
            self.cfg = read_json(self.studio / "studio.json", {}) or {}
        else:
            self.cfg = {"answers": (read_json(POINTER, {}) or {}).get("setup", {})}
        self.cfg.setdefault("answers", {})

    @property
    def a(self):
        return self.cfg["answers"]

    def save(self):
        if self.studio:
            derive(self.cfg)
            save_profile(self.studio, self.cfg)
            write_json(POINTER, {"studio": str(self.studio), "skill": str(SKILL)})
        else:
            write_json(POINTER, {"setup": self.a, "skill": str(SKILL)})

    def create(self, folder):
        self.studio = folder
        for name in ("Raw", "Exports", "References", "Brand Kit", "Styles", "Voices", "Approved Videos", "Tools"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        self.cfg = {"version": 1, "answers": self.a, "installed": False}


def derive(cfg):
    """The settings the scripts read, worked out from the answers."""
    a = cfg["answers"]
    cfg["modes"] = modes(a)
    code = language_code(a)
    cfg["whisperLanguage"] = code
    cfg["captionLang"] = {"latin": f"{code}-Latn", "english": "en", "none": "none"}.get(a.get("captions"), code)
    cfg.setdefault("loudness", -14)
    cfg["sfxVolume"] = {"full": .5, "light": .28, "none": 0}.get(a.get("sfx"), .5)
    brand = cfg.setdefault("brand", {})
    text = "" if str(a.get("brand", "none")).strip().lower() in ("none", "no") else str(a["brand"])
    handle = re.search(r"@[\w.]+", text)
    brand["handle"] = handle.group(0) if handle else ""
    name = re.sub(r"@[\w.]+", "", text).strip(" ,.;:-()|/&")
    brand["name"] = re.sub(r"\s*(,|\band\b|\bhandle\b|\bis\b)\s*$", "", name).strip() or brand["handle"].lstrip("@")
    logo = a.get("logo")
    brand["logo"] = None if logo in (None, "none") else logo
    if a.get("brandColor"):
        brand["color"] = a["brandColor"]


def modes(a):
    m = a.get("mode") or []
    m = m if isinstance(m, list) else [m]
    return ["voice", "record", "idea"] if "all" in m else [x for x in ("voice", "record", "idea") if x in m]


# ---------------------------------------------------------------- the computer, question 1
def settled(a):
    """The user's answer fits the computer this runs on. Nothing else is asked or installed before that."""
    return a.get("computer") is not None and a["computer"] == computer.value()


def origin(st):
    """The computer this studio was set up on, None when it isn't known yet."""
    tools = read_json(st.studio / "Tools" / "paths.json", {}) if st.studio else {}
    return st.a.get("computer") or {"windows": "windows", "macos": "mac", "linux": "linux"}.get((tools or {}).get("os"))


def ask_computer(st):
    if st.studio or len(st.a):
        print("Tell the user: \"One question first, then we go on where you stopped. Your answers are saved.\"\n")
    else:
        print("Tell the user: \"Let's set up your video studio. I ask a few short questions, one at a time, then I show you what I would install "
              "and why. Nothing is installed before you say yes.\"\n")
    ask(load_questions("setup")[0], "setup question 1 of about 20", "Ask it even if you can see which computer this is. Save the user's own words.")


def other_computer(said):
    now, choice = computer.mismatch(said)
    print(f"STEP: the computer\nTELL THE USER: \"{now} {choice}\"\nNothing was installed. Stop here and wait for the answer.")
    if computer.value():
        print(f"\nONLY if the user wants to use this computer, RUN: {ME} answer computer {computer.value()}")


def answer_computer(st, text):
    said = computer.understand(text)
    if said is None:
        raise SystemExit(f"{text!r} does not say clearly which computer it is, so nothing was saved. Ask again: \"Will a Windows computer or a Mac make your videos?\" "
                         "The studio needs a computer, it does not run on a phone, a tablet or a Chromebook.")
    if said != computer.value():
        if st.cfg.get("installed") and settled(st.a):
            return other_needs_setup()
        if settled(st.a):  # they changed their mind before the install
            st.a.pop("computer")
            st.save()
        return other_computer(said)
    if origin(st) not in (None, said):
        return moved(st)
    st.a["computer"] = said
    st.save()
    print("saved: computer\n")
    return show_next(st)


def other_needs_setup():
    print(f"This studio is set up on {computer.NAMES[computer.value()]}, and nothing was changed. Another computer needs its own setup, because the tools are different.\n"
          f"TELL THE USER: on the other computer, {computer.OPEN_THERE}. If they copy the studio folder there too and open the chat in it, their answers stay "
          "and only the tools are installed again.")


def settle(st):
    """Before every command. False: this computer has to be sorted out first, and what to do was printed."""
    was, now = origin(st), computer.value()
    if was is None:
        if st.cfg.get("installed") and now:  # finished before this question existed
            st.a["computer"] = now
            st.save()
        return True
    if was == now:
        if st.cfg.get("installed") and not st.a.get("computer"):
            st.a["computer"] = now
            st.save()
        return True
    if not st.studio:  # only answers so far: the question is simply asked again
        st.a.pop("computer", None)
        return True
    if now in ("windows", "mac"):
        moved(st)
    else:  # a Linux container or WSL often only looks at the user's folder: never take it over without a question
        other_computer(was)
    return False


def moved(st):
    """The studio folder came from the other kind of computer: keep the answers, find the files again, install the tools again."""
    cfg, a, was = st.cfg, st.a, origin(st)
    old = str(a.get("studioFolder") or "").replace("\\", "/").rstrip("/")

    def find(v):
        """The path on this computer, None when the file isn't here."""
        if not isinstance(v, str) or v == "none" or re.match(r"https?://", v):
            return v
        p = v.replace("\\", "/")
        f = st.studio / p[len(old):].lstrip("/") if old and p.lower().startswith(old.lower() + "/") else Path(v)
        return str(f) if f.exists() else None

    def refresh(d, keys):
        for k in keys:
            if d and k in d:
                new = [find(x) for x in d[k]] if isinstance(d[k], list) else find(d[k])
                if new is None or isinstance(new, list) and None in new:
                    d.pop(k)
                else:
                    d[k] = new
    refresh(a, ["logo"])
    refresh(cfg, ["current"])
    refresh(cfg.get("draft"), ["project", "source", "micFile", "voiceover", "assets", "track"])
    refresh(cfg.get("styleDraft"), ["references", "own"])
    if cfg.get("draft", {}).get("was") and not cfg["draft"].get("project"):
        cfg.pop("draft")  # it was about an older video that did not come along
    voice = cfg.get("voice") or {}
    if voice.get("engine") == "system" or voice.get("sample") and not find(voice["sample"]):
        cfg.pop("voice")  # the built-in voices are different here, or the recording is missing
    elif voice.get("sample"):
        voice["sample"] = find(voice["sample"])
    if a.get("voiceKind") == "clone" and not computer.can_clone():
        a.pop("voiceKind")
        cfg.pop("voice", None)
    a["computer"], a["studioFolder"] = computer.value(), str(st.studio)
    cfg["installed"] = False
    cfg.pop("installApproved", None)
    write_json(st.studio / "Tools" / "paths.json", {})  # the tool list of the other computer
    st.save()
    write_studio_files(st)
    print(f"TELL THE USER: \"This studio folder was set up on {computer.NAMES[was]}, now it is on {computer.NAMES[computer.value()]}. Your answers and videos are still here. "
          "The tools have to be installed again for this computer.\"\n")
    show_next(st)


def values(a, key):
    if key == "mode":
        return modes(a)
    v = a.get(key)
    return v if isinstance(v, list) else [v]


def applies(when, a):
    return all(set(want) & set(values(a, key)) for key, want in (when or {}).items())


# ---------------------------------------------------------------- asking and reading answers
def language_code(a):
    lang = str(a.get("language", "English")).strip().lower()
    return LANGUAGES.get(lang) or (lang if re.fullmatch(r"[a-z]{2}", lang) else next((c for n, c in LANGUAGES.items() if n in lang), "auto"))


def has_system_voice(a):
    """Windows and macOS only bring voices for some languages."""
    code = language_code(a)
    if "language" not in a or code == "auto" or computer.value() not in ("windows", "mac"):
        return True
    import local_voice
    try:
        return any(c.lower().replace("_", "-").split("-")[0] == code for _, c in local_voice.system_voices())
    except (SystemExit, OSError):
        return False


def options_of(q, a=None):
    """The options that work on this computer, and with the answers so far."""
    opts = [o for o in q.get("options", []) if o.get("only") in (None, computer.value())]
    if q["id"] == "voiceKind" and not computer.can_clone():
        opts = [o for o in opts if o["value"] != "clone"]
    if q["id"] == "voiceKind" and a and not has_system_voice(a):
        opts = [o for o in opts if o["value"] != "system"]
    return opts


def ask(q, step, extra="", options=None):
    options = options if options is not None else options_of(q)
    if q.get("type") in ("file", "files"):
        extra = f"HOW TO GIVE A FILE (tell the user): {computer.file_tip()}" + (f"\n{extra}" if extra else "")
    lines = [f"STEP: {step}", "ASK THE USER this one question, then stop and wait for the answer:", "", f"  {q['ask']}"]
    for i, o in enumerate(options, 1):
        lines.append(f"  {i}. {o['label']}" + (f": {o['note']}" if o.get("note") else ""))
    if q.get("multi"):
        lines.append("  (more than one is fine)")
    if q.get("why"):
        lines += ["", f"WHY (say it in one short sentence): {q['why']}"]
    if extra:
        lines += ["", extra]
    lines += ["", f'THEN RUN: {ME} answer {q["id"]} "<number, option or the user\'s words>"',
              "If the user already told you the answer earlier in this chat, save that instead of asking again."]
    print("\n".join(lines))


def paths_in(text):
    """Files and links in an answer: one per line, or separated by | or ;."""
    parts = [p.strip().strip("'\"") for p in re.split(r"[\n|;]+", text) if p.strip()]
    out = []
    for p in parts:
        if re.match(r"https?://", p):
            out.append(p)
            continue
        f = Path(p.replace("\\ ", " ") if not WINDOWS else p).expanduser()
        if not f.exists():
            raise SystemExit(f"not found: {p}\nAsk the user for the correct path. Separate several files with |")
        out.append(str(f.resolve()))
    return out


def choose(text, options):
    """One option from a number, its value or its label; None when it is free text."""
    t = text.strip().lower()
    if t.isdigit() and 1 <= int(t) <= len(options):
        return options[int(t) - 1]["value"]
    for o in options:
        if t in (str(o["value"]).lower(), o["label"].lower()):
            return o["value"]
    return None


def parse(q, text, options=None):
    options = options if options is not None else options_of(q)
    kind = q.get("type", "choice")
    text = text.strip()
    if not text:
        raise SystemExit("the answer is empty")
    if q.get("multi"):
        if re.fullmatch(r"\d( \d)+", text):  # PowerShell turns 1,3 without quotes into 1 3
            text = text.replace(" ", ",")
        found = [choose(p, options) for p in re.split(r"\s*(?:,|&|\band\b|\+)\s*", text) if p]
        if None in found:
            raise SystemExit(f"could not match {text!r}. Use the numbers, for example \"1,3\"")
        return list(dict.fromkeys(found))
    hit = choose(text, options)
    if kind == "choice":
        if hit is None:
            raise SystemExit(f"could not match {text!r} to an option. Use the number, 1 to {len(options)}")
        return hit
    if hit == "other":
        raise SystemExit("ask the user which one exactly, then save that")
    if hit is not None:
        return hit
    if kind == "color":
        m = re.search(r"#?([0-9a-fA-F]{6})\b", text)
        if not m:
            raise SystemExit("give a colour code such as #00A3A3 (find the code for the colour the user described and confirm it)")
        return "#" + m.group(1).upper()
    if kind == "file":
        if text.lower() in ("no", "none", "nope", "skip") and any(o["value"] == "none" for o in options):
            return "none"
        return paths_in(text)[0]
    if kind == "files":
        return "none" if text.lower() in ("no", "none", "nothing") else paths_in(text)
    if kind == "folder":
        return str(Path(text.strip("'\"")).expanduser())
    return text


def load_questions(name):
    return read_json(SKILL / "interview" / f"{name}.json")["questions"]


# ---------------------------------------------------------------- styles
def styles(studio):
    built = [dict(s, custom=False, skin=s["id"], guide=str(SKILL / "styles" / s["file"])) for s in read_json(SKILL / "styles" / "styles.json")["styles"]]
    own = []
    for f in sorted((studio / "Styles").glob("*/style.json")) if studio else []:
        s = read_json(f, {}) or {}
        if s.get("ready"):
            own.append({"id": f.parent.name, "name": s["name"], "look": s.get("look", "your own style"), "best": "your brand", "custom": True,
                        "skin": s["skin"], "guide": str(f.parent / "style.md")})
    return built + own


def style_options(st):
    favourite = st.cfg.get("style", {}).get("default")
    opts = [{"value": s["id"], "label": s["name"] + (" (your usual style)" if s["id"] == favourite else ""), "note": f"{s['look']} Best for {s['best']}."} for s in styles(st.studio)]
    return opts + [{"value": "own", "label": "Create my own style", "note": "Send a reel you like, as a link or a file. I study it and build your style from it."}]


def ask_style(st, q, step):
    board = SKILL / "styles" / "previews" / "style-board.jpg"
    ask(q, step, options=style_options(st), extra=f"SHOW THE USER this picture of the six styles (send it or open it): {board}\n"
        f"If they want to see one move: {board.parent}, files 01.mp4 to 06.mp4. The colours there are an example, theirs will be used.\n"
        "Offer every numbered option. If the user sends a reel as an example, that means \"Create my own style\".")


# ---------------------------------------------------------------- the steps
def taken(folder):
    """The folder holds files of another program, or of an older studio, that the setup would write over."""
    return any((folder / f).exists() for f in ("studio.json", "Tools/paths.json"))


def suggested_folder():
    first, n = usual_folder(), 1
    folder = first
    while taken(folder):
        n += 1
        folder = first.with_name(f"{first.name} {n}")
    return folder


def usual_folder():
    home = Path.home()
    if not WINDOWS:
        return home / "Documents" / "AI Reel Studio"
    # Documents is usually synced by OneDrive on Windows, so the studio goes beside it.
    return home / "AI Reel Studio" if not folder_problem(home / "AI Reel Studio") else Path(home.anchor) / "AI Reel Studio"


def folder_problem(folder):
    """Windows only: what would break in this folder, or None. The video tools can't read every path."""
    if not WINDOWS:
        return None
    if not str(folder).isascii():
        return "the path has letters that some video tools for Windows can't open (use only A to Z, numbers and spaces; video titles may have any letters)"
    if len(str(folder)) > 70:
        return "the path is too long, and Windows stops at 260 letters including everything inside (use at most 70)"
    if str(folder).startswith("\\\\"):
        return "it is a network folder, which is too slow and unreliable for video"
    clouds = [os.environ[k] for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial") if os.environ.get(k)]
    if any(os.path.normcase(str(folder)).startswith(os.path.normcase(c)) for c in clouds) or re.search(r"[\\/](OneDrive|Dropbox|Google Drive|iCloudDrive)", str(folder), re.I):
        return "it is inside a cloud-synced folder, which would upload several GB of tools and lock files while a video renders"
    return None


def setup_questions(st):
    return [q for q in load_questions("setup") if applies(q.get("when"), st.a)]


def show_next(st):
    cfg, a = st.cfg, st.a
    if not settled(a):
        return ask_computer(st)
    asked = setup_questions(st)
    for i, q in enumerate(asked, 1):
        if q["id"] not in a:
            total = len(asked) if "mode" in a else "about 20"
            extra = ""
            if q["id"] == "studioFolder":
                extra = f"SUGGEST: {suggested_folder()}"
            return ask(q, f"setup question {i} of {total}", extra, options_of(q, a))
    if not cfg.get("installed"):
        import install_tools
        stop, slow = install_tools.advice(st.studio, cfg)
        if stop:
            print("STEP: this computer is not ready yet\nTELL THE USER, nothing was installed:\n- " + "\n- ".join(stop) +
                  f"\n\nWhen it is fixed, RUN: {ME} next      (less to install: {ME} change mode)")
            return None
        if cfg.get("installApproved"):
            print(f"STEP: install\nRUN (10 to 30 minutes, in the background if you can; safe to run again): {ME} run install_tools install\nThen run: {ME} next")
            return None
        print("STEP: the last setup question, the install plan\nSHOW THE USER this whole table: every tool, what it does and how it helps them.\n")
        if slow:
            print("TELL THE USER FIRST:\n- " + "\n- ".join(slow) + "\n")
        install_tools.plan(st.studio, cfg)
        print(f"\nTELL THE USER: \"{computer.permission_tip()}\"" if computer.permission_tip() else "")
        print("\nASK THE USER: \"Everything is free and runs on your own computer. Shall I install these now?\"\nWait for a clear yes.\n"
              f'THEN RUN: {ME} answer install yes      (or: answer install no)')
        return None
    if "idea" in cfg.get("modes", []) and not cfg.get("voice", {}).get("voice"):
        return voice_step(st)
    if not cfg.get("brand", {}).get("color"):
        print(f"STEP: brand colour\nRUN: {ME} run brand_colors \"{cfg['brand']['logo']}\"\nSHOW THE USER the swatch picture it makes. "
              f"ASK which colour to use for all motion graphics (recommend the first one).\nTHEN RUN: {ME} answer brandColor \"#RRGGBB\"")
        return None
    if cfg.get("styleDraft") is not None:
        return own_style_step(st)
    if not cfg.get("style", {}).get("default"):
        return ask_style(st, {"id": "style", "ask": "Do you want your videos to look like one of these six styles, or do you want to create your own style?",
                              "why": "This becomes your usual style. I still ask before every video."}, "your style")
    if cfg.get("draft"):
        return video_step(st)
    current = cfg.get("current")
    print("STEP: ready\nThe studio is set up. " + (f"The last video was: {current}\n" if current else "\n") +
          "In every new chat, before any editing, the style has to be asked again. Both commands below do that.\n"
          f"New video: ask what it is about, then run: {ME} new-video \"<short title>\"\n" +
          (f"Continue the last video: {ME} open-video \"{current}\"\n" if current else "") +
          f"Change a setup answer: {ME} change <question id>   All answers: {ME} summary")
    return None


def voice_step(st):
    kind = st.a.get("voiceKind")
    lang = st.cfg["whisperLanguage"]
    if kind == "clone":
        print("STEP: your voice\nASK THE USER: \"Please record about 30 seconds of yourself talking naturally in a quiet room and give me the file. "
              "Is this your own voice?\"\n" + f"HOW TO GIVE A FILE (tell the user): {computer.file_tip()}\nOnly continue when the user confirms that it is their own voice (or that the speaker agreed).\n"
              f"THEN RUN: {ME} run voices clone \"<file>\" --mine --language {lang}\nPlay the test file to the user. If they don't like it: a cleaner recording, or "
              f"{ME} change voiceKind")
    else:
        engine = " --engine system" if kind == "system" else ""
        print(f"STEP: choose the voice\nRUN: {ME} run voices {'list' if engine else 'sample'} --language {lang}{engine}\n"
              "It speaks one line in several voices. SHOW THE USER the page or the files it prints, and ASK which number they like.\n"
              f"THEN RUN: {ME} run voices choose \"<voice name>\"{engine} --language {lang}")
    print(f"Then run: {ME} next")


def own_style_step(st):
    d = st.cfg["styleDraft"]
    for i, q in enumerate(load_questions("style"), 1):
        if q["id"] not in d:
            return ask(q, f"your own style, question {i} of 5")
    slug = d["slug"]
    folder = st.studio / "Styles" / slug
    refs = d["references"] if isinstance(d["references"], list) else [d["references"]]
    if not (folder / "style.md").exists():
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SKILL / "styles" / "style-template.md", folder / "style.md")
        write_json(folder / "style.json", {"name": d["name"], "skin": "", "look": "", "ready": False})
    print(f"STEP: study the references and write the style\nREAD FIRST: {SKILL / 'references' / 'reference-study.md'}\n")
    for i, r in enumerate(refs, 1):
        print(f"RUN: {ME} run study_reference \"{r}\" --style {slug} --name ref-{i}")
    print(f"\nThen LOOK at every picture it lists, fill in {folder / 'style.md'} and {folder / 'style.json'}, "
          "and tell the user: what you saw, which music and effects would make it better, where to download them, and that the video works without them too.\n"
          f"They like: {d['love']}\nThey do not want: {d['change']}\nTheir own files: {d['own']}\n\nTHEN RUN: {ME} style-done {slug}")
    return None


def video_step(st):
    d, cfg = st.cfg["draft"], st.cfg
    context = {**st.a, **d}
    if "mode" not in d and len(cfg["modes"]) == 1 and not d.get("project"):
        d["mode"] = context["mode"] = cfg["modes"][0]
        st.save()
    qs = [q for q in load_questions("video") if q["id"] == "style" or not d.get("project")]
    for q in qs:
        if q["id"] in d or not applies({k: v for k, v in q.get("when", {}).items()}, context):
            continue
        if q["id"] == "mode":
            opts = [o for o in q["options"] if o["value"] in cfg["modes"]]
            return ask(q, f"new video \"{d['title']}\"", options=opts)
        if q["id"] == "style":
            q = dict(q, ask=f"Before I edit \"{d['title']}\": which style should this video have?")
            if d.get("was"):
                q["ask"] = f"\"{d['title']}\" was in the style {d['was']}. Keep it, or use another one?"
            return ask_style(st, q, "style of this video")
        return ask(q, f"new video \"{d['title']}\"")
    sys.path.insert(0, str(SKILL / "scripts"))
    import new_project
    edit = new_project.open_project(st.studio, cfg, d) if d.get("project") else new_project.create(st.studio, cfg, d)
    cfg["current"] = str(edit)
    cfg.pop("draft")
    st.save()
    new_project.next_steps(edit, ME)
    return None


# ---------------------------------------------------------------- commands
def answer(st, qid, text):
    cfg, a = st.cfg, st.a
    draft = cfg.get("draft")
    if qid == "computer":
        return answer_computer(st, text)
    if not settled(a):
        print(f"NOT saved yet: {qid}. The computer comes first.\n")
        return ask_computer(st)
    if qid == "install":
        if text.strip().lower() in ("yes", "y", "ok", "1"):
            cfg["installApproved"] = True
            st.save()
            return show_next(st)
        cfg.pop("installApproved", None)
        st.save()
        print("Nothing was installed. I ask again in the next chat. Ask what the user would like to leave out or change. Voice kinds and modes can be changed with: "
              f"{ME} change voiceKind   or   {ME} change mode")
        return None
    if cfg.get("styleDraft") is not None and qid in ("name", "references", "love", "change", "own"):
        q = next(x for x in load_questions("style") if x["id"] == qid)
        value = parse(q, text)
        if qid == "name":
            slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "my-style"
            base, n = slug, 2
            while (st.studio / "Styles" / slug).exists():
                slug, n = f"{base}-{n}", n + 1
            cfg["styleDraft"]["slug"] = slug
        cfg["styleDraft"][qid] = value
    elif qid == "style":
        value = parse({"type": "choice"}, text, style_options(st))
        if value == "own":
            cfg["styleDraft"] = {}
        elif draft is not None:
            draft["style"] = value
        else:
            cfg.setdefault("style", {})["default"] = value
    elif draft is not None and qid in [q["id"] for q in load_questions("video")]:
        q = next(x for x in load_questions("video") if x["id"] == qid)
        opts = [o for o in q["options"] if o["value"] in cfg["modes"]] if qid == "mode" else None
        draft[qid] = parse(q, text, opts)
    else:
        q = next((x for x in load_questions("setup") if x["id"] == qid), None)
        if q is None:
            raise SystemExit(f"no question called {qid!r} here. Run: {ME} next")
        value = parse(q, text, options_of(q, a))
        if qid == "logo" and value != "none" and Path(value).suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".svg"):
            raise SystemExit("the logo should be a PNG, JPG, WEBP or SVG picture. Ask the user for one of those")
        if qid == "studioFolder":
            folder = Path(value).expanduser().resolve()
            if is_studio(folder):
                raise SystemExit(f"there is already a studio in {folder}. Ask for another folder, or go there and run next")
            if taken(folder):
                raise SystemExit(f"{folder} already belongs to another program or an older studio, and nothing in it was changed.\nTell the user and offer this one instead: {suggested_folder()}")
            if SKILL == folder or SKILL in folder.parents:
                raise SystemExit("the studio folder must be outside the skill folder")
            problem = folder_problem(folder)
            if problem:
                raise SystemExit(f"this folder will not work well: {problem}.\nTell the user why and offer this one instead: {suggested_folder()}")
            import install_tools
            need, free = install_tools.need_gb(None, {"answers": a, "modes": modes(a)}), computer.free_gb(folder)
            if free < need:
                raise SystemExit(f"only {free:.1f} GB free there, about {need:.1f} GB needed. Ask the user for a folder on a drive with more space, or to free some space")
            a[qid] = str(folder)
            st.create(folder)
        else:
            a[qid] = value
        if qid == "language" and a.get("voiceKind") == "system" and not has_system_voice(a):
            a.pop("voiceKind")
            print(f"TELL THE USER: \"This computer has no built-in voice for {value}, so please choose another kind of voice.\"\n")
        if qid == "logo" and value != "none" and not str(value).startswith("http"):
            a.pop("brandColor", None)
            cfg.get("brand", {}).pop("color", None)
    if st.studio and st.a.get("logo") not in (None, "none"):  # keep a copy of the logo with the studio
        src = Path(st.a["logo"])
        kept = st.studio / "Brand Kit" / f"logo{src.suffix.lower()}"
        if src.exists() and src.resolve() != kept.resolve():
            shutil.copy2(src, kept)
            st.a["logo"] = str(kept)
    st.save()
    if st.studio:
        write_studio_files(st)
    print(f"saved: {qid}\n")
    return show_next(st)


def write_studio_files(st):
    """What an agent sees when a new chat is opened on the studio folder itself."""
    text = f"""# Video studio

This folder belongs to the AI Reel Studio skill in `{SKILL}`.

Before doing anything here:
1. Read `{SKILL / 'SKILL.md'}` and follow it.
2. Run `{ME} next` and do what it prints.
3. Ask the user for the style before editing any video, in every new chat, even when it was chosen before.

Never change or delete the user's files in `Raw/` or `References/`. Every export gets a new version number.
"""
    for name in ("AGENTS.md", "CLAUDE.md"):
        f = st.studio / name
        old = f.read_text(encoding="utf8", errors="replace") if f.exists() else ""
        if not f.exists() or old.startswith("# Video studio\n") and "This folder belongs to the AI Reel Studio skill in" in old:
            f.write_text(text, encoding="utf8")


def tool_env(studio):
    tools = studio / "Tools"
    env = {**os.environ, "REEL_STUDIO": str(studio), "PYTHONUTF8": "1", "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1",
           "HF_HOME": str(tools / "models" / "huggingface"), "HF_HUB_DISABLE_TELEMETRY": "1"}
    paths = read_json(tools / "paths.json", {}) or {}
    extra = [tools / "bin"] + [Path(paths[k]).parent for k in ("ffmpeg", "node") if paths.get(k)]
    env["PATH"] = os.pathsep.join([str(p) for p in extra] + [env.get("PATH", "")])
    return env, paths


def join_lists(args):
    """PowerShell passes --only beat-01,beat-02 without quotes on as two words. Put such lists together again."""
    out, open_list = [], False
    for x in args:
        if open_list and not x.startswith("-") and x not in ("preview", "final"):
            out[-1] += ("" if out[-1].endswith(",") or x.startswith(",") else ",") + x
            continue
        if out and out[-1] in ("--only", "--voices", "--with", "--crop", "--hide"):
            open_list = True
        elif x.startswith("-"):
            open_list = False
        out.append(x)
    return out


def run_script(st, name, args):
    stem = re.sub(r"\.(py|cjs)$", "", Path(name).name)
    args = join_lists(args) if WINDOWS else args
    if stem == "install_tools":
        return subprocess.call([sys.executable, str(SKILL / "scripts" / "install_tools.py"), *args], stdin=subprocess.DEVNULL)
    if not st.studio:
        raise SystemExit(f"finish the setup first: {ME} next")
    env, paths = tool_env(st.studio)
    if not paths.get("python"):
        raise SystemExit(f"the tools are not installed yet: {ME} next")
    edit = Path(st.cfg["current"]) if st.cfg.get("current") else None
    if "--in" in args:
        i = args.index("--in")
        edit, args = Path(args[i + 1]).resolve(), args[:i] + args[i + 2:]
    if edit and st.cfg.get("draft") and "--in" not in sys.argv and not (SKILL / "scripts" / (stem + ".py")).exists():
        raise SystemExit(f"the questions for the new video \"{st.cfg['draft']['title']}\" are not finished, so nothing was run. Run: {ME} next")
    folders = ([(edit / "scripts", edit)] if edit else []) + [(SKILL / "scripts", None)]
    for folder, cwd in folders:
        for ext, exe in ((".py", [paths.get("python") or sys.executable, "-X", "utf8"]), (".cjs", [paths.get("node") or "node"])):
            f = folder / (stem + ext)
            if f.exists():
                return subprocess.call([*exe, str(f), *args], cwd=str(cwd) if cwd else None, env=env, stdin=subprocess.DEVNULL)
    raise SystemExit(f"no script called {stem}" + ("" if edit else " (no video is open yet)"))


def board(st, stop):
    edit = Path(st.cfg.get("current") or "")
    if not st.cfg.get("current"):
        raise SystemExit("no video is open")
    pidfile, config = edit / "analysis" / "board.pid", read_json(edit / "project.json")
    url = f"http://127.0.0.1:{config['port']}"

    def alive():
        try:
            return json.loads(urllib.request.urlopen(url + "/api/storyboard", timeout=2).read()).get("title") == read_json(edit / "storyboard.json")["title"]
        except (OSError, ValueError):
            return False
    if stop:
        if pidfile.exists() and alive():
            try:
                os.kill(int(pidfile.read_text()), 15)
            except (OSError, ValueError):
                pass  # it was started another way or has just ended
        if pidfile.exists():
            pidfile.unlink()
        print("storyboard page stopped")
        return
    if not alive():
        sys.path.insert(0, str(SKILL / "scripts"))
        import new_project
        if not new_project.port_is_free(config["port"]):  # another program took it, or Windows reserved it since
            config["port"] = new_project.free_port(st.studio)
            url = f"http://127.0.0.1:{config['port']}"
            write_json(edit / "project.json", config)
        env, paths = tool_env(st.studio)

        def start(flags):
            with open(edit / "analysis" / "board.log", "ab") as log:
                return subprocess.Popen([paths.get("node") or "node", str(edit / "storyboard" / "server.cjs")], cwd=str(edit), env=env, stdout=log, stderr=log,
                                        stdin=subprocess.DEVNULL, **flags)
        if WINDOWS:  # no window, own group, and outside the agent's job, which would end the page together with this command
            try:
                p = start({"creationflags": 0x08000000 | 0x00000200 | 0x01000000})
            except OSError:  # the job doesn't let it out
                p = start({"creationflags": 0x08000000 | 0x00000200})
        else:
            p = start({"start_new_session": True})
        pidfile.write_text(str(p.pid))
        for _ in range(40):
            if alive():
                break
            time.sleep(.15)
        else:
            raise SystemExit("the storyboard page did not start:\n" + (edit / "analysis" / "board.log").read_text(errors="replace")[-600:])
    print(f"storyboard page: {url}")


def style_done(st, slug):
    folder = st.studio / "Styles" / slug
    meta, guide = read_json(folder / "style.json", {}) or {}, (folder / "style.md")
    text = guide.read_text(encoding="utf8") if guide.exists() else ""
    problems = []
    if not re.fullmatch(r"0[1-6]", str(meta.get("skin", ""))):
        problems.append('style.json "skin" must be the closest built-in look, "01" to "06" (its caption, card and label shapes are the base)')
    if len(str(meta.get("look", ""))) < 20:
        problems.append('style.json "look" needs one sentence that describes the style')
    left = re.findall(r"\{\{[^}]*\}\}", text)
    if left or not text:
        problems.append(f"style.md still has {len(left) or 'all'} unfilled parts: " + ", ".join(left[:4]))
    if problems:
        raise SystemExit("not ready yet:\n- " + "\n- ".join(problems))
    meta["ready"] = True
    write_json(folder / "style.json", meta)
    st.cfg.pop("styleDraft", None)
    if st.cfg.get("draft") is not None:
        st.cfg["draft"]["style"] = slug
    st.cfg.setdefault("style", {}).setdefault("default", slug)
    st.save()
    print(f"the style \"{meta['name']}\" is ready and is number {[s['id'] for s in styles(st.studio)].index(slug) + 1} in the list\n")
    show_next(st)


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8")
    if WINDOWS:
        ctypes.windll.kernel32.SetErrorMode(0x8003)  # a missing DLL gives an error to read, not a window that waits for a click
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, args, st = sys.argv[1], sys.argv[2:], State()
    if (cmd, args[:1]) != ("answer", ["computer"]) and not settle(st):
        return 0
    if cmd == "next":
        show_next(st)
    elif cmd == "answer" and len(args) >= 2:
        answer(st, args[0], " ".join(args[1:]))
    elif cmd == "change" and args:
        qid = args[0]
        if qid == "computer" and st.cfg.get("installed"):
            return other_needs_setup() or 0
        if qid == "style":
            st.cfg.get("style", {}).pop("default", None)
        elif qid not in [q["id"] for q in load_questions("setup")] or qid == "studioFolder":
            raise SystemExit("can change: " + ", ".join(q["id"] for q in load_questions("setup") if q["id"] != "studioFolder") + ", style")
        st.a.pop(qid, None)
        if qid in ("brandColor", "logo"):
            st.cfg.get("brand", {}).pop("color", None)
            if qid == "brandColor" and st.a.get("logo") not in (None, "none"):
                st.save()
                return show_next(st) or 0
        if qid in ("voiceKind", "language"):
            st.cfg.pop("voice", None)
        if qid in ("mode", "voiceKind"):  # other tools may be needed now
            st.cfg["installed"] = False
            st.cfg.pop("installApproved", None)
        st.save()
        show_next(st)
    elif cmd == "summary":
        for q in setup_questions(st):
            v = st.a.get(q["id"], "(not answered)")
            print(f"{q['id']:15} {', '.join(v) if isinstance(v, list) else v}")
        for k in ("installed", "voice", "brand", "style", "current"):
            if k in st.cfg:
                print(f"{k:15} {st.cfg[k]}")
    elif cmd == "styles":
        for i, s in enumerate(styles(st.studio), 1):
            print(f"{i}. {s['name']}: {s['look']}\n   guide: {s['guide']}")
    elif cmd == "style-done" and args:
        style_done(st, args[0])
    elif cmd in ("new-video", "open-video") and args:
        if not st.studio or not st.cfg.get("installed"):
            raise SystemExit(f"finish the setup first: {ME} next")
        if cmd == "new-video":
            st.cfg["draft"] = {"title": " ".join(args)}
        else:
            edit = Path(args[0]).expanduser().resolve()
            project = read_json(edit / "project.json")
            if not isinstance(project, dict) or not {"title", "skill", "styleName", "mode"} <= set(project):
                raise SystemExit(f"{edit} is not an edit folder of this studio, so nothing was changed")
            st.cfg["draft"] = {"title": project["title"], "project": str(edit), "was": project.get("styleName")}
        st.save()
        show_next(st)
    elif cmd == "run" and args:
        return run_script(st, args[0], args[1:])
    elif cmd == "board":
        board(st, "stop" in args)
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
