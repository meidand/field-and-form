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
  const selected = new Set();  // product ids ticked in the grid
  let queue = { jobs: [] };    // Mocart queue from the server
  const CREDITS_PER_IMAGE = 4;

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
    $("#nav-mocart").toggleAttribute("aria-current", h === "#/mocart");
    if (h === "#/mocart") return renderMocart();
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
    { key: "select", label: "Select", cls: "c-sel", sort: false },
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

  let updateSelection = () => {};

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
      case "select": return el("input", { type: "checkbox", class: "pick", checked: selected.has(p.id), "aria-label": `Select ${p.name}`,
        onchange: (e) => { e.target.checked ? selected.add(p.id) : selected.delete(p.id); updateSelection(); } });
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
      if (c.key === "select") {
        th.append(el("input", { type: "checkbox", id: "pick-all", "aria-label": "Select all shown products", onchange: (e) => {
          visibleProducts().forEach((p) => (e.target.checked ? selected.add(p.id) : selected.delete(p.id)));
          fill();
        } }));
        return th;
      }
      if (c.sort === false) { th.append(el("span", { class: c.key === "image" ? "visually-hidden" : null }, c.label)); return th; }
      th.setAttribute("aria-sort", list.sort.key === c.key ? (list.sort.dir > 0 ? "ascending" : "descending") : "none");
      th.append(el("button", { type: "button", onclick: () => {
        // click cycles: ascending → descending → store order
        list.sort = list.sort.key !== c.key ? { key: c.key, dir: 1 } : list.sort.dir > 0 ? { key: c.key, dir: -1 } : { key: null, dir: 1 };
        renderList();
      } }, c.label));
      return th;
    }));

    const selBar = el("div", { class: "selbar", hidden: true },
      el("span", { class: "selcount" }),
      el("button", { class: "btn", type: "button", onclick: () => openMocartDialog([...selected], ["main"]) }, "Send to Mocart…"),
      el("button", { class: "btn-quiet", type: "button", onclick: () => { selected.clear(); fill(); } }, "Clear selection"));
    updateSelection = () => {
      selBar.hidden = !selected.size;
      selBar.querySelector(".selcount").textContent = `${selected.size} product${selected.size === 1 ? "" : "s"} selected`;
      const all = $("#pick-all");
      if (all) {
        const vis = visibleProducts();
        const n = vis.filter((p) => selected.has(p.id)).length;
        all.checked = n > 0 && n === vis.length;
        all.indeterminate = n > 0 && n < vis.length;
      }
    };

    function fill() {
      const rows = visibleProducts();
      count.textContent = `${rows.length} of ${catalog.products.length} products`;
      tbody.replaceChildren(...(rows.length ? rows.map((p) => {
        const tr = el("tr", { tabindex: "0", "aria-label": `Edit ${p.name}` }, COLS.map((c) => el("td", { class: c.cls }, cell(p, c))));
        const go = () => (location.hash = `#/products/${p.id}`);
        tr.addEventListener("click", (e) => { if (!e.target.closest("a, input, .c-sel")) go(); });
        tr.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target === tr) go(); });
        return tr;
      }) : [el("tr", { class: "empty-row" }, el("td", { colspan: COLS.length }, "No products match."))]));
      updateSelection();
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
      el("div", { class: "list-bar" }, count, selBar),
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
          el("button", { class: "btn-quiet", type: "button", onclick: () => openMocartDialog([p.id], [s.key]) }, "Send to Mocart…"),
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

  // ---------- Mocart: send, review, approve
  async function refreshQueue() {
    try { queue = await api("GET", "/api/mocart"); } catch (_) { return; }
    const waiting = items().filter((i) => i.status === "ready").length;
    const badge = $("#mocart-badge");
    badge.textContent = waiting;
    badge.hidden = !waiting;
  }
  const items = () => queue.jobs.flatMap((j) => j.items.map((i) => ({ ...i, prompt: j.prompt, jobId: j.id, created: j.created })));
  let lastPrompt = "Create a stock photo with a white background and light shading around the centered product.";

  function openMocartDialog(productIds, slots) {
    const prods = productIds.map((id) => catalog.products.find((p) => p.id === id)).filter(Boolean);
    if (!prods.length) return;
    const boxes = SLOTS.map((s) => el("label", { class: "check" },
      el("input", { type: "checkbox", name: "slot", value: s.key, checked: slots.includes(s.key) }), ` ${s.label}`));
    const prompt = el("textarea", { id: "m-prompt", rows: 4, maxlength: 1000, required: true }, lastPrompt);
    const estimate = el("p", { class: "muted estimate" });
    const send = el("button", { class: "btn", type: "submit" }, "Add to queue");
    const names = prods.slice(0, 6).map((p) => p.name).join(", ") + (prods.length > 6 ? ` and ${prods.length - 6} more` : "");
    const form = el("form", { method: "dialog", class: "mocart-form" },
      el("h2", {}, "Send to Mocart"),
      el("p", { class: "muted" }, `${prods.length} product${prods.length === 1 ? "" : "s"}: ${names}`),
      el("fieldset", { class: "slots" }, el("legend", {}, "Images to edit"), boxes),
      el("div", { class: "field" }, el("label", { for: "m-prompt" }, "Prompt"), prompt),
      estimate,
      el("div", { class: "actions" }, send, el("button", { class: "btn-quiet", type: "button", value: "cancel", onclick: () => dlg.close() }, "Cancel")));
    const dlg = el("dialog", { class: "mocart-dialog", "aria-labelledby": "m-title" }, form);
    form.querySelector("h2").id = "m-title";
    const chosen = () => [...form.querySelectorAll("input[name=slot]:checked")].map((i) => i.value);
    const update = () => {
      const n = chosen().length * prods.length;
      estimate.textContent = n ? `${n} image${n === 1 ? "" : "s"} · about ${n * CREDITS_PER_IMAGE} Mocart credits. Nothing goes live until you approve it.` : "Choose at least one image.";
      send.disabled = !n;
    };
    form.addEventListener("change", update);
    update();
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      send.disabled = true;
      try {
        const res = await api("POST", "/api/mocart/jobs", {
          prompt: prompt.value,
          items: prods.flatMap((p) => chosen().map((slot) => ({ productId: p.id, slot }))),
        });
        lastPrompt = prompt.value;
        dlg.close();
        selected.clear();
        await refreshQueue();
        toast(`Queued ${res.job.items.length} image${res.job.items.length === 1 ? "" : "s"}. Ask Claude to “process the Mocart queue”.`);
        if (location.hash === "#/mocart") renderMocart(); else route();
      } catch (err) {
        send.disabled = false;
        toast(err.message, true);
      }
    });
    dlg.addEventListener("close", () => dlg.remove());
    document.body.append(dlg);
    dlg.showModal();
    prompt.focus();
  }

  const STATUS = {
    queued: "Queued — ask Claude to process the Mocart queue",
    sent: "Being edited in Mocart",
    ready: "Waiting for your approval",
    approved: "Approved",
    rejected: "Rejected",
    failed: "Failed",
  };

  function publishNote(pub) {
    if (!pub) return;
    toast(pub.message, !pub.ok);
  }

  function reviewCard(it) {
    const p = catalog.products.find((x) => x.id === it.productId);
    const shape = `shape-${it.slot}`;
    const approveBtn = el("button", { class: "btn", type: "button" }, "Approve and publish");
    const rejectBtn = el("button", { class: "btn-quiet", type: "button" }, "Reject");
    const card = el("article", { class: "review" },
      el("header", {},
        el("h3", {}, el("a", { href: `#/products/${it.productId}` }, it.name)),
        el("p", { class: "muted" }, `${it.sku} · ${SLOTS.find((s) => s.key === it.slot).label} image`)),
      el("div", { class: "compare" },
        el("figure", {}, el("div", { class: `frame ${shape}` }, el("img", { src: img(p ? p.images[it.slot] : it.before), alt: "Current image" })), el("figcaption", {}, "Now")),
        el("figure", {}, el("div", { class: `frame ${shape}` }, el("img", { src: `../${it.after}?v=${bust}`, alt: "Mocart edit" })), el("figcaption", {}, "Mocart edit"))),
      el("p", { class: "prompt" }, "“", it.prompt, "”"),
      el("div", { class: "buttons" }, approveBtn, rejectBtn));
    approveBtn.addEventListener("click", async () => {
      card.classList.add("busy");
      try {
        const res = await api("POST", `/api/mocart/items/${it.id}/approve`);
        catalog = await api("GET", "/api/catalog");
        bust = Date.now();
        await refreshQueue();
        renderMocart();
        publishNote(res.publish);
      } catch (err) { card.classList.remove("busy"); toast(err.message, true); }
    });
    rejectBtn.addEventListener("click", async () => {
      card.classList.add("busy");
      try {
        await api("POST", `/api/mocart/items/${it.id}/reject`);
        await refreshQueue();
        renderMocart();
        toast("Rejected. The current image stays.");
      } catch (err) { card.classList.remove("busy"); toast(err.message, true); }
    });
    return card;
  }

  function renderMocart() {
    document.title = `Mocart · Admin · ${catalog.store.name}`;
    const all = items();
    const ready = all.filter((i) => i.status === "ready");
    const open = all.filter((i) => i.status === "queued" || i.status === "sent");
    const done = all.filter((i) => !["ready", "queued", "sent"].includes(i.status)).slice(0, 40);

    const row = (i) => el("tr", {},
      el("td", {}, el("img", { class: "thumb", src: img(i.status === "approved" && i.after ? i.after : i.before), alt: "" })),
      el("td", {}, el("a", { href: `#/products/${i.productId}` }, i.name), el("div", { class: "muted small" }, `${i.sku} · ${i.slot}`)),
      el("td", { class: "c-desc", title: i.prompt }, i.prompt),
      el("td", {}, el("span", { class: `pill st-${i.status}` }, STATUS[i.status]), i.note ? el("div", { class: "muted small" }, i.note) : null),
      el("td", { class: "muted small" }, i.updated.replace("T", " ").slice(0, 16)),
      el("td", {}, i.status === "queued" || i.status === "failed"
        ? el("button", { class: "btn-quiet small", type: "button", onclick: async () => {
            try { await api("POST", `/api/mocart/items/${i.id}/reject`); await refreshQueue(); renderMocart(); } catch (err) { toast(err.message, true); }
          } }, i.status === "queued" ? "Cancel" : "Dismiss")
        : null));
    const table = (rows, empty) => rows.length
      ? el("div", { class: "table-wrap" }, el("table", { class: "products queue" },
          el("thead", {}, el("tr", {}, ["", "Product", "Prompt", "Status", "Updated", ""].map((h) => el("th", { scope: "col" }, h)))),
          el("tbody", {}, rows.map(row))))
      : el("p", { class: "muted" }, empty);

    const approveAll = ready.length > 1 ? el("button", { class: "btn", type: "button", onclick: async (e) => {
      e.target.disabled = true;
      let last;
      for (const it of ready) {
        try { last = (await api("POST", `/api/mocart/items/${it.id}/approve`)).publish; } catch (err) { toast(err.message, true); break; }
      }
      catalog = await api("GET", "/api/catalog");
      bust = Date.now();
      await refreshQueue();
      renderMocart();
      publishNote(last);
    } }, `Approve all ${ready.length}`) : null;

    view.replaceChildren(
      el("div", { class: "page-head" },
        el("div", {}, el("h1", {}, "Mocart edits"),
          el("p", { class: "muted" }, "Pick products in the grid (or an image on a product page) and choose “Send to Mocart…”. Results wait here for your approval.")),
        el("div", { class: "pager" },
          el("button", { class: "btn-quiet", type: "button", onclick: async () => { await refreshQueue(); renderMocart(); } }, "Refresh"),
          el("button", { class: "btn-quiet", type: "button", title: "Commit and push the store files", onclick: async (e) => {
            e.target.disabled = true;
            try { publishNote((await api("POST", "/api/publish")).publish); } catch (err) { toast(err.message, true); }
            e.target.disabled = false;
          } }, "Publish now"))),
      el("section", { class: "q-section" },
        el("div", { class: "q-head" }, el("h2", {}, `Waiting for approval (${ready.length})`), approveAll),
        ready.length ? el("div", { class: "reviews" }, ready.map(reviewCard)) : el("p", { class: "muted" }, "Nothing waiting. Results from Mocart show up here.")),
      el("section", { class: "q-section" },
        el("h2", {}, `In progress (${open.length})`),
        open.some((i) => i.status === "queued") ? el("p", { class: "hint-box" }, "To start these, tell Claude: “process the Mocart queue”.") : null,
        table(open, "Nothing in progress.")),
      el("section", { class: "q-section" }, el("h2", {}, "History"), table(done, "No finished edits yet.")));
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
    await refreshQueue();
    route();
    setInterval(async () => {   // pick up results Claude delivers while the page is open
      const before = JSON.stringify(queue);
      await refreshQueue();
      if (location.hash === "#/mocart" && JSON.stringify(queue) !== before && !document.querySelector("dialog[open]")) renderMocart();
    }, 15000);
  })();
})();
