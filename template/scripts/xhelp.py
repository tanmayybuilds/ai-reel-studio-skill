"""Shared storyboard helpers for every style, so a video's build_storyboard.py is only its beats.

    from xhelp import S, at, end, words
    S.beat("beat-01", [overlays...], "what the picture does")                  camera beat when there is a camera, else the style's backdrop
    S.beat("beat-02", [...], "note", base=S.world("beat-02", {...}))           a 3D world (references/worlds.md), then run render_world.py
    S.beat("beat-03", [...], "note", base=S.clip("rec.mp4"))  · S.picture("page.png")  · S.backdrop()
  Overlays, in the current style's look:
    *S.cap(i, ["key", "words"])                     captions covering every spoken word
    S.card(i, "page.png", marks=[...])              a real screenshot
    S.lab(i, "text", x, y, at(i, "word"))           a label            S.term(i, lines)    a terminal
    S.chips(i, items, y)  S.dev(i, src, ...)        style 04           S.mascot(i, "point")  S.icard(...)  S.connect(...)   style 01
    S.line(i, "browser", x, y, w, at_)  S.hero(i)   style 05           S.endcard(i, at_, "line")            every style
    S.save()                                        writes storyboard.json and worlds.json
at(i, "word") is the time that word is spoken: every graphic hangs on one. Names, numbers and screens must be real.
"""
import json

from project import CONFIG, EDIT, style_id
from words import at, chunks, end, words

ASSETS = EDIT / "storyboard" / "assets"
HOLD = 2.0
POSES = ("point", "facepalm", "shrug", "wow", "think", "thumbs", "laptop")
CAP = {"01": dict(y=190, size=3), "02": dict(y=1290, size=3), "03": dict(y=1270, size=3), "05": dict(y=205, size=3), "06": dict(y=1300, size=2)}
CAP_CAMERA_Y = 1350  # under a talking head's chin, clear of the app's own caption area
LABEL = {"01": "tag", "02": "sign", "03": "callout", "05": "bubble", "06": "tag"}
WORLD = {"set": "city street office factory stage space moon studio", "camera": "push-in pull-back orbit crane-up crane-down low-hero track fly-in hold",
         "model": "tower server tree cloud lamp car suitcase laptop phone screen sign rocket globe chart coins bulb desk chair door trophy gear flag crate clock shape",
         "anim": "pop drop grow slide", "pose": "stand point wave cheer shrug think sit walk carry", "item": "cap crown helmet tie glasses case phone",
         "mood": "happy sad wow", "event": "coins confetti smoke shake"}
SHOWN = {"icard": "Card", "xlabel": "Label", "mascot": "Character", "xline": "Drawing", "xconnect": "Connecting lines", "s4chips": "Tags", "device": "Screen", "xcard": "Screenshot",
         "endcard": "End card", "s4term": "Terminal", "s4gauge": "Gauge", "s4cta": "Comment call"}
QUIET = {"s4cap", "xcap", "cap", "s4tag"}  # captions and furniture, not listed as motion graphics on the dashboard


class Board:
    def __init__(self):
        self.board = json.loads((EDIT / "storyboard.json").read_text(encoding="utf8"))
        self.B = {b["id"]: b for b in self.board["beats"]}
        self.style = style_id()
        self.st = "s" + self.style[1]
        self.tags = None  # style 04: one short label per beat, e.g. ["PROBLEM", "TOOL", ...]
        self.worlds = {}

    # ---- beats and what is behind them ----
    def beat(self, i, overlays, note, base=None, files=(), camera=None):
        beat = self.B[i]
        filmed = bool(CONFIG.get("source")) and base is None
        n = list(self.B).index(i) + 1
        head = [{"type": "s4tag", "in": 0, "out": end(i) + HOLD, "num": n, "label": self.tags[n - 1]}] if self.style == "04" and self.tags else []
        for o in overlays:
            if o.pop("autoY", None) and filmed:
                o["y"] = CAP_CAMERA_Y
            if filmed and o["type"] in ("xcap", "s4cap"):
                o["filmed"] = True  # keywords get a brand box: plain coloured text is lost on real footage
        beat.pop("base", None)
        if filmed:
            beat["camera"] = camera or [[0, 1.0, 0], [beat["duration"], 1.06, 0]]
        else:
            beat["base"] = base or self.backdrop()
        beat.update(noBlur=True, overlays=[*head, *overlays], cameraNote=note, graphics=[self.describe(i, o) for o in overlays if o["type"] not in QUIET],
                    assets=[{"label": f, "file": f"assets/{f}"} for f in files])

    def describe(self, i, o):
        """[trigger word, what appears] for the dashboard."""
        t = o.get("at", o.get("in", 0)) or 0
        spoken = words(i)
        near = min(spoken, key=lambda w: abs(w[1] - t))[0] if spoken else ""
        text = o.get("text") or o.get("title") or o.get("line") or o.get("label") or o.get("pose") or o.get("art") or ""
        name = SHOWN.get(o["type"], o["type"])
        return [near, f"{name}{': ' + str(text).replace('|', ' ') if text else ''}"]

    def backdrop(self):
        return {"kind": "backdrop"}

    def world(self, i, spec):
        """A 3D scene for this beat. Run render_world.py after build_storyboard.py."""
        spec = dict(spec)
        if isinstance(spec.get("camera"), dict):
            spec["camera"] = spec["camera"].get("move", "push-in")
        checks = [("set", [spec.get("set", "studio")]), ("camera", [spec["camera"]] if isinstance(spec.get("camera"), str) else [])]
        checks += [("model", [p.get("model", "shape") for p in spec.get("props", [])]), ("anim", [p["anim"] for p in spec.get("props", []) if "anim" in p]),
                   ("pose", [p.get("pose", "stand") for p in spec.get("people", [])]), ("item", [p["item"] for p in spec.get("people", []) if p.get("item")]),
                   ("mood", [p.get("mood", "happy") for p in spec.get("people", [])]), ("event", [e.get("type") for e in spec.get("events", [])])]
        for name, used in checks:
            for v in used:
                if v not in WORLD[name].split():
                    raise SystemExit(f"{i}: there is no 3D {name} '{v}'. Use one of: {WORLD[name]}")
        self.worlds[i] = {**spec, "duration": self.B[i]["duration"]}
        return {"kind": "clip", "src": f"world-{i}.mp4", "layout": "full", "y": 0, "h": 1920, "from": 0}

    def clip(self, src, layout="full", **o):
        return {"kind": "clip", "src": src, "layout": layout, **({"y": 0, "h": 1920} if layout == "full" else {}), "from": 0, **o}

    def picture(self, src, layout="full", **o):
        return {"kind": "image", "src": src, "layout": layout, **({"y": 0, "h": 1920} if layout == "full" else {}), **o}

    # ---- overlays every style has ----
    def cap(self, i, keys=(), **o):
        if CONFIG.get("captions") == "none":
            return []
        fixed = "y" in o
        if self.style == "04":
            caps = chunks(i, keys, **o)
        else:
            caps = chunks(i, keys, type="xcap", style=self.st, **{**CAP[self.style], **o})
        return caps if fixed else [{**c, "autoY": True} for c in caps]

    def term(self, i, lines, y=980, x=70, w=940, title="terminal", **o):
        t = {"type": "s4term", "in": o.pop("in", 0), "out": end(i) + HOLD, "x": x, "y": y, "w": w, "title": title, "lines": lines, **o}
        if self.style != "04":
            t["skin"] = self.st
        return t

    def card(self, i, src, y=360, h=560, x=130, w=820, title=None, marks=(), **o):
        if self.style == "04":
            return self.dev(i, src, y=y, h=h, title=title, marks=marks, **o)
        return {"type": "xcard", "in": o.pop("in", 0), "out": end(i) + HOLD, "style": self.st, "src": f"assets/{src}", "x": x, "y": y,
                "w": w, "h": h, "title": title, "marks": list(marks), "t0": self.B[i]["start"], **o}

    def lab(self, i, text, x, y, at_, kind=None, **o):
        if self.style == "04":
            return {"type": "s4chips", "in": max(0, at_ - .05), "out": end(i) + HOLD, "y": y, "x": x, "at": at_, "text": text,
                    "items": [{"text": text.replace("|", " "), "at": at_, **{k: v for k, v in o.items() if k in ("sub", "icon", "hot", "tone", "strikeAt")}}]}
        return {"type": "xlabel", "in": max(0, at_ - .05), "out": end(i) + HOLD, "style": self.st, "kind": kind or LABEL[self.style],
                "text": text, "x": x, "y": y, "at": at_, **o}

    def chips(self, i, items, y, **o):
        first = min(it["at"] for it in items)
        return {"type": "s4chips", "in": max(0, first - .05), "out": end(i) + HOLD, "y": y, "items": items, "at": first, "text": ", ".join(it["text"] for it in items), **o}

    def endcard(self, i, at_, line="", **o):
        """The logo (or brand name), one line, and the handle. Use it on the last beat."""
        return {"type": "endcard", "in": max(0, at_ - .05), "out": end(i) + HOLD, "at": at_, "line": line, "light": self.style == "01", **o}

    # ---- style 04 ----
    def dev(self, i, src, y=300, h=644, title=None, marks=(), kind="dash", **o):
        return {"type": "device", "kind": kind, "src": f"assets/{src}", "title": title, "in": o.pop("in", 0), "out": end(i) + HOLD,
                "t0": self.B[i]["start"], "x": o.pop("x", 70), "y": y, "w": o.pop("w", 940), "h": h, "rx": o.pop("rx", 7),
                "ry": o.pop("ry", -8), "marks": list(marks), **o}

    # ---- style 01 ----
    def mascot(self, i, pose, x=250, y=860, w=580, h=640, at_=0.0):
        """Poses: point, facepalm, shrug, wow, think, thumbs, laptop. Your own art wins: storyboard/assets/mascot-<pose>.png."""
        if pose not in POSES:
            raise SystemExit(f"{i}: no mascot pose '{pose}'. Use one of {', '.join(POSES)}")
        o = {"type": "mascot", "in": at_, "out": end(i) + HOLD, "pose": pose, "x": x, "y": y, "w": w, "h": h, "at": at_, "t0": self.B[i]["start"]}
        if (ASSETS / f"mascot-{pose}.png").exists():
            o["src"] = f"assets/mascot-{pose}.png"
        return o

    def icard(self, i, icon, label, x, y, at_, **o):
        return {"type": "icard", "in": max(0, at_ - .05), "out": end(i) + HOLD, "icon": icon, "label": label, "x": x, "y": y, "at": at_, **o}

    def connect(self, i, lines):
        return {"type": "xconnect", "in": 0, "out": end(i) + HOLD, "lines": lines}

    # ---- style 05 ----
    def line(self, i, art, x, y, w, at_, **o):
        return {"type": "xline", "in": max(0, at_ - .05), "out": end(i) + HOLD, "art": art, "x": x, "y": y, "w": w, "at": at_, **o}

    def hero(self, i, at_=0.0, x=120, y=960, w=250, walk=0):
        return {"type": "xline", "in": at_, "out": end(i) + HOLD, "art": "hero", "x": x, "y": y, "w": w, "at": at_, "walk": walk}

    def save(self):
        missing = [i for i, b in self.B.items() if not b.get("overlays")]
        (EDIT / "storyboard.json").write_text(json.dumps(self.board, indent=2, ensure_ascii=False), encoding="utf8")
        (EDIT / "worlds.json").write_text(json.dumps(self.worlds, indent=1, ensure_ascii=False), encoding="utf8")
        print(f"style {self.style}:", ", ".join(f"{b['id']} {(b.get('base') or {'kind': 'camera'})['kind']} {len(b['overlays'])}" for b in self.board["beats"]))
        if missing:
            print("no captions or graphics yet in:", ", ".join(missing))
        if self.worlds:
            print(f"{len(self.worlds)} 3D scene(s): run render_world.py before render_picture.py")


S = Board()
__all__ = ["S", "at", "end", "words"]
