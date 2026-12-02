#!/usr/bin/env python3
"""Bring an edited image (e.g. a Mocart export) into the store.

  python3 scripts/import_image.py <product-id> <main|hero|marketing> <png/jpg URL or file>
  python3 scripts/import_image.py <product-id> <slot> --reset    # go back to the built image

The image is saved as images/<product-id>/<slot>-edited.<ext> and recorded in
images/overrides.json, so rebuilding photos (fetch_photos.py --rebuild) never
overwrites it. products.js is regenerated to point at it.
Then commit and push (GitHub Desktop) to publish.
"""
import json, os, shutil, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES = os.path.join(ROOT, "images")
OVERRIDES = os.path.join(IMAGES, "overrides.json")
SLOTS = ("main", "hero", "marketing")


def main():
    if len(sys.argv) != 4 or sys.argv[2] not in SLOTS:
        sys.exit(__doc__)
    pid, slot, src = sys.argv[1:]
    folder = os.path.join(IMAGES, pid)
    if not os.path.isdir(folder):
        sys.exit(f"No product folder images/{pid}")
    try:
        overrides = json.load(open(OVERRIDES))
    except FileNotFoundError:
        overrides = {}

    if src == "--reset":
        old = overrides.get(pid, {}).pop(slot, None)
        if old and os.path.exists(os.path.join(ROOT, old)):
            os.remove(os.path.join(ROOT, old))
        if pid in overrides and not overrides[pid]:
            del overrides[pid]
        print(f"{pid} {slot}: back to the built image")
    else:
        if src.startswith("http"):
            req = urllib.request.Request(src, headers={"User-Agent": "web-store-import/1.0"})
            data = urllib.request.urlopen(req, timeout=60).read()
        else:
            data = open(src, "rb").read()
        ext = ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".jpg" if data[:3] == b"\xff\xd8\xff" else ".webp" if data[8:12] == b"WEBP" else None
        if not ext:
            sys.exit("That file isn't a PNG, JPEG or WebP image.")
        for e in (".png", ".jpg", ".webp"):  # remove an older edit of this slot
            p = os.path.join(folder, f"{slot}-edited{e}")
            if os.path.exists(p):
                os.remove(p)
        rel = f"images/{pid}/{slot}-edited{ext}"
        with open(os.path.join(ROOT, rel), "wb") as f:
            f.write(data)
        overrides.setdefault(pid, {})[slot] = rel
        print(f"{pid} {slot}: now uses {rel} ({len(data) // 1024} KB)")

    with open(OVERRIDES, "w") as f:
        json.dump(overrides, f, indent=2)

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import generate_catalog
    generate_catalog.main()


if __name__ == "__main__":
    main()
