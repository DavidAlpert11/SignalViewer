/* made by tools/make_report_answer.mjs from frontend/src/answerPlaces.ts and answerPaint.ts: change them, not this */
window.svAnswer = (function () {
const BIG = 14, SMALL = 12;
const GAP = 7;
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const meets = (a, b) => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
function covers(g, r) {
    let n = 0;
    for (const cols of g.lines)
        for (let k = Math.max(0, Math.floor((r.x - g.box.left) / g.step)); k < cols.length && g.box.left + k * g.step < r.x + r.w; k++) {
            const c = cols[k];
            if (c && c[0] <= r.y + r.h && c[1] >= r.y)
                n++;
        }
    return n;
}
function place(page, g) {
    var _a;
    const { box, d } = g, right = box.left + box.width, bottom = box.top + box.height;
    const shapes = [], labels = [];
    const cx = (t) => clamp(g.x(t), box.left, right), cy = (y) => clamp(y, box.top, bottom);
    const seen = (y) => y >= box.top && y <= bottom;
    const inside = (r) => r.x >= box.left && r.x + r.w <= right && r.y >= box.top && r.y + r.h <= bottom;
    const shown = (spans) => spans.filter(([a, b]) => g.x(b) >= box.left && g.x(a) <= right).map(([a, b]) => [cx(a), cx(b)]);
    const onMark = (r) => shapes.some((s) => (s.type === "level" || s.type === "span") && meets(r, { x: s.x0, y: s.y - d, w: s.x1 - s.x0, h: 2 * d })
        || s.type === "span" && meets(r, { x: s.x1 - d, y: Math.min(s.y, s.drop), w: 2 * d, h: Math.abs(s.y - s.drop) })
        || s.type === "peak" && meets(r, { x: s.x - d, y: Math.min(s.y0, s.y1), w: 2 * d, h: Math.abs(s.y0 - s.y1) }));
    const cost = (r) => covers(g, r) + (onMark(r) ? 8 : 0) + (labels.some((l) => meets(l, r)) ? 1000 : 0) + (inside(r) ? 0 : 500);
    const put = (of, text, big, tone, at) => {
        if (!text)
            return;
        const w = g.measure(text, big), h = (big ? BIG : SMALL) * 1.3 * d;
        let best = null, least = Infinity;
        for (const [x, y] of at(w, h)) {
            const r = { x, y, w, h }, c = cost(r);
            if (c < least) {
                least = c;
                best = r;
            }
            if (!c)
                break;
        }
        if (!best || (least >= 1 && !big))
            return;
        labels.push({ ...best, x: clamp(best.x, box.left, Math.max(box.left, right - w)), y: clamp(best.y, box.top, Math.max(box.top, bottom - h)), text, big, tone, of });
    };
    const parts = page.marks.flatMap((m) => m.parts.map((p) => ({ ...p, of: m.kind, ok: m.ok })));
    for (const p of parts) {
        const { ok } = p;
        if (p.type === "band") {
            const a = g.y(p.lo), b = g.y(p.hi);
            for (const [x0, x1] of shown([[p.a, p.b]]))
                shapes.push({ type: "band", ok, x0, x1, y0: cy(Math.min(a, b)), y1: cy(Math.max(a, b)) });
        }
        else if (p.type === "level") {
            if (seen(g.y(p.y)))
                for (const [x0, x1] of shown(p.spans))
                    shapes.push({ type: "level", ok, x0, x1, y: g.y(p.y) });
        }
        else if (p.type === "over")
            for (const [x0, x1] of shown(p.spans))
                shapes.push({ type: "over", ok, x0, x1, y: cy(g.y(p.y)), side: p.side });
        else if (p.type === "corridor")
            for (const [x0, x1] of shown([[p.a, p.b]]))
                shapes.push({ type: "corridor", ok, x0, x1, abs: p.abs, pct: p.pct });
        else if (p.type === "apart")
            for (const [x0, x1] of shown(p.spans))
                shapes.push({ type: "apart", ok, x0, x1, ...(p.period ? { period: p.period } : {}) });
    }
    for (const p of parts)
        if (p.type === "peak") {
            const x = g.x(p.t), y0 = cy(g.y(p.from)), y1 = cy(g.y(p.y)), up = y1 <= y0;
            if (x < box.left - 1 || x > right + 1)
                continue;
            shapes.push({ type: "peak", ok: p.ok, x, y0, y1 });
            put(p.of, p.text, true, p.ok ? "ok" : "bad", (w, h) => {
                const beyond = up ? y1 - GAP * d - h : y1 + GAP * d, mid = clamp(x - w / 2, box.left + GAP * d, Math.max(box.left + GAP * d, right - w - GAP * d)), half = (y0 + y1 - h) / 2;
                const far = [1, 2, 3, 4, 5].flatMap((k) => [[mid, beyond + (up ? -1 : 1) * k * h * 0.8], [mid, (up ? y0 + GAP * d : y0 - GAP * d - h) + (up ? 1 : -1) * k * h * 0.8]]);
                return [[mid, beyond], [x + 2 * GAP * d, beyond], [x - w - 2 * GAP * d, beyond], [x + 1.5 * GAP * d, half], [x - w - 1.5 * GAP * d, half], [x + 4 * GAP * d, y1], [x - w - 4 * GAP * d, y1], ...far];
            });
        }
    for (const p of parts)
        if (p.type === "level" && seen(g.y(p.y))) {
            const y = g.y(p.y), in_ = shown(p.spans);
            if (!in_.length)
                continue;
            const a = in_[0][0], b = in_[in_.length - 1][1], tone = p.ok ? "ok" : "bad";
            put(p.of, p.text, false, tone, (w, h) => [[a - w - GAP * d, y - h / 2], ...[b - w - GAP * d, a + GAP * d, (a + b - w) / 2, a + (b - a) * 0.75 - w / 2, a + (b - a) * 0.25 - w / 2]
                    .flatMap((x) => [[x, y - h - 2 * d], [x, y + 2 * d]])]);
        }
    for (const p of parts)
        if (p.type === "span") {
            if (g.x(p.b) < box.left || g.x(p.a) > right)
                continue;
            const x0 = cx(p.a), x1 = cx(p.b), band = shapes.find((s) => s.type === "band");
            const lo = band ? band.y1 : bottom, hi = band ? band.y0 : box.top, tick = g.x(p.tick);
            const peak = shapes.find((s) => s.type === "peak"), first = g.lines.length ? g.lines[g.lines.length - 1].find((c) => c) : null;
            const busy = peak ? (peak.y1 < peak.y0 ? -1 : 1) : first && first[0] < hi ? 1 : -1;
            const w = g.measure(p.text, true), h = BIG * 1.3 * d, room = right - x1 >= w + 2 * GAP * d;
            let row = lo, least = Infinity, drop = lo;
            for (const side of [1, -1])
                for (let k = 9; k < 60; k++) {
                    const y = side > 0 ? lo + k * 8 * d : hi - k * 8 * d;
                    if (y > bottom - 26 * d || y < box.top + h + 4 * d)
                        break;
                    const text = room ? { x: x1 + GAP * d, y: y - h / 2, w, h } : { x: x1 - w, y: y - h - 4 * d, w, h };
                    const c = Math.max(0, covers(g, { x: x0, y: y - 3 * d, w: x1 - x0, h: 6 * d }) - 6) * 2 + cost(text) * 4 + covers(g, { x: x0, y: y + 5 * d, w: x1 - x0, h: SMALL * 1.4 * d }) * 0.5
                        + labels.filter((l) => meets(l, { x: x0, y: y - 4 * d, w: x1 - x0, h: 8 * d })).length * 300 + k * 0.4 + (side === busy ? 60 : 0);
                    if (c < least) {
                        least = c;
                        row = y;
                        drop = side > 0 ? lo : hi;
                    }
                }
            if (least === Infinity) {
                row = cy((box.top + bottom) / 2);
                drop = row;
            }
            shapes.push({ type: "span", ok: p.ok, x0, x1, y: row, tick: tick >= box.left && tick <= right ? tick : null, drop });
            put(p.of, p.text, true, p.ok ? "ok" : "bad", (lw, lh) => [[x1 + GAP * d, row - lh / 2], [x1 - lw, row - lh - 4 * d], [(x0 + x1 - lw) / 2, row - lh - 4 * d], [x0, row - lh - 4 * d]]);
            if (tick >= box.left && tick <= right)
                put(p.of, p.tickText, false, "ink", (lw, lh) => [[tick - lw / 2, row + 9 * d], [tick - lw - GAP * d, row + 6 * d], [tick - lw / 2, row - lh - 9 * d], [tick - lw - GAP * d, row - lh - 3 * d]]);
        }
    for (const p of parts)
        if (p.type === "band") {
            const s = shapes.find((x) => x.type === "band"), b = cx(p.b);
            if (s)
                put(p.of, p.text, false, "ok", (w, h) => [[b - w - GAP * d, s.y1 + 3 * d], [b - w - GAP * d, s.y0 - h - 3 * d], [b - w - GAP * d, s.y1 + 14 * d], [b - w - GAP * d, s.y0 - h - 14 * d]]);
        }
        else if (p.type === "corridor") {
            const line = (_a = g.lines[0]) !== null && _a !== void 0 ? _a : [], tol = Math.abs(g.y(p.tol) - g.y(0));
            put(p.of, p.text, false, "ok", (w, h) => [0.98, 0.02, 0.75, 0.25, 0.5].flatMap((f) => {
                const x = box.left + f * (box.width - w), c = line[Math.floor((x + w / 2 - box.left) / g.step)];
                return c ? [[x, c[1] + tol + 3 * d], [x, c[0] - tol - h - 3 * d], [x, c[1] + tol + 14 * d], [x, c[0] - tol - h - 14 * d]] : [];
            }));
        }
    return { shapes, labels };
}
const answerFont = (big, d) => `${big ? 600 : 500} ${Math.round((big ? BIG : SMALL) * d)}px "IBM Plex Sans", "IBM Plex Sans Hebrew", sans-serif`;
function columnsOf(points, left, width, step) {
    const out = new Array(Math.ceil(width / step)).fill(null);
    const add = (k, a, b) => {
        if (k < 0 || k >= out.length)
            return;
        const lo = Math.min(a, b), hi = Math.max(a, b), c = out[k];
        out[k] = c ? [Math.min(c[0], lo), Math.max(c[1], hi)] : [lo, hi];
    };
    let last = null;
    for (const p of points) {
        if (p) {
            const [x, y] = p, k1 = Math.floor((x - left) / step);
            if (last) {
                const [px, py] = last, k0 = Math.floor((px - left) / step);
                const at = (c) => (x === px ? y : py + ((y - py) * (Math.max(px, Math.min(x, left + c * step)) - px)) / (x - px));
                for (let k = Math.max(0, k0); k <= Math.min(out.length - 1, k1); k++)
                    add(k, k === k0 ? py : at(k), k === k1 ? y : at(k + 1));
            }
            else
                add(k1, y, y);
        }
        last = p;
    }
    return out;
}
function runs(points, x0, x1) {
    const out = [];
    let run = [];
    const end = () => { if (run.length && run[run.length - 1][0] >= x0 && run[0][0] <= x1)
        out.push(run); run = []; };
    for (const p of points)
        if (p)
            run.push(p);
        else
            end();
    end();
    return out;
}
function paintUnder(ctx, at, g, lines, c, px) {
    const { left, top, width, height } = g.box, { d } = g;
    const color = (ok) => (ok ? c.ok : c.bad);
    const rect = (x, y, w, h) => { ctx.beginPath(); ctx.rect(x, y, w, h); };
    const filled = (ok, how) => {
        ctx.fillStyle = color(ok);
        ctx.globalAlpha = c.dark ? 0.22 : 0.15;
        ctx.fill(how);
        ctx.clip(how);
        ctx.globalAlpha = 0.45;
        ctx.strokeStyle = color(ok);
        ctx.lineWidth = Math.max(1, px);
        ctx.beginPath();
        for (let x = left - height; x < left + width; x += 7 * d) {
            ctx.moveTo(x, top + height);
            ctx.lineTo(x + height, top);
        }
        ctx.stroke();
    };
    const corridor = (abs, pct, x0, x1) => {
        ctx.beginPath();
        for (const run of runs(lines.ref, x0, x1)) {
            const edge = (v, s) => g.y(v + s * Math.max(abs, (Math.abs(v) * pct) / 100));
            run.forEach(([x, v], i) => (i ? ctx.lineTo(x, edge(v, 1)) : ctx.moveTo(x, edge(v, 1))));
            for (let i = run.length - 1; i >= 0; i--)
                ctx.lineTo(run[i][0], edge(run[i][1], -1));
            ctx.closePath();
        }
    };
    const shortWay = (period, abs, pct, x0, x1) => {
        var _a;
        const perPx = (g.y(1) - g.y(0)), ref = runs(lines.ref, x0, x1).flat();
        ctx.beginPath();
        let k = 0, run = [];
        const end = () => {
            if (run.length > 1) {
                run.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
                for (let i = run.length - 1; i >= 0; i--)
                    ctx.lineTo(run[i][0], run[i][2]);
                ctx.closePath();
            }
            run = [];
        };
        for (const p of lines.signal) {
            if (!p || p[0] < x0 || p[0] > x1) {
                end();
                continue;
            }
            while (k + 1 < ref.length && ref[k + 1][0] <= p[0])
                k++;
            const a = ref[k], b = (_a = ref[k + 1]) !== null && _a !== void 0 ? _a : a;
            if (!a)
                continue;
            const turn = (v) => v - period * Math.round(v / period), f = b[0] > a[0] ? Math.max(0, Math.min(1, (p[0] - a[0]) / (b[0] - a[0]))) : 0;
            const r = a[1] + f * turn(b[1] - a[1]), v = (p[1] - g.y(0)) / perPx, off = turn(v - r), tol = Math.max(abs, (Math.abs(r) * pct) / 100);
            const y = Math.abs(off) > tol ? g.y(v - off + Math.sign(off) * tol) : p[1], last = run[run.length - 1];
            if (last && Math.abs(last[1] - p[1]) > Math.abs(perPx * period) / 2)
                end();
            run.push([p[0], p[1], y]);
        }
        end();
    };
    ctx.save();
    rect(left, top, width, height);
    ctx.clip();
    for (const s of at.shapes) {
        ctx.save();
        if (s.type === "band") {
            const h = Math.max(2 * d, s.y1 - s.y0), hair = Math.max(1, px);
            ctx.fillStyle = c.ok;
            ctx.globalAlpha = c.dark ? 0.16 : 0.11;
            ctx.fillRect(s.x0, s.y0, s.x1 - s.x0, h);
            ctx.globalAlpha = 0.55;
            ctx.fillRect(s.x0, s.y0, s.x1 - s.x0, hair);
            ctx.fillRect(s.x0, s.y0 + h - hair, s.x1 - s.x0, hair);
        }
        else if (s.type === "corridor") {
            rect(s.x0, top, s.x1 - s.x0, height);
            ctx.clip();
            corridor(s.abs, s.pct, s.x0, s.x1);
            ctx.fillStyle = c.ok;
            ctx.globalAlpha = c.dark ? 0.16 : 0.11;
            ctx.fill();
            ctx.strokeStyle = c.ok;
            ctx.globalAlpha = 0.55;
            ctx.lineWidth = Math.max(1, px);
            ctx.stroke();
        }
        else if (s.type === "over") {
            if (s.side > 0)
                rect(s.x0, top, s.x1 - s.x0, s.y - top);
            else
                rect(s.x0, s.y, s.x1 - s.x0, top + height - s.y);
            ctx.clip();
            ctx.beginPath();
            for (const run of runs(lines.signal, s.x0, s.x1)) {
                ctx.moveTo(run[0][0], s.y);
                for (const [x, y] of run)
                    ctx.lineTo(x, y);
                ctx.lineTo(run[run.length - 1][0], s.y);
                ctx.closePath();
            }
            filled(s.ok, "nonzero");
        }
        else if (s.type === "apart" && s.period) {
            rect(s.x0, top, s.x1 - s.x0, height);
            ctx.clip();
            const track = at.shapes.find((q) => q.type === "corridor");
            if (track) {
                shortWay(s.period, track.abs, track.pct, s.x0, s.x1);
                filled(s.ok, "nonzero");
            }
        }
        else if (s.type === "apart") {
            rect(s.x0, top, s.x1 - s.x0, height);
            ctx.clip();
            const track = at.shapes.find((q) => q.type === "corridor");
            if (track) {
                corridor(track.abs, track.pct, s.x0, s.x1);
                ctx.rect(left - width, top - height, 3 * width, 3 * height);
                ctx.clip("evenodd");
            }
            ctx.beginPath();
            const near = (r) => r.filter((_p, i) => { var _a, _b; return ((_a = r[i + 1]) !== null && _a !== void 0 ? _a : r[i])[0] >= s.x0 && ((_b = r[i - 1]) !== null && _b !== void 0 ? _b : r[i])[0] <= s.x1; });
            const a = runs(lines.signal, s.x0, s.x1).flatMap(near), b = runs(lines.ref, s.x0, s.x1).flatMap(near);
            a.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
            for (let i = b.length - 1; i >= 0; i--)
                ctx.lineTo(b[i][0], g.y(b[i][1]));
            ctx.closePath();
            filled(s.ok, "evenodd");
        }
        ctx.restore();
    }
    ctx.restore();
}
function paintOver(ctx, at, g, c, rtl, shown) {
    const { left, top, width, height } = g.box, { d } = g;
    const line = (x0, y0, x1, y1) => { ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); };
    ctx.save();
    ctx.beginPath();
    ctx.rect(left, top, width, height);
    ctx.clip();
    ctx.lineCap = "butt";
    for (const s of at.shapes) {
        ctx.strokeStyle = ctx.fillStyle = s.ok ? c.ok : c.bad;
        ctx.lineWidth = 1.5 * d;
        ctx.setLineDash([]);
        if (s.type === "level") {
            ctx.setLineDash([6 * d, 4 * d]);
            line(s.x0, s.y, s.x1, s.y);
        }
        else if (s.type === "peak") {
            line(s.x, s.y0, s.x, s.y1);
            line(s.x - 4 * d, s.y0, s.x + 4 * d, s.y0);
            ctx.beginPath();
            ctx.arc(s.x, s.y1, 4 * d, 0, 7);
            ctx.fill();
            ctx.strokeStyle = c.bg;
            ctx.stroke();
        }
        else if (s.type === "span") {
            line(s.x0, s.y, s.x1, s.y);
            line(s.x0, s.y - 5 * d, s.x0, s.y + 5 * d);
            line(s.x1, s.y + (s.drop <= s.y ? 5 : -5) * d, s.x1, s.drop);
            if (s.tick !== null) {
                ctx.strokeStyle = c.ink;
                ctx.lineWidth = 2 * d;
                line(s.tick, s.y - 7 * d, s.tick, s.y + 7 * d);
            }
        }
    }
    ctx.setLineDash([]);
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    ctx.direction = rtl ? "rtl" : "ltr";
    ctx.lineJoin = "round";
    for (const l of at.labels) {
        ctx.font = answerFont(l.big, d);
        ctx.strokeStyle = c.bg;
        ctx.lineWidth = 4 * d;
        ctx.globalAlpha = 0.85;
        ctx.strokeText(shown(l.text), l.x, l.y + l.h / 2);
        ctx.globalAlpha = 1;
        ctx.fillStyle = l.tone === "bad" ? c.bad : l.tone === "ok" ? c.ok : c.ink;
        ctx.fillText(shown(l.text), l.x, l.y + l.h / 2);
    }
    ctx.restore();
}
return { place, columnsOf, answerFont, paintUnder, paintOver };
})();
