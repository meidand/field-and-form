#!/usr/bin/env python3
"""Queue of image edits to make in Mocart, with an approval step before they go live.

The admin (scripts/admin_server.py) adds jobs: a prompt plus the product images to
edit. Claude processes the queue with Mocart (when you ask it to "process the Mocart
queue") and delivers each result here. Results wait in pending/ (never published)
until you press Approve in the admin.

Item statuses:  queued -> sent -> ready -> approved | rejected      (or failed)

For Claude, processing the queue (use the project's .venv python for deliver):
  python3 scripts/mocart_queue.py list                    # queued + sent items, as JSON
  python3 scripts/mocart_queue.py sent <item> <mocart-product-id> <piece-id>
  .venv/bin/python scripts/mocart_queue.py deliver <item> <png url or file>
  python3 scripts/mocart_queue.py fail <item> "what went wrong"
"""
import contextlib, fcntl, json, os, secrets, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
JOBS = os.path.join(ROOT, "data", "mocart_jobs.json")
PENDING = os.path.join(ROOT, "pending")
SLOTS = ("main", "hero", "marketing")
# size each slot is cropped to when a result is delivered
SIZES = {"main": (1200, 1200), "hero": (1600, 900), "marketing": (1080, 1350)}
OPEN = ("queued", "sent")


@contextlib.contextmanager
def locked():
    """Serialise changes between the admin server and the command line."""
    os.makedirs(os.path.dirname(JOBS), exist_ok=True)
    with open(JOBS + ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def load():
    try:
        return json.load(open(JOBS, encoding="utf-8"))
    except FileNotFoundError:
        return {"jobs": []}


def save(data):
    os.makedirs(os.path.dirname(JOBS), exist_ok=True)
    tmp = JOBS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, JOBS)


def find(data, item_id):
    for job in data["jobs"]:
        for it in job["items"]:
            if it["id"] == item_id:
                return job, it
    raise ValueError(f"No queue item {item_id}")


def _create_job(prompt, items, products):
    """items: [{productId, slot}]. products: catalogue list (to check ids and keep name/sku)."""
    prompt = (prompt or "").strip()
    if not prompt:
        raise ValueError("Write a prompt for Mocart.")
    if len(prompt) > 1000:
        raise ValueError("Keep the prompt under 1,000 characters.")
    by_id = {p["id"]: p for p in products}
    seen, clean = set(), []
    for it in items or []:
        pid, slot = it.get("productId"), it.get("slot")
        if pid not in by_id or slot not in SLOTS:
            raise ValueError(f"Unknown product or image: {pid} {slot}")
        if (pid, slot) in seen:
            continue
        seen.add((pid, slot))
        p = by_id[pid]
        clean.append({
            "id": "it_" + secrets.token_hex(5), "productId": pid, "slot": slot,
            "name": p["name"], "sku": p["sku"], "before": p["images"][slot],
            "status": "queued", "updated": now(),
        })
    if not clean:
        raise ValueError("Choose at least one product image.")
    if len(clean) > 60:
        raise ValueError("Send at most 60 images at a time.")
    data = load()
    job = {"id": "job_" + secrets.token_hex(4), "created": now(), "prompt": prompt, "items": clean}
    data["jobs"].insert(0, job)
    save(data)
    return job


def _set_status(item_id, status, **extra):
    data = load()
    _, it = find(data, item_id)
    it.update(status=status, updated=now(), **extra)
    save(data)
    return it


def _deliver(item_id, image_bytes):
    """Crop the Mocart result to the slot's shape and keep it in pending/ for approval."""
    from io import BytesIO
    from PIL import Image  # only needed here; the admin server doesn't import this function's deps
    data = load()
    _, it = find(data, item_id)
    im = Image.open(BytesIO(image_bytes)).convert("RGB")
    tw, th = SIZES[it["slot"]]
    w, h = im.size
    if w / h > tw / th:                   # too wide: trim the sides
        nw = round(h * tw / th); box = ((w - nw) // 2, 0, (w - nw) // 2 + nw, h)
    else:                                 # too tall: trim top and bottom equally
        nh = round(w * th / tw); box = (0, (h - nh) // 2, w, (h - nh) // 2 + nh)
    im = im.crop(box).resize((tw, th), Image.LANCZOS)
    os.makedirs(PENDING, exist_ok=True)
    rel = f"pending/{item_id}.png"
    im.save(os.path.join(ROOT, rel), optimize=True)
    it.update(status="ready", after=rel, updated=now())
    save(data)
    return it


def _approve(item_id):
    """Make the pending result the product's image. Caller rebuilds products.js and publishes."""
    sys.path.insert(0, HERE)
    import import_image
    data = load()
    _, it = find(data, item_id)
    if it["status"] != "ready":
        raise ValueError("Only results waiting for approval can be approved.")
    src = os.path.join(ROOT, it["after"])
    path = import_image.set_image(it["productId"], it["slot"], open(src, "rb").read())
    os.remove(src)
    it.update(status="approved", after=path, updated=now())
    save(data)
    return it


def _reject(item_id):
    data = load()
    _, it = find(data, item_id)
    if it["status"] not in ("ready", "queued", "failed"):
        raise ValueError("This item can't be rejected now.")
    if it.get("after", "").startswith("pending/"):
        p = os.path.join(ROOT, it["after"])
        if os.path.exists(p):
            os.remove(p)
        it.pop("after")
    it.update(status="rejected", updated=now())
    save(data)
    return it


def create_job(*a, **k):
    with locked():
        return _create_job(*a, **k)


def set_status(*a, **k):
    with locked():
        return _set_status(*a, **k)


def deliver(*a, **k):
    with locked():
        return _deliver(*a, **k)


def approve(*a, **k):
    with locked():
        return _approve(*a, **k)


def reject(*a, **k):
    with locked():
        return _reject(*a, **k)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    cmd = args[0]
    if cmd == "list":
        out = []
        for job in load()["jobs"]:
            for it in job["items"]:
                if it["status"] in OPEN:
                    out.append({**it, "jobId": job["id"], "prompt": job["prompt"]})
        print(json.dumps(out, indent=2, ensure_ascii=False))
    elif cmd == "sent" and len(args) == 4:
        print(json.dumps(set_status(args[1], "sent", mocartProductId=args[2], pieceId=args[3])))
    elif cmd == "deliver" and len(args) == 3:
        src = args[2]
        if src.startswith("http"):
            req = urllib.request.Request(src, headers={"User-Agent": "web-store-import/1.0"})
            raw = urllib.request.urlopen(req, timeout=60).read()
        else:
            raw = open(src, "rb").read()
        print(json.dumps(deliver(args[1], raw)))
    elif cmd == "fail" and len(args) == 3:
        print(json.dumps(set_status(args[1], "failed", note=args[2][:300])))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
