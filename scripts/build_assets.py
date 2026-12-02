"""Builds the noir Hamburg images for my profile README.

Usage: python scripts/build_assets.py [--build 2026.12]

Writes into assets/:
  header.jpg / header.svg   wordmark collage (the SVG adds a slow light sweep)
  chilehaus.jpg             tall panel beside the intro
"""
import argparse
import base64
import datetime as dt
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "sources" / "photos"
FONTS = ROOT / "sources" / "fonts"
ASSETS = ROOT / "assets"

AMBER = (232, 176, 75)
WHITE = (244, 244, 240)
GREY = (160, 166, 176)
NIGHT = np.array([5, 7, 11], dtype=np.float32)


# ---------- helpers ----------
def font(name, size, weight):
    f = ImageFont.truetype(str(FONTS / name), size)
    f.set_variation_by_name(weight)
    return f


def mono(size, weight="Medium"):
    return font("JetBrainsMono.ttf", size, weight)


def inter(size, weight):
    return font("Inter.ttf", size, weight)


def spaced(draw, xy, text, f, fill, tracking=0.0):
    """Draws text with letter-spacing and returns the x where it ends."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += draw.textlength(ch, font=f) + tracking
    return x - tracking


def spaced_width(draw, text, f, tracking=0.0):
    return sum(draw.textlength(ch, font=f) for ch in text) + tracking * (len(text) - 1)


def cover(img, w, h, fx=0.5, fy=0.5, zoom=1.0):
    s = max(w / img.width, h / img.height) * zoom
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x = min(max(round(img.width * fx - w / 2), 0), img.width - w)
    y = min(max(round(img.height * fy - h / 2), 0), img.height - h)
    return img.crop((x, y, x + w, y + h))


def luminance(a):
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def grade(img, rng, gain=1.0, sat=0.22, sky=0.0):
    """Noir grade: near-monochrome, crushed blacks, cold shadows, amber highlights, grain.
    sky > 0 turns bright daylight sky into night."""
    a = np.clip(np.asarray(img.convert("RGB")).astype(np.float32) / 255.0 * gain, 0, 1)
    lum = luminance(a)[..., None]
    if sky:
        night = np.clip((lum - 0.55) / 0.3, 0, 1) * sky
        a, lum = a * (1 - night), lum * (1 - night)
    a = lum + (a - lum) * sat
    a = np.clip((a - 0.05) / 0.85, 0, 1) ** 1.35
    a = a * a * (3 - 2 * a)
    l2 = luminance(a)[..., None]
    a = a + np.array([0.03, 0.05, 0.09]) * (1 - l2) ** 2
    a = a + (np.array([1.0, 0.74, 0.36]) - l2) * (l2 ** 3) * 0.45
    a = a + rng.normal(0, 0.022, a.shape[:2])[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def darken(img, shade):
    base = np.asarray(img).astype(np.float32)
    base = base * (1 - shade[..., None]) + NIGHT * shade[..., None]
    return Image.fromarray(base.astype(np.uint8))


def save_jpg(img, name):
    img.save(ASSETS / name, quality=86, optimize=True, progressive=True)
    return ASSETS / name


# ---------- header ----------
HEADER_W, HEADER_H, SLANT, GAP = 1600, 640, 70, 5
PANELS = [  # photo, focus x, focus y, zoom, exposure, saturation, label, place
    ("koehlbrandbruecke.jpg", 0.60, 0.50, 1.00, 2.20, 0.22, "STRUCTURES", "Köhlbrandbrücke"),
    ("altenwerder.jpg", 0.42, 0.45, 1.05, 1.15, 0.22, "AUTOMATION", "CTA Altenwerder"),
    ("elbphilharmonie.jpg", 0.56, 0.40, 1.00, 0.95, 0.10, "SIGNALS", "Elbphilharmonie"),
    ("speicherstadt.jpg", 0.62, 0.50, 1.00, 1.00, 0.22, "MARKETS", "Speicherstadt"),
    ("elbtunnel.jpg", 0.50, 0.50, 1.10, 0.72, 0.15, "INFRASTRUCTURE", "Alter Elbtunnel"),
]


def build_header(build):
    W, H = HEADER_W, HEADER_H
    rng = np.random.default_rng(7)
    canvas = Image.new("RGB", (W, H), tuple(NIGHT.astype(int)))
    n, pw = len(PANELS), (W + SLANT) / len(PANELS)
    for i, (fn, fx, fy, z, gain, sat, _, _) in enumerate(PANELS):
        box_w = int(pw + SLANT) + 2
        tile = grade(cover(Image.open(PHOTOS / fn), box_w, H, fx, fy, z), rng, gain, sat)
        mask = Image.new("L", (box_w, H), 0)
        lt, lb = (0, 0) if i == 0 else (SLANT + GAP / 2, GAP / 2)
        rt, rb = (box_w, box_w) if i == n - 1 else (box_w - GAP / 2, box_w - SLANT - GAP / 2)
        ImageDraw.Draw(mask).polygon([(lt, 0), (rt, 0), (rb, H), (lb, H)], fill=255)
        canvas.paste(tile, (int(i * pw - SLANT), 0), mask)

    yy = np.linspace(0, 1, H)[:, None]
    xx = np.linspace(-1, 1, W)[None, :]
    shade = np.clip((yy - 0.38) / 0.62, 0, 1) ** 1.4 * 0.93 + np.clip(0.25 - yy, 0, 1) * 1.6
    canvas = darken(canvas, np.clip(shade + xx ** 2 * 0.18, 0, 0.95))

    d = ImageDraw.Draw(canvas)
    for i, (*_, label, place) in enumerate(PANELS):
        x = i * pw + (SLANT * 0.55 if i else 34)
        width = spaced_width(d, f"0{i + 1}", mono(20), 2) + 12 + spaced_width(d, label, mono(20), 3)
        x = min(x, W - 34 - width)  # keep the last label inside the frame
        end = spaced(d, (x, 30), f"0{i + 1}", mono(20), AMBER, 2)
        spaced(d, (end + 12, 30), label, mono(20), (236, 236, 236), 3)
        d.text((end + 12, 58), place, font=mono(15, "Regular"), fill=GREY)

    # coordinates (left) and build tag (right) on one line above the name
    d.rectangle((68, 372, 124, 375), fill=AMBER)
    spaced(d, (138, 362), "HAMBURG · 53.55°N 9.99°E", mono(19), AMBER, 1.5)
    tag = f"BUILD {build} · STILL COMPILING"
    tag_w = spaced_width(d, tag, mono(19), 1.5)
    tag_x = W - 64 - 16 - tag_w
    spaced(d, (tag_x, 362), tag, mono(19), (205, 208, 214), 1.5)
    cursor = (W - 64 - 12, 383, 12, 3)  # x, y, w, h of the blinking underscore (drawn in the SVG)

    spaced(d, (62, 392), "AHMED REZA", inter(128, "Black"), WHITE, -1)
    lead = "Engineering Science @ TU Hamburg"
    d.text((68, 548), lead, font=inter(30, "Regular"), fill=(225, 226, 228))
    d.text((68 + d.textlength(lead, font=inter(30, "Regular")) + 20, 548),
           "—  data · machine learning · web · automation", font=inter(30, "Light"), fill=(150, 156, 166))

    canvas = canvas.filter(ImageFilter.UnsharpMask(radius=1.2, percent=40, threshold=2))
    jpg = save_jpg(canvas, "header.jpg")
    write_header_svg(jpg, cursor)


def write_header_svg(jpg, cursor):
    """Wraps header.jpg in an SVG with a slow diagonal light sweep and a blinking cursor."""
    W, H = HEADER_W, HEADER_H
    data = base64.b64encode(jpg.read_bytes()).decode()
    cx, cy, cw, ch = cursor
    angle = np.degrees(np.arctan(SLANT / H))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Ahmed Reza, Engineering Science at TU Hamburg: data, machine learning, web, automation">
<defs>
  <clipPath id="frame"><rect width="{W}" height="{H}" rx="14"/></clipPath>
  <linearGradient id="beam" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#ffe7b0" stop-opacity="0"/>
    <stop offset="0.5" stop-color="#ffe7b0" stop-opacity="0.24"/>
    <stop offset="1" stop-color="#ffe7b0" stop-opacity="0"/>
  </linearGradient>
</defs>
<g clip-path="url(#frame)">
  <image width="{W}" height="{H}" xlink:href="data:image/jpeg;base64,{data}"/>
  <g transform="skewX(-{angle:.2f})" style="mix-blend-mode:screen">
    <rect x="-700" y="0" width="420" height="{H}" fill="url(#beam)">
      <animate attributeName="x" values="-700;-700;{W + 300}" keyTimes="0;0.35;1" dur="12s" repeatCount="indefinite"/>
    </rect>
  </g>
  <rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" fill="rgb{AMBER}">
    <animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1.1s" repeatCount="indefinite"/>
  </rect>
</g>
</svg>
'''
    (ASSETS / "header.svg").write_text(svg)


# ---------- tall Chilehaus panel ----------
def build_chilehaus():
    W, H = 560, 760
    img = Image.open(PHOTOS / "chilehaus.jpg").convert("RGB")
    s = H / img.height * 1.18
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    cx, top = round(img.width * 0.505), round(img.height * 0.02)
    img = img.crop((cx - W // 2, top, cx + W // 2, top + H))
    a = np.asarray(img).astype(np.float32) / 255.0
    lum = luminance(a)
    l = lum * (1 - np.clip((lum - 0.55) / 0.3, 0, 1) * 0.97)
    l = np.clip((l - 0.03) / 0.75, 0, 1) ** 1.25
    l = l * l * (3 - 2 * l)
    yy = np.linspace(0, 1, H)[:, None]
    xx = np.linspace(-1, 1, W)[None, :]
    l = l * np.clip(1.05 - xx ** 2 * 0.55 - np.clip(yy - 0.7, 0, 1) * 1.6, 0, 1)
    rgb = np.stack([l] * 3, -1)
    rgb = rgb + np.array([0.02, 0.035, 0.07]) * (1 - l[..., None]) ** 2
    rgb = rgb + (np.array([1, 0.74, 0.36]) - l[..., None]) * l[..., None] ** 3 * 0.5
    rgb = rgb + np.random.default_rng(3).normal(0, 0.02, (H, W))[..., None]
    out = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(out)
    d.rectangle((32, H - 86, 72, H - 83), fill=AMBER)
    d.text((32, H - 72), "CHILEHAUS · 1924", font=mono(16), fill=(235, 235, 235))
    d.text((32, H - 46), "Kontorhausviertel, Hamburg", font=mono(13, "Regular"), fill=(150, 156, 166))
    save_jpg(out, "chilehaus.jpg")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--build", default=dt.datetime.now(dt.timezone.utc).strftime("%Y.%m"))
    args = p.parse_args()
    ASSETS.mkdir(exist_ok=True)
    build_header(args.build)
    build_chilehaus()
    (ASSETS / "BUILD").write_text(args.build + "\n")
    print("built assets for build", args.build)
