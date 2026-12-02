#!/usr/bin/env python3
"""Turn a Mocart post (4:5 or 1:1, product on the right) into a 16:9 store hero banner.

  .venv/bin/python scripts/compose_hero.py <in.png> <out.png> [--logo file.png] [--erase x0,y0,x1,y1]   (extra logo box to trim)

- trims away the logo Mocart stamps on its posts (a band at the top or bottom)
- widens the picture to 1600x900 by extending its own background on the left,
  keeping the product on the right
- puts the brand logo in the top-left corner
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1600, 900


def find_stamp(im):
    """Bounding box of Mocart's 'abra' mark: dark navy lettering in the top or bottom band."""
    w, h = im.size
    px = im.load()
    boxes = []
    for y0, y1 in ((0, int(h * .14)), (int(h * .86), h)):
        xs, ys = [], []
        for y in range(y0, y1, 2):
            for x in range(0, w, 2):
                r, g, b = px[x, y]
                if abs(r - 18) < 28 and abs(g - 31) < 28 and abs(b - 63) < 32 and b - r > 30:   # Mocart's navy lettering (#121F3F)
                    xs.append(x); ys.append(y)
        if len(xs) > 40:
            x0, x1, top, bot = min(xs), max(xs), min(ys), max(ys)
            tw, th = x1 - x0, bot - top
            if tw < w * .5 and th < h * .12:          # a word-sized mark, not part of the product
                boxes.append((max(0, x0 - int(tw * .62) - 14), max(0, top - int(th * .55) - 10),
                              min(w, x1 + 14), min(h, bot + int(th * .3) + 12)))
    return boxes


def compose(src, dst, logo_path, extra=()):
    im = Image.open(src).convert("RGB")
    # trim the band Mocart's logo sits in (top or bottom) rather than painting over it
    top, bottom = 0, im.height
    for x0, y0, x1, y1 in [*find_stamp(im), *extra]:
        if y1 < im.height / 2:
            top = max(top, y1 + 10)
        else:
            bottom = min(bottom, y0 - 10)
    im = im.crop((0, top, im.width, bottom))
    # scale to banner height, put it flush right
    pw = round(im.width * H / im.height)
    pic = im.resize((pw, H), Image.LANCZOS)
    x = W - pw
    # background for the left part: the picture's own left edge, stretched and softened
    edge = pic.crop((0, 0, 24, H)).resize((1, H), Image.LANCZOS)
    edge = edge.resize((1, 30), Image.LANCZOS).resize((1, H), Image.BICUBIC)   # keep the broad light, lose the bands
    canvas = edge.resize((W, H)).filter(ImageFilter.GaussianBlur(30))
    mask = Image.new("L", (pw, H), 255)        # soft seam where the picture meets the extension
    mask.paste(Image.linear_gradient("L").rotate(90, expand=True).resize((160, H)), (0, 0))
    canvas.paste(pic, (x, 0), mask)
    logo = Image.open(logo_path).convert("RGBA")
    lw = 240
    logo = logo.resize((lw, round(logo.height * lw / logo.width)), Image.LANCZOS)
    canvas.paste(logo, (60, 54), logo)
    canvas.save(dst, optimize=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    logo = os.path.join(ROOT, "images", "brand", "abra-logo.png")
    if "--logo" in args:
        i = args.index("--logo"); logo = args[i + 1]; del args[i:i + 2]
    extra = []
    while "--erase" in args:   # extra box to paint out, x0,y0,x1,y1 in the source picture's pixels
        i = args.index("--erase"); extra.append(tuple(int(v) for v in args[i + 1].split(","))); del args[i:i + 2]
    if len(args) != 2:
        sys.exit(__doc__)
    compose(args[0], args[1], logo, extra)
