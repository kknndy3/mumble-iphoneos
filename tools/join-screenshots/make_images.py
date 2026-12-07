#!/usr/bin/env python3
"""Turn Kyle's Mumble New screenshots into annotated join-page images.

  uv run --with pillow make_images.py OUT_DIR

Reads originals/IMG_*.PNG (iPhone, 1206x2622), crops the status bar, draws orange
rings/arrows on what to tap, and writes small WebP files to OUT_DIR. The last step
("Connect") is redrawn once per server so the Farm page doesn't show "Family", and the
real username in Kyle's screenshot is replaced with "Your name".
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SRC = HERE / "originals"
FONT = "/usr/share/fonts/noto/NotoSans-Regular.ttf"
MARK = (255, 159, 28)  # orange: stands out against the app's blue and grey
WIDTH = 600            # output width in px (sharp at ~300 CSS px on retina)
TOP = 170              # status bar height in the originals

SERVERS = {
    "main": {"label": "Farm", "addr": "mumble.kernfama.com:64738"},
    "family": {"label": "Family", "addr": "family.kernfama.com:64739"},
}


def ring(d, box, pad=18, width=12, radius=48):
    x0, y0, x1, y1 = box
    d.rounded_rectangle((x0 - pad, y0 - pad, x1 + pad, y1 + pad), radius=radius, outline=MARK, width=width)


def circle(d, cx, cy, r, width=12):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=MARK, width=width)


def arrow(d, tip, tail, width=14, head=46):
    import math
    d.line((tail, tip), fill=MARK, width=width)
    ang = math.atan2(tip[1] - tail[1], tip[0] - tail[0])
    for s in (-1, 1):
        a = ang + math.pi + s * 0.5
        d.line((tip, (tip[0] + head * math.cos(a), tip[1] + head * math.sin(a))), fill=MARK, width=width)


def finish(img, bottom, out):
    img = img.crop((0, TOP, img.width, bottom))
    h = round(img.height * WIDTH / img.width)
    img.resize((WIDTH, h), Image.LANCZOS).save(out, "WEBP", quality=82, method=6)
    print(f"wrote {out.name} {WIDTH}x{h}")


def load(n):
    return Image.open(SRC / f"IMG_{n}.PNG").convert("RGB")


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)

    # Choose how to speak: Push-to-talk, then Continue.
    im = load(6065); d = ImageDraw.Draw(im)
    ring(d, (61, 1316, 1153, 1500))
    ring(d, (72, 2232, 1135, 2384), pad=12, radius=80, width=10)
    finish(im, 2480, out / "speak.webp")

    # Your certificate: Generate New Certificate (then Finish).
    im = load(6066); d = ImageDraw.Draw(im)
    ring(d, (51, 1112, 1158, 1255))
    finish(im, 2480, out / "certificate.webp")

    # Home: Manage (next to Favourite Servers).
    im = load(6067); d = ImageDraw.Draw(im)
    ring(d, (898, 694, 1097, 765), pad=22, radius=40)
    arrow(d, tip=(990, 820), tail=(820, 1020))
    finish(im, 1400, out / "home.webp")

    # Favourite Servers: + at top right.
    im = load(6069); d = ImageDraw.Draw(im)
    circle(d, 1093, 253, 92)
    arrow(d, tip=(1040, 360), tail=(840, 560))
    finish(im, 700, out / "favourites.webp")

    # New Favourite form, then Done.
    im = load(6070); d = ImageDraw.Draw(im)
    ring(d, (49, 503, 1158, 1295), pad=10, radius=60, width=10)
    ring(d, (940, 238, 1160, 366), pad=10, radius=64, width=10)
    finish(im, 1400, out / "new-favourite.webp")

    # Saved server: tap it, then Connect. Redrawn per server.
    base = load(6073)
    row_bg = base.getpixel((600, 360))
    pop_bg = base.getpixel((400, 720))
    title_f = ImageFont.truetype(FONT, 48)
    sub_f = ImageFont.truetype(FONT, 37)
    pop_f = ImageFont.truetype(FONT, 46)
    for sid, s in SERVERS.items():
        im = base.copy(); d = ImageDraw.Draw(im)
        d.rectangle((40, 392, 1100, 515), fill=row_bg)              # old title + subtitle
        d.text((49, 400), s["label"], font=title_f, fill=(240, 240, 240))
        d.text((49, 462), f"Your name on {s['addr']}", font=sub_f, fill=(150, 150, 155))
        d.rectangle((420, 650, 790, 722), fill=pop_bg)              # old popup title
        tw = d.textlength(s["label"], font=pop_f)
        d.text((605 - tw / 2, 655), s["label"], font=pop_f, fill=(240, 240, 240))
        ring(d, (294, 1110, 915, 1250), pad=14, radius=80)
        finish(im, 1350, out / f"connect-{sid}.webp")


if __name__ == "__main__":
    main()
