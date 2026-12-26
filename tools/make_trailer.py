"""Renders assets/trailer.mp4 (1080p) and assets/trailer.gif (README preview) from window screenshots.
usage: python make_trailer.py <shots_dir>"""
import math
import os
import subprocess
import sys

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SHOTS = sys.argv[1]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'assets')
W, H, FPS = 1920, 1080, 30
F_BOLD = r'C:\Windows\Fonts\seguisb.ttf'
F_LIGHT = r'C:\Windows\Fonts\segoeuisl.ttf'
F_REG = r'C:\Windows\Fonts\segoeui.ttf'
DOTS = [(41, 128, 185), (46, 204, 113), (201, 176, 15), (228, 104, 78), (230, 58, 64), (142, 68, 173)]


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ramp(t, a, b):
    return ease((t - a) / (b - a)) if b > a else float(t >= a)


def background():
    bg = Image.new('RGBA', (W, H), (22, 22, 22, 255))
    glow = Image.new('L', (W, H), 0)
    ImageDraw.Draw(glow).ellipse([int(W * 0.25), int(-H * 0.35), int(W * 1.1), int(H * 1.0)], fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(260))
    bg.paste((41, 128, 185, 255), (0, 0), glow.point(lambda v: v // 3))
    return bg


def shadowed(name, scale=1.0, blur=34, offset=16):
    im = Image.open(os.path.join(SHOTS, name)).convert('RGBA')
    if scale != 1.0:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    ImageDraw.Draw(im).rectangle([0, 0, im.width - 1, im.height - 1], outline=(58, 58, 58, 255))
    pad = blur * 2
    out = Image.new('RGBA', (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new('RGBA', out.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([pad, pad + offset, pad + im.width, pad + im.height + offset], fill=(0, 0, 0, 190))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    out.alpha_composite(im, (pad, pad))
    return out


def put(frame, im, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0:
        return
    if abs(scale - 1.0) > 1e-3:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if alpha < 1.0:
        a = im.getchannel('A').point(lambda v: int(v * alpha))
        im = im.copy()
        im.putalpha(a)
    frame.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def text_layer(text, font, fill):
    f = ImageFont.truetype(*font)
    box = f.getbbox(text)
    im = Image.new('RGBA', (box[2] + 8, box[3] + 12), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4, 0), text, font=f, fill=fill)
    return im


def caption(frame, text, t, a, b):
    """Small label bottom-left; fades in after a, out before b."""
    k = min(ramp(t, a + 0.3, a + 0.9), 1 - ramp(t, b - 0.5, b))
    if k <= 0:
        return
    lay = text_layer(text, (F_REG, 34), (230, 230, 230, 255))
    bar = Image.new('RGBA', (6, lay.height - 14), (41, 128, 185, 255))
    put(frame, bar, 96 + 3, 84 + lay.height / 2 + 4, alpha=k)
    put(frame, lay, 96 + 24 + lay.width / 2 + 12 * (1 - k), 84 + lay.height / 2, alpha=k)


# ------------------------------------------------------------------ assets
BG = background()
icon = Image.open(os.path.join(OUT, 'icon.png')).convert('RGBA').resize((180, 180), Image.LANCZOS)
title = text_layer('SH Dark', (F_BOLD, 150), (255, 255, 255, 255))
tagline = text_layer('A clean dark theme for Windows 10 and 11', (F_LIGHT, 52), (154, 154, 154, 255))
dot_imgs = []
for col in DOTS:
    d = Image.new('RGBA', (44, 44), (0, 0, 0, 0))
    ImageDraw.Draw(d).ellipse([0, 0, 43, 43], fill=col + (255,))
    dot_imgs.append(d)
explorer = shadowed('explorer.png', 1.28)
control = shadowed('controlpanel.png', 1.4)
appearance = shadowed('appearance.png', 1.4)
mouse = shadowed('mouse.png', 1.55)
folders = shadowed('folderoptions.png', 1.55)
banner_art = Image.open(os.path.join(OUT, 'banner.png')).convert('RGBA')
small_title = text_layer('SH Dark', (F_BOLD, 96), (255, 255, 255, 255))
cta = text_layer('Free on GitHub', (F_LIGHT, 44), (154, 154, 154, 255))


# ------------------------------------------------------------------ scenes (local time, duration)
def s_title(f, t, d):
    k = ramp(t, 0.0, 0.8)
    put(f, icon, W / 2, 330 + 20 * (1 - k), 0.85 + 0.15 * k, k)
    k = ramp(t, 0.4, 1.2)
    put(f, title, W / 2, 545 + 40 * (1 - k), alpha=k)
    k = ramp(t, 0.9, 1.6)
    put(f, tagline, W / 2, 665 + 30 * (1 - k), alpha=k)
    for i, dot in enumerate(dot_imgs):
        k = ramp(t, 1.4 + i * 0.1, 1.8 + i * 0.1)
        put(f, dot, W / 2 - 145 + i * 58, 780, 0.4 + 0.6 * k, k)


def s_window(img, label):
    def scene(f, t, d):
        k = ramp(t, 0.0, 0.7)
        zoom = 1.0 + 0.035 * (t / d)
        put(f, img, W / 2, H / 2 + 45 + 70 * (1 - k), zoom, k)
        caption(f, label, t, 0, d)
    return scene


def s_dialogs(f, t, d):
    zoom = 1.0 + 0.03 * (t / d)
    k1, k2 = ramp(t, 0.0, 0.7), ramp(t, 0.35, 1.05)
    put(f, mouse, W / 2 - 330, H / 2 + 40 + 70 * (1 - k1), zoom, k1)
    put(f, folders, W / 2 + 330, H / 2 + 60 + 70 * (1 - k2), zoom, k2)
    caption(f, 'Dialogs and controls', t, 0, d)


def s_outro(f, t, d):
    k = ramp(t, 0.0, 1.0)
    scale = 0.86 - 0.04 * (t / d)
    put(f, banner_art, W / 2, H / 2 - 40, scale * (1.0 + 0.0), k)
    k2 = ramp(t, 1.0, 1.7)
    put(f, cta, W / 2, H - 120 + 20 * (1 - k2), alpha=k2)


SCENES = [(s_title, 3.4), (s_window(explorer, 'File Explorer'), 3.8), (s_window(control, 'Control Panel'), 3.6),
          (s_window(appearance, 'Every panel, dark'), 3.6), (s_dialogs, 4.0), (s_outro, 4.6)]
XF = 0.45  # crossfade


def render(t):
    starts, acc = [], 0.0
    for fn, d in SCENES:
        starts.append(acc)
        acc += d
    layers = []
    for (fn, d), s in zip(SCENES, starts):
        if s - XF <= t <= s + d:
            lt = t - s
            vis = min(ramp(t, s - XF, s) if s > 0 else 1.0, 1 - ramp(t, s + d - XF, s + d) if s + d < acc else 1.0)
            layers.append((fn, lt, d, vis))
    frame = BG.copy()
    for fn, lt, d, vis in layers:
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        fn(lay, max(lt, 0.0), d)
        if vis < 1:
            lay.putalpha(lay.getchannel('A').point(lambda v: int(v * vis)))
        frame.alpha_composite(lay)
    # fade from / to black
    edge = min(ramp(t, 0, 0.5), 1 - ramp(t, acc - 0.7, acc))
    if edge < 1:
        frame = Image.blend(Image.new('RGBA', (W, H), (0, 0, 0, 255)), frame, edge)
    return frame.convert('RGB'), acc


def main():
    _, total = render(0)
    n = int(total * FPS)
    mp4 = os.path.join(OUT, 'trailer.mp4')
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18',
                          '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mp4], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(render(i / FPS)[0].tobytes())
    p.stdin.close()
    p.wait()
    gif = os.path.join(OUT, 'trailer.gif')
    vf = ('fps=12,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];'
          '[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle')
    subprocess.run([ff, '-y', '-loglevel', 'error', '-i', mp4, '-vf', vf, gif], check=True)


if __name__ == '__main__':
    main()
