"""Study a reference reel: how it is cut, its text and text animation, colours, camera, sound and music.

  studio.py run study_reference "<link or file>" --style <slug> [--name ref-1] [--language en]     for a custom style
  studio.py run study_reference "<link or file>" [--name "Short name"]                             any other study -> References/Studies/
Measures what can be measured into report.md and makes pictures of the rest. LOOK at every picture: the numbers never say what it feels like.
Links are downloaded for private study only. Nothing from the reference is ever put into the user's videos.
"""
import argparse, json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brand_colors import hexa  # noqa: E402
from studio_config import load_studio, studio_folder  # noqa: E402
from studio_paths import model, whisper_cli  # noqa: E402

LABEL = "drawtext=text='%{eif\\:t\\:d}s':x=6:y=6:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.6"


def ff(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def log_of(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", *map(str, args)], capture_output=True, text=True, encoding="utf8", errors="replace").stderr


def download(url, studio):
    out = studio / "References"
    paths = json.loads((studio / "Tools" / "paths.json").read_text(encoding="utf8"))
    before = set(out.iterdir())
    cmd = [paths["ytdlp"], "--no-playlist", "--no-progress", "-f", "bv*[height<=1920]+ba/b", "--merge-output-format", "mp4", "--max-filesize", "500M",
           "--js-runtimes", f"node:{paths['node']}", "-P", str(out), "-o", "%(id)s.%(ext)s", "--print", "after_move:filepath", "--no-simulate", url]
    done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf8", errors="replace")
    lines = [l for l in done.stdout.splitlines() if l.strip() and Path(l.strip()).exists()]
    if done.returncode or not lines:
        found = [f for f in out.iterdir() if f not in before and f.suffix == ".mp4"]
        if not found:
            raise SystemExit("this link could not be downloaded (many Instagram links need a login).\nASK THE USER: \"Please download the reel yourself, or screen-record it, "
                             "and give me the file.\"\nDon't ask for a password and don't read the browser's cookies.\n" + done.stderr.strip()[-300:])
        lines = [str(found[0])]
    return Path(lines[-1].strip())


def frames(video, fps, width, start=0.0, length=None):
    """Small RGB frames as one array: (n, h, w, 3)."""
    w, h = SIZE
    height = int(round(width * h / w / 2)) * 2
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{start:.3f}", *(["-t", f"{length:.3f}"] if length else []), "-i", str(video), "-vf",
                          f"fps={fps},scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, height, width, 3)


def palette(video, out):
    px = frames(video, 1, 90).reshape(-1, 3).astype(np.float32)
    px = px[np.random.default_rng(1).permutation(len(px))[:60000]]
    lab = cv2.cvtColor((px[None] / 255).astype(np.float32), cv2.COLOR_RGB2LAB)[0]
    _, label, centre = cv2.kmeans(lab, 10, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, .5), 3, cv2.KMEANS_PP_CENTERS)
    share = np.bincount(label.ravel(), minlength=10) / len(lab)
    rgbs = cv2.cvtColor(centre[None].astype(np.float32), cv2.COLOR_LAB2RGB)[0] * 255
    main = [(hexa(rgbs[i]), float(share[i])) for i in np.argsort(-share)][:7]
    hsv = cv2.cvtColor(px[None].astype(np.uint8), cv2.COLOR_RGB2HSV)[0]
    vivid = px[(hsv[:, 1] > 150) & (hsv[:, 2] > 130)]
    accents = []
    if len(vivid) > 150:
        k = 4
        _, lb, ce = cv2.kmeans(vivid, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, .5), 3, cv2.KMEANS_PP_CENTERS)
        sh = np.bincount(lb.ravel(), minlength=k) / len(px)
        accents = [(hexa(ce[i]), float(sh[i])) for i in np.argsort(-sh) if sh[i] > .002]
    im = Image.new("RGB", (1000, 330), "white")
    d, font = ImageDraw.Draw(im), ImageFont.load_default(size=20)
    for row, (name, cols) in enumerate((("Whole picture", main), ("Bright accents", accents))):
        d.text((20, 12 + row * 160), name, font=font, fill="black")
        for i, (c, s) in enumerate(cols):
            d.rectangle((20 + i * 138, 42 + row * 160, 146 + i * 138, 112 + row * 160), fill=c)
            d.text((22 + i * 138, 118 + row * 160), f"{c} {s:.0%}", font=font, fill="black")
    im.save(out / "colours.png")
    return main, accents


def camera(video, cuts, duration):
    """Zoom and pan inside each shot, from matched points in its first and last frames."""
    edges, rows, orb = [0.0, *cuts, duration], [], cv2.ORB_create(700)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    for a, b in list(zip(edges, edges[1:]))[:40]:
        if b - a < .5:
            continue
        clip = frames(video, 8, 270, a + .1, b - a - .2)
        if len(clip) < 3:
            continue
        first, last = (cv2.cvtColor(clip[i], cv2.COLOR_RGB2GRAY) for i in (0, -1))
        (k1, d1), (k2, d2) = orb.detectAndCompute(first, None), orb.detectAndCompute(last, None)
        if d1 is None or d2 is None:
            continue
        m = matcher.match(d1, d2)
        if len(m) < 15:
            continue
        M, ok = cv2.estimateAffinePartial2D(np.float32([k1[x.queryIdx].pt for x in m]), np.float32([k2[x.trainIdx].pt for x in m]), ransacReprojThreshold=4)
        if M is None or ok.sum() < 12:
            continue
        rows.append((a, b, float(np.hypot(M[0, 0], M[0, 1]))))
    return rows


def pops(video, cuts, out):
    """Moments where something appears on a mostly still picture (text, cards, stickers), and a map of where that happens."""
    fps = 10
    v = frames(video, fps, 135).astype(np.int16).mean(3)
    diff = np.abs(np.diff(v, axis=0))
    changed = diff > 40
    part = changed.mean((1, 2))
    near_cut = np.zeros(len(part), bool)
    for c in cuts:
        i = int(c * fps)
        near_cut[max(0, i - 2):i + 3] = True
    local = (part > .006) & (part < .22) & ~near_cut
    heat = changed[local].mean(0) if local.any() else changed.mean(0)
    heat = cv2.GaussianBlur(heat.astype(np.float32), (0, 0), 2)
    bands = [float(heat[int(len(heat) * i / 6):int(len(heat) * (i + 1) / 6)].mean()) for i in range(6)]
    view = cv2.applyColorMap((255 * heat / max(heat.max(), 1e-6)).astype(np.uint8), cv2.COLORMAP_INFERNO)
    mid = v[len(v) // 2].clip(0, 255).astype(np.uint8)
    both = np.hstack([cv2.cvtColor(mid, cv2.COLOR_GRAY2BGR), view])
    cv2.imwrite(str(out / "where-things-appear.jpg"), cv2.resize(both, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC))
    times, last = [], -1.0
    for i in np.argsort(-part * local):
        t = (i + 1) / fps
        if not local[i] or len(times) >= 10:
            break
        if all(abs(t - x) > 1.2 for x in times):
            times.append(t)
    count = int((np.diff(np.flatnonzero(local), prepend=-10) > 3).sum()) if local.any() else 0
    return sorted(times), count, bands


def sound(video, out, cuts, duration, words):
    sr = 22050
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    if len(x) < sr:
        return {"audio": "none"}
    hop, win = 512, 2048
    n = (len(x) - win) // hop
    S = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, win)[::hop][:n] * np.hanning(win), axis=1))
    db = 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
    t = np.arange(n) * hop / sr
    flux = np.maximum(0, np.diff(np.log1p(S), axis=0)).sum(1)
    flux = (flux - flux.mean()) / (flux.std() + 1e-9)
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    lags = np.arange(1, len(ac)) * hop / sr
    ok = (lags > 60 / 170) & (lags < 60 / 70)
    peak = int(np.flatnonzero(ok)[np.argmax(ac[1:][ok])]) if ok.any() else 0
    bpm, strength = 60 / lags[peak], float(ac[1 + peak] / ac[0])
    speaking = np.zeros(n, bool)
    for a, b in words:
        speaking |= (t >= a - .05) & (t <= b + .05)
    quiet = db[~speaking]
    voice, gap = (float(np.median(db[speaking])) if speaking.any() else None), (float(np.median(quiet)) if len(quiet) > 20 else None)
    hits = [float(t[i]) for i in range(2, n - 2) if flux[i] > 2.6 and flux[i] == flux[i - 2:i + 3].max()]
    on_cut = sum(any(abs(h - c) < .13 for h in hits) for c in cuts)
    centroid = float((S.mean(0) * np.fft.rfftfreq(win, 1 / sr)).sum() / S.mean(0).sum())
    loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", log_of("-i", video, "-vn", "-af", "ebur128", "-f", "null", "-"))
    music = gap is not None and gap > -45 and (voice is None or voice - gap < 32)
    return {"loudness": loud[-1] if loud else None, "music": music, "bpm": round(bpm) if music and strength > .12 else None, "steady": round(strength, 2),
            "under": round(voice - gap) if music and voice is not None else None, "hitsPerMinute": round(len(hits) / duration * 60), "cutsWithSound": f"{on_cut} of {len(cuts)}", "brightness": round(centroid)}


def shopping(s, cuts_per_min):
    """What is worth downloading for this look, with the exact search words."""
    rows = []
    if s.get("music"):
        bpm = s.get("bpm")
        mood = "energetic electronic" if (bpm or 100) > 112 else "chill lofi" if (bpm or 100) < 92 else "upbeat background"
        if (s.get("brightness") or 0) < 1200:
            mood = "dark cinematic" if (bpm or 100) < 105 else "phonk bass"
        rows.append(f"Background music: search \"{mood}{f' {bpm} bpm' if bpm else ''} instrumental\". If the reel uses a trending song, note its name instead and add it inside "
                    "Instagram when posting: only Instagram has the licence for it.")
    if s.get("hitsPerMinute", 0) > 25 or cuts_per_min > 18:
        rows.append("Sound effects: \"whoosh transition\", \"pop ui\", \"cinematic hit\", \"riser short\".")
    rows.append("Only if the pictures show them: \"film grain overlay\", \"light leak overlay\", \"paper texture\", \"green screen <object>\", and the font family that matches the captions (Google Fonts).")
    return rows


def main():
    global SIZE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--style")
    ap.add_argument("--name")
    ap.add_argument("--language", default="auto")
    a = ap.parse_args()
    studio = studio_folder()
    video = download(a.video, studio) if re.match(r"https?://", a.video) else Path(a.video).expanduser().resolve()
    if not video.is_file():
        raise SystemExit(f"not found: {video}")
    name = re.sub(r"[^\w -]+", "", a.name or video.stem)[:40] or "reference"
    out = (studio / "Styles" / a.style if a.style else studio / "References" / "Studies") / name
    (out / "frames").mkdir(parents=True, exist_ok=True)
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:stream_side_data=rotation:format=duration", "-of", "json",
                                      str(video)], capture_output=True, text=True, check=True).stdout)
    st, duration = info["streams"][0], float(info["format"]["duration"])
    SIZE = (st["width"], st["height"])
    if any(abs(int(s.get("rotation", 0))) % 180 == 90 for s in st.get("side_data_list", [])):
        SIZE = SIZE[::-1]
    num, den = (int(x) for x in st["r_frame_rate"].split("/"))
    cuts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", log_of("-i", video, "-vf", "scale=360:-2,select='gt(scene,0.22)',showinfo", "-an", "-f", "null", "-"))]
    cuts = [c for i, c in enumerate(cuts) if i == 0 or c - cuts[i - 1] > .15]

    def listen():
        if not log_of("-i", video).count("Audio:"):
            return []
        ff("-i", video, "-vn", "-ac", "1", "-ar", "16000", out / "sound.wav")
        lang = a.language
        subprocess.run([str(whisper_cli(studio)), "-m", str(model(studio)), "-f", str(out / "sound.wav"), "-l", lang, "-ml", "1", "-sow", "-oj", "-osrt", "-of", str(out / "words"),
                        "-np", "-t", "6"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (out / "sound.wav").unlink()
        data = json.loads((out / "words.json").read_text(encoding="utf8", errors="replace"))["transcription"]
        (out / "words.json").unlink()
        return [(x["text"].strip(), x["offsets"]["from"] / 1000, x["offsets"]["to"] / 1000) for x in data if x["text"].strip() and not re.match(r"\s*[\[(♪]", x["text"])]

    with ThreadPoolExecutor(4) as pool:
        pool.submit(ff, "-i", video, "-vf", "fps=1", "-q:v", "2", out / "frames" / "f%03d.jpg")
        sheet = pool.submit(ff, "-i", video, "-vf", f"fps=1,scale=300:-2,{LABEL},tile=6x2:padding=4", "-q:v", "3", out / "sheet-%02d.jpg")
        colours, cam, appear, heard = pool.submit(palette, video, out), pool.submit(camera, video, cuts, duration), pool.submit(pops, video, cuts, out), pool.submit(listen)
        (main_c, accents), shots, (moments, pop_count, bands), words = colours.result(), cam.result(), appear.result(), heard.result()
        sheet.result()
        strips = [pool.submit(ff, "-ss", f"{max(0, c - .3):.2f}", "-t", "0.8", "-i", video, "-vf", "fps=12,scale=220:-2,tile=10x1:padding=3", "-frames:v", "1", "-q:v", "3", out / f"cut-{c:06.2f}.jpg") for c in cuts[:8]]
        strips += [pool.submit(ff, "-ss", f"{max(0, m - .25):.2f}", "-t", "0.5", "-i", video, "-vf", "fps=20,scale=260:-2,tile=8x1:padding=3", "-frames:v", "1", "-q:v", "3", out / f"appear-{m:06.2f}.jpg") for m in moments]
        [s.result() for s in strips]
    snd = sound(video, out, cuts, duration, [(b, c) for _, b, c in words])

    lens = np.diff([0.0, *cuts, duration])
    zoom = [z for _, _, z in shots]
    rate = len(words) / max(.1, sum(c - b for _, b, c in words)) if words else 0
    where = ["top edge", "upper part", "above the middle", "below the middle", "lower part", "bottom edge"]
    busiest = [where[i] for i in np.argsort(bands)[::-1][:2]]
    per_min = len(cuts) / duration * 60
    text = " ".join(w for w, _, _ in words)
    report = f"""# Study: {name}

## Measured
- {SIZE[0]}x{SIZE[1]}, {num / den:.0f} fps, {duration:.1f} s, language {a.language}
- Cuts: {len(cuts)} ({per_min:.0f} a minute). Shot length: median {np.median(lens):.1f} s, shortest {lens.min():.1f} s, longest {lens.max():.1f} s
- First 3 seconds: {sum(c < 3 for c in cuts)} cuts, {sum(m < 3 for m in moments)} strong appearances
- Things that pop in without a cut (text, cards, stickers): about {pop_count}, mostly in the {busiest[0]} and {busiest[1]}
- Camera: {('of ' + str(len(zoom)) + ' measured shots, ' + str(sum(z > 1.02 for z in zoom)) + ' push in, ' + str(sum(z < .98 for z in zoom)) + ' pull back, median scale change ' + f'{np.median(zoom):.2f}') if zoom else 'could not be measured (fast motion or animation)'}
- Speech: {len(words)} words{f', {rate:.1f} words a second while talking' if words else ''}
- Sound: {json.dumps(snd)}
- Main colours: {', '.join(f'{c} {s:.0%}' for c, s in main_c)}
- Bright accents: {', '.join(f'{c} {s:.1%}' for c, s in accents) or 'none'}

## Look at these pictures before writing anything
- sheet-*.jpg: one frame a second, the whole video at a glance
- cut-*.jpg: 0.8 s around a cut. Is it a hard cut, zoom, blur, slide, flash?
- appear-*.jpg: half a second of something appearing. This is the text and graphics animation, frame by frame
- where-things-appear.jpg: left a frame, right a heat map of where text and graphics pop in
- colours.png, and frames/ for any single second

## Worth asking the user to download (the video is made without them too)
""" + "\n".join(f"- {r}" for r in shopping(snd, per_min)) + f"""

## Transcript
{text or '(no speech)'}
"""
    (out / "report.md").write_text(report, encoding="utf8")
    print(report.split("## Transcript")[0])
    print("folder:", out)


if __name__ == "__main__":
    main()
