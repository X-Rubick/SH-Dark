"""Build SH Dark msstyles from the original Darker++ (Aerodark10) msstyles.
usage: python -I build.py <src.msstyles> <dst.msstyles> [report.txt]"""
import sys, os, io, struct, shutil, ctypes
from ctypes import wintypes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import ms, names, palette as P
from res import load

SYSFIX = {  # explicit system colors (classic Win32 apps: Hammer++, Control Panel, MFC dialogs)
    'SYS_SCROLLBAR': P.BG, 'SYS_BACKGROUND': P.BG, 'SYS_ACTIVECAPTION': P.NAV, 'SYS_INACTIVECAPTION': P.NAV,
    'SYS_GRADIENTACTIVECAPTION': P.NAV, 'SYS_GRADIENTINACTIVECAPTION': P.NAV,
    'SYS_MENU': P.NAV, 'SYS_MENUBAR': P.NAV, 'SYS_MENUTEXT': P.TEXT, 'SYS_MENUHILIGHT': P.ACCENT_DARK,
    'SYS_WINDOW': P.NAV, 'SYS_WINDOWTEXT': P.TEXT, 'SYS_WINDOWFRAME': P.BORDER,
    'SYS_CAPTIONTEXT': P.TEXT, 'SYS_INACTIVECAPTIONTEXT': P.TEXT2,
    'SYS_ACTIVEBORDER': P.NAV, 'SYS_INACTIVEBORDER': P.NAV, 'SYS_APPWORKSPACE': 0x181818,
    'SYS_HIGHLIGHT': P.ACCENT_DARK, 'SYS_HIGHLIGHTTEXT': 0xFFFFFF, 'SYS_HOTTRACKING': P.ACCENT_LIGHT,
    'SYS_BTNFACE': P.BG, 'SYS_BTNTEXT': P.TEXT, 'SYS_BTNHIGHLIGHT': P.HOVER, 'SYS_LIGHT3D': P.PRI,
    'SYS_BTNSHADOW': 0x161616, 'SYS_DKSHADOW3D': 0x121212, 'SYS_GRAYTEXT': 0x8A8A8A,
    'SYS_INFOBK': P.PRI, 'SYS_INFOTEXT': P.TEXT, 'SYS_BUTTONALTERNATEFACE': P.PRI,
}
TEXT_PROPS = {'TEXTCOLOR', 'GLYPHTEXTCOLOR', 'HEADING1TEXT', 'HEADING2TEXT', 'BODYTEXT', 'TEXTBORDERCOLOR'}
SKIP_CLASS = ('HC', 'HighContrast', 'Light::', 'Light')

# image fixes found in the audit (resource ids in Aerodark10.msstyles)
INVERT = [913, 914, 915, 844, 845, 846, 847, 848, 854, 855, 856, 857, 858, 550, 552, 554, 555, 556, 558,
          578, 588, 609, 615, 623, 683, 788, 884, 997, 1001, 869, 610, 611, 612, 613, 614]
GLYPH = [582, 583, 920, 805, 806, 807, 808, 1141, 1098, 1099, 1062, 1068, 1069,
         616, 617, 618, 619, 620, 678, 679, 680, 681]
PROGRESS_FILL = [660, 661, 664]
FORCE = {789: P.ORANGE, 1014: P.ORANGE, 1015: P.ORANGE}  # taskbar attention flash


def recolor_png(rid, data):
    im = Image.open(io.BytesIO(data))
    mode = im.mode
    im = im.convert('RGBA')
    a = np.asarray(im).astype(float) / 255
    rgb, al = a[..., :3], a[..., 3:]
    if rid in INVERT:
        rgb = P.invert_surface(rgb)
    elif rid in GLYPH:
        rgb = P.lighten_glyph(rgb)
    elif rid in PROGRESS_FILL:
        h, l, s = P.rgb_to_hls(rgb)
        g = P.rgb_to_hls(P.c2a(P.GREEN))
        rgb = P.hls_to_rgb(np.full_like(h, float(g[0])), np.clip(l * float(g[1]) / max(float(l.max()), 1e-6), 0, 1),
                           np.full_like(h, float(g[2])))
    elif rid in FORCE:
        h, l, s = P.rgb_to_hls(rgb)
        fh, fl, fs = P.rgb_to_hls(P.c2a(FORCE[rid]))
        sat = (s > 0.15)[..., None]
        rgb = np.where(sat, P.hls_to_rgb(np.full_like(h, float(fh)), l, np.full_like(h, float(fs))), P.unify(rgb))
    else:
        rgb = P.unify(rgb)
    out = np.concatenate([rgb, al], -1)
    o = Image.fromarray(np.clip(np.round(out * 255), 0, 255).astype(np.uint8), 'RGBA')
    b = io.BytesIO(); o.save(b, 'PNG', optimize=True)
    return b.getvalue()


def patch_variant(path, report):
    n, props, R = ms.parse(path)
    v = bytearray(R[('VARIANT', 'NORMAL')])
    changed = 0
    for off, h, d in props:
        if h[1] != 204:
            continue
        cls, nm = n[h[2]], names.pname(h[0])
        old = (d[0] << 16) | (d[1] << 8) | d[2]
        if nm in SYSFIX and cls == 'sysmetrics':
            new = SYSFIX[nm]
        elif nm.startswith('SYS_') or any(s in cls for s in SKIP_CLASS):
            continue
        elif nm in TEXT_PROPS or nm.endswith('TEXT') or nm == 'TEXTSHADOWCOLOR' and False:
            new = P.fix_text(old)
        elif nm in ('TEXTSHADOWCOLOR', 'SHADOWCOLOR', 'GLOWCOLOR', 'TRANSPARENTCOLOR', 'GLYPHTRANSPARENT'):
            continue  # magenta keys / shadows stay
        else:
            new = P.fix_fill(old)
        if new != old:
            v[off + 32:off + 35] = bytes(((new >> 16) & 255, (new >> 8) & 255, new & 255))
            changed += 1
            report.append('%s.%d.%d.%s %06x -> %06x' % (cls, h[3], h[4], nm, old, new))
    return bytes(v), changed


k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.BeginUpdateResourceW.restype = wintypes.HANDLE
k32.BeginUpdateResourceW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL]
k32.UpdateResourceW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD, ctypes.c_void_p, wintypes.DWORD]
k32.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]


def _id(x):
    return ctypes.c_void_p(x) if isinstance(x, int) else ctypes.cast(ctypes.c_wchar_p(x), ctypes.c_void_p)


def write(dst, updates):
    h = k32.BeginUpdateResourceW(dst, False)
    if not h:
        raise OSError(ctypes.get_last_error())
    keep = []
    for (t, name, lang), data in updates:
        buf = ctypes.create_string_buffer(data, len(data)); keep.append(buf)
        tt, nn = _id(t), _id(name); keep += [tt, nn]
        if not k32.UpdateResourceW(h, tt, nn, lang, buf, len(data)):
            raise OSError('UpdateResource %s %s: %d' % (t, name, ctypes.get_last_error()))
    if not k32.EndUpdateResourceW(h, False):
        raise OSError('EndUpdateResource %d' % ctypes.get_last_error())


def main(src, dst, rep=None):
    shutil.copyfile(src, dst)
    report = []
    full = load(src)
    variant, nchg = patch_variant(src, report)
    updates = []
    nimg = 0
    for p, b in full:
        if p[0] == 'VARIANT' and p[1] == 'NORMAL':
            updates.append(((p[0], p[1], p[2]), variant))
        elif p[0] == 'IMAGE':
            nb = recolor_png(p[1], b)
            updates.append(((p[0], p[1], p[2]), nb)); nimg += 1
    write(dst, updates)
    # verify
    n2, props2, R2 = ms.parse(dst)
    assert R2[('VARIANT', 'NORMAL')] == variant
    for (t, nm, lang), data in updates:
        assert R2[(t, nm)] == data, (t, nm)
    print('colors changed:', nchg, ' images recolored:', nimg, ' props:', len(props2))
    if rep:
        open(rep, 'w').write('\n'.join(report))


if __name__ == '__main__':
    main(*sys.argv[1:])
