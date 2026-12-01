"""Draws assets/icon.png and assets/icon.ico (crescent mark)."""
import os
from PIL import Image, ImageDraw

S = 1024
out = os.path.join(os.path.dirname(__file__), '..', 'assets')
img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([40, 40, S - 40, S - 40], radius=220, fill=(41, 41, 41, 255))
# crescent: blue disc with a background-colored disc cut out
moon = Image.new('L', (S, S), 0)
m = ImageDraw.Draw(moon)
m.ellipse([230, 230, 794, 794], fill=255)
m.ellipse([390, 150, 954, 714], fill=0)
img.paste((41, 128, 185, 255), (0, 0), moon)
img.resize((256, 256), Image.LANCZOS).save(os.path.join(out, 'icon.png'))
img.save(os.path.join(out, 'icon.ico'), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
