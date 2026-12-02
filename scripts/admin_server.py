#!/usr/bin/env python3
"""Local admin for the store: browse, edit and re-image products.

  python3 scripts/admin_server.py            # then open http://localhost:8800/admin/

It only listens on this computer (127.0.0.1). Saving a product writes
data/product_edits.json, uploading an image writes images/<id>/<slot>-edited.*
and images/overrides.json, and both rebuild products.js. Nothing goes online
until you commit and push in GitHub Desktop.

API (JSON):
  GET    /api/catalog                          store, categories, products, edited images
  PUT    /api/products/<id>                    save fields (see generate_catalog.EDITABLE)
  PUT    /api/products/<id>/images/<slot>      body = the image file (PNG, JPEG or WebP)
  DELETE /api/products/<id>/images/<slot>      back to the original image
  GET    /api/mocart                           the Mocart queue (see scripts/mocart_queue.py)
  POST   /api/mocart/jobs                      {prompt, items: [{productId, slot}]} -> queued
  POST   /api/mocart/items/<item>/approve      use the result, rebuild and publish
  POST   /api/mocart/items/<item>/reject       drop the result (or a queued request)
  POST   /api/publish                          commit + push the store files
"""
import json, os, re, sys, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate_catalog  # noqa: E402
import import_image  # noqa: E402
import mocart_queue  # noqa: E402
import publish  # noqa: E402

ROOT = os.path.dirname(HERE)
EDITS = os.path.join(ROOT, "data", "product_edits.json")
PORT = int(os.environ.get("ADMIN_PORT", "8800"))
MAX_UPLOAD = 15 * 1024 * 1024
LOCK = threading.Lock()  # one write + rebuild at a time


def read_catalog():
    src = open(os.path.join(ROOT, "products.js"), encoding="utf-8").read()
    grab = lambda name: json.loads(re.search(rf"window\.{name} = (.*?);\n", src, re.S).group(1))
    return {
        "store": grab("STORE"),
        "categories": grab("CATEGORIES"),
        "products": grab("PRODUCTS"),
        "editedImages": import_image.load_overrides(),
    }


def load_edits():
    try:
        return json.load(open(EDITS, encoding="utf-8"))
    except FileNotFoundError:
        return {}


def clean_fields(pid, body, catalog):
    """Validate the submitted fields. Returns (fields, errors)."""
    errors, out = {}, {}
    text = lambda k, n: str(body.get(k, "")).strip()[:n]

    out["name"] = text("name", 120)
    if not out["name"]:
        errors["name"] = "Name is required."
    out["brand"] = text("brand", 80)
    out["description"] = text("description", 2000)

    out["sku"] = text("sku", 40).upper()
    if not out["sku"]:
        errors["sku"] = "SKU is required."
    elif any(p["sku"] == out["sku"] and p["id"] != pid for p in catalog["products"]):
        errors["sku"] = "Another product already uses this SKU."

    try:
        price = round(float(body.get("price")), 2)
        if not 0 <= price <= 1_000_000:
            raise ValueError
        out["price"] = int(price) if price == int(price) else price
    except (TypeError, ValueError):
        errors["price"] = "Enter a price of 0 or more."

    try:
        weight = float(body.get("weight"))
        if not 0 <= weight <= 1_000_000 or weight != int(weight):
            raise ValueError
        out["weight"] = int(weight)
    except (TypeError, ValueError):
        errors["weight"] = "Enter a whole number of grams."

    cats = {c["name"]: c["subcategories"] for c in catalog["categories"]}
    cat = body.get("category")
    if cat not in cats:
        errors["category"] = "Choose a category."
    else:
        out["category"] = cat
        sub = body.get("subcategory") or None
        if cats[cat]:
            if sub not in cats[cat]:
                errors["subcategory"] = f"Choose a {cat} subcategory."
            out["subcategory"] = sub
        else:
            out["subcategory"] = None

    link = text("paymentLink", 500)
    if link and not link.startswith("https://"):
        errors["paymentLink"] = "Payment links start with https:// (e.g. https://buy.stripe.com/...)."
    out["paymentLink"] = link
    return out, errors


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, fmt, *args):
        if self.command != "GET" or self.path.startswith("/api/"):
            sys.stderr.write("%s %s\n" % (self.command, self.path))

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # always show the latest files
        super().end_headers()

    # ---- helpers
    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def local_request(self):
        """Only accept writes from this admin page (blocks other sites in the browser)."""
        host = (self.headers.get("Host") or "").split(":")[0]
        origin = self.headers.get("Origin")
        ok_host = host in ("localhost", "127.0.0.1")
        ok_origin = origin is None or origin in (f"http://localhost:{PORT}", f"http://127.0.0.1:{PORT}")
        return ok_host and ok_origin

    def body(self, limit):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            raise ValueError("That file is too large (15 MB at most).")
        return self.rfile.read(n)

    def route(self):
        m = re.fullmatch(r"/api/products/([a-z0-9-]+)(?:/images/(main|hero|marketing))?", self.path.split("?")[0])
        return (m.group(1), m.group(2)) if m else (None, None)

    # ---- methods
    def do_GET(self):
        if self.path.split("?")[0] == "/admin":
            self.send_response(302)
            self.send_header("Location", "/admin/")
            self.end_headers()
            return
        if self.path.split("?")[0] == "/api/catalog":
            if not self.local_request():
                return self.send_json(403, {"error": "Forbidden"})
            return self.send_json(200, read_catalog())
        if self.path.split("?")[0] == "/api/mocart":
            if not self.local_request():
                return self.send_json(403, {"error": "Forbidden"})
            return self.send_json(200, {"jobs": mocart_queue.load()["jobs"][:100]})
        return super().do_GET()

    def do_POST(self):
        if not self.local_request():
            return self.send_json(403, {"error": "Forbidden"})
        path = self.path.split("?")[0]
        try:
            if path == "/api/mocart/jobs":
                body = json.loads(self.body(200_000) or b"{}")
                with LOCK:
                    job = mocart_queue.create_job(body.get("prompt"), body.get("items"), read_catalog()["products"])
                return self.send_json(200, {"job": job})
            if path == "/api/publish":
                with LOCK:
                    result = publish.publish("Update store from admin")
                return self.send_json(200, {"publish": result})
            m = re.fullmatch(r"/api/mocart/items/(it_[0-9a-f]+)/(approve|reject)", path)
            if not m:
                return self.send_json(404, {"error": "Not found"})
            item_id, action = m.groups()
            with LOCK:
                if action == "reject":
                    return self.send_json(200, {"item": mocart_queue.reject(item_id)})
                item = mocart_queue.approve(item_id)
                generate_catalog.main()
                result = publish.publish(f"Mocart edit: {item['name']} ({item['slot']} image)")
            return self.send_json(200, {"item": item, "publish": result})
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json(400, {"error": str(e)})

    def do_PUT(self):
        if not self.local_request():
            return self.send_json(403, {"error": "Forbidden"})
        pid, slot = self.route()
        if not pid:
            return self.send_json(404, {"error": "Not found"})
        with LOCK:
            catalog = read_catalog()
            if not any(p["id"] == pid for p in catalog["products"]):
                return self.send_json(404, {"error": f"No product {pid}"})
            try:
                if slot:
                    import_image.set_image(pid, slot, self.body(MAX_UPLOAD))
                else:
                    fields, errors = clean_fields(pid, json.loads(self.body(100_000) or b"{}"), catalog)
                    if errors:
                        return self.send_json(422, {"error": "Please fix the highlighted fields.", "fields": errors})
                    edits = load_edits()
                    edits[pid] = fields
                    os.makedirs(os.path.dirname(EDITS), exist_ok=True)
                    with open(EDITS, "w", encoding="utf-8") as f:
                        json.dump(edits, f, indent=2, ensure_ascii=False)
            except (ValueError, json.JSONDecodeError) as e:
                return self.send_json(400, {"error": str(e)})
            generate_catalog.main()
            catalog = read_catalog()
        product = next(p for p in catalog["products"] if p["id"] == pid)
        return self.send_json(200, {"product": product, "editedImages": catalog["editedImages"].get(pid, {})})

    def do_DELETE(self):
        if not self.local_request():
            return self.send_json(403, {"error": "Forbidden"})
        pid, slot = self.route()
        if not (pid and slot):
            return self.send_json(404, {"error": "Not found"})
        with LOCK:
            try:
                import_image.reset_image(pid, slot)
            except ValueError as e:
                return self.send_json(400, {"error": str(e)})
            generate_catalog.main()
            catalog = read_catalog()
        product = next(p for p in catalog["products"] if p["id"] == pid)
        return self.send_json(200, {"product": product, "editedImages": catalog["editedImages"].get(pid, {})})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Admin running: http://localhost:{PORT}/admin/   (store preview: http://localhost:{PORT}/)")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
