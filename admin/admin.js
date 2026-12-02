(function () {
  "use strict";
  const $ = (sel, root = document) => root.querySelector(sel);
  const view = $("#view");
  const SLOTS = [
    { key: "main", label: "Main", hint: "Square product shot, 1:1. Used on the product card." },
    { key: "hero", label: "Hero", hint: "Wide banner, 16:9." },
    { key: "marketing", label: "Marketing", hint: "Social post, 4:5." },
  ];

  let catalog = null;          // { store, categories, products, editedImages }
  let money = null;
  const list = { q: "", cat: "All", sort: { key: null, dir: 1 } };   // key null = store order
  let dirty = false;           // unsaved field changes on the edit page
  let currentHash = "";
  let bust = Date.now();       // cache-buster for images replaced in this session

  // ---------- small helpers
  function el(tag, attrs = {}, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const k of kids.flat()) if (k != null) n.append(k.nodeType ? k : String(k));
    return n;
  }
  const img = (path) => "../" + path + (path.includes("-edited") ? `?v=${bust}` : "");
  const edited = (id) => (catalog.editedImages[id] || {});
  const fmtWeight = (g) => (g >= 1000 ? `${+(g / 1000).toFixed(2)} kg` : `${g} g`);

  let toastTimer;
  function toast(msg, isError) {
    const t = $("#toast");
    t.textContent = msg;
    t.classList.toggle("error", !!isError);
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (t.hidden = true), isError ? 6000 : 3000);
  }

  async function api(method, url, body, isFile) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.body = isFile ? body : JSON.stringify(body);
      opts.headers["Content-Type"] = isFile ? (body.type || "application/octet-stream") : "application/json";
    }
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error(data.error || `Request failed (${res.status})`), { data });
    return data;
  }

  function replaceProduct(p, editedImgs) {
    const i = catalog.products.findIndex((x) => x.id === p.id);
    catalog.products[i] = p;
    if (editedImgs && Object.keys(editedImgs).length) catalog.editedImages[p.id] = editedImgs;
    else delete catalog.editedImages[p.id];
  }

  // ---------- routing
  function route() {
    const h = location.hash || "#/products";
    $("#nav-products").toggleAttribute("aria-current", h.startsWith("#/products"));
    const m = h.match(/^#\/products\/([a-z0-9-]+)$/);
    if (m) return renderEdit(m[1]);
    return renderList();
  }

  window.addEventListener("hashchange", () => {
    if (location.hash === currentHash) return;
    if (dirty && !confirm("You have unsaved changes. Leave without saving?")) {
      history.replaceState(null, "", currentHash);   // stay on this product
      return;
    }
    dirty = false;
    currentHash = location.hash;
    route();
    view.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  });
  window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

  // ---------- products grid
  const COLS = [
    { key: "image", label: "Image", cls: "c-img", sort: false },
    { key: "name", label: "Name", cls: "c-name" },
    { key: "sku", label: "SKU", cls: "c-sku" },
    { key: "brand", label: "Brand" },
    { key: "category", label: "Category" },
    { key: "subcategory", label: "Subcategory" },
    { key: "price", label: "Price", cls: "num" },
    { key: "weight", label: "Weight", cls: "num" },
    { key: "description", label: "Description", cls: "c-desc" },
    { key: "paymentLink", label: "Payment link" },
    { key: "images", label: "Images", sort: false },
    { key: "id", label: "ID", cls: "c-id" },
  ];

  function visibleProducts() {
    const q = list.q.trim().toLowerCase();
    const rows = catalog.products.filter((p) =>
      (list.cat === "All" || p.category === list.cat) &&
      (!q || [p.name, p.sku, p.brand, p.category, p.subcategory || "", p.description, p.id].join(" ").toLowerCase().includes(q)));
    const { key, dir } = list.sort;
    if (!key) return rows;
    return rows.sort((a, b) => {
      const x = a[key] ?? "", y = b[key] ?? "";
      return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true })) * dir;
    });
  }

  function cell(p, c) {
    switch (c.key) {
      case "image": return el("img", { class: "thumb", src: img(p.images.main), alt: "", loading: "lazy" });
      case "name": return el("a", { href: `#/products/${p.id}` }, p.name);
      case "price": return money.format(p.price);
      case "weight": return fmtWeight(p.weight);
      case "subcategory": return p.subcategory || "—";
      case "description": return p.description;
      case "paymentLink": return p.paymentLink ? el("span", { class: "pill ok", title: p.paymentLink }, "Set") : el("span", { class: "pill" }, "Not set");
      case "images": {
        const e = edited(p.id);
        return el("div", { class: "thumbs-row" }, SLOTS.map((s) =>
          el("img", { src: img(p.images[s.key]), alt: "", loading: "lazy", class: e[s.key] ? "edited" : null, title: `${s.label}${e[s.key] ? " (edited)" : ""}` })));
      }
      default: return p[c.key];
    }
  }

  function renderList() {
    document.title = `Products · Admin · ${catalog.store.name}`;
    const tbody = el("tbody");
    const count = el("p", { class: "muted count" });

    const headRow = el("tr", {}, COLS.map((c) => {
      const th = el("th", { class: c.cls, scope: "col" });
      if (c.sort === false) { th.append(el("span", { class: c.key === "image" ? "visually-hidden" : null }, c.label)); return th; }
      th.setAttribute("aria-sort", list.sort.key === c.key ? (list.sort.dir > 0 ? "ascending" : "descending") : "none");
      th.append(el("button", { type: "button", onclick: () => {
        // click cycles: ascending → descending → store order
        list.sort = list.sort.key !== c.key ? { key: c.key, dir: 1 } : list.sort.dir > 0 ? { key: c.key, dir: -1 } : { key: null, dir: 1 };
        renderList();
      } }, c.label));
      return th;
    }));

    function fill() {
      const rows = visibleProducts();
      count.textContent = `${rows.length} of ${catalog.products.length} products`;
      tbody.replaceChildren(...(rows.length ? rows.map((p) => {
        const tr = el("tr", { tabindex: "0", "aria-label": `Edit ${p.name}` }, COLS.map((c) => el("td", { class: c.cls }, cell(p, c))));
        const go = () => (location.hash = `#/products/${p.id}`);
        tr.addEventListener("click", (e) => { if (!e.target.closest("a")) go(); });
        tr.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === tr) go(); });
        return tr;
      }) : [el("tr", { class: "empty-row" }, el("td", { colspan: COLS.length }, "No products match."))]));
    }

    const search = el("input", { type: "search", placeholder: "Search name, SKU, brand…", "aria-label": "Search products", value: list.q,
      oninput: (e) => { list.q = e.target.value; fill(); } });
    const catSel = el("select", { "aria-label": "Filter by category", onchange: (e) => { list.cat = e.target.value; fill(); } },
      el("option", { value: "All" }, "All categories"),
      catalog.categories.map((c) => el("option", { value: c.name, selected: c.name === list.cat }, c.name)));

    view.replaceChildren(
      el("div", { class: "page-head" },
        el("div", {}, el("h1", {}, "Products"), el("p", { class: "muted" }, "Click a product to edit its fields and images.")),
        el("div", { class: "tools" }, search, catSel)),
      count,
      el("div", { class: "table-wrap" }, el("table", { class: "products" }, el("thead", {}, headRow), tbody)));
    fill();
    if (list.q) { search.focus(); search.setSelectionRange(list.q.length, list.q.length); }
  }

  // ---------- product edit page
  function field(name, label, input, opts = {}) {
    return el("div", { class: "field" + (opts.wide ? " wide" : ""), "data-field": name },
      el("label", { for: `f-${name}` }, label),
      input,
      el("p", { class: "error", id: `e-${name}`, hidden: true }));
  }

  function renderEdit(id) {
    const p = catalog.products.find((x) => x.id === id);
    if (!p) {
      view.replaceChildren(el("p", {}, "No product with the ID ", el("code", {}, id), ". ", el("a", { href: "#/products" }, "Back to products")));
      return;
    }
    document.title = `${p.name} · Admin · ${catalog.store.name}`;
    const ordered = visibleProducts();
    const idx = ordered.findIndex((x) => x.id === id);
    const prev = ordered[idx - 1], next = ordered[idx + 1];

    // --- fields
    const input = (name, attrs = {}) => el("input", { id: `f-${name}`, name, value: p[name] ?? "", ...attrs });
    const cat = el("select", { id: "f-category", name: "category" },
      catalog.categories.map((c) => el("option", { value: c.name, selected: c.name === p.category }, c.name)));
    const sub = el("select", { id: "f-subcategory", name: "subcategory" });
    function fillSubs(keep) {
      const subs = catalog.categories.find((c) => c.name === cat.value).subcategories;
      sub.replaceChildren(...(subs.length
        ? [el("option", { value: "" }, "Choose…"), ...subs.map((s) => el("option", { value: s, selected: s === keep }, s))]
        : [el("option", { value: "" }, "None for this category")]));
      sub.disabled = !subs.length;
    }
    fillSubs(p.subcategory);
    cat.addEventListener("change", () => fillSubs(null));

    const form = el("form", { class: "panel", novalidate: true },
      el("h2", {}, "Details"),
      el("p", { class: "muted hint" }, "Changes go into the store's files when you save."),
      el("div", { class: "form-grid" },
        field("name", "Name", input("name", { required: true, maxlength: 120 }), { wide: true }),
        field("sku", "SKU", input("sku", { required: true, maxlength: 40, autocomplete: "off", spellcheck: "false" })),
        field("brand", "Brand", input("brand", { maxlength: 80 })),
        field("category", "Category", cat),
        field("subcategory", "Subcategory", sub),
        field("price", "Price", el("div", { class: "unit" }, input("price", { type: "number", min: 0, step: "0.01", inputmode: "decimal" }), el("span", {}, catalog.store.currency))),
        field("weight", "Weight", el("div", { class: "unit" }, input("weight", { type: "number", min: 0, step: 1, inputmode: "numeric" }), el("span", {}, "g"))),
        field("description", "Description", el("textarea", { id: "f-description", name: "description", maxlength: 2000 }, p.description), { wide: true }),
        field("paymentLink", "Stripe payment link", input("paymentLink", { type: "url", placeholder: "https://buy.stripe.com/…", spellcheck: "false" }), { wide: true }),
        el("div", { class: "field wide" }, el("label", {}, "Product ID"),
          el("p", { class: "readonly-note muted" }, el("code", {}, p.id), " — fixed: it names the image folder and the store link")),
      ));

    const status = el("span", { class: "status", "aria-live": "polite" }, "No changes");
    const saveBtn = el("button", { class: "btn", type: "submit", disabled: true }, "Save changes");
    const resetBtn = el("button", { class: "btn-quiet", type: "button", disabled: true }, "Discard");
    form.append(el("div", { class: "actions" }, saveBtn, resetBtn, status));

    const values = () => {
      const fd = new FormData(form);
      return {
        name: fd.get("name"), sku: fd.get("sku"), brand: fd.get("brand"), category: fd.get("category"),
        subcategory: sub.disabled ? null : (fd.get("subcategory") || null),
        price: fd.get("price"), weight: fd.get("weight"), description: fd.get("description"), paymentLink: fd.get("paymentLink"),
      };
    };
    const snapshot = () => JSON.stringify(values());
    let saved = snapshot();
    function sync() {
      dirty = snapshot() !== saved;
      saveBtn.disabled = resetBtn.disabled = !dirty;
      status.textContent = dirty ? "Unsaved changes" : "No changes";
      status.classList.toggle("dirty", dirty);
    }
    form.addEventListener("input", sync);
    form.addEventListener("change", sync);
    resetBtn.addEventListener("click", () => { dirty = false; renderEdit(id); });

    function showErrors(errs = {}) {
      form.querySelectorAll(".field").forEach((f) => {
        const name = f.dataset.field, msg = errs[name];
        f.classList.toggle("invalid", !!msg);
        const e = f.querySelector(".error");
        if (e) { e.hidden = !msg; e.textContent = msg || ""; }
        const ctl = f.querySelector("input, select, textarea");
        if (ctl) { ctl.toggleAttribute("aria-invalid", !!msg); if (msg) ctl.setAttribute("aria-describedby", `e-${name}`); else ctl.removeAttribute("aria-describedby"); }
      });
      const first = Object.keys(errs)[0];
      if (first) $(`#f-${first}`)?.focus();
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      saveBtn.disabled = true;
      status.textContent = "Saving…";
      try {
        const res = await api("PUT", `/api/products/${id}`, values());
        replaceProduct(res.product, res.editedImages);
        showErrors();
        saved = snapshot();
        sync();
        status.textContent = "Saved";
        $("h1", view).textContent = res.product.name;
        toast(`Saved ${res.product.name}`);
      } catch (err) {
        showErrors(err.data && err.data.fields);
        sync();
        toast(err.message, true);
      }
    });

    // --- images
    const images = el("section", { class: "panel" },
      el("h2", {}, "Images"),
      el("p", { class: "muted hint" }, "Choose or drop a PNG, JPEG or WebP. Images save right away."),
      el("div", { class: "images" }, SLOTS.map((s) => imageCard(p, s))));

    view.replaceChildren(
      el("nav", { class: "crumbs-nav", "aria-label": "Breadcrumb" }, el("a", { href: "#/products" }, "Products"), " / ", p.category, p.subcategory ? ` / ${p.subcategory}` : ""),
      el("div", { class: "page-head" },
        el("div", {}, el("h1", {}, p.name), el("p", { class: "muted" }, `${p.sku} · ${p.brand}`)),
        el("div", { class: "pager" },
          el("a", { class: "btn-quiet", href: `../#product/${p.id}`, target: "_blank", rel: "noopener" }, "View in store ↗"),
          prev ? el("a", { class: "btn-quiet", href: `#/products/${prev.id}`, title: prev.name }, "← Previous") : null,
          next ? el("a", { class: "btn-quiet", href: `#/products/${next.id}`, title: next.name }, "Next →") : null)),
      el("div", { class: "edit-layout" }, form, images));
    dirty = false;
  }

  function imageCard(p, s) {
    const isEdited = !!edited(p.id)[s.key];
    const fileInput = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", class: "visually-hidden", id: `file-${s.key}`, tabindex: "-1" });
    const card = el("div", { class: "image-card", "data-slot": s.key },
      el("div", { class: "frame" }, el("img", { src: img(p.images[s.key]), alt: `${p.name} — ${s.label} image` })),
      el("div", {},
        el("h3", {}, s.label, isEdited ? el("span", { class: "pill ok" }, "Edited") : null),
        el("p", {}, s.hint, el("br"), p.images[s.key]),
        el("div", { class: "buttons" },
          el("button", { class: "btn-quiet", type: "button", onclick: () => fileInput.click() }, "Replace image…"),
          isEdited ? el("button", { class: "btn-quiet", type: "button", onclick: () => restore() }, "Restore original") : null),
        fileInput));

    async function upload(file) {
      if (!file) return;
      if (!/^image\/(png|jpeg|webp)$/.test(file.type)) return toast("Use a PNG, JPEG or WebP image.", true);
      card.classList.add("busy");
      try {
        const res = await api("PUT", `/api/products/${p.id}/images/${s.key}`, file, true);
        bust = Date.now();
        replaceProduct(res.product, res.editedImages);
        card.replaceWith(imageCard(res.product, s));
        toast(`${s.label} image updated`);
      } catch (err) {
        card.classList.remove("busy");
        toast(err.message, true);
      }
    }
    async function restore() {
      if (!confirm(`Restore the original ${s.label.toLowerCase()} image? The edited one will be deleted.`)) return;
      card.classList.add("busy");
      try {
        const res = await api("DELETE", `/api/products/${p.id}/images/${s.key}`);
        replaceProduct(res.product, res.editedImages);
        card.replaceWith(imageCard(res.product, s));
        toast(`${s.label} image restored`);
      } catch (err) {
        card.classList.remove("busy");
        toast(err.message, true);
      }
    }
    fileInput.addEventListener("change", () => upload(fileInput.files[0]));
    card.addEventListener("dragover", (e) => { e.preventDefault(); card.classList.add("drag"); });
    card.addEventListener("dragleave", () => card.classList.remove("drag"));
    card.addEventListener("drop", (e) => { e.preventDefault(); card.classList.remove("drag"); upload(e.dataTransfer.files[0]); });
    return card;
  }

  // ---------- start
  (async function start() {
    try {
      catalog = await api("GET", "/api/catalog");
    } catch (_) {
      view.replaceChildren($("#offline").content.cloneNode(true));
      return;
    }
    money = new Intl.NumberFormat(undefined, { style: "currency", currency: catalog.store.currency });
    $("#brand").textContent = catalog.store.name;
    if (!location.hash) history.replaceState(null, "", "#/products");
    currentHash = location.hash;
    route();
  })();
})();
