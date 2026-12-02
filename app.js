(function () {
  const store = window.STORE;
  const products = window.PRODUCTS;
  const categories = window.CATEGORIES;
  const fmt = new Intl.NumberFormat(undefined, { style: "currency", currency: store.currency });
  const $ = (id) => document.getElementById(id);
  // weight is stored in grams
  const formatWeight = (g) => (g >= 1000 ? `${+(g / 1000).toFixed(2)} kg` : `${g} g`);

  // Store-wide text
  document.title = store.name;
  $("brand").textContent = store.name;
  $("footer-name").textContent = store.name;
  $("tagline").textContent = store.tagline;
  $("year").textContent = new Date().getFullYear();
  $("contact-link").href = "mailto:" + store.contactEmail;
  $("contact-link").textContent = store.contactEmail;

  const state = { category: "All", sub: "All", q: "", sort: "featured" };

  function chip(label, selected, onClick, extra) {
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("aria-pressed", String(selected));
    b.innerHTML = `<span></span>${extra != null ? `<small>${extra}</small>` : ""}`;
    b.firstChild.textContent = label;
    b.addEventListener("click", onClick);
    return b;
  }

  // ---- Catalog routing: #shop, #shop/kitchen, #shop/kitchen/cookware
  const slug = (s) => s.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const hashFor = (cat, sub) =>
    cat === "All" ? "#shop" : "#shop/" + slug(cat) + (sub && sub !== "All" ? "/" + slug(sub) : "");
  const countFor = (cat, sub) => products.filter((p) =>
    (cat === "All" || p.category === cat) && (!sub || sub === "All" || p.subcategory === sub)).length;

  function applyHash(scroll) {
    const h = location.hash;
    // Product links: #product/<id> opens that product (used as the store page in Mocart)
    if (h.startsWith("#product/")) {
      const p = products.find((x) => x.id === decodeURIComponent(h.slice(9)));
      if (!p) return false;
      render();
      $("shop").scrollIntoView();
      open(p);
      return true;
    }
    if (h !== "#shop" && !h.startsWith("#shop/")) return false;
    const [, c, s] = h.slice(1).split("/");
    const cat = categories.find((x) => slug(x.name) === c);
    state.category = cat ? cat.name : "All";
    state.sub = (cat && cat.subcategories.find((x) => slug(x) === s)) || "All";
    if (cat) treeOpen.side.add(cat.name);
    render();
    if (scroll && h !== "#shop") $("shop").scrollIntoView({ behavior: "smooth" });
    return true;
  }

  // ---- Catalog tree (used in the header menu and the sidebar)
  const treeOpen = {
    menu: new Set(categories.filter((c) => c.subcategories.length).map((c) => c.name)),
    side: new Set(),
  };

  function treeLink(label, cat, sub, current) {
    const a = document.createElement("a");
    a.className = "tree-link";
    a.href = hashFor(cat, sub);
    a.innerHTML = "<span></span><small></small>";
    a.firstChild.textContent = label;
    a.lastChild.textContent = countFor(cat, sub);
    if (current) a.setAttribute("aria-current", "page");
    a.addEventListener("click", () => {
      closeMenu();
      if (a.getAttribute("href") === location.hash) applyHash(true); // same link: still scroll
    });
    return a;
  }

  function buildTree(container, which) {
    const open = treeOpen[which];
    container.innerHTML = "";
    const ul = document.createElement("ul");
    ul.className = "tree";
    ul.setAttribute("role", "list");

    const allLi = document.createElement("li");
    allLi.innerHTML = '<div class="tree-row"><span class="twisty-space"></span></div>';
    allLi.firstChild.appendChild(treeLink("All products", "All", null, state.category === "All"));
    ul.appendChild(allLi);

    categories.forEach((c) => {
      const li = document.createElement("li");
      const row = document.createElement("div");
      row.className = "tree-row";
      const hasSubs = c.subcategories.length > 0;
      const expanded = hasSubs && open.has(c.name);
      if (hasSubs) {
        const t = document.createElement("button");
        t.type = "button";
        t.className = "twisty";
        t.setAttribute("aria-expanded", String(expanded));
        t.setAttribute("aria-label", (expanded ? "Collapse " : "Expand ") + c.name);
        t.innerHTML = '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="M6 3l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
        t.addEventListener("click", () => {
          open.has(c.name) ? open.delete(c.name) : open.add(c.name);
          buildTree(container, which);
          container.querySelector(`.twisty[aria-label$="${c.name}"]`)?.focus();
        });
        row.appendChild(t);
      } else {
        row.insertAdjacentHTML("beforeend", '<span class="twisty-space"></span>');
      }
      row.appendChild(treeLink(c.name, c.name, null, state.category === c.name && state.sub === "All"));
      li.appendChild(row);

      if (hasSubs) {
        const sub = document.createElement("ul");
        sub.className = "subtree";
        sub.hidden = !expanded;
        c.subcategories.forEach((s) => {
          const sli = document.createElement("li");
          sli.appendChild(treeLink(s, c.name, s, state.category === c.name && state.sub === s));
          sub.appendChild(sli);
        });
        li.appendChild(sub);
      }
      ul.appendChild(li);
    });
    container.appendChild(ul);
  }

  function renderNav() {
    buildTree($("cat-nav"), "side");
    buildTree($("menu-tree"), "menu");

    $("crumbs").textContent = state.category === "All" ? "All products"
      : state.sub === "All" ? state.category : `${state.category} › ${state.sub}`;

    const sub = $("subfilters");
    sub.innerHTML = "";
    const cat = categories.find((c) => c.name === state.category);
    if (cat && cat.subcategories.length) {
      ["All", ...cat.subcategories].forEach((s) =>
        sub.appendChild(chip(s === "All" ? "All " + cat.name : s, state.sub === s, () => {
          location.hash = hashFor(cat.name, s);
        })));
    }
  }

  // ---- Header menu open / close
  const menu = $("menu"), menuBtn = $("menu-btn"), backdrop = $("menu-backdrop");
  function openMenu() {
    document.documentElement.style.setProperty("--header-h", $("site-header").getBoundingClientRect().bottom + "px");
    menu.hidden = false;
    backdrop.hidden = false;
    menuBtn.setAttribute("aria-expanded", "true");
    menu.querySelector(".tree-link")?.focus();
  }
  function closeMenu() {
    if (menu.hidden) return;
    menu.hidden = true;
    backdrop.hidden = true;
    menuBtn.setAttribute("aria-expanded", "false");
  }
  menuBtn.addEventListener("click", () => (menu.hidden ? openMenu() : closeMenu()));
  backdrop.addEventListener("click", closeMenu);
  $("menu-close").addEventListener("click", () => { closeMenu(); menuBtn.focus(); });
  menu.querySelectorAll(".menu-links a").forEach((a) => a.addEventListener("click", closeMenu));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !menu.hidden) { closeMenu(); menuBtn.focus(); }
  });
  window.addEventListener("hashchange", () => applyHash(true));

  function filtered() {
    const q = state.q.trim().toLowerCase();
    let list = products.filter((p) =>
      (state.category === "All" || p.category === state.category) &&
      (state.sub === "All" || p.subcategory === state.sub) &&
      (!q || [p.name, p.brand, p.sku, p.description, p.category, p.subcategory || ""].join(" ").toLowerCase().includes(q)));
    if (state.sort === "price-asc") list = [...list].sort((a, b) => a.price - b.price);
    if (state.sort === "price-desc") list = [...list].sort((a, b) => b.price - a.price);
    if (state.sort === "name") list = [...list].sort((a, b) => a.name.localeCompare(b.name));
    return list;
  }

  function render() {
    renderNav();
    const list = filtered();
    $("count").textContent = `${list.length} product${list.length === 1 ? "" : "s"}`;
    const grid = $("grid");
    grid.innerHTML = "";
    if (!list.length) {
      grid.innerHTML = '<p class="muted">No products match your search.</p>';
      return;
    }
    list.forEach((p) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "card";
      card.innerHTML = `<img class="media" loading="lazy" alt="">
        <div class="card-body"><p class="brand-line"></p><h3></h3><div class="row"><span class="cat"></span><span class="pr"></span></div></div>`;
      const img = card.querySelector("img");
      img.src = p.images.main;
      img.alt = p.name;
      card.querySelector(".brand-line").textContent = p.brand;
      card.querySelector("h3").textContent = p.name;
      card.querySelector(".cat").textContent = p.subcategory || p.category;
      card.querySelector(".pr").textContent = fmt.format(p.price);
      card.addEventListener("click", () => open(p));
      grid.appendChild(card);
    });
  }

  $("search").addEventListener("input", (e) => { state.q = e.target.value; render(); });
  $("sort").addEventListener("change", (e) => { state.sort = e.target.value; render(); });

  // Product dialog with a 3-image gallery
  const dlg = $("product-dialog");
  const LABELS = { main: "Main", hero: "Hero", marketing: "Marketing" };
  function show(p, kind) {
    $("dlg-media").src = p.images[kind];
    $("dlg-media").alt = `${p.name} — ${LABELS[kind]} image`;
    $("dlg-thumbs").querySelectorAll("button").forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.kind === kind)));
  }
  function open(p) {
    const thumbs = $("dlg-thumbs");
    thumbs.innerHTML = "";
    Object.keys(LABELS).forEach((kind) => {
      const b = document.createElement("button");
      b.type = "button";
      b.dataset.kind = kind;
      b.innerHTML = `<img alt=""><span>${LABELS[kind]}</span>`;
      b.querySelector("img").src = p.images[kind];
      b.addEventListener("click", () => show(p, kind));
      thumbs.appendChild(b);
    });
    show(p, "main");
    $("dlg-cat").textContent = p.subcategory ? `${p.category} › ${p.subcategory}` : p.category;
    $("dlg-title").textContent = p.name;
    $("dlg-price").textContent = fmt.format(p.price);
    $("dlg-desc").textContent = p.description;
    $("dlg-credit").hidden = !p.photoCredit;
    if (p.photoCredit) {
      $("dlg-credit-link").textContent = p.photoCredit.name;
      $("dlg-credit-link").href = p.photoCredit.url;
    }
    $("dlg-brand").textContent = p.brand;
    $("dlg-sku").textContent = p.sku;
    $("dlg-weight").textContent = formatWeight(p.weight);
    const buy = $("dlg-buy");
    if (p.paymentLink) {
      buy.href = p.paymentLink;
      buy.textContent = "Buy now";
      buy.removeAttribute("aria-disabled");
    } else {
      buy.removeAttribute("href");
      buy.textContent = "Coming soon";
      buy.setAttribute("aria-disabled", "true");
    }
    dlg.showModal();
  }
  $("dlg-close").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });

  if (!applyHash(true)) render();
})();
