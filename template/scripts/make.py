"""The two long steps, in the right order and as parallel as this computer allows.

  studio.py run make preview             after build_storyboard.py: 3D scenes, quick picture, sounds. Then open the storyboard page
  studio.py run make final --approved    full quality export. --approved means the user said yes to the storyboard (or asked to see only the final)
  add --only beat-03 to a preview to redo single beats
"""
import argparse, shutil, subprocess, sys, time, urllib.request

from project import CONFIG, EDIT, load, resolve, save_config

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("what", choices=["preview", "final"])
ap.add_argument("--approved", action="store_true")
ap.add_argument("--only", default="")
args = ap.parse_args()
S = EDIT / "scripts"


def py(name, *more):
    return [sys.executable, "-X", "utf8", str(S / f"{name}.py"), *more]


def do(*jobs):
    """Run these at the same time and stop on the first failure."""
    running = [subprocess.Popen(j) for j in jobs]
    if any([p.wait() for p in running]):
        raise SystemExit("a step failed, see the message above")


if args.what == "final" and not args.approved:
    raise SystemExit("show the user the storyboard and get a yes first, then add --approved")
started = time.time()
do(py("build_storyboard"))
beats = load("storyboard.json")["beats"]
empty = [b["id"] for b in beats if not b.get("overlays")] if CONFIG.get("captions") != "none" else []
if not beats or empty:
    raise SystemExit("these beats have no captions or graphics yet: " + (", ".join(empty) or "all"))
music = CONFIG.get("music") or {}
sound = [py("make_sfx")] + ([py("make_music")] if music.get("mood") else [])
only = ["--only", args.only] if args.only else []
if (EDIT / "worlds.json").exists() and load("worlds.json"):
    do(py("render_world", *only))

if args.what == "preview":
    do(py("render_picture", *only), *sound)
    print(f"preview ready in {time.time() - started:.0f}s. Look at the frames first (qa_sheet), then show the user: studio.py board")
    raise SystemExit

version = resolve(CONFIG["export"])
while version.exists():  # never overwrite an export
    stem, _, n = version.stem.rpartition("-v")
    version = version.with_name(f"{stem}-v{int(n) + 1}.mp4")
CONFIG["export"] = version.as_posix()
save_config()
do(py("render_picture", "--height", "1920"), *sound)
do(py("add_sounds"))
# The motion layer is filmed from the storyboard page, so make sure one is running.
server = None
url = f"http://127.0.0.1:{CONFIG['port']}/api/storyboard"


def up():
    try:
        return urllib.request.urlopen(url, timeout=2).status == 200
    except OSError:
        return False


node = shutil.which("node") or "node"
if not up():
    server = subprocess.Popen([node, str(EDIT / "storyboard" / "server.cjs")], cwd=EDIT, stdout=subprocess.DEVNULL)
    for _ in range(50):
        if up():
            break
        time.sleep(.1)
try:
    do([node, str(S / "render_overlay.cjs")])
finally:
    if server:
        server.terminate()
do(py("assemble"))
print(f"final ready in {time.time() - started:.0f}s: {CONFIG['export']}")
