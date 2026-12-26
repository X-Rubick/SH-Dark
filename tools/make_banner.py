"""Builds assets/banner.png (README hero) and assets/preview.png (installer) from window screenshots.
usage: python make_banner.py <shots_dir>   (explorer.png, controlpanel.png, mouse.png)"""
import os
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SHOTS = sys.argv[1]
OUT = os.path.join(os.path.dirname(__file__), '..', 'assets')
FONT = r'C:\Windows\Fonts\segoeuisl.ttf'
FONT_BOLD = r'C:\Windows\Fonts\seguisb.ttf'
DOTS = [(41, 128, 185), (46, 204, 113), (201, 176, 15), (228, 104, 78), (230, 58, 64), (142, 68, 173)]


def window(name, scale):
    im = Image.open(os.path.join(SHOTS, name)).convert('RGBA')
    im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width - 1, im.height - 1], outline=(58, 58, 58, 255))
    return im


def place(canvas, im, x, y, blur=38, offset=18, alpha=200):
    sh = Image.new('RGBA', (im.width + blur * 4, im.height + blur * 4), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([blur * 2, blur * 2, blur * 2 + im.width, blur * 2 + im.height], fill=(0, 0, 0, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(sh, (x - blur * 2, y - blur * 2 + offset))
    canvas.alpha_composite(im, (x, y))


def background(w, h):
    bg = Image.new('RGBA', (w, h), (22, 22, 22, 255))
    glow = Image.new('L', (w, h), 0)
    ImageDraw.Draw(glow).ellipse([int(w * 0.38), int(-h * 0.25), int(w * 1.15), int(h * 1.1)], fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(220))
    bg.paste((41, 128, 185, 255), (0, 0), glow.point(lambda v: v // 3))
    return bg


def collage(sc, pad=60):
    """Control Panel back-left, Explorer center, Mouse dialog front-right; everything fully inside."""
    cp, ex, mo = window('controlpanel.png', 0.80 * sc), window('explorer.png', 0.92 * sc), window('mouse.png', 1.0 * sc)
    ex_x, ex_y = int(0.27 * cp.width), int(0.18 * cp.height)
    mo_x, mo_y = ex_x + ex.width - int(0.50 * mo.width), ex_y + int(0.16 * ex.height)
    w = max(ex_x + ex.width, mo_x + mo.width) + 2 * pad
    h = max(ex_y + ex.height, mo_y + mo.height) + 2 * pad
    c = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    place(c, cp, pad, pad)
    place(c, ex, pad + ex_x, pad + ex_y)
    place(c, mo, pad + mo_x, pad + mo_y)
    return c


# README banner
W, H = 2400, 1000
canvas = background(W, H)
art = collage(1.0)
art = art.resize((int(art.width * 0.98), int(art.height * 0.98)), Image.LANCZOS)
canvas.alpha_composite(art, (W - art.width - 20, (H - art.height) // 2))
d = ImageDraw.Draw(canvas)
icon = Image.open(os.path.join(OUT, 'icon.png')).convert('RGBA').resize((150, 150), Image.LANCZOS)
x0, y0 = 140, 300
canvas.alpha_composite(icon, (x0, y0))
d.text((x0, y0 + 180), 'SH Dark', font=ImageFont.truetype(FONT_BOLD, 128), fill=(255, 255, 255))
d.text((x0 + 4, y0 + 340), 'A clean dark theme for Windows 10/11', font=ImageFont.truetype(FONT, 46), fill=(154, 154, 154))
for i, col in enumerate(DOTS):
    cx = x0 + 22 + i * 58
    d.ellipse([cx - 18, y0 + 452 - 18, cx + 18, y0 + 452 + 18], fill=col)
canvas.convert('RGB').save(os.path.join(OUT, 'banner.png'), optimize=True)

# installer preview (collage only, on the installer background)
P = Image.new('RGBA', (1296, 460), (30, 30, 30, 255))
art = collage(1.0)
s = min(1296 / art.width, 460 / art.height)
art = art.resize((int(art.width * s), int(art.height * s)), Image.LANCZOS)
P.alpha_composite(art, ((1296 - art.width) // 2, (460 - art.height) // 2))
P.convert('RGB').save(os.path.join(OUT, 'preview.png'), optimize=True)
