"""SH Dark palette and color-transform rules."""
import numpy as np

BG, NAV, PRI = 0x1E1E1E, 0x292929, 0x303030
HOVER, PRESS, BORDER = 0x3A3A3A, 0x262626, 0x3A3A3A
TEXT, TEXT2, DISABLED = 0xE6E6E6, 0x9A9A9A, 0x6E6E6E
ACCENT, ACCENT_LIGHT, ACCENT_DARK = 0x2980B9, 0x3498DB, 0x1F6391
GREEN, RED, YELLOW, PURPLE, ORANGE = 0x2ECC71, 0xE63A40, 0xC9B00F, 0x8E44AD, 0xE4684E


def rgb(c):
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255)


# hue families -> palette colors  (deg ranges)
FAMILIES = [((345, 360), RED), ((0, 10), RED), ((10, 35), ORANGE), ((35, 70), YELLOW),
            ((70, 170), GREEN), ((170, 255), ACCENT), ((255, 345), PURPLE)]

# neutral gray ramp anchors (old -> new), lines the old theme's grays up with the palette's
GRAY = [(0, 0), (0x12, 0x12), (0x1a, 0x18), (0x20, 0x1E), (0x2d, 0x29), (0x33, 0x30),
        (0x3d, 0x3A), (0x4c, 0x46), (0x94, 0x9A), (0xd4, 0xE6), (0xff, 0xff)]
_gx, _gy = zip(*GRAY)


def gray_map(v):
    return np.interp(v, _gx, _gy)


def rgb_to_hls(a):
    """a: float array [...,3] in 0..1 -> h(0..360), l, s"""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    l = (mx + mn) / 2
    d = mx - mn
    s = np.where(d == 0, 0, d / np.where(l < 0.5, mx + mn, 2 - mx - mn + 1e-12) + 0)
    s = np.nan_to_num(s)
    dd = np.where(d == 0, 1, d)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60
    h = np.where(d == 0, 0, h)
    return h, l, s


def hls_to_rgb(h, l, s):
    c = (1 - np.abs(2 * l - 1)) * s
    hp = (h % 360) / 60
    x = c * (1 - np.abs(hp % 2 - 1))
    z = np.zeros_like(h)
    conds = [(hp < 1), (hp < 2), (hp < 3), (hp < 4), (hp < 5), (hp >= 5)]
    rs = [c, x, z, z, x, c]; gs = [x, c, c, x, z, z]; bs = [z, z, x, c, c, x]
    r = np.select(conds, rs); g = np.select(conds, gs); b = np.select(conds, bs)
    m = l - c / 2
    return np.stack([r + m, g + m, b + m], -1)


_fam_h, _fam_s = [], []
for (lo, hi), col in FAMILIES:
    h, l, s = rgb_to_hls(np.array(rgb(col), float) / 255)
    _fam_h.append(float(h)); _fam_s.append(float(s))


def family_index(h):
    idx = np.zeros(h.shape, int)
    for i, ((lo, hi), _) in enumerate(FAMILIES):
        idx = np.where((h >= lo) & (h < hi), i, idx)
    return idx


def unify(arr, sat_min=0.15):
    """arr float [...,3] 0..1. Saturated pixels -> palette hue family (keep lightness);
    neutral pixels -> gray ramp."""
    h, l, s = rgb_to_hls(arr)
    fi = family_index(h)
    fh = np.array(_fam_h)[fi]; fs = np.array(_fam_s)[fi]
    sat = (s >= sat_min) & (l > 0.04) & (l < 0.97)
    out_sat = hls_to_rgb(fh, l, np.maximum(fs * 0.9, np.minimum(s, fs)))
    # neutrals: map luminance through the gray ramp, keep tiny tint out
    lum = arr.mean(-1) * 255
    g = gray_map(lum)[..., None] / 255
    neutral = np.repeat(g, 3, -1)
    return np.where(sat[..., None], out_sat, neutral)


def invert_surface(arr):
    """Light surface (white/light-blue Aero piece) -> dark surface; dark glyphs -> light.
    Keeps hue so blue selections become accent-tinted."""
    h, l, s = rgb_to_hls(arr)
    nl = np.clip(0.115 + (1 - l) * 0.9, 0, 1)
    ns = np.where(nl < 0.35, s * 0.55, s)
    out = hls_to_rgb(h, nl, ns)
    return unify(out)


def lighten_glyph(arr):
    """Black/navy glyph meant for light backgrounds -> light glyph (darker stays brighter)."""
    h, l, s = rgb_to_hls(arr)
    nl = np.clip(0.25 + (1 - l) * 0.55, 0, 1)
    return unify(hls_to_rgb(h, nl, s))


# ---- single-color (theme property) rules ----
def c2a(c):
    return np.array(rgb(c), float) / 255


def a2c(a):
    a = np.clip(np.round(np.asarray(a) * 255), 0, 255).astype(int)
    return (a[0] << 16) | (a[1] << 8) | a[2]


def lum(c):
    r, g, b = c2a(c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def is_neutral(c):
    h, l, s = rgb_to_hls(c2a(c))
    return float(s) < 0.15 or float(l) < 0.04 or float(l) > 0.97


def fix_text(c):
    if not is_neutral(c):
        a = unify(c2a(c))
        h, l, s = rgb_to_hls(a)
        if float(l) < 0.55:  # dark link/heading on dark bg
            a = hls_to_rgb(h, np.array(0.55), s)
        return a2c(a)
    L = lum(c)
    if L < 0.30:
        return TEXT
    if L < 0.42:
        return DISABLED
    return a2c(unify(c2a(c)))


def fix_fill(c):
    if not is_neutral(c):
        a = unify(c2a(c))
        h, l, s = rgb_to_hls(a)
        if float(l) > 0.62:  # pastel fill -> accent-tinted dark
            fam = unify(c2a(c))
            a = c2a(BG) * 0.72 + hls_to_rgb(h, np.array(0.45), s) * 0.28
        return a2c(a)
    L = lum(c)
    if L > 0.6:
        return PRI if L < 0.97 else NAV
    return a2c(unify(c2a(c)))
