"""Fill gaps and darken leftovers in the Windows 10 edition, in place. Safe to run again.
usage: python -I refine10.py <stock10 aero.msstyles>"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
import ms, palette as P
from build import write
from build11 import MOTION, THEME10, add_string, assemble, merge_classes
from res import load

SURFACES = [553, 557, 589, 591, 592, 608, 690, 691, 692, 871, 1030, 1146]
ARROWS = list(range(598, 608))
HOVER_STATES = {508: 0x48, 1212: 0x5A}
SKIP = ('StartPanel', 'StartPanelPriv')


def fix_image(rid, data):
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    a = np.asarray(im).astype(float) / 255
    rgb, al = a[..., :3].copy(), a[..., 3:]
    solid = al[..., 0] > 0.5
    mean = float(rgb[solid].mean()) if solid.any() else 0.0
    if rid in SURFACES and mean > 0.55:
        rgb = P.invert_surface(rgb)
    elif rid in ARROWS and mean < 0.35:
        rgb = P.lighten_glyph(np.clip(rgb / np.maximum(al, 1 / 255), 0, 1)) * al
    elif rid in HOVER_STATES:
        step = im.height // 6
        hot = rgb[step:2 * step]
        level = float(hot[step // 2, im.width // 2].mean())
        if level < 0.6:
            return data
        hot *= HOVER_STATES[rid] / 255 / level
    else:
        return data
    out = np.clip(np.round(np.concatenate([rgb, al], -1) * 255), 0, 255).astype(np.uint8)
    b = io.BytesIO()
    Image.fromarray(out, 'RGBA').save(b, 'PNG', optimize=True)
    return b.getvalue()


def main(stock):
    path = os.path.join(THEME10, 'SHDark.msstyles')
    old, new = ms.parse(path), ms.parse(stock)
    filled = {old[0][h[2]] for _, h, _ in old[1]}
    borrowed = tuple(c for c in old[0] if c not in filled)
    merged, added = merge_classes(old, new, old[0], SKIP + MOTION + borrowed)
    resources = load(path)
    variant, fresh = assemble(old[0], merged, resources, load(stock))
    updates, darkened = [], 0
    for p, b in resources:
        data = b
        if p[0] == 'VARIANT':
            data = variant
        elif p[0] == 'IMAGE':
            data = fix_image(p[1], b)
            darkened += data != b
        elif p[0] == 6 and p[1] == 31:
            data = add_string(b, 14, 'Segoe UI, 9, Quality:ClearType')
        if data != b:
            updates.append((tuple(p), data))
    updates += fresh
    if updates:
        write(path, updates)
    after = ms.parse(path)
    assert after[0] == old[0]
    for (t, name, _), data in updates:
        assert after[2][(t, name)] == data, (t, name)
    print('props added:', added, ' images added:', len(fresh), ' images fixed:', darkened)


if __name__ == '__main__':
    main(*sys.argv[1:])
