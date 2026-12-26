"""Build the Windows 11 edition of SH Dark from the Windows 10 one.
usage: python -I build11.py <stock10 shellstyle.dll> <stock11 aero.msstyles> <stock11 shellstyle.dll>"""
import difflib
import io
import os
import re
import shutil
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
import ms, names, palette as P
from build import write, TEXT_PROPS
from res import load

THEME10 = os.path.join(HERE, '..', 'theme', 'SHDark')
THEME11 = os.path.join(HERE, '..', 'theme', 'SHDark11')
SHELLSTYLE = os.path.join('Shell', 'NormalColor', 'shellstyle.dll')
IMAGE, COLOR, STREAM, RECT = 206, 204, 213, 209
KEEP_COLORS = ('TEXTSHADOWCOLOR', 'SHADOWCOLOR', 'GLOWCOLOR', 'TRANSPARENTCOLOR', 'GLYPHTRANSPARENT')
LAYOUT = ('AMAP', 'BCMAP', 'CMAP', 'DESKTOP', 'IMMERSIVE', 'PVL', 'RMAP', 'VMAP')
PLACEHOLDERS = (0xFF0000, 0xFF00FF, 0xFFFF00)
MOTION = ('timingfunction', 'animations')


def is_dark(cls):
    return cls.startswith('DarkMode')


def dark_twin(cls, known):
    app, _, base = cls.rpartition('::')
    apps = ('DarkMode_' + app,) if app else ('DarkMode', 'DarkMode_Explorer', 'DarkMode_DarkTheme')
    for name in ('%s::%s' % (a, base) for a in apps):
        if name in known:
            return name
    return None


def recolor_image(data, dark):
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    a = np.asarray(im).astype(float) / 255
    rgb, al = a[..., :3], a[..., 3:]
    if dark:
        rgb = P.unify(rgb)
    else:
        solid = al[..., 0] > 0.5
        light = solid.any() and float(rgb[solid].mean()) > 0.5
        rgb = P.invert_surface(rgb) if light else P.lighten_glyph(rgb)
    out = np.clip(np.round(np.concatenate([rgb, al], -1) * 255), 0, 255).astype(np.uint8)
    b = io.BytesIO()
    Image.fromarray(out, 'RGBA').save(b, 'PNG', optimize=True)
    return b.getvalue()


def recolor_value(name, data, dark, cls):
    if name in KEEP_COLORS or name.startswith('SYS_'):
        return data
    old = (data[0] << 16) | (data[1] << 8) | data[2]
    text = name in TEXT_PROPS or name.endswith('TEXT')
    if cls == 'DarkMode_DarkTheme::ListView' and old in PLACEHOLDERS:
        new = P.TEXT if text else P.NAV
    elif text and not cls.endswith('::TaskManager'):
        new = P.fix_text(old)
    elif dark:
        new = P.a2c(P.unify(P.c2a(old)))
    else:
        new = P.fix_fill(old)
    return bytes(((new >> 16) & 255, (new >> 8) & 255, new & 255)) + data[3:]


def by_class(parsed):
    out = {}
    for _, h, d in parsed[1]:
        out.setdefault(parsed[0][h[2]], []).append((h, d))
    return out


def merge_classes(old, new, classes, keep=()):
    a, b = by_class(old), by_class(new)
    merged, added = {}, 0
    for cls in classes:
        ours, theirs = a.get(cls, []), b.get(cls, [])
        if cls in keep:
            merged[cls] = [(h, d, 'old') for h, d in ours]
            continue
        if cls in MOTION:
            merged[cls] = [(h, d, 'raw') for h, d in theirs]
            continue
        rows = [(h, d, 'old') for h, d in ours]
        have = {(h[3], h[4]) for h, _ in ours}
        extra = {}
        for h, d in theirs:
            if h[1] == RECT and h[5]:
                continue
            if (h[3], h[4]) not in have:
                extra.setdefault((h[3], h[4], h[0]), []).append((h, d, 'dark' if is_dark(cls) else 'light'))
        twin = None if is_dark(cls) else dark_twin(cls, b)
        if twin and extra:
            states = {k[:2] for k in extra}
            swap = {}
            for h, d in b[twin]:
                if (h[3], h[4]) in states:
                    swap.setdefault((h[3], h[4], h[0]), []).append((h, d, 'dark'))
            extra.update(swap)
        for group in extra.values():
            rows += group
            added += len(group)
        rows.sort(key=lambda r: (r[0][3], r[0][4]))
        merged[cls] = rows
    return merged, added


def assemble(classes, merged, ours, theirs):
    images = {p[1]: b for p, b in theirs if p[0] == 'IMAGE'}
    lang = next(p[2] for p, _ in ours if p[0] == 'IMAGE')
    next_id = max(p[1] for p, _ in ours if isinstance(p[1], int)) + 1
    ids, fresh, variant = {}, [], bytearray()
    for index, cls in enumerate(classes):
        for h, d, kind in merged[cls]:
            h = list(h)
            h[2] = index
            if kind in ('dark', 'light'):
                if h[1] == STREAM:
                    raise ValueError('unexpected stream in ' + cls)
                if h[1] == IMAGE:
                    key = (h[5], kind)
                    if key not in ids:
                        ids[key] = next_id
                        fresh.append((('IMAGE', next_id, lang), recolor_image(images[h[5]], kind == 'dark')))
                        next_id += 1
                    h[5] = ids[key]
                elif h[1] == COLOR:
                    d = recolor_value(names.pname(h[0]), d, kind == 'dark', cls)
            variant += struct.pack('<8i', *h) + d
            variant += b'\0' * (-len(variant) % 8)
    return bytes(variant), fresh


def build_style(src10, src11, dst):
    old, new = ms.parse(src10), ms.parse(src11)
    merged, added = merge_classes(old, new, new[0])
    res10 = load(src10)
    variant, fresh = assemble(new[0], merged, res10, load(src11))
    updates = []
    for p, b in res10:
        if p[0] == 'VARIANT':
            b = variant
        elif p[0] in LAYOUT:
            b = new[2][(p[0], p[1])]
        elif p[0] == 6 and p[1] == 31:
            b = add_string(b, 14, 'Segoe UI, 9, Quality:ClearType')
        updates.append((tuple(p), b))
    updates += fresh
    shutil.copyfile(src10, dst)
    write(dst, updates)
    check_style(dst, new, updates)
    print('classes:', len(new[0]), ' props added:', added, ' images added:', len(fresh))


def add_string(block, slot, text):
    items, o = [], 0
    for _ in range(16):
        n = struct.unpack_from('<H', block, o)[0]
        items.append(block[o + 2:o + 2 + 2 * n])
        o += 2 + 2 * n
    items[slot] = items[slot] or text.encode('utf-16le')
    return b''.join(struct.pack('<H', len(i) // 2) + i for i in items)


def check_style(path, new, updates):
    cls, props, R = ms.parse(path)
    assert cls == new[0]
    for (t, name, _), data in updates:
        assert R[(t, name)] == data, (t, name)
    order = [h[2:5] for _, h, _ in props]
    assert order == sorted(order)
    strings = {(k[1] - 1) * 16 + i for k, b in R.items() if k[0] == 6 for i in filled(b)}
    have = {(cls[h[2]], h[3], h[4]) for _, h, _ in props}
    need = {(new[0][h[2]], h[3], h[4]) for _, h, _ in new[1] if not (h[1] == RECT and h[5])}
    assert need <= have
    for _, h, _ in props:
        if h[1] == IMAGE:
            assert ('IMAGE', h[5]) in R, h
        elif h[1] == STREAM:
            assert ('STREAM', h[5]) in R, h
        elif h[5]:
            assert h[5] in strings, h


def filled(block):
    o = 0
    for i in range(16):
        n = struct.unpack_from('<H', block, o)[0]
        o += 2 + 2 * n
        if n:
            yield i


def split_tags(data):
    text = data.decode('utf-8').replace('\r\n', '\n')
    parts = re.findall(r'<[^>]*>[^<]*', text)
    return parts, [re.sub(r'\s+', ' ', re.match(r'<[^>]*>', p)[0]) for p in parts]


def merge_markup(base, ours, theirs):
    (_, kb), (ro, ko), (rt, kt) = split_tags(base), split_tags(ours), split_tags(theirs)
    where = {}
    for i, j, n in difflib.SequenceMatcher(None, kb, ko, autojunk=False).get_matching_blocks():
        for k in range(n):
            where[i + k] = j + k
    where[len(kb)] = len(ko)
    out = list(ro)
    edits = [op for op in difflib.SequenceMatcher(None, kb, kt, autojunk=False).get_opcodes() if op[0] != 'equal']
    for _, i1, i2, j1, j2 in reversed(edits):
        at = where[i1]
        assert [where[i] for i in range(i1, i2)] == list(range(at, at + i2 - i1))
        out[at:at + i2 - i1] = rt[j1:j2]
    print('markup edits merged:', len(edits))
    return ''.join(out).encode('utf-8')


def build_shellstyle(stock10, ours, stock11, dst):
    base = {tuple(p[:2]): b for p, b in load(stock10)}
    theirs = load(stock11)
    markup = next(b for p, b in theirs if p[:2] == ['UIFILE', 1])
    updates = []
    for p, b in load(ours):
        if p[:2] == ['UIFILE', 1]:
            b = merge_markup(base[('UIFILE', 1)], b, markup)
        updates.append((tuple(p), b))
    updates += [(tuple(p), recolor_image(b, True)) for p, b in theirs if p[0] == 'IMAGE']
    shutil.copyfile(ours, dst)
    write(dst, updates)
    R = {tuple(p): b for p, b in load(dst)}
    for key, b in updates:
        assert R[key] == b, key


def main(shell10, aero11, shell11):
    os.makedirs(os.path.join(THEME11, 'Shell', 'NormalColor'), exist_ok=True)
    build_style(os.path.join(THEME10, 'SHDark.msstyles'), aero11, os.path.join(THEME11, 'SHDark.msstyles'))
    build_shellstyle(shell10, os.path.join(THEME10, SHELLSTYLE), shell11, os.path.join(THEME11, SHELLSTYLE))


if __name__ == '__main__':
    main(*sys.argv[1:])
