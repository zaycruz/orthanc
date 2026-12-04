#!/usr/bin/env python3
"""Render docs/assets/og.png (1200x630), the social preview used by every page.

Needs Pillow plus Inter Tight and IBM Plex Mono (Google Fonts). Pass the font
files with --inter-tight and --plex-mono. Update the numbers when a release
changes them, then re-run:

  python3 scripts/make_og_image.py --commands 572 --writes 248 --version v0.7.19 \
    --inter-tight InterTight-VariableFont_wght.ttf --plex-mono IBMPlexMono-Medium.ttf
"""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("--commands", default="572")
ap.add_argument("--writes", default="248")
ap.add_argument("--version", default="v0.7.19")
ap.add_argument("--inter-tight", required=True)
ap.add_argument("--plex-mono", required=True)
ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "docs/assets/og.png"))
a = ap.parse_args()

W, H = 1200, 630
ink, muted, rule, acc = (17, 18, 20), (107, 112, 118), (214, 216, 219), (26, 63, 203)
im = Image.new("RGB", (W, H), (255, 255, 255))
d = ImageDraw.Draw(im)


def vf(size, weight):
    f = ImageFont.truetype(a.inter_tight, size)
    f.set_variation_by_axes([weight])
    return f


def mono(size):
    return ImageFont.truetype(a.plex_mono, size)


d.line([(64, 64), (64, 84)], fill=ink, width=3)
d.line([(64, 64), (84, 64)], fill=ink, width=3)
d.text((104, 60), "ORTHANC.SH", font=mono(22), fill=ink)
d.line([(290, 73), (W - 64, 73)], fill=rule, width=2)
d.text((64, 150), "A Foundry CLI", font=vf(92, 700), fill=ink)
d.text((64, 250), "built for agents.", font=vf(92, 700), fill=ink)
d.text((64, 380), "One Rust binary for Palantir Foundry, with structured JSON", font=vf(32, 500), fill=muted)
d.text((64, 424), "output and plan-first writes.", font=vf(32, 500), fill=muted)
d.line([(64, 510), (W - 64, 510)], fill=ink, width=4)
x = 64
for label, value, color in [
    ("COMMANDS", a.commands, ink),
    ("PLAN-FIRST WRITES", a.writes, ink),
    ("VERSION", a.version, acc),
]:
    d.text((x, 534), label, font=mono(18), fill=muted)
    d.text((x, 562), value, font=mono(30), fill=color)
    x += 330
im.save(a.out, optimize=True)
