#!/usr/bin/env python3
"""Generate the placeholder catalog: products.js plus 3 SVG images per product.

Run from the project folder:  python3 scripts/generate_catalog.py
WARNING: this overwrites products.js and everything in images/. Once you start
editing products.js by hand or adding real photos, stop using this script.
"""
import json, os, re, colorsys, shutil
from html import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STORE = {
    "name": "Field & Form",
    "tagline": "Small-batch goods for everyday rituals.",
    "currency": "USD",
    "contactEmail": "hello@example.com",
}

# (category, hue, icon, {subcategory: [(name, price, description), ...]} or [products])
CATALOG = [
    ("Kitchen", 25, "pot", {
        "Cookware": [
            ("Cast Iron Skillet", 68, "Pre-seasoned 10-inch skillet that goes from stovetop to oven to table."),
            ("Enameled Dutch Oven", 165, "5.5-quart enameled cast iron for braises, soups and bread."),
        ],
        "Knives & Tools": [
            ("Chef's Knife", 120, "8-inch carbon steel blade with an oiled oak handle."),
            ("Olive Wood Spoon Set", 34, "Three hand-carved spoons cut from fallen olive branches."),
        ],
        "Bakeware": [
            ("Ceramic Pie Dish", 42, "Deep 9-inch stoneware dish with a fluted rim."),
            ("Stoneware Loaf Pan", 38, "Even-heating loaf pan for sandwich bread and banana cake."),
        ],
        "Storage": [
            ("Glass Pantry Jars", 46, "Set of three borosilicate jars with beechwood lids."),
            ("Beeswax Food Wraps", 22, "Reusable cotton wraps in three sizes, coated in beeswax and jojoba."),
        ],
        "Coffee & Tea": [
            ("Pour-Over Dripper", 36, "Porcelain cone dripper that fits most mugs and carafes."),
            ("Cast Iron Teapot", 78, "Enamel-lined 24 oz teapot with a stainless steel infuser."),
        ],
    }),
    ("Tableware", 200, "plate", [
        ("Stoneware Mug", 28, "Hand-thrown, 12 oz, with a speckled matte glaze. Dishwasher safe."),
        ("Dinner Plate Set", 96, "Four 10.5-inch stoneware plates with a raw clay rim."),
        ("Pasta Bowl", 26, "Wide, shallow bowl sized for pasta, salads and grain bowls."),
        ("Wine Glasses", 54, "Pair of hand-blown, lead-free glasses with a thin rim."),
        ("Tumbler Set", 40, "Four recycled-glass tumblers with a faint green tint."),
        ("Serving Platter", 58, "Oval 16-inch platter for roasts and shared plates."),
        ("Butter Dish", 32, "Covered ceramic dish that keeps a full stick soft and fresh."),
        ("Salt Cellar", 24, "Marble cellar with a swivel lid and tiny wooden spoon."),
        ("Flatware Set", 88, "Five-piece brushed steel setting with a weighty feel."),
        ("Walnut Serving Board", 64, "Solid black walnut, finished with food-safe oil and wax."),
    ]),
    ("Textiles", 140, "cloth", [
        ("Linen Tea Towel", 18, "Stonewashed European linen that gets softer with every wash."),
        ("Wool Throw", 120, "Woven merino throw, 130 x 180 cm, in undyed oatmeal."),
        ("Linen Napkins", 36, "Set of four napkins with mitered corners."),
        ("Table Runner", 48, "Heavyweight linen runner, 40 x 200 cm."),
        ("Waffle Bath Towel", 44, "Quick-drying Turkish cotton in a deep waffle weave."),
        ("Cotton Apron", 42, "Cross-back canvas apron with two deep pockets."),
        ("Linen Pillow Cover", 38, "50 x 50 cm cover with a hidden zip closure."),
        ("Quilted Placemats", 34, "Set of four hand-quilted cotton placemats."),
        ("Wool Blanket", 185, "Queen-size blanket woven in a Welsh family mill."),
        ("Linen Duvet Cover", 210, "Garment-washed linen duvet cover with coconut buttons."),
    ]),
    ("Candles & Scent", 45, "candle", [
        ("Beeswax Candle", 24, "Pure beeswax pillar, cotton wick, about 40 hours of burn time."),
        ("Taper Candle Pair", 16, "Two hand-dipped 10-inch tapers that burn drip-free."),
        ("Cedar Jar Candle", 34, "Soy wax with cedar, vetiver and smoke in a reusable glass jar."),
        ("Reed Diffuser", 42, "Fig and green tea diffuser that lasts about three months."),
        ("Incense Sticks", 14, "Forty hand-rolled sticks of sandalwood and hinoki."),
        ("Ceramic Incense Holder", 22, "Small glazed dish that catches falling ash."),
        ("Brass Candle Holder", 36, "Solid brass holder that fits standard tapers."),
        ("Linen Room Spray", 20, "Clean cotton and lavender mist for rooms and bedding."),
        ("Tealight Set", 18, "Twenty-four beeswax tealights in aluminium-free cups."),
        ("Wick Trimmer", 26, "Blackened steel trimmer for a clean, even flame."),
    ]),
    ("Bath & Body", 320, "bottle", [
        ("Olive Oil Soap", 12, "Cold-process bar made with olive oil and sea salt."),
        ("Hand Cream", 24, "Rich shea and calendula cream in a recyclable tin tube."),
        ("Body Oil", 38, "Lightweight blend of jojoba, almond and rosehip."),
        ("Mineral Bath Salts", 28, "Magnesium flakes and pink salt with eucalyptus."),
        ("Wooden Bath Brush", 30, "Long-handled beech brush with natural bristles."),
        ("Konjac Sponge", 10, "Gentle plant-fiber sponge for daily cleansing."),
        ("Ceramic Soap Dish", 18, "Draining dish that keeps bars dry between uses."),
        ("Lip Balm", 8, "Beeswax and cocoa butter balm, lightly scented with mint."),
        ("Liquid Hand Wash", 22, "Gentle castile wash with bergamot and rosemary."),
        ("Bath Soak", 26, "Oat milk and chamomile soak for dry skin."),
    ]),
    ("Home Decor", 15, "vase", [
        ("Ceramic Vase", 58, "Wheel-thrown vase with an ash glaze, 25 cm tall."),
        ("Bud Vase Trio", 44, "Three small vases for single stems and cuttings."),
        ("Woven Basket", 52, "Seagrass basket for blankets, toys or plants."),
        ("Round Wall Mirror", 145, "60 cm mirror in a slim oak frame."),
        ("Brass Bookends", 68, "Pair of weighted solid brass bookends."),
        ("Dried Flower Bundle", 32, "Seasonal mix of wheat, lavender and grasses."),
        ("Linen Lampshade", 72, "Drum shade in natural linen, 35 cm wide."),
        ("Catchall Tray", 28, "Leather tray for keys, rings and coins."),
        ("Oak Wall Clock", 86, "Silent-sweep clock with a solid oak face."),
        ("Picture Frame", 34, "Oak frame with museum glass, 8 x 10 inch."),
    ]),
    ("Stationery", 230, "notebook", [
        ("Notebook Set", 22, "Three A5 notebooks with dot-grid pages and lay-flat binding."),
        ("Fountain Pen", 48, "Brass-barrel pen with a fine steel nib."),
        ("Letterpress Cards", 18, "Six blank cards printed on cotton paper."),
        ("Leather Journal", 56, "Refillable vegetable-tanned leather cover with an A5 insert."),
        ("Desk Calendar", 24, "Twelve risograph-printed monthly pages."),
        ("Pencil Set", 14, "Twelve cedar pencils in assorted graphite grades."),
        ("Brass Ruler", 26, "Solid 15 cm ruler that patinas over time."),
        ("Washi Tape Set", 16, "Five rolls of Japanese paper tape in muted tones."),
        ("Envelope Set", 15, "Twenty-five recycled-paper envelopes with liners."),
        ("Desk Organizer", 62, "Walnut tray with slots for pens, cards and phone."),
    ]),
    ("Garden", 100, "planter", [
        ("Terracotta Planter", 32, "Hand-pressed Italian terracotta, 20 cm."),
        ("Watering Can", 48, "Galvanized steel can with a long brass rose."),
        ("Pruning Shears", 42, "Bypass pruners with replaceable carbon steel blades."),
        ("Garden Gloves", 24, "Goatskin gloves with a breathable canvas back."),
        ("Heirloom Seed Collection", 20, "Ten packets of easy-grow vegetable and herb seeds."),
        ("Hanging Planter", 38, "Glazed ceramic pot with a macrame hanger."),
        ("Brass Plant Mister", 30, "Fine-mist sprayer for humidity-loving plants."),
        ("Kneeling Pad", 22, "Waxed-canvas pad filled with recycled foam."),
        ("Twine Dispenser", 28, "Cast iron holder with a roll of jute twine."),
        ("Copper Herb Markers", 18, "Set of eight stamped copper plant markers."),
    ]),
    ("Pantry", 35, "jar", [
        ("Wildflower Honey", 16, "Raw, unfiltered honey from a single family apiary."),
        ("Extra Virgin Olive Oil", 28, "Early-harvest oil from a single estate, 500 ml."),
        ("Flaky Sea Salt", 12, "Hand-harvested pyramid flakes for finishing."),
        ("Loose Leaf Tea", 18, "Organic black tea with bergamot, 100 g tin."),
        ("Whole Coffee Beans", 20, "Medium-roast single origin, 340 g."),
        ("Fruit Preserves", 14, "Small-batch apricot preserves with vanilla."),
        ("Maple Syrup", 22, "Grade A dark syrup from a Vermont sugarhouse."),
        ("Spice Blend", 12, "Smoky za'atar blend for roasting and dipping."),
        ("Dark Chocolate Bar", 9, "72% single-origin cacao with a touch of sea salt."),
        ("Granola", 14, "Maple-toasted oats, pecans and dried cherries."),
    ]),
    ("Travel & Outdoor", 175, "bag", [
        ("Canvas Tote", 38, "Heavy waxed-canvas tote with leather handles."),
        ("Enamel Camp Mug", 18, "Speckled enamel mug that survives the campfire."),
        ("Picnic Blanket", 78, "Wool blanket with a waterproof backing that rolls up."),
        ("Insulated Bottle", 34, "Double-wall steel bottle that keeps drinks cold for 24 hours."),
        ("Leather Key Fob", 16, "Hand-stitched bridle leather with a brass ring."),
        ("Merino Wool Socks", 22, "Cushioned hiking socks that resist odor."),
        ("Canvas Weekender", 145, "Carry-on duffel in waxed canvas and leather."),
        ("Wicker Picnic Basket", 92, "Willow basket with service for two."),
        ("Steel Food Flask", 40, "Vacuum flask that keeps soup hot for 12 hours."),
        ("Folding Pocket Knife", 54, "Compact knife with an olive wood handle."),
    ]),
]


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def color(h, l, s):
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, l, s)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


# ---- icons: drawn in a 200x200 box, using c (main), d (dark), w (light) ----
def icon(kind, c, d, w):
    return {
        "pot": f'<rect x="30" y="80" width="140" height="90" rx="18" fill="{c}"/><rect x="20" y="70" width="160" height="18" rx="9" fill="{d}"/>'
               f'<rect x="85" y="52" width="30" height="18" rx="6" fill="{d}"/><rect x="4" y="100" width="30" height="12" rx="6" fill="{d}"/><rect x="166" y="100" width="30" height="12" rx="6" fill="{d}"/>',
        "plate": f'<ellipse cx="100" cy="110" rx="92" ry="60" fill="{w}"/><ellipse cx="100" cy="110" rx="92" ry="60" fill="none" stroke="{d}" stroke-width="4"/>'
                 f'<ellipse cx="100" cy="108" rx="58" ry="36" fill="{c}"/>',
        "cloth": f'<rect x="30" y="40" width="140" height="130" rx="6" fill="{c}"/><rect x="30" y="40" width="140" height="26" fill="{d}"/>'
                 f'<path d="M30 100h140M30 130h140" stroke="{w}" stroke-width="6" opacity=".6"/>',
        "candle": f'<rect x="60" y="60" width="80" height="120" rx="8" fill="{c}"/><path d="M100 18c14 18 14 30 0 38c-14-8-14-20 0-38z" fill="#ecc3a0"/>'
                  f'<rect x="97" y="48" width="6" height="14" fill="{d}"/><ellipse cx="100" cy="62" rx="40" ry="8" fill="{w}" opacity=".5"/>',
        "bottle": f'<rect x="55" y="70" width="90" height="115" rx="16" fill="{c}"/><rect x="80" y="40" width="40" height="34" fill="{d}"/>'
                  f'<rect x="75" y="20" width="50" height="22" rx="5" fill="{d}"/><rect x="68" y="105" width="64" height="44" rx="4" fill="{w}"/>',
        "vase": f'<path d="M75 25h50v20c0 15 35 35 35 80c0 40-25 60-60 60s-60-20-60-60c0-45 35-65 35-80z" fill="{c}"/>'
                f'<rect x="72" y="20" width="56" height="10" rx="4" fill="{d}"/><path d="M50 120q50 20 100 0" stroke="{w}" stroke-width="6" fill="none" opacity=".6"/>',
        "notebook": f'<rect x="40" y="25" width="120" height="155" rx="8" fill="{c}"/><rect x="40" y="25" width="18" height="155" fill="{d}"/>'
                    f'<rect x="80" y="60" width="60" height="30" rx="3" fill="{w}"/><rect x="140" y="25" width="8" height="70" fill="{d}"/>',
        "planter": f'<path d="M45 95h110l-15 85h-80z" fill="{c}"/><rect x="38" y="85" width="124" height="20" rx="4" fill="{d}"/>'
                   f'<path d="M100 85c-5-30-30-45-50-45c5 25 25 40 50 45zM100 85c5-35 30-55 55-55c-5 30-30 50-55 55z" fill="#b5c2a5"/>',
        "jar": f'<rect x="45" y="60" width="110" height="125" rx="20" fill="{c}"/><rect x="50" y="30" width="100" height="32" rx="6" fill="{d}"/>'
               f'<rect x="62" y="100" width="76" height="50" rx="4" fill="{w}"/>',
        "bag": f'<path d="M70 70v-20a30 30 0 0 1 60 0v20" stroke="{d}" stroke-width="10" fill="none"/><rect x="35" y="65" width="130" height="120" rx="10" fill="{c}"/>'
               f'<rect x="35" y="65" width="130" height="28" fill="{d}" opacity=".5"/>',
    }[kind]


def place(svg_icon, x, y, size):
    s = size / 200
    return f'<g transform="translate({x} {y}) scale({s})">{svg_icon}</g>'


def img_main(p, ic, pal):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" width="1000" height="1000">
<rect width="1000" height="1000" fill="{pal['bg']}"/>
<ellipse cx="500" cy="800" rx="300" ry="36" fill="#5a4a55" opacity=".06"/>
{place(ic, 200, 180, 600)}
</svg>'''


def img_hero(p, ic, pal):
    name, cat = escape(p["name"]), escape((p["subcategory"] or p["category"]).upper())
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" width="1600" height="900">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{pal['g1']}"/><stop offset="1" stop-color="{pal['g2']}"/></linearGradient></defs>
<rect width="1600" height="900" fill="url(#g)"/>
<circle cx="1150" cy="450" r="330" fill="#fff" opacity=".55"/>
<circle cx="1150" cy="450" r="330" fill="none" stroke="#fff" stroke-width="2"/>
{place(ic, 870, 170, 560)}
<text x="120" y="360" fill="#7d746c" font-family="Helvetica, Arial, sans-serif" font-size="28" font-weight="300" letter-spacing="8">{cat}</text>
<text x="120" y="460" fill="#3e3638" font-family="Georgia, serif" font-size="{min(88, int(640 / (0.5 * len(p['name']))))}">{name}</text>
<line x1="120" y1="505" x2="200" y2="505" stroke="#3e3638" stroke-width="1.5" opacity=".4"/>
<text x="120" y="560" fill="#7d746c" font-family="Helvetica, Arial, sans-serif" font-size="30" font-weight="300">{escape(STORE['name'])}</text>
</svg>'''


def img_marketing(p, ic, pal):
    name = escape(p["name"])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1350" width="1080" height="1350">
<rect width="1080" height="1350" fill="#ffffff"/>
<rect x="60" y="60" width="960" height="860" rx="44" fill="{pal['g1']}" stroke="#ece6e2" stroke-width="2"/>
{place(ic, 240, 200, 600)}
<rect x="100" y="100" width="150" height="56" rx="28" fill="#ffffff" stroke="{pal['d']}" stroke-width="1.5"/>
<text x="175" y="137" text-anchor="middle" fill="#3e3638" font-family="Helvetica, Arial, sans-serif" font-size="24" font-weight="400" letter-spacing="5">NEW</text>
<text x="540" y="1060" text-anchor="middle" fill="#3e3638" font-family="Georgia, serif" font-size="{min(76, int(880 / (0.5 * len(p['name']))))}">{name}</text>
<text x="540" y="1140" text-anchor="middle" fill="#7d746c" font-family="Helvetica, Arial, sans-serif" font-size="36" font-weight="300">${p['price']}  ·  Shop now at {escape(STORE['name'])}</text>
</svg>'''


# Brand palette: (hue, saturation). Categories cycle through pink, lilac, stone.
TONES = [(350, .42), (268, .30), (28, .14)]


def palette(cat_index, n):
    hue, sat = TONES[cat_index % len(TONES)]
    h = hue + (n - 5) * 3  # tiny shift so products in a category aren't identical
    return {
        "c": color(h, .78 - (n % 4) * .03, sat),   # object
        "d": color(h, .52, sat * .8),              # shading / accents
        "w": color(h, .94, sat),                   # highlights
        "bg": color(h, .975, sat * .6),            # soft background
        "g1": color(h, .95, sat), "g2": color(h + 25, .90, sat * .9),
    }


# Placeholder maker brands: two per category, alternating between products.
BRANDS = {
    "Kitchen": ("Hearth & Co.", "Rosewood Kitchen"),
    "Tableware": ("Clay Hour", "Petal Ceramics"),
    "Textiles": ("Linen Lane", "Lilac Loom"),
    "Candles & Scent": ("Soft Flame", "Blush Wick"),
    "Bath & Body": ("Bloom Bath", "Stone & Rose"),
    "Home Decor": ("Still Room", "Pale Studio"),
    "Stationery": ("Paper Petal", "Quiet Ink"),
    "Garden": ("Rosemary Row", "Fern & Stone"),
    "Pantry": ("Little Larder", "Honeyfield"),
    "Travel & Outdoor": ("Wander Goods", "Meadow Supply"),
}

# SKU prefix per category: FF-<CODE>-<NNN>
SKU_CODES = {
    "Kitchen": "KIT", "Tableware": "TAB", "Textiles": "TEX", "Candles & Scent": "CAN",
    "Bath & Body": "BTH", "Home Decor": "DEC", "Stationery": "STA", "Garden": "GAR",
    "Pantry": "PAN", "Travel & Outdoor": "TRV",
}

# Fields the admin may change. id stays fixed: it names the image folder and the product link.
EDITABLE = ("sku", "brand", "name", "weight", "category", "subcategory", "price", "description", "paymentLink")

# Estimated shipping weight in grams.
WEIGHTS = {
    "Cast Iron Skillet": 2300, "Enameled Dutch Oven": 5400, "Chef's Knife": 210, "Olive Wood Spoon Set": 180,
    "Ceramic Pie Dish": 1100, "Stoneware Loaf Pan": 1300, "Glass Pantry Jars": 1650, "Beeswax Food Wraps": 90,
    "Pour-Over Dripper": 450, "Cast Iron Teapot": 1400,
    "Stoneware Mug": 380, "Dinner Plate Set": 2800, "Pasta Bowl": 620, "Wine Glasses": 420, "Tumbler Set": 1000,
    "Serving Platter": 1900, "Butter Dish": 700, "Salt Cellar": 450, "Flatware Set": 420, "Walnut Serving Board": 1200,
    "Linen Tea Towel": 90, "Wool Throw": 1100, "Linen Napkins": 220, "Table Runner": 380, "Waffle Bath Towel": 520,
    "Cotton Apron": 400, "Linen Pillow Cover": 200, "Quilted Placemats": 480, "Wool Blanket": 2300, "Linen Duvet Cover": 1800,
    "Beeswax Candle": 450, "Taper Candle Pair": 160, "Cedar Jar Candle": 520, "Reed Diffuser": 480, "Incense Sticks": 60,
    "Ceramic Incense Holder": 150, "Brass Candle Holder": 320, "Linen Room Spray": 180, "Tealight Set": 400, "Wick Trimmer": 90,
    "Olive Oil Soap": 120, "Hand Cream": 90, "Body Oil": 230, "Mineral Bath Salts": 550, "Wooden Bath Brush": 210,
    "Konjac Sponge": 30, "Ceramic Soap Dish": 260, "Lip Balm": 20, "Liquid Hand Wash": 420, "Bath Soak": 450,
    "Ceramic Vase": 1200, "Bud Vase Trio": 600, "Woven Basket": 800, "Round Wall Mirror": 4200, "Brass Bookends": 2600,
    "Dried Flower Bundle": 150, "Linen Lampshade": 450, "Catchall Tray": 140, "Oak Wall Clock": 900, "Picture Frame": 650,
    "Notebook Set": 540, "Fountain Pen": 45, "Letterpress Cards": 160, "Leather Journal": 420, "Desk Calendar": 300,
    "Pencil Set": 90, "Brass Ruler": 70, "Washi Tape Set": 110, "Envelope Set": 200, "Desk Organizer": 950,
    "Terracotta Planter": 1400, "Watering Can": 1300, "Pruning Shears": 240, "Garden Gloves": 160,
    "Heirloom Seed Collection": 80, "Hanging Planter": 900, "Brass Plant Mister": 260, "Kneeling Pad": 350,
    "Twine Dispenser": 1100, "Copper Herb Markers": 120,
    "Wildflower Honey": 480, "Extra Virgin Olive Oil": 950, "Flaky Sea Salt": 260, "Loose Leaf Tea": 180,
    "Whole Coffee Beans": 360, "Fruit Preserves": 420, "Maple Syrup": 620, "Spice Blend": 110, "Dark Chocolate Bar": 80,
    "Granola": 400,
    "Canvas Tote": 650, "Enamel Camp Mug": 220, "Picnic Blanket": 1500, "Insulated Bottle": 380, "Leather Key Fob": 25,
    "Merino Wool Socks": 90, "Canvas Weekender": 1700, "Wicker Picnic Basket": 3200, "Steel Food Flask": 450,
    "Folding Pocket Knife": 110,
}


def main():
    products, categories = [], []
    for ci, (cat, hue, ic_kind, items) in enumerate(CATALOG):
        subs = list(items.keys()) if isinstance(items, dict) else []
        categories.append({"name": cat, "subcategories": subs})
        groups = items.items() if subs else [(None, items)]
        n = 0
        for sub, plist in groups:
            for name, price, desc in plist:
                pal = palette(ci, n)
                brand = BRANDS[cat][n % 2]
                n += 1
                pid = slug(name)
                p = {
                    "id": pid,
                    "sku": f"FF-{SKU_CODES[cat]}-{n:03d}",
                    "brand": brand,
                    "name": name,
                    "weight": WEIGHTS[name],  # grams
                    "category": cat, "subcategory": sub,
                    "price": price, "description": desc,
                    "color": pal["c"],
                    "images": {k: f"images/{pid}/{k}.svg" for k in ("main", "hero", "marketing")},
                    "paymentLink": "",
                }
                ic = icon(ic_kind, pal["c"], pal["d"], pal["w"])
                products.append((p, ic, pal))

    ids = [p["id"] for p, _, _ in products]
    skus = [p["sku"] for p, _, _ in products]
    assert len(ids) == len(set(ids)) == 100, (len(ids), len(set(ids)))
    assert len(set(skus)) == 100, "duplicate SKU"

    # Products with a real photo (images/<id>/main.jpg, made by fetch_photos.py) keep it;
    # the rest get placeholder SVG drawings. Photos are never deleted here.
    img_dir = os.path.join(ROOT, "images")
    try:
        credits = json.load(open(os.path.join(img_dir, "credits.json")))
    except FileNotFoundError:
        credits = {}
    try:
        overrides = json.load(open(os.path.join(img_dir, "overrides.json")))
    except FileNotFoundError:
        overrides = {}
    for p, ic, pal in products:
        d = os.path.join(img_dir, p["id"])
        os.makedirs(d, exist_ok=True)
        if os.path.exists(os.path.join(d, "main.jpg")):
            p["images"] = {k: f"images/{p['id']}/{k}.jpg" for k in ("main", "hero", "marketing")}
            # edited images brought in with import_image.py (e.g. from Mocart) win
            for slot, path in overrides.get(p["id"], {}).items():
                if os.path.exists(os.path.join(ROOT, path)):
                    p["images"][slot] = path
            c = credits.get(p["id"])
            if c:
                p["photoCredit"] = {"name": c["photographer"], "url": c["url"]}
            continue
        for kind, fn in (("main", img_main), ("hero", img_hero), ("marketing", img_marketing)):
            with open(os.path.join(d, kind + ".svg"), "w") as f:
                f.write(fn(p, ic, pal))

    # Field edits made in the admin (scripts/admin_server.py) win over the defaults above.
    try:
        edits = json.load(open(os.path.join(ROOT, "data", "product_edits.json")))
    except FileNotFoundError:
        edits = {}
    for p, _, _ in products:
        for k, v in edits.get(p["id"], {}).items():
            if k in EDITABLE:
                p[k] = v

    with open(os.path.join(ROOT, "products.js"), "w") as f:
        f.write("// Store catalogue. Generated by scripts/generate_catalog.py — don't edit by hand:\n")
        f.write("// change products in the admin (python3 scripts/admin_server.py), which saves to\n")
        f.write("// data/product_edits.json and images/overrides.json and rebuilds this file.\n//\n")
        f.write("// Each product has 3 images: main (square product shot), hero (16:9 banner),\n")
        f.write("// marketing (4:5 social post). Photos come from Pixabay via scripts/fetch_photos.py;\n")
        f.write("// photoCredit links to the photographer's page.\n")
        f.write("// sku: unique stock code. brand: maker. weight: shipping weight in grams.\n")
        f.write("// paymentLink: paste a Stripe Payment Link (https://buy.stripe.com/...); empty = \"Coming soon\".\n\n")
        f.write("window.STORE = " + json.dumps(STORE, indent=2, ensure_ascii=False) + ";\n\n")
        f.write("window.CATEGORIES = " + json.dumps(categories, indent=2, ensure_ascii=False) + ";\n\n")
        f.write("window.PRODUCTS = [\n")
        f.write(",\n".join("  " + json.dumps(p, ensure_ascii=False) for p, _, _ in products))
        f.write("\n];\n")
    print(f"{len(products)} products, {len(categories)} categories, {len(products) * 3} images")


if __name__ == "__main__":
    main()
