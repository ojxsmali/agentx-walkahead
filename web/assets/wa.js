/* WalkAhead engine: API, the shelf mosaic, the swing tag, field colours, status, motion, theme, nav. */
const WA = (() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const rupee = v => "₹" + Number(v).toLocaleString("en-IN");
  const pct = v => (v * 100).toFixed(1).replace(/\.0$/, "") + "%";
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const COLORS = { black: "#26272C", white: "#ECEAE4", navy: "#22336B", olive: "#77803A", blue: "#3B7BEA", grey: "#868B93", red: "#E0393E", green: "#2E9B57", yellow: "#F0BE2B", pink: "#EF86B0", brown: "#865A35", maroon: "#80203A", beige: "#DCCBA6", tan: "#C0915C", gold: "#D3A92E", silver: "#B2B6BC", teal: "#1F9A9A", peach: "#F4AB86", magenta: "#CC2486", ivory: "#F1EAD7", rust: "#BE5A2E" };
  const STATUS = { listening: "Listening", narrowing: "Narrowing the shelf", pinned: "One left, confirming", hold: "Holding back", commit: "Shown", showing: "Showing", done: "Final check passed" };
  const FIELDS = ["category", "colour", "size", "brand", "max_price"];

  async function trace(text, opts = {}) {
    const q = new URLSearchParams({ text, delay: opts.delay ?? 1, max_searches: opts.max_searches ?? 2 });
    if (opts.store) q.set("store", opts.store);
    if (opts.voice) q.set("voice", "1");
    const r = await fetch("/api/trace?" + q); if (!r.ok) throw new Error("trace " + r.status); return r.json();
  }
  async function bench(set = "dev", delay = 1) {
    const r = await fetch(`/api/bench?set=${set}&delay=${delay}`); if (!r.ok) throw new Error("bench " + r.status); return r.json();
  }

  /* which word set which detail: compare the filters before and after each word */
  function fieldMarks(steps) {
    return steps.map((s, i) => {
      const a = i ? steps[i - 1].filters : {}, b = s.filters;
      return FIELDS.find(k => b[k] != null && String(b[k]) !== String(a[k] ?? "")) || null;
    });
  }
  function wordHTML(s, field, extra = "") {
    return `<span class="w ${s.state} ${extra}${field ? " fc-" + field : ""}"${field ? ` data-f="${field}"` : ""} title="${esc(s.why)}">${esc(s.word)}</span>`;
  }

  function swatch(p, size = 58) {
    const c = COLORS[p.colour] || "#555", light = ["white", "beige", "yellow", "silver", "gold", "tan", "peach", "ivory"].includes(p.colour);
    return `<div class="swatch" style="width:${size}px;height:${size}px;background:${c};color:${light ? "#141310" : "#fff"}">${esc(p.category || "")}</div>`;
  }
  function prodHTML(p) {
    return `${swatch(p)}<div><div class="t">${esc(p.title)}</div><div class="m">${esc(p.product_id)} · ${esc(p.brand)} · ${esc(p.colour)}${p.size ? " · size " + esc(p.size) : ""}</div></div><div class="p">${rupee(p.price)}</div>`;
  }
  /* the swing tag. mode: ghost | pinned | held | shown | near */
  function setTag(wrap, p, mode = "ghost", ghostText = "") {
    if (!wrap) return;
    const key = p ? p.product_id + ":" + (mode === "shown" || mode === "near" ? "s" : "p") : "ghost:" + ghostText;
    if (!p) { if (wrap.dataset.k !== key) { wrap.dataset.k = key; wrap.className = "tagwrap"; wrap.innerHTML = `<div class="tagghost">${esc(ghostText || "The tag drops here before the sentence ends.")}</div>`; } return; }
    if (wrap.dataset.k !== key) {
      wrap.dataset.k = key; wrap.className = "tagwrap has";
      wrap.innerHTML = `<span class="string"></span><div class="tag ${mode === "shown" || mode === "near" ? "drop" : ""}"><span class="hole"></span><div class="sw" style="background:${COLORS[p.colour] || "#777"}"></div><div><div class="t">${esc(p.title)}</div><div class="m">${esc(p.product_id)} · ${esc(p.brand)}${p.size ? " · size " + esc(p.size) : ""}${p.differs ? " · differs in " + esc(p.differs) : ""}</div></div><div class="p">${rupee(p.price)}</div><span class="clip">HOLD</span></div>`;
    }
    const t = wrap.querySelector(".tag");
    t.classList.toggle("held", mode === "held"); t.classList.toggle("near", mode === "near");
    t.style.opacity = mode === "pinned" || mode === "held" ? ".62" : "1";
  }
  function status(el, state, text) { if (!el) return; const big = el.classList.contains("statusbig"); el.className = "status " + state + (big ? " statusbig" : ""); el.innerHTML = `<i></i>${esc(text || STATUS[state] || state)}`; }

  /* ---------- the shelf: every product as a tile in its own colour ---------- */
  class Shelf {
    constructor(canvas, store = "kit", opts = {}) {
      this.c = canvas; canvas.style.width = "100%"; canvas.style.height = "100%"; canvas.style.display = "block"; this.ctx = canvas.getContext("2d"); this.max = opts.max || 64; this.pad = opts.pad ?? 10; this.gap = opts.gap ?? .2;
      this.scan = -1; this.running = false; this.setStore(store);
      this.ro = new ResizeObserver(() => this.resize()); this.ro.observe(canvas); this.resize();
    }
    setStore(store) {
      this.store = store; const d = (window.WA_SHELF || {})[store] || { p: [], cats: [], cols: [], brands: [] }; this.d = d;
      this.tiles = d.p.map(r => ({ id: r[0], cat: d.cats[r[1]], col: d.cols[r[2]], size: r[3], brand: d.brands[r[4]], price: r[5], x: 0, y: 0, s: 0, a: 0, tx: 0, ty: 0, ts: 0, ta: 1 }));
      this.live = this.tiles.slice(); this.first = true; if (this.W) this.layout();
    }
    resize() { const r = this.c.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1); if (!r.width) return; this.W = r.width; this.H = r.height; this.c.width = r.width * dpr; this.c.height = r.height * dpr; this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0); this.layout(true); }
    match(t, f) {
      for (const k of FIELDS) { const v = f[k]; if (v == null) continue;
        if (k === "max_price") { if (t.price > v) return false; } else if (String(t[k === "category" ? "cat" : k === "colour" ? "col" : k]).toLowerCase() !== String(v).toLowerCase()) return false; }
      return true;
    }
    /* f = filters; when shelf is false nothing is pulled yet, so the whole store stays lit */
    filter(f, shelf = true) { this.live = shelf ? this.tiles.filter(t => this.match(t, f)) : this.tiles.slice(); this.scan = 0; this.layout(); return this.live.length; }
    reset() { this.live = this.tiles.slice(); this.layout(); }
    layout(snap) {
      const W = this.W - this.pad * 2, H = this.H - this.pad * 2, n = Math.max(1, this.live.length);
      let cols = Math.max(1, Math.ceil(Math.sqrt(n * W / H))), rows = Math.ceil(n / cols);
      while (cols > 1 && Math.ceil(n / (cols - 1)) * (W / (cols - 1)) <= H) { cols--; rows = Math.ceil(n / cols); }
      const cell = Math.min(W / cols, H / rows, this.max), size = cell * (1 - this.gap);
      const ox = this.pad + (W - cols * cell) / 2 + cell / 2, oy = this.pad + (H - rows * cell) / 2 + cell / 2;
      const liveSet = new Set(this.live);
      this.live.forEach((t, i) => { t.tx = ox + (i % cols) * cell; t.ty = oy + Math.floor(i / cols) * cell; t.ts = size; t.ta = 1; });
      this.tiles.forEach(t => { if (!liveSet.has(t)) { t.ts = 0; t.ta = 0; t.ty += 6; } });
      if (snap || this.first || reduce) { this.tiles.forEach(t => { t.x = t.tx; t.y = t.ty; t.s = t.ts; t.a = t.ta; }); this.first = false; }
      this.kick();
    }
    kick() { if (!this.running) { this.running = true; requestAnimationFrame(() => this.frame()); } }
    frame() {
      const g = this.ctx, k = .13; let moving = false;
      g.clearRect(0, 0, this.W, this.H);
      const dark = document.documentElement.dataset.theme !== "light";
      for (const t of this.tiles) {
        t.x += (t.tx - t.x) * k; t.y += (t.ty - t.y) * k; t.s += (t.ts - t.s) * k; t.a += (t.ta - t.a) * k;
        if (Math.abs(t.tx - t.x) + Math.abs(t.ty - t.y) + Math.abs(t.ts - t.s) > .3 || Math.abs(t.ta - t.a) > .01) moving = true;
        if (t.s < .4 || t.a < .02) continue;
        const s = t.s, r = Math.min(6, s * .22);
        g.globalAlpha = t.a; g.fillStyle = COLORS[t.col] || "#888";
        g.beginPath(); g.roundRect(t.x - s / 2, t.y - s / 2, s, s, r); g.fill();
        if (s > 14) { g.strokeStyle = dark ? "rgba(255,255,255,.10)" : "rgba(0,0,0,.10)"; g.lineWidth = 1; g.stroke(); }
      }
      if (this.live.length === 1) { const t = this.live[0]; g.globalAlpha = 1; g.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--go"); g.lineWidth = 3; g.beginPath(); g.roundRect(t.x - t.s / 2 - 7, t.y - t.s / 2 - 7, t.s + 14, t.s + 14, 10); g.stroke(); }
      if (this.scan >= 0) { // a scan line sweeps the shelf once per word
        const x = this.scan * (this.W + 120) - 60; const gr = g.createLinearGradient(x - 60, 0, x + 60, 0);
        gr.addColorStop(0, "rgba(255,255,255,0)"); gr.addColorStop(.5, dark ? "rgba(255,255,255,.16)" : "rgba(17,18,23,.08)"); gr.addColorStop(1, "rgba(255,255,255,0)");
        g.globalAlpha = 1; g.fillStyle = gr; g.fillRect(x - 60, 0, 120, this.H); this.scan += .045; if (this.scan > 1) this.scan = -1; moving = true;
      }
      g.globalAlpha = 1;
      if (moving) requestAnimationFrame(() => this.frame()); else this.running = false;
    }
  }

  const brandMark = `<svg class="mk" viewBox="0 0 28 28" aria-hidden="true"><path d="M9 4h15a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H9L2.5 14z" fill="currentColor"/><circle cx="9.5" cy="14" r="2.3" fill="var(--bg)"/><rect x="14" y="17.5" width="2.2" height="3" rx=".6" fill="var(--f-cat)"/><rect x="16.6" y="17.5" width="2.2" height="3" rx=".6" fill="var(--f-col)"/><rect x="19.2" y="17.5" width="2.2" height="3" rx=".6" fill="var(--f-size)"/><rect x="21.8" y="17.5" width="2.2" height="3" rx=".6" fill="var(--f-brand)"/><rect x="14" y="8" width="8" height="2.2" rx="1" fill="var(--bg)" opacity=".45"/></svg>`;
  function toast(t) { let e = $("#toast"); if (!e) { e = document.createElement("div"); e.id = "toast"; e.className = "toast"; document.body.appendChild(e); } e.textContent = t; e.classList.add("on"); clearTimeout(e._t); e._t = setTimeout(() => e.classList.remove("on"), 1900); }
  function theme(t) {
    if (t) { document.documentElement.dataset.theme = t; try { localStorage.setItem("wa-theme", t) } catch (e) { } }
    const b = $("#themeBtn"); if (b) b.querySelector("span").textContent = document.documentElement.dataset.theme === "light" ? "Dark" : "Light";
  }
  (() => { let t = "dark"; try { t = localStorage.getItem("wa-theme") || "dark" } catch (e) { } document.documentElement.dataset.theme = t; })();
  const PAGES = [["/", "Product"], ["/demo", "Jury bench"], ["/console", "Store console"], ["/studio", "Studio"], ["/faq", "FAQ"], ["/deck", "Deck"]];
  function nav(current) {
    const h = document.createElement("header"); h.className = "nav";
    h.innerHTML = `<div class="wrap"><a class="brand" href="/">${brandMark}WalkAhead</a><nav>${PAGES.map(([u, l]) => `<a href="${u}"${u === current ? ' aria-current="page"' : ""}>${l}</a>`).join("")}</nav><div class="sp"></div><button class="tbtn" id="themeBtn" title="Switch theme (T)"><span>Light</span><kbd>T</kbd></button></div>`;
    document.body.prepend(h); theme();
    $("#themeBtn").onclick = () => theme(document.documentElement.dataset.theme === "light" ? "dark" : "light");
    document.addEventListener("keydown", e => { if (!e.target.matches("input,textarea,select") && (e.key === "t" || e.key === "T") && !e.metaKey && !e.ctrlKey) $("#themeBtn").click(); });
  }
  function splitLines(el) { if (el.dataset.split) return; el.dataset.split = 1; el.innerHTML = el.innerHTML.split(/<br\s*\/?>/i).map(l => `<span class="mask"><span>${l}</span></span>`).join(""); }
  function countTo(el, to, ms = 1200, dec = 0) { if (!el) return; if (reduce) { el.textContent = to.toFixed(dec); return; } const t0 = performance.now(); const f = n => { const p = Math.min(1, (n - t0) / ms), e = 1 - Math.pow(1 - p, 4); el.textContent = (to * e).toLocaleString("en-IN", { minimumFractionDigits: dec, maximumFractionDigits: dec }); if (p < 1) requestAnimationFrame(f); }; requestAnimationFrame(f); }
  function motion() {
    if (reduce || !window.gsap) return null;
    if (window.ScrollTrigger) gsap.registerPlugin(ScrollTrigger);
    let lenis = null;
    if (window.Lenis) { lenis = new Lenis({ lerp: .11 }); if (window.ScrollTrigger) lenis.on("scroll", ScrollTrigger.update); gsap.ticker.add(t => lenis.raf(t * 1000)); gsap.ticker.lagSmoothing(0); }
    $$("[data-rise]").forEach(el => { splitLines(el); gsap.from(el.querySelectorAll(".mask>span"), { yPercent: 110, duration: 1.1, ease: "expo.out", stagger: .08, delay: el.dataset.rise === "now" ? .1 : 0, scrollTrigger: el.dataset.rise === "now" || !window.ScrollTrigger ? undefined : { trigger: el, start: "top 86%", toggleActions: "play none none none" } }); });
    if (window.ScrollTrigger) {
      $$("[data-fade]").forEach(el => gsap.from(el, { y: 28, opacity: 0, duration: 1, ease: "expo.out", scrollTrigger: { trigger: el, start: "top 88%", toggleActions: "play none none none" } }));
      $$("[data-count]").forEach(el => ScrollTrigger.create({ trigger: el, start: "top 90%", once: false, onEnter: () => countTo(el, +el.dataset.count, 1300, +(el.dataset.dec || 0)) }));
    }
    return lenis;
  }
  /* voice: ask the server which speech guess the store understands best */
  async function bestGuess(alts, store) {
    try { const r = await fetch("/api/voice?" + new URLSearchParams({ alts: alts.join("||"), store: store || "kit" })); if (r.ok) return r.json(); } catch (e) { }
    return { raw: alts[0] || "", text: alts[0] || "", fixes: [] };
  }
  function fixesHTML(fx) { return (fx || []).filter(f => f.heard !== f.as).map(f => `<span class="pill fc-brand">heard “${esc(f.heard)}” → ${esc(f.as)}</span>`).join(" "); }
  return { bestGuess, fixesHTML, $, $$, esc, rupee, pct, wait, reduce, trace, bench, fieldMarks, wordHTML, swatch, prodHTML, setTag, status, Shelf, toast, theme, nav, motion, splitLines, countTo, brandMark, COLORS, STATUS, FIELDS };
})();
