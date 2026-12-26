/* P8 (1.26): the pages' one formatter of distances and heights - metres / km, or feet / nautical miles (the
   app's Settings > Map and objects; the app's own is mapDefaults.ts fmtDistance). */
/* a number with its unit, in the page's language (as the app's i18n/held.ts): in Hebrew the unit after the number, the sign before it */
function svUnit(num, unit) {
  "use strict";
  const he = { m: "\u05de\u05f3", km: "\u05e7\u05f4\u05de", ft: "\u05e8\u05d2\u05dc", NM: "\u05de\u05d9\u05d9\u05dc \u05d9\u05de\u05d9" };
  return document.documentElement.lang === "he" ? "\u2067\u2066" + num + "\u2069 " + he[unit] + "\u2069" : num + " " + unit;
}
function svDist(m, units) {
  "use strict";
  const a = Math.abs(m);
  if (units === "imperial") return a >= 1852 ? svUnit((m / 1852).toFixed(2), "NM") : svUnit((m / 0.3048).toFixed(0), "ft");
  return a >= 1000 ? svUnit((m / 1000).toFixed(a >= 10000 ? 1 : 2), "km") : svUnit(m.toFixed(a >= 100 ? 0 : 1), "m");
}

/* The relation box of the offline pages - the app's relation box
   (RelationPanel.tsx) in plain JS: the reference and the compared object at the page's time - range,
   horizontal distance, Δalt, bearing, relative bearing, closure, closest-approach time, heading Δ. The
   pair is chosen in its header (solid ring: the reference, dashed: compared); the toolbar's Relation
   button shows / hides it. Objects: {name, color, t[], E[], N[], U[] | null, yaw[] | null} in local metres
   (east / north / up) on one origin. */
function svRelation(host, objs, S, pair, onPair, onSeek) {
  "use strict";
  const api = { pair: { p: 0, s: 1 }, update: function () {}, el: null, at: null };
  const bs = function (a, v) { let lo = 0, hi = a.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (a[m] <= v) lo = m; else hi = m - 1; } return lo; };
  const wrap = function (d) { return ((d + 540) % 360) - 180; };
  // an object at time t (interpolated; angles the short way), null outside its span
  const at = function (o, t) {
    const n = o.t.length;
    if (!n || t < o.t[0] - 1e-9 || t > o.t[n - 1] + 1e-9) return null;
    const k = bs(o.t, t), k2 = Math.min(n - 1, k + 1);
    if (o.cut && o.cut.has(k) && t > o.t[k] + 1e-6 && t < o.t[k2] - 1e-6) return null;      // it has no place there
    const f = o.t[k2] > o.t[k] ? (t - o.t[k]) / (o.t[k2] - o.t[k]) : 0;
    const L = function (a) { return a ? a[k] + (a[k2] - a[k]) * f : null; };
    const y = o.yaw && o.yaw[k] !== null && o.yaw[k2] !== null ? o.yaw[k] + wrap(o.yaw[k2] - o.yaw[k]) * f : null;
    return { e: L(o.E), n: L(o.N), u: o.U ? L(o.U) : null, yaw: y };
  };
  api.at = at;
  const idx = function (name, d) { const i = objs.findIndex(function (o) { return o.name === name; }); return i >= 0 ? i : d; };
  api.pair.p = idx(pair && pair.primary, 0);
  api.pair.s = idx(pair && pair.secondary, api.pair.p === 0 ? 1 : 0);
  if (api.pair.s === api.pair.p) api.pair.s = api.pair.p === 0 ? 1 : 0;
  if (objs.length < 2) return api;
  const dist = function (m) { return svDist(m, S.units); };
  const deg = function (v) { return v === null ? "—" : v.toFixed(1) + "°"; };
  const box = document.createElement("div"); box.className = "svrel"; box.setAttribute("role", "region"); box.setAttribute("aria-label", S.relation);
  const head = document.createElement("div"); head.className = "svrel-head";
  const fold = document.createElement("button"); fold.className = "svrel-fold"; fold.textContent = "▾"; fold.title = S.fold;
  const sel = function (cls, label, v) {
    const l = document.createElement("label"); l.className = cls; l.title = label;
    const ring = document.createElement("i"); ring.className = "svring " + (cls === "svrel-ref" ? "p" : "s");
    const s = document.createElement("select"); s.setAttribute("aria-label", label);
    objs.forEach(function (o, i) { const op = document.createElement("option"); op.value = i; op.textContent = o.name; s.append(op); });
    s.value = String(v); l.append(ring, s); return { l: l, s: s };
  };
  const ref = sel("svrel-ref", S.ref, api.pair.p), cmp = sel("svrel-cmp", S.cmp, api.pair.s);
  const swap = document.createElement("button"); swap.className = "svrel-swap"; swap.textContent = "⇄"; swap.title = S.swap;
  const close = document.createElement("button"); close.className = "svrel-close"; close.textContent = "×"; close.title = S.hide;
  head.append(fold, ref.l, swap, cmp.l, close);
  const body = document.createElement("div"); body.className = "svrel-body";
  box.append(head, body); host.append(box);
  api.el = box;
  let lastT = null;
  const changed = function () { onPair && onPair(api.pair); if (lastT !== null) api.update(lastT); };
  ref.s.onchange = function () { api.pair.p = +ref.s.value; if (api.pair.s === api.pair.p) { api.pair.s = objs.findIndex(function (_, i) { return i !== api.pair.p; }); cmp.s.value = api.pair.s; } changed(); };
  cmp.s.onchange = function () { api.pair.s = +cmp.s.value; if (api.pair.s === api.pair.p) { api.pair.p = objs.findIndex(function (_, i) { return i !== api.pair.s; }); ref.s.value = api.pair.p; } changed(); };
  swap.onclick = function () { const p = api.pair.p; api.pair.p = api.pair.s; api.pair.s = p; ref.s.value = api.pair.p; cmp.s.value = api.pair.s; changed(); };
  fold.onclick = function () { body.hidden = !body.hidden; fold.textContent = body.hidden ? "▸" : "▾"; fold.title = body.hidden ? S.unfold : S.fold; };
  close.onclick = function () { api.show(false); };
  api.onShow = null;
  api.show = function (on) { box.hidden = !on; if (api.onShow) api.onShow(on); };
  api.shown = function () { return !box.hidden; };
  api.update = function (t) {
    lastT = t;
    const P = objs[api.pair.p], Q = objs[api.pair.s];
    const p0 = at(P, t), s0 = at(Q, t), p1 = at(P, t + 0.5), s1 = at(Q, t + 0.5);
    body.textContent = "";
    if (!p0 || !s0) { body.textContent = S.noTime; return; }
    const de = s0.e - p0.e, dn = s0.n - p0.n, du = p0.u !== null && s0.u !== null ? s0.u - p0.u : null;
    const horiz = Math.hypot(de, dn), slant = du !== null ? Math.hypot(horiz, du) : null;
    const brg = (Math.atan2(de, dn) * 180 / Math.PI + 360) % 360;
    const rows = [[S.range, dist(slant !== null ? slant : horiz)]];
    if (slant !== null) rows.push([S.horiz, dist(horiz)]);
    if (du !== null) rows.push([S.dalt, (du >= 0 ? "+" : "") + dist(du)]);
    rows.push([S.bearing, deg(brg)]);
    if (p0.yaw !== null) rows.push([S.relBearing, deg(wrap(brg - p0.yaw))]);
    if (p1 && s1) {
      const r0 = slant !== null ? slant : horiz;
      const de1 = s1.e - p1.e, dn1 = s1.n - p1.n, du1 = du !== null && p1.u !== null && s1.u !== null ? s1.u - p1.u : 0;
      const r1 = du !== null ? Math.hypot(de1, dn1, du1) : Math.hypot(de1, dn1);
      rows.push([S.closure, (-(r1 - r0) / 0.5).toFixed(1) + " m/s"]);
      const v = [(de1 - de) / 0.5, (dn1 - dn) / 0.5, du !== null ? (du1 - du) / 0.5 : 0], rr = [de, dn, du || 0];
      const vv = v[0] * v[0] + v[1] * v[1] + v[2] * v[2];
      const tca = vv > 1e-9 ? -(rr[0] * v[0] + rr[1] * v[1] + rr[2] * v[2]) / vv : null;
      if (tca !== null && tca > 0 && tca < 3600) rows.push([S.tca, tca.toFixed(1) + " " + S.sec, t + tca]);   // a click: go there
    }
    if (p0.yaw !== null && s0.yaw !== null) rows.push([S.hdgDiff, deg(wrap(s0.yaw - p0.yaw))]);
    rows.forEach(function (r) { const d = document.createElement("div"); const a = document.createElement("span"); const b = document.createElement("bdi");
      a.textContent = r[0]; b.textContent = r[1]; b.dir = "ltr"; d.append(a, b); body.append(d);
      if (r[2] !== undefined && onSeek) { d.className = "seek"; d.title = S.tcaGo; d.tabIndex = 0;
        const go = function () { onSeek(r[2]); }; d.onclick = go; d.onkeydown = function (e) { if (e.key === "Enter") go(); }; } });
    api.value = { horiz: horiz, slant: slant, bearing: brg };          // for tests
  };
  return api;
}

/* The page's toolbar: its words, the camera (Free · On the object) and the object it is on
   (default the reference). `set(mode)` is called on a change. */
function svToolbar(S, objs, start, set) {
  "use strict";
  const $ = function (id) { return document.getElementById(id); };
  const words = { camT: S.camera, objT: S.object, timeT: S.time };
  Object.keys(words).forEach(function (id) { if ($(id)) $(id).textContent = words[id]; });
  [["zin", S.zin], ["zout", S.zout], ["fit", S.fit], ["theme", S.theme], ["rel", S.relationHint]].forEach(function (p) {
    const b = $(p[0]); if (b) { b.title = p[1]; b.setAttribute("aria-label", p[1]); } });
  if ($("rel")) $("rel").textContent = S.relation;
  if ($("slider")) $("slider").setAttribute("aria-label", S.time);
  const cams = Array.prototype.slice.call(document.querySelectorAll("#cam button"));
  // the app's two cameras: Free · On the object ("centre")
  const label = { free: S.camFree, centre: S.camCentre }, hint = { free: S.camFreeHint, centre: S.camCentreHint };
  cams.forEach(function (b) { b.textContent = label[b.dataset.cam]; b.title = hint[b.dataset.cam]; });
  const sel = $("obj");
  objs.forEach(function (o, i) { const op = document.createElement("option"); op.value = i; op.textContent = o.name; sel.append(op); });
  sel.value = String(start.obj);
  const h = svHash.read();
  const modes = cams.map(function (b) { return b.dataset.cam; });
  // a link made with an earlier page: Behind it / Cockpit were on the object, From above was not
  const hc = h.cam === "close" || h.cam === "cockpit" ? "centre" : h.cam === "top" ? "free" : h.cam;
  const st = { mode: modes.indexOf(hc) >= 0 ? hc : start.mode, obj: h.obj !== undefined && objs[+h.obj] ? +h.obj : start.obj };
  sel.value = String(st.obj);
  const show = function () { cams.forEach(function (b) { const on = b.dataset.cam === st.mode; b.classList.toggle("on", on); b.setAttribute("aria-checked", String(on)); }); };
  cams.forEach(function (b) { b.addEventListener("click", function () { st.mode = b.dataset.cam; show(); set(st, true); }); });
  sel.addEventListener("change", function () { st.obj = +sel.value; if (st.mode === "free") st.mode = "centre"; show(); set(st, true); });
  show();
  return { st: st, free: function () { if (st.mode !== "free") { st.mode = "free"; show(); set(st, false); } },
    // P10: the Story moves the camera itself (no user's choice: no glide of the toolbar's own)
    to: function (mode, obj) { st.mode = mode; st.obj = obj; sel.value = String(obj); show(); } };
}

/* The time a page moves to: its own slider, or - inside a replay page or a live report - the page's one time
   (the report's viewer.js listens for "replay-seek"). */
function svSeek(slider, t, draw) {
  "use strict";
  if (window.parent && window.parent !== window) { try { window.parent.postMessage({ sv: "replay-seek", t: t }, "*"); } catch (e) { /* no parent page */ } }
  slider.value = Math.min(+slider.max, Math.max(+slider.min, t)); draw();
}

/* The trail, a row under the time slider as in the app (owner, 2026-12-09): *Whole track* draws all of each track;
   the slider how much of it behind the object - left none, right from the start, between the last seconds (a log
   scale over the recording's length `len`). It starts as the map was in the app (`tail`: null = whole, 0 = from the
   start, seconds, -1 = none). `sec`: null whole · -1 none · 0 from the start · seconds; `from(t)`: where the drawn
   part starts at time t (null = whole track, Infinity = nothing). */
function svTrail(S, tail, len, onChange) {
  "use strict";
  const $ = function (id) { return document.getElementById(id); };
  const rng = $("trail"), all = $("trailAll"), val = $("trailV");
  const st = { sec: typeof tail === "number" ? tail : null, from: function (t) { return st.sec === null ? null : st.sec < 0 ? Infinity : st.sec === 0 ? -Infinity : t - st.sec; } };
  if (!rng) return st;
  const N = 1000, L = Math.log(Math.max(2, len || 600));
  const toPos = function (s) { return s === null || s === 0 ? N : s < 0 ? 0 : Math.max(1, Math.min(N - 1, Math.round(1 + (N - 2) * Math.log(Math.max(1, s)) / L))); };
  const toSec = function (p) { if (p <= 0) return -1; if (p >= N) return 0; const s = Math.exp((p - 1) / (N - 2) * L); return s < 10 ? Math.round(s * 10) / 10 : Math.round(s); };
  $("trailT").textContent = S.trail; $("trailAllT").textContent = S.trailAll;
  rng.title = S.trailHint; rng.setAttribute("aria-label", S.trail);
  const show = function () {
    all.checked = st.sec === null; rng.value = toPos(st.sec); rng.classList.toggle("whole", st.sec === null);
    val.textContent = st.sec === null ? "" : st.sec < 0 ? S.trailNone : st.sec === 0 ? S.trailStart : st.sec + " " + S.sec;
  };
  rng.addEventListener("input", function () { st.sec = toSec(+rng.value); show(); onChange(); });
  all.addEventListener("change", function () { st.sec = all.checked ? null : 0; show(); onChange(); });
  show();
  return st;
}

/* A page opened on its own keeps the view in its address: #t=…&cam=…&obj=… - a link to the same moment, camera
   and object (paste it with the file). Inside a report the report's own address keeps the time. */
const svHash = {
  read: function () {
    const out = {};
    (location.hash || "").replace(/^#/, "").split("&").forEach(function (kv) { const p = kv.split("="); if (p.length === 2) out[p[0]] = decodeURIComponent(p[1]); });
    return out;
  },
  write: function (t, cam) {
    if (window.parent && window.parent !== window) return;
    try { history.replaceState(null, "", "#t=" + (+t).toFixed(2) + "&cam=" + cam.mode + "&obj=" + cam.obj); } catch (e) { /* a page without history */ }
  },
};

/* P6 (1.26): the legend of the offline pages - each row a button: a click hides / shows that object, Alt+click
   shows only it (again: all). One rule as in the app: a hidden object is not drawn and keeps its place
   (greyed, struck through). `objs`: [{name, color, track, hidden}]; onChange() redraws. Returns
   {hidden(i), list()}. */
function svLegend(host, objs, S, onChange) {
  "use strict";
  const off = objs.map(function (o) { return !!o.hidden; });
  const rows = [];
  const paint = function () { rows.forEach(function (b, i) { b.classList.toggle("off", off[i]); b.setAttribute("aria-pressed", String(!off[i])); }); };
  objs.forEach(function (o, i) {
    const b = document.createElement("button"); b.type = "button"; b.className = "lg";
    b.title = (S.legendHint || "Click: hide / show · Alt+click: only this one");
    const sw = document.createElement("i"); sw.style.borderTopColor = o.color; if (o.track) sw.className = o.track;
    b.append(sw, document.createTextNode(o.name));
    b.addEventListener("click", function (e) {
      if (e.altKey) {
        const alone = off.every(function (h, j) { return h === (j !== i); });
        for (let j = 0; j < off.length; j++) off[j] = alone ? false : j !== i;
      } else off[i] = !off[i];
      paint(); onChange();
    });
    rows.push(b); host.append(b);
  });
  paint();
  return { hidden: function (i) { return off[i]; }, list: function () { return objs.filter(function (_, i) { return off[i]; }).map(function (o) { return o.name; }); } };
}

/* P7 (1.26): a place's tag over the map / scene - its icon (the app's shape, embedded by the app) or a dot, and
   its name. `p`: {name, kind, color, img}. */
function svPlaceTag(host, x, y, p) {
  "use strict";
  const d = document.createElement("div");
  d.className = "place-tag " + (p.kind || "point");
  d.style.left = x + "px"; d.style.top = y + "px";
  if (p.kind === "point" && p.img) { const im = document.createElement("img"); im.src = p.img; im.alt = ""; d.append(im); }
  else if (p.kind === "point") { const i = document.createElement("i"); i.style.background = p.color || "#d29922"; d.append(i); }
  if (p.num && p.kind === "point" && !p.img) { const i = d.firstChild; i.className = "num"; i.textContent = p.num; d.style.zIndex = String(20 - p.num); }     // a report's departure: over what stands beside it
  const s = document.createElement("span"); s.textContent = p.num ? p.name.replace(/^\d+( · )?/, "") : p.name; d.append(s);
  host.append(d);
  return d;
}
