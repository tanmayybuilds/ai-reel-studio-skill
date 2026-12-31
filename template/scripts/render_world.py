"""Render the 3D world scenes with HyperFrames (free, on this computer) into storyboard/assets/world-<beat>.mp4.

Usage, from the edit folder:  render_world.py [--only beat-01,beat-04] [--draft] [--still 1.2]
The scenes are in worlds.json: {"beat-01": {"set": "city", ...}}. S.world() in build_storyboard.py writes it; see references/worlds.md.
Only scenes whose description or length changed are rendered again.
--draft     half the quality settings, for checking
--still T   one PNG at T seconds instead of a video (analysis/worlds/<beat>-T.png): the quick way to check a composition
"""
import argparse, hashlib, json, os, shutil, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from project import ANALYSIS, EDIT, FPS, STUDIO, load, replace_file

ap = argparse.ArgumentParser()
ap.add_argument("--only", default="")
ap.add_argument("--draft", action="store_true")
ap.add_argument("--still", type=float)
args = ap.parse_args()

TOOLS = STUDIO / "Tools"
CLI = TOOLS / "node_modules" / "hyperframes"
VENDOR = TOOLS / "vendor"
bin_js = json.loads((CLI / "package.json").read_text(encoding="utf8"))["bin"]
bin_js = CLI / (bin_js if isinstance(bin_js, str) else bin_js["hyperframes"])
BRAND = (EDIT / "storyboard" / "brand.json").read_text(encoding="utf8")
worlds = load("worlds.json")
beats = {b["id"]: b for b in load("storyboard.json")["beats"]}
want = set(args.only.split(",")) if args.only else None
paths = json.loads((TOOLS / "paths.json").read_text(encoding="utf8"))
env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1"}
if paths.get("chrome"):
    env.setdefault("HYPERFRAMES_BROWSER_PATH", paths["chrome"])

def one(item):
    name, spec = item
    length = spec.get("duration") or (beats[name]["duration"] if name in beats else 4)
    spec = {**spec, "duration": round(length + .1, 3)}
    sources = [EDIT / "worlds" / f for f in ("world.js", "index.html")]
    key = hashlib.sha1((json.dumps(spec, sort_keys=True) + BRAND + "".join(f.read_text(encoding="utf8") for f in sources) + str(args.draft) + str(FPS)).encode()).hexdigest()
    out, stamp = EDIT / "storyboard" / "assets" / f"world-{name}.mp4", ANALYSIS / "worlds" / f"{name}.key"
    if args.still is None and out.exists() and stamp.exists() and stamp.read_text() == key:
        return print(f"{name}: unchanged")
    folder = ANALYSIS / "worlds" / name
    (folder / "assets").mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(sources[1].read_text(encoding="utf8").replace("__DURATION__", str(spec["duration"])), encoding="utf8")
    shutil.copy2(sources[0], folder / "assets" / "world.js")
    shutil.copy2(EDIT / "storyboard" / "fonts" / "archivo-latin-standard-normal.woff2", folder / "assets" / "archivo.woff2")
    for f in ("three.js", "gsap.min.js"):
        shutil.copy2(VENDOR / f, folder / "assets" / f)
    (folder / "assets" / "spec.js").write_text(f"window.BRAND = {BRAND};\nwindow.SPEC = {json.dumps(spec, ensure_ascii=False)};\n", encoding="utf8")
    (folder / "hyperframes.json").write_text("{}", encoding="utf8")
    if args.still is not None:
        done = subprocess.run(["node", str(bin_js), "snapshot", str(folder), "--at", str(args.still)], env=env, capture_output=True, text=True, encoding="utf8", errors="replace")
        shots = sorted(folder.rglob("*.png"), key=lambda f: f.stat().st_mtime)
        if done.returncode or not shots:
            raise SystemExit(f"{name}: snapshot failed\n{(done.stdout + done.stderr)[-1500:]}")
        png = ANALYSIS / "worlds" / f"{name}-{args.still}.png"
        shutil.copy2(shots[-1], png)
        return print("look at", png, flush=True)
    tmp = folder / "render.mp4"
    done = subprocess.run(["node", str(bin_js), "render", str(folder), "-o", str(tmp), "-f", str(FPS), "-q", "draft" if args.draft else "high", "--quiet"],
                          env=env, capture_output=True, text=True, encoding="utf8", errors="replace")
    if done.returncode or not tmp.exists():
        raise SystemExit(f"{name}: HyperFrames could not render this scene\n{(done.stdout + done.stderr)[-1500:]}")
    out.parent.mkdir(parents=True, exist_ok=True)
    replace_file(tmp, out)
    stamp.write_text(key)
    print(f"{name}: {spec['duration']:.1f}s -> {out.relative_to(EDIT)}", flush=True)

jobs = [(n, s) for n, s in worlds.items() if not want or n in want]
if want and want - set(worlds):
    raise SystemExit("not in worlds.json: " + ", ".join(sorted(want - set(worlds))))
# Stills are light, so several run at once. A video render already uses several browser workers of its own.
with ThreadPoolExecutor(4 if args.still is not None else 1) as pool:
    list(pool.map(one, jobs))
