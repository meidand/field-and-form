#!/usr/bin/env python3
"""Download a real product photo from Pixabay for each product and build its
three images: main (1200x1200), hero (1600x900) and marketing (1080x1350).

Setup (once):
  1. Log in at pixabay.com; your free API key is shown at https://pixabay.com/api/docs/
  2. Save it in a file named .pixabay_key in the project folder
     (or set the PIXABAY_API_KEY environment variable).

Run from the project folder:
  .venv/bin/python scripts/fetch_photos.py               # fetch missing photos, rebuild images
  .venv/bin/python scripts/fetch_photos.py --next ID ... # swap a product's photo for the next search result
  .venv/bin/python scripts/fetch_photos.py --query ID "new words" [ID "words" ...]  # search again
  .venv/bin/python scripts/fetch_photos.py --rebuild     # only rebuild the 3 images from existing photos

Photo credits are kept in images/credits.json and shown on the site.
"""
import json, os, sys, time, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES = os.path.join(ROOT, "images")
CREDITS = os.path.join(IMAGES, "credits.json")
UA = "web-store-catalog-script/1.0"

# Search words where the product name alone finds poor matches.
QUERIES = {
    "pour-over-dripper": "pour over coffee dripper",
    "glass-pantry-jars": "glass storage jars kitchen",
    "beeswax-food-wraps": "beeswax wrap",
    "olive-wood-spoon-set": "wooden spoons",
    "chef-s-knife": "chef knife",
    "flatware-set": "cutlery set",
    "salt-cellar": "salt bowl",
    "walnut-serving-board": "wooden serving board",
    "tumbler-set": "drinking glasses",
    "linen-tea-towel": "linen kitchen towel",
    "linen-napkins": "linen napkins table",
    "waffle-bath-towel": "bath towel",
    "linen-pillow-cover": "linen cushion",
    "quilted-placemats": "placemat table setting",
    "linen-duvet-cover": "linen bedding",
    "taper-candle-pair": "taper candles",
    "cedar-jar-candle": "candle jar",
    "ceramic-incense-holder": "incense holder",
    "linen-room-spray": "spray bottle",
    "tealight-set": "tealight candles",
    "wick-trimmer": "candle wick trimmer",
    "olive-oil-soap": "handmade soap bar",
    "mineral-bath-salts": "bath salt",
    "wooden-bath-brush": "bath brush",
    "konjac-sponge": "natural sponge",
    "ceramic-soap-dish": "soap dish",
    "liquid-hand-wash": "hand soap pump bottle",
    "bath-soak": "bath milk soak",
    "bud-vase-trio": "bud vases",
    "round-wall-mirror": "round mirror",
    "linen-lampshade": "lamp shade",
    "catchall-tray": "jewelry tray",
    "oak-wall-clock": "wall clock",
    "dried-flower-bundle": "dried flowers",
    "letterpress-cards": "greeting cards",
    "desk-calendar": "desk calendar",
    "pencil-set": "pencils",
    "washi-tape-set": "washi tape",
    "envelope-set": "envelopes",
    "desk-organizer": "desk organizer",
    "heirloom-seed-collection": "seed packets",
    "brass-plant-mister": "plant mister",
    "kneeling-pad": "gardening",
    "twine-dispenser": "jute twine",
    "copper-herb-markers": "plant markers",
    "extra-virgin-olive-oil": "olive oil bottle",
    "loose-leaf-tea": "loose leaf tea",
    "whole-coffee-beans": "coffee beans",
    "fruit-preserves": "jam jar",
    "spice-blend": "spices",
    "dark-chocolate-bar": "chocolate bar",
    "enamel-camp-mug": "enamel mug",
    "insulated-bottle": "water bottle",
    "leather-key-fob": "leather keychain",
    "merino-wool-socks": "wool socks",
    "canvas-weekender": "duffel bag",
    "wicker-picnic-basket": "picnic basket",
    "steel-food-flask": "thermos",
    "folding-pocket-knife": "pocket knife",
}

# Site palette
TEXT, MUTED, LINE, WHITE = (62, 54, 56), (125, 116, 108), (236, 230, 226), (255, 255, 255)
SERIF = "/System/Library/Fonts/Supplemental/Georgia.ttf"
SANS = "/System/Library/Fonts/Helvetica.ttc"


# ---------------------------------------------------------------- data
def load_products():
    src = open(os.path.join(ROOT, "products.js"), encoding="utf-8").read()
    start = src.index("window.PRODUCTS = [") + len("window.PRODUCTS = ")
    end = src.index("];", start) + 1
    return json.loads(src[start:end])


def load_credits():
    try:
        return json.load(open(CREDITS))
    except FileNotFoundError:
        return {}


def save_credits(c):
    with open(CREDITS, "w") as f:
        json.dump(c, f, indent=2, ensure_ascii=False)


def api_key():
    k = os.environ.get("PIXABAY_API_KEY")
    path = os.path.join(ROOT, ".pixabay_key")
    if not k and os.path.exists(path):
        k = open(path).read().strip()
    if not k:
        sys.exit("No Pixabay key: save it in .pixabay_key or set PIXABAY_API_KEY.")
    return k


# ---------------------------------------------------------------- pixabay
def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:  # rate limit: 100 requests / minute
                time.sleep(20 * (attempt + 1))
                continue
            # never echo the URL: it contains the API key
            raise SystemExit(f"Pixabay request failed: HTTP {e.code} {e.reason}") from None


def fetch(p, key, credits, used, query=None):
    pid = p["id"]
    entry = credits.get(pid, {})
    rejected = set(entry.get("rejected", []))
    q = query or entry.get("query") or QUERIES.get(pid) or p["name"].lower()
    url = "https://pixabay.com/api/?" + urllib.parse.urlencode({
        "key": key, "q": q, "image_type": "photo", "per_page": 50, "safesearch": "true",
    })
    results = json.loads(get(url)).get("hits", [])
    time.sleep(0.7)
    # Rank results: favour photos tagged with every search word, avoid photos of people.
    words = [w for w in q.lower().split() if len(w) > 2]
    PEOPLE = {"woman", "man", "girl", "boy", "person", "people", "portrait", "model", "face", "child", "smoker"}

    def score(item):
        i, ph = item
        tags = ph.get("tags", "").lower()
        tagset = {t.strip() for t in tags.split(",")} | set(tags.replace(",", " ").split())
        hits = sum(1 for w in words if w in tags)
        return (hits == len(words)) * 50 + hits * 10 - 40 * bool(tagset & PEOPLE) - i * 0.2

    candidates = [ph for ph in results if ph["id"] not in rejected and ph["id"] not in used]
    ranked = sorted(enumerate(candidates), key=score, reverse=True)
    choice = ranked[0][1] if ranked else None
    if not choice:
        print(f"  !! {pid}: no unused result for '{q}'")
        return False
    data = get(choice["largeImageURL"])
    os.makedirs(os.path.join(IMAGES, pid), exist_ok=True)
    with open(os.path.join(IMAGES, pid, "photo.jpg"), "wb") as f:
        f.write(data)
    credits[pid] = {
        "source": "Pixabay", "photoId": choice["id"], "query": q,
        "photographer": choice["user"],
        "photographerUrl": f"https://pixabay.com/users/{choice['user']}-{choice['user_id']}/",
        "url": choice["pageURL"], "tags": choice.get("tags", ""),
        "rejected": sorted(rejected),
    }
    used.add(choice["id"])
    print(f"  {pid}: '{q}' -> {choice['pageURL']}")
    return True


# ---------------------------------------------------------------- compose
def font(path, size):
    return ImageFont.truetype(path, size)


def spaced(draw, xy, text, f, fill, spacing):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += draw.textlength(ch, font=f) + spacing


def spaced_width(draw, text, f, spacing):
    return sum(draw.textlength(ch, font=f) + spacing for ch in text) - spacing


def fit_lines(draw, text, path, max_size, min_size, max_w):
    """Largest size where text fits in one line, else two lines."""
    for size in range(max_size, min_size - 1, -2):
        f = font(path, size)
        if draw.textlength(text, font=f) <= max_w:
            return f, [text]
    words = text.split()
    for size in range(max_size, min_size - 1, -2):
        f = font(path, size)
        for i in range(len(words) - 1, 0, -1):
            a, b = " ".join(words[:i]), " ".join(words[i:])
            if draw.textlength(a, font=f) <= max_w and draw.textlength(b, font=f) <= max_w:
                return f, [a, b]
    return font(path, min_size), [text]


def compose(p):
    d = os.path.join(IMAGES, p["id"])
    photo = ImageOps.exif_transpose(Image.open(os.path.join(d, "photo.jpg")))
    if photo.mode in ("RGBA", "LA", "P"):
        # transparent cutout: place it on the soft stone background with some breathing room
        photo = photo.convert("RGBA")
        side = int(max(photo.size) * 1.25)
        bg = Image.new("RGBA", (side, side), (247, 245, 242, 255))
        bg.alpha_composite(photo, ((side - photo.width) // 2, (side - photo.height) // 2))
        photo = bg
    photo = photo.convert("RGB")

    # main: square product shot
    ImageOps.fit(photo, (1200, 1200), Image.LANCZOS).save(os.path.join(d, "main.jpg"), quality=86)

    # hero: full-bleed photo with a soft white panel on the left
    hero = ImageOps.fit(photo, (1600, 900), Image.LANCZOS, centering=(0.6, 0.5)).convert("RGBA")
    panel = Image.new("RGBA", hero.size, (0, 0, 0, 0))
    ImageDraw.Draw(panel).rectangle([0, 0, 700, 900], fill=(253, 251, 250, 232))
    hero = Image.alpha_composite(hero, panel).convert("RGB")
    dr = ImageDraw.Draw(hero)
    dr.line([(700, 0), (700, 900)], fill=LINE, width=2)
    cat = (p["subcategory"] or p["category"]).upper()
    name_f, lines = fit_lines(dr, p["name"], SERIF, 80, 52, 540)
    lh = int(name_f.size * 1.15)
    block = 40 + len(lines) * lh + 40 + 30
    y = (900 - block) // 2
    spaced(dr, (100, y), cat, font(SANS, 24), MUTED, 6)
    y += 52
    for ln in lines:
        dr.text((100, y), ln, font=name_f, fill=TEXT)
        y += lh
    y += 18
    dr.line([(100, y), (180, y)], fill=(180, 170, 172), width=2)
    dr.text((100, y + 24), p["brand"], font=font(SANS, 28), fill=MUTED)
    hero.save(os.path.join(d, "hero.jpg"), quality=86)

    # marketing: 4:5 social post
    mk = Image.new("RGB", (1080, 1350), WHITE)
    sq = ImageOps.fit(photo, (960, 960), Image.LANCZOS)
    mask = Image.new("L", sq.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 959, 959], radius=44, fill=255)
    mk.paste(sq, (60, 60), mask)
    dr = ImageDraw.Draw(mk)
    dr.rounded_rectangle([60, 60, 1019, 1019], radius=44, outline=LINE, width=2)
    dr.rounded_rectangle([100, 100, 250, 156], radius=28, fill=WHITE, outline=(201, 143, 155), width=2)
    f = font(SANS, 22)
    w = spaced_width(dr, "NEW", f, 5)
    spaced(dr, (175 - w / 2, 116), "NEW", f, TEXT, 5)
    name_f, lines = fit_lines(dr, p["name"], SERIF, 72, 44, 940)
    for i, ln in enumerate(reversed(lines)):
        dr.text((540, 1095 - i * int(name_f.size * 1.1)), ln, font=name_f, fill=TEXT, anchor="ms")
    dr.text((540, 1165), f"${p['price']}  ·  {p['brand']}", font=font(SANS, 34), fill=MUTED, anchor="ms")
    dr.text((540, 1255), "Shop now at Field & Form", font=font(SANS, 26), fill=(179, 170, 161), anchor="ms")
    mk.save(os.path.join(d, "marketing.jpg"), quality=86)

    # remove the old placeholder drawings
    for k in ("main", "hero", "marketing"):
        old = os.path.join(d, k + ".svg")
        if os.path.exists(old):
            os.remove(old)


# ---------------------------------------------------------------- main
def main():
    args = sys.argv[1:]
    products = load_products()
    by_id = {p["id"]: p for p in products}
    credits = load_credits()
    used = {c["photoId"] for c in credits.values()}

    if args[:1] == ["--rebuild"]:
        targets = []
    elif args[:1] == ["--next"]:
        key = api_key()
        targets = args[1:]
        for pid in targets:
            c = credits.get(pid)
            if c:
                c.setdefault("rejected", []).append(c["photoId"])
                used.discard(c["photoId"])
            fetch(by_id[pid], key, credits, used)
    elif args[:1] == ["--query"]:
        # --query ID "search words" [ID "search words" ...]
        key = api_key()
        pairs = args[1:]
        for pid, q in zip(pairs[::2], pairs[1::2]):
            c = credits.get(pid)
            if c:
                c.setdefault("rejected", []).append(c["photoId"])
                used.discard(c["photoId"])
            fetch(by_id[pid], key, credits, used, query=q)
    else:
        key = api_key()
        for p in products:
            if not os.path.exists(os.path.join(IMAGES, p["id"], "photo.jpg")):
                fetch(p, key, credits, used)
    save_credits(credits)

    built = 0
    for p in products:
        if os.path.exists(os.path.join(IMAGES, p["id"], "photo.jpg")):
            compose(p)
            built += 1
    print(f"Built images for {built}/{len(products)} products.")

    # Rewrite products.js with the new image paths and credits.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import generate_catalog
    generate_catalog.main()


if __name__ == "__main__":
    main()
