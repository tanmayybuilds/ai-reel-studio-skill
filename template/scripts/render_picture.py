"""Render the picture of every beat: camera beats with render_scene.py, made pictures (a beat with a `base`) with render_base.py.

Usage, from the edit folder:  render_picture.py [--height 1280|1920] [--only beat-03,beat-05] [--workers 2]
1280 is the fast preview for the storyboard. The final render needs --height 1920 for EVERY beat (no --only).
Several beats render at the same time, as many as this computer's memory and processor allow.
"""
import argparse, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

from project import EDIT, concat_scenes, is_camera, load, workers

ap = argparse.ArgumentParser()
ap.add_argument("--height", type=int, default=1280)
ap.add_argument("--only", default="")
ap.add_argument("--workers", type=int)
args = ap.parse_args()
want = set(args.only.split(",")) if args.only else None
beats = [b for b in load("storyboard.json")["beats"] if want is None or b["id"] in want]
if not beats:
    raise SystemExit("no matching beats in storyboard.json")
started = time.time()


def render(job):
    script, ids = job
    subprocess.run([sys.executable, "-X", "utf8", str(EDIT / "scripts" / script), "--height", str(args.height), "--no-join", "--only", ",".join(ids)], check=True)


def share(script, group, n):
    """Split the beats into n lists of about the same length in seconds."""
    lists = [[0.0, []] for _ in range(n)]
    for b in sorted(group, key=lambda b: -b["duration"]):
        smallest = min(lists, key=lambda x: x[0])
        smallest[0] += b["duration"]
        smallest[1].append(b["id"])
    return [(script, ids) for _, ids in lists if ids]


filmed, made = [b for b in beats if is_camera(b)], [b for b in beats if not is_camera(b)]
if filmed:  # the first one alone: it also builds the empty-room picture the others reuse
    render(("render_scene.py", [filmed[0]["id"]]))
n = args.workers or workers(2.0)
with ThreadPoolExecutor(n) as pool:
    list(pool.map(render, share("render_scene.py", filmed[1:], n) + share("render_base.py", made, n)))
rough = concat_scenes()
print(f"rough cut: {rough or 'not complete yet'} ({time.time() - started:.0f}s, {n} at a time)")
