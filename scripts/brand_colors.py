"""Find the brand colour in a logo, and build the variants that stay readable on dark and light pictures.

  studio.py run brand_colors "<logo.png|jpg|webp|svg>"     shows the logo's colours -> <studio>/Brand Kit/brand-colours.png
The palette part has no dependencies: new_project.py imports `variants` to write each video's brand.json and brand.css.
"""
import colorsys, json, subprocess, sys
from pathlib import Path


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexa(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def luminance(h):
    parts = [v / 255 for v in rgb(h)]
    r, g, b = (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in parts)
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + .05) / (y + .05)


def shift(h, against, need, up):
    """Move a colour lighter (up) or darker until it reads against a background, keeping its hue."""
    hue, light, sat = colorsys.rgb_to_hls(*(v / 255 for v in rgb(h)))
    while contrast(h, against) < need and 0 < light < 1:
        light = min(1, light + .02) if up else max(0, light - .02)
        h = hexa(v * 255 for v in colorsys.hls_to_rgb(hue, light, sat))
    return h


def variants(main):
    """One brand colour -> the set every graphic uses."""
    main = main.lower()
    dark, light = shift(main, "#0b0b10", 5, True), shift(main, "#f3efe9", 4.5, False)

    def ink(bg):
        return "#0b0b10" if contrast("#0b0b10", bg) >= contrast("#ffffff", bg) else "#ffffff"
    return {"main": main, "onDark": dark, "onLight": light, "ink": ink(dark), "onLightInk": ink(light)}


def css(v):
    def triple(h):
        return ", ".join(str(x) for x in rgb(h))
    return ("/* The user's brand colour, written by new_project.py */\n:root {\n"
            f"  --brand: {v['main']}; --brand-rgb: {triple(v['main'])};\n"
            f"  --brand-on-dark: {v['onDark']}; --brand-on-dark-rgb: {triple(v['onDark'])};\n"
            f"  --brand-on-light: {v['onLight']}; --brand-on-light-ink: {v['onLightInk']};\n  --brand-ink: {v['ink']};\n}}\n")


def colours_of(path):
    """[(hex, share)] of the logo's real colours, most important first. White, black and grey are listed apart."""
    import cv2
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    im.thumbnail((360, 360))
    px = np.asarray(im, np.float32).reshape(-1, 4)
    px = px[px[:, 3] > 200][:, :3]
    if len(px) < 20:
        raise SystemExit("the logo is almost empty or fully transparent; ask for another file")
    k = min(7, len(np.unique(px.astype(int), axis=0)))
    _, label, centre = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 60, .3), 4, cv2.KMEANS_PP_CENTERS)
    share = np.bincount(label.ravel(), minlength=k) / len(px)
    strong, neutral = [], []
    for i in range(k):
        if share[i] < .012:
            continue
        # the median pixel of a group is a real logo colour, its mean is a blend with the edges
        c = hexa(np.median(px[label.ravel() == i], axis=0))
        _, light, sat = colorsys.rgb_to_hls(*(v / 255 for v in rgb(c)))
        chroma = (max(rgb(c)) - min(rgb(c))) / 255
        (strong if chroma > .16 and .08 < light < .94 else neutral).append((c, float(share[i]), chroma))
    strong.sort(key=lambda x: -(x[1] ** .5) * (.35 + x[2]))
    kept = []
    for c, s, _ in strong:  # merge near-identical shades
        if all(sum((a - b) ** 2 for a, b in zip(rgb(c), rgb(o))) ** .5 > 48 for o, _ in kept):
            kept.append((c, s))
    return kept[:4], [(c, s) for c, s, _ in sorted(neutral, key=lambda x: -x[1])][:3]


def rasterise(svg, studio, out):
    """SVG -> PNG with the studio's Chrome."""
    paths = json.loads((studio / "Tools" / "paths.json").read_text(encoding="utf8"))
    js = ("const p = require(process.argv[1]), fs = require('fs'); (async () => { const b = await p.launch({executablePath: process.argv[2], headless: true, args: ['--disable-gpu']});"
          "const g = await b.newPage(); await g.setJavaScriptEnabled(false); await g.setViewport({width: 900, height: 900});"
          "await g.setContent('<style>body{margin:0;display:grid;place-items:center;height:100vh}img{width:800px;max-height:800px}</style><img src=\"data:image/svg+xml;base64,' + fs.readFileSync(process.argv[3]).toString('base64') + '\">');"
          "await g.screenshot({path: process.argv[4], omitBackground: true}); await b.close(); })().catch(e => { console.error(e); process.exit(1); })")
    subprocess.run([paths["node"], "-e", js, str(studio / "Tools" / "node_modules" / "puppeteer-core"), paths["chrome"], str(svg), str(out)], check=True)
    return out


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    from PIL import Image, ImageDraw, ImageFont

    from studio_config import studio_folder
    logo, studio = Path(sys.argv[1]), studio_folder()
    kit = studio / "Brand Kit"
    picture = rasterise(logo, studio, kit / "logo-from-svg.png") if logo.suffix.lower() == ".svg" else logo
    strong, neutral = colours_of(picture)
    if not strong:
        print("This logo is only black, white or grey, so it gives no colour for the graphics.\nNeutral colours: " + ", ".join(c for c, _ in neutral))
        print("ASK THE USER to choose a colour instead: 1 blue #2F6BFF, 2 cyan #2EE6FF, 3 purple #7C4DFF, 4 pink #FF4FA0, 5 orange #FF6B1A, 6 yellow #FFC21A, "
              "7 green #1FBF75, 8 red #E5322D, or any colour code")
        return
    w, row = 1000, 190
    sheet = Image.new("RGB", (w, 250 + row * len(strong)), "#ffffff")
    d = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=30)
    small = ImageFont.load_default(size=22)
    im = Image.open(picture).convert("RGBA")
    im.thumbnail((420, 180))
    d.rectangle((0, 0, w, 230), fill="#e9e9ee")
    sheet.paste(im, (40, (230 - im.height) // 2), im)
    d.text((500, 95), "Colours in your logo", font=font, fill="#111111")
    for i, (c, share) in enumerate(strong):
        y, v = 250 + i * row, variants(c)
        d.rounded_rectangle((40, y, 220, y + 160), 24, fill=c)
        d.text((60, y + 60), f"{i + 1}", font=font, fill=v["ink"] if contrast(c, "#ffffff") < 3 else "#ffffff")
        d.text((250, y + 20), f"{c.upper()}   {share:.0%} of the logo", font=font, fill="#111111")
        d.rounded_rectangle((250, y + 72, 600, y + 160), 18, fill="#0b0b10")
        d.text((276, y + 100), "on dark scenes", font=small, fill=v["onDark"])
        d.rounded_rectangle((620, y + 72, 960, y + 160), 18, fill="#f3efe9")
        d.text((646, y + 100), "on light scenes", font=small, fill=v["onLight"])
        print(f"{i + 1}. {c.upper()} ({share:.0%} of the logo){'  recommended' if i == 0 else ''}")
    out = kit / "brand-colours.png"
    sheet.save(out)
    print("show the user:", out)


if __name__ == "__main__":
    main()
