"""SH Dark colors and small pixel helpers (pure Python)."""
import colorsys

BG, NAV, PRI = 0x1E1E1E, 0x292929, 0x303030
ACCENT, ACCENT_DARK, ACCENT_LIGHT = 0x2980B9, 0x1F6391, 0x3498DB
GREEN, RED, YELLOW, PURPLE, ORANGE = 0x2ECC71, 0xE63A40, 0xC9B00F, 0x8E44AD, 0xE4684E

# hue ranges (degrees) -> palette color
FAMILIES = [((345, 360), RED), ((0, 10), RED), ((10, 35), ORANGE), ((35, 70), YELLOW),
            ((70, 170), GREEN), ((170, 255), ACCENT), ((255, 345), PURPLE)]


def rgb(c):
    return (c >> 16) & 255, (c >> 8) & 255, c & 255


def hls(c):
    r, g, b = rgb(c)
    return colorsys.rgb_to_hls(r / 255, g / 255, b / 255)


def family(h_deg):
    for (lo, hi), col in FAMILIES:
        if lo <= h_deg < hi:
            return col
    return ACCENT


def recolor_saturated(r, g, b, refs):
    """Map a saturated pixel onto its palette color, keeping relative shading.
    refs: {family_color: median lightness of that family in the source image}"""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    col = family(h * 360)
    fh, fl, fs = hls(col)
    nl = min(1.0, l * fl / refs.get(col, l or 1))
    nr, ng, nb = colorsys.hls_to_rgb(fh, nl, fs)
    return round(nr * 255), round(ng * 255), round(nb * 255)


def darken_surface(r, g, b, base=NAV):
    """Light surface -> dark (white becomes `base`), keeping hue."""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    bl = rgb(base)[0] / 255
    nl = max(0.0, min(1.0, bl + (1 - l) * 0.9))
    nr, ng, nb = colorsys.hls_to_rgb(h, nl, s * 0.5)
    return round(nr * 255), round(ng * 255), round(nb * 255)
