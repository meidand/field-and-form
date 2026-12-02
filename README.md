# Field & Form — web store

A static storefront (plain HTML/CSS/JS, no build step). Checkout is handled by Stripe Payment Links, so there's no server to run.

## Catalog
100 products in 10 categories (10 each). **Kitchen** has 5 subcategories (Cookware, Knives & Tools, Bakeware, Storage, Coffee & Tea), with 2 products each.

Each product has 3 images in `images/<product-id>/`:
- `main.svg`: square product shot, used on the product card
- `hero.svg`: 16:9 banner
- `marketing.svg`: 4:5 social post

The images are built from free Pixabay stock photos (`images/<id>/photo.jpg`). Credits are in `images/credits.json` and shown on the site.

```bash
.venv/bin/python scripts/fetch_photos.py --query <product-id> "new search words"   # swap a bad match
.venv/bin/python scripts/fetch_photos.py --next <product-id>                       # take the next search result
.venv/bin/python scripts/fetch_photos.py --rebuild                                 # rebuild main/hero/marketing from photo.jpg
```

To use your own photo for a product, replace its `photo.jpg` and run `--rebuild`. The Pixabay key lives in `.pixabay_key`, which isn't committed.

Product fields: `id`, `sku` (`FF-<category code>-<number>`, e.g. `FF-KIT-001`), `brand`, `name`, `weight` (grams), `category`, `subcategory`, `price`, `description`, `color`, `images`, `paymentLink`.

## Edit the store
- **Name, tagline, email:** `window.STORE` at the top of `products.js`
- **Categories and subcategories:** `window.CATEGORIES` in `products.js`
- **Products:** `window.PRODUCTS` in `products.js`
- `scripts/generate_catalog.py` rebuilds the placeholder catalog and images. **It overwrites `products.js` and `images/`**, so don't run it after you've made manual edits.

## Turn on payments
1. In the Stripe Dashboard, go to **Payment Links → New**, pick or create the product, and copy the link (`https://buy.stripe.com/...`).
2. Paste it as that product's `paymentLink` in `products.js`. Products without a link show "Coming soon".
3. Optional: in each Payment Link's settings, set the after-payment redirect to your site's `success.html`.

## Preview locally
```bash
python3 -m http.server 8000
```
Then open http://localhost:8000

## Publish
Any static host works: drag the folder into Netlify Drop, or push to GitHub and enable GitHub Pages / Vercel / Cloudflare Pages.

## Live site and Mocart
- **Live:** https://meidand.github.io/field-and-form/ (GitHub Pages, from the `main` branch). Push from GitHub Desktop to publish changes.
- **Product links:** `#product/<product-id>`, e.g. https://meidand.github.io/field-and-form/#product/cast-iron-teapot
- **Mocart:** all 100 products are in the **ABRA-IT** brand with SKU, name, category, the 3 images and the product link. Find them by SKU (e.g. `FF-KIT-001`).

### Bringing an edited image back from Mocart
1. Edit or create the image in Mocart, then export it as PNG (Mocart's export / download, or ask Claude to export the slides).
2. Import it into the slot it should replace:
   ```bash
   python3 scripts/import_image.py <product-id> <main|hero|marketing> <PNG link or file>
   ```
   It's saved as `images/<product-id>/<slot>-edited.png` and listed in `images/overrides.json`, so rebuilding photos never overwrites it. Undo with `--reset` in place of the link.
3. Commit and push in GitHub Desktop; the live site updates in a minute or two.
