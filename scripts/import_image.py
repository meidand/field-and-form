#!/usr/bin/env python3
"""Bring an edited image (e.g. a Mocart export) into the store.

  python3 scripts/import_image.py <product-id> <main|hero|marketing> <png/jpg URL or file>
  python3 scripts/import_image.py <product-id> <slot> --reset    # go back to the built image

The image is saved as images/<product-id>/<slot>-edited.<ext> and recorded in
images/overrides.json, so rebuilding photos (fetch_photos.py --rebuild) never
overwrites it. products.js is regenerated to point at it.
The admin (scripts/admin_server.py) uses the same functions for its image uploads.
Then commit and push (GitHub Desktop) to publish.
"""
import json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES = os.path.join(ROOT, "images")
OVERRIDES = os.path.join(IMAGES, "overrides.json")
SLOTS = ("main", "hero", "marketing")
EXTS = (".png", ".jpg", ".webp")


def image_ext(data):
    """File extension for PNG / JPEG / WebP bytes, or None for anything else."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def load_overrides():
    try:
        return json.load(open(OVERRIDES))
    except FileNotFoundError:
        return {}


def _save_overrides(overrides):
    with open(OVERRIDES, "w") as f:
        json.dump(overrides, f, indent=2)


def _check(pid, slot):
    if slot not in SLOTS:
        raise ValueError(f"Image slot must be one of {', '.join(SLOTS)}")
    if not os.path.isdir(os.path.join(IMAGES, pid)) or os.sep in pid or pid.startswith("."):
        raise ValueError(f"No product folder images/{pid}")


def set_image(pid, slot, data):
    """Save image bytes as <slot>-edited.<ext> for the product. Returns the relative path."""
    _check(pid, slot)
    ext = image_ext(data)
    if not ext:
        raise ValueError("That file isn't a PNG, JPEG or WebP image.")
    folder = os.path.join(IMAGES, pid)
    for e in EXTS:  # remove an older edit of this slot
        p = os.path.join(folder, f"{slot}-edited{e}")
        if os.path.exists(p):
            os.remove(p)
    rel = f"images/{pid}/{slot}-edited{ext}"
    with open(os.path.join(ROOT, rel), "wb") as f:
        f.write(data)
    overrides = load_overrides()
    overrides.setdefault(pid, {})[slot] = rel
    _save_overrides(overrides)
    return rel


def reset_image(pid, slot):
    """Drop the edited image for this slot so the built image is used again."""
    _check(pid, slot)
    overrides = load_overrides()
    old = overrides.get(pid, {}).pop(slot, None)
    if old and os.path.exists(os.path.join(ROOT, old)):
        os.remove(os.path.join(ROOT, old))
    if pid in overrides and not overrides[pid]:
        del overrides[pid]
    _save_overrides(overrides)


def rebuild():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import generate_catalog
    generate_catalog.main()


def main():
    if len(sys.argv) != 4 or sys.argv[2] not in SLOTS:
        sys.exit(__doc__)
    pid, slot, src = sys.argv[1:]
    try:
        if src == "--reset":
            reset_image(pid, slot)
            print(f"{pid} {slot}: back to the built image")
        else:
            if src.startswith("http"):
                req = urllib.request.Request(src, headers={"User-Agent": "web-store-import/1.0"})
                data = urllib.request.urlopen(req, timeout=60).read()
            else:
                data = open(src, "rb").read()
            rel = set_image(pid, slot, data)
            print(f"{pid} {slot}: now uses {rel} ({len(data) // 1024} KB)")
    except ValueError as e:
        sys.exit(str(e))
    rebuild()


if __name__ == "__main__":
    main()
