r"""Makes the app icons for the installable app (PWA): frontend/public/icons/*.png

  python make_pwa_icons.py           the green "leaf" mark (same as the logo mark in the app)  <- default
  python make_pwa_icons.py --logo    your own logo from backend/brand/logo.png, centred on a white tile

Run it with the backend's Python (it has Pillow):   backend\.venv\Scripts\python.exe make_pwa_icons.py
Then commit the new files in frontend/public/icons and redeploy. Phones that already installed the app keep the
old icon until it is reinstalled.

Files written:
  icon-192.png, icon-512.png     rounded icons (Android / desktop)
  maskable-512.png               full square, the phone cuts its own shape (needs safe margins - handled here)
  apple-touch-icon.png (180)     iPhone home screen (full square; iOS rounds it itself)
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "frontend" / "public" / "icons"
SS = 4  # draw 4x bigger then shrink: smooth edges


def bezier(p0, p1, p2, p3, n=240):
    pts = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        pts.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return pts


# the leaf of the app's logo mark (24x24 grid): outline + vein
LEAF = bezier((5, 19), (5, 10), (10, 5), (20, 4)) + bezier((20, 4), (20, 14), (15, 19), (6, 19))
VEIN = bezier((5, 19), (7.5, 15), (10.5, 12.5), (14, 11))


def gradient_tile(size):
    """Diagonal green -> blue, like the logo mark in the app."""
    small = 64
    g = Image.new("RGB", (small, small))
    px = g.load()
    stops = [(0.0, (134, 239, 172)), (0.5, (34, 197, 94)), (1.0, (14, 165, 233))]
    for y in range(small):
        for x in range(small):
            t = min(1.0, (x + y) / (2 * (small - 1)) / 0.9)
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t <= t1:
                    k = (t - t0) / (t1 - t0)
                    px[x, y] = tuple(round(c0[i] + (c1[i] - c0[i]) * k) for i in range(3))
                    break
    return g.resize((size, size), Image.BICUBIC)


def draw_leaf(img, scale_ratio):
    """Draw the leaf centred, filling about `scale_ratio` of the icon."""
    S = img.width
    d = ImageDraw.Draw(img)
    unit = S * scale_ratio / 24.0
    off = (S - 24 * unit) / 2
    width = max(2, round(2.1 * unit * 1.25))
    r = width / 2
    for path in (LEAF, VEIN):
        # a dot at every point of the curve: a perfectly smooth, round-ended stroke
        for x, y in ((off + px * unit, off + py * unit) for px, py in path):
            d.ellipse((x - r, y - r, x + r, y + r), fill=(3, 20, 10))
    return img


def leaf_icon(size, rounded, content):
    big = size * SS
    tile = gradient_tile(big).convert("RGBA")
    draw_leaf(tile, content)
    if rounded:
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=int(big * 0.225), fill=255)
        tile.putalpha(mask)
    return tile.resize((size, size), Image.LANCZOS)


def logo_icon(size, rounded, content, logo):
    big = size * SS
    tile = Image.new("RGBA", (big, big), (255, 255, 255, 255))
    box = int(big * content)
    lg = logo.copy()
    lg.thumbnail((box, box), Image.LANCZOS)
    tile.alpha_composite(lg, ((big - lg.width) // 2, (big - lg.height) // 2))
    if rounded:
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=int(big * 0.225), fill=255)
        tile.putalpha(mask)
    return tile.resize((size, size), Image.LANCZOS)


def main():
    use_logo = "--logo" in sys.argv
    logo = None
    if use_logo:
        path = ROOT / "backend" / "brand" / "logo.png"
        if not path.exists():
            raise SystemExit("Sioni backend/brand/logo.png. Weka logo kwanza, au endesha bila --logo kupata alama ya jani.")
        logo = Image.open(path).convert("RGBA")
    OUT.mkdir(parents=True, exist_ok=True)

    def make(size, rounded, content):
        return logo_icon(size, rounded, content, logo) if use_logo else leaf_icon(size, rounded, content)

    make(192, True, 0.60 if not use_logo else 0.78).save(OUT / "icon-192.png", optimize=True)
    make(512, True, 0.60 if not use_logo else 0.78).save(OUT / "icon-512.png", optimize=True)
    make(512, False, 0.46 if not use_logo else 0.60).save(OUT / "maskable-512.png", optimize=True)  # keep clear of the phone's crop
    make(180, False, 0.58 if not use_logo else 0.74).convert("RGB").save(OUT / "apple-touch-icon.png", optimize=True)
    print(("Ikoni kutoka kwenye logo yako" if use_logo else "Ikoni za alama ya jani") + f" zimeandikwa kwenye {OUT}")


if __name__ == "__main__":
    main()
