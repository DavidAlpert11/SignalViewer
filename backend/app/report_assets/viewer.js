/* Signal Viewer — standalone interactive report viewer.
   Everything this file needs is embedded in the HTML: uPlot, the data and this script.
   Time signals carry several min/max resolution levels; zooming switches to the
   finest level that keeps the visible point count reasonable, so detail appears
   as you zoom in without any server. */
(function () {
  "use strict";
  var R = JSON.parse(document.getElementById("sv-data").textContent);
  var root = document.documentElement;
  var T = R.strings;
  var SEC = T.sec || "s";            // A3: the time's unit in the report's language
  // R1: a replay page has one time for the whole page (report.py's _replay); a report keeps a cursor per plot
  var RP = R.replay || null;
  var SCREEN = !!RP && !document.querySelector(".tabpane.doc");      // a replay by itself, not a written report that has one in it
  // one zoom and one cursor for the time plots of a tab (the 🔗 button; a replay page: RP.link)
  var LINK = { on: !RP && R.link !== false };
  function linked() { return RP ? RP.link !== false : LINK.on; }

  function dec(b64, Ctor) {
    var bin = atob(b64), u = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    return new Ctor(u.buffer);
  }
  // REV B6: a time column several signals share is written once (R.xs, `xr`: which) and decoded once
  var XS = [];
  function xOf(o) {
    if (o.xr === undefined) return dec(o.x, Float64Array);
    return XS[o.xr] || (XS[o.xr] = dec(R.xs[o.xr], Float64Array));
  }
  function arr(o) {
    if (!o.__x) { o.__x = xOf(o); o.__y = dec(o.y, Float32Array); }
    return [o.__x, o.__y];
  }
  function fmt(v, d) {
    if (v === null || v === undefined || !isFinite(v)) return "—";
    var a = Math.abs(v);
    if (a !== 0 && (a >= 1e6 || a < 1e-3)) return v.toExponential(3);
    return Number(v.toPrecision(d || 5)).toLocaleString(R.lang === "he" ? "he-IL" : "en-US", { maximumSignificantDigits: d || 5 });
  }
  function ticks(u, splits) {
    return splits.map(function (v) {
      if (v === null || !isFinite(v)) return "";
      var a = Math.abs(v);
      if (a !== 0 && (a < 1e-3 || a >= 1e6)) return v.toExponential(0).replace("e+", "e");
      return String(+v.toPrecision(6));
    });
  }
  // a clock's time (seconds since 1970 in 2000 .. 2100) is read as the time of day in UTC, the date where it starts and where
  // it changes - as the app draws it (frontend chartUtil.ts clockTicks; chartUtil.test.ts holds the two together)
  function isClock(v) { return v >= 946684800 && v < 4102444800; }
  function clockTicks(splits) {
    var ok = splits.filter(function (v) { return v !== null && v !== undefined && isFinite(v); });
    if (!ok.length || !ok.every(isClock)) return null;
    var step = ok.length > 1 ? Math.abs(ok[1] - ok[0]) : 1, digits = step >= 1 ? 0 : step >= 0.1 ? 1 : step >= 0.01 ? 2 : 3;
    var shown = "", wide = false;
    return splits.map(function (v) {
      if (v === null || v === undefined || !isFinite(v)) return "";
      var iso = new Date(Math.round(v * 1000)).toISOString(), day = iso.slice(0, 10), time = iso.slice(11, digits ? 20 + digits : 19);
      var dated = day !== shown, room = !wide;
      wide = dated; shown = day;
      return dated ? day + " " + time : room ? time : "";
    });
  }
  // end of clockTicks
  function xTicks(u, splits) { return clockTicks(splits) || splits.map(function (v) { return v === null || !isFinite(v) ? "" : (+v.toPrecision(12)).toLocaleString("en-US", { maximumFractionDigits: 9 }); }); }
  function timeText(v, d) { return isClock(v) ? new Date(Math.round(v * 1000)).toISOString().slice(11, d ? 20 + d : 19) : null; }
  function sayT(v, d) { return timeText(v, d ? 1 : 0) || v.toFixed(d) + " " + SEC; }
  function lowerBound(a, v) { var lo = 0, hi = a.length; while (lo < hi) { var m = (lo + hi) >> 1; if (a[m] < v) lo = m + 1; else hi = m; } return lo; }
  function interp(x, y, t) {
    var n = x.length; if (!n) return null;
    if (t <= x[0]) return y[0]; if (t >= x[n - 1]) return y[n - 1];
    var i = lowerBound(x, t); var t0 = x[i - 1], t1 = x[i];
    return t1 === t0 ? y[i] : y[i - 1] + (y[i] - y[i - 1]) * (t - t0) / (t1 - t0);
  }
  // the value at the cursor: between the two samples beside it - none in a gap (null), nor before the first / after the last by more than a step
  function valueAt(xs, ys, t) {
    var b = lowerBound(xs, t), a = b, n = xs.length;
    if (b < n && xs[b] === t && ys[b] !== undefined) return ys[b];
    for (a = b - 1; a >= 0 && ys[a] === undefined; a--);
    while (b < n && ys[b] === undefined) b++;
    if ((a >= 0 && ys[a] === null) || (b < n && ys[b] === null)) return null;
    if (a >= 0 && b < n) return interp([xs[a], xs[b]], [ys[a], ys[b]], t);
    var at = a >= 0 ? a : b, k = at, d = a >= 0 ? -1 : 1;
    if (at < 0 || at >= n) return null;
    do k += d; while (k >= 0 && k < n && ys[k] === undefined);
    return k >= 0 && k < n && Math.abs(t - xs[at]) <= Math.abs(xs[at] - xs[k]) ? ys[at] : null;
  }
  function css(name) { return getComputedStyle(root).getPropertyValue(name).trim(); }
  // the app's state colours (frontend/src/values.ts): a state's code picks its colour, the same as on screen
  var STATE_LIGHT = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#E45756", "#72B7B2", "#9D755D", "#EECA3B", "#FF9DA6", "#79706E", "#3189AE", "#A0CBE8"];
  var STATE_DARK = ["#5B8FD0", "#F59A3D", "#62B85A", "#C08CC0", "#EA6B6A", "#7FCAC4", "#B08A70", "#E6C547", "#FFA8B2", "#9A918E", "#3E9CC4", "#A9D1EE"];

  // a sample with a gap on both sides has no line: a dot (the app's lonePoints.ts) - no point is left out of a picture
  function lonePoints(u, si, i0, i1) {
    var ys = u.data[si], n = ys.length, out = [], near = function (i, d) { do i += d; while (i >= 0 && i < n && ys[i] === undefined); return i >= 0 && i < n && ys[i] !== null; };
    if (i0 === undefined) { i0 = 0; i1 = n - 1; }
    for (var i = i0; i <= i1; i++) if (ys[i] !== null && ys[i] !== undefined && !near(i, -1) && !near(i, 1)) out.push(i);
    return out.length ? out : null;
  }
  var orderedLines = function (u, si) {
    var xs = u.data[si][0], ys = u.data[si][1], p = new Path2D(), pen = false;
    for (var i = 0; i < xs.length; i++) {
      var y = ys[i];
      if (y === null || !isFinite(y)) { pen = false; continue; }
      var cx = u.valToPos(xs[i], "x", true), cy = u.valToPos(y, "y", true);
      if (pen) p.lineTo(cx, cy); else { p.moveTo(cx, cy); pen = true; if (i + 1 >= xs.length || ys[i + 1] === null || !isFinite(ys[i + 1])) p.arc(cx, cy, 1.5 * (devicePixelRatio || 1), 0, 7); }      // (alone between two gaps: a dot)
    }
    var b = u.bbox, clip = new Path2D(); clip.rect(b.left, b.top, b.width, b.height);
    return { stroke: p, fill: null, clip: clip, band: null, gaps: null, flags: 0 };
  };

  function cut(ctx, text, room) {    // the text within `room` px, cut with "…"; "" when not even two letters fit
    if (ctx.measureText(text).width <= room) return text;
    for (var n = text.length - 1; n >= 2; n--) { var t = text.slice(0, n) + "…"; if (ctx.measureText(t).width <= room) return t; }
    return "";
  }
  function flag(ctx, x, top, text, bg, fg, b) {
    var r = devicePixelRatio || 1;
    ctx.font = 11 * r + "px " + getComputedStyle(document.body).fontFamily;
    ctx.textBaseline = "middle"; ctx.textAlign = "left";
    var tw = ctx.measureText(text).width + 10 * r, th = 17 * r, fx = x + 1;
    if (fx + tw > b.left + b.width) fx = x - tw;
    ctx.fillStyle = bg; ctx.fillRect(fx, top, tw, th);
    ctx.fillStyle = fg; ctx.fillText(text, fx + 5 * r, top + th / 2 + r);
  }

  /* ------------------------------------------------------------- one plot */
  function Plot(spec, host) {
    this.spec = spec; this.host = host; this.cursor = RP && spec.mode === "time" ? RP.t : null; this.u = null;
    // FINB: the report's cursors as on the screen - the first is the page's own (a click moves it), a dual pair's second
    // stays where the app had it and the span between them is shaded
    var cs = !RP && spec.mode === "time" && spec.cursors ? spec.cursors : [];
    if (cs.length) this.cursor = +cs[0];
    this.cursor2 = cs.length > 1 ? +cs[1] : null;
    this.legend = host.querySelector(".legend"); this.canvas = host.querySelector(".canvas");
    this.hidden = {};
    this.build();
  }
  Plot.prototype.timeData = function (x0, x1) {
    var tables = [];
    this.spec.signals.forEach(function (s) {
      var lv = s.levels, pick = lv[0];
      if (x0 !== null) {
        for (var k = lv.length - 1; k >= 0; k--) {           // finest first
          var a = arr(lv[k]), c = lowerBound(a[0], x1) - lowerBound(a[0], x0);
          if (c <= 20000 || k === 0) { pick = lv[k]; break; }
        }
      }
      var d = arr(pick), xs = d[0], ys = d[1], i0 = 0, i1 = xs.length;
      if (x0 !== null && pick !== lv[0]) { i0 = Math.max(0, lowerBound(xs, x0) - 2); i1 = Math.min(xs.length, lowerBound(xs, x1) + 2); }
      var X = Array.prototype.slice.call(xs, i0, i1), Y = new Array(i1 - i0);
      for (var i = i0; i < i1; i++) Y[i - i0] = isFinite(ys[i]) ? ys[i] : null;
      tables.push([X, Y]);
    });
    return tables.length === 1 ? tables[0] : uPlot.join(tables, tables.map(function () { return [1, 2]; }));      // 2: a gap reaches its two samples, whatever the other lines' times
  };
  Plot.prototype.build = function () {
    var self = this, spec = this.spec;
    if (this.u) this.u.destroy();
    var axis = { stroke: css("--axis"), grid: { stroke: css("--grid"), width: 1 }, ticks: { stroke: css("--grid"), width: 1 },
      font: "11px " + getComputedStyle(document.body).fontFamily, labelFont: "11px " + getComputedStyle(document.body).fontFamily };
    var w = this.canvas.clientWidth || 800, h = 340, amber = css("--amber"), amberInk = css("--amber-ink");
    var opts, data;
    var drawCursor = function (u) {
      if (self.cursor === null || spec.mode !== "time") return;
      var b = u.bbox, ctx = u.ctx, right = b.left + b.width;
      if (self.cursor2 !== null) {                           // FINB: a dual pair - the span between the cursors shaded
        var xa = Math.max(Math.min(u.valToPos(self.cursor, "x", true), u.valToPos(self.cursor2, "x", true)), b.left),
          xz = Math.min(Math.max(u.valToPos(self.cursor, "x", true), u.valToPos(self.cursor2, "x", true)), right);
        if (xz > xa) { ctx.save(); ctx.fillStyle = amber; ctx.globalAlpha = 0.12; ctx.fillRect(xa, b.top, xz - xa, b.height); ctx.restore(); }
      }
      [self.cursor, self.cursor2].forEach(function (t, k) {
        if (t === null) return;
        var x = Math.round(u.valToPos(t, "x", true)) + 0.5;
        if (x < b.left || x > right) return;
        ctx.save(); ctx.strokeStyle = amber; ctx.lineWidth = 1.5 * (devicePixelRatio || 1);
        ctx.beginPath(); ctx.moveTo(x, b.top); ctx.lineTo(x, b.top + b.height); ctx.stroke();
        flag(ctx, x, b.top, (k ? "T2 " : self.cursor2 !== null ? "T1 " : "") + (timeText(t, 1) || fmt(t, 7)), amber, amberInk, b); ctx.restore();
      });
    };
    // RP1: a state next to values is a band of its states above the plot (the app's lane, its colours), not a line of
    // codes on the values' axis; a plot of states alone keeps its steps and their names
    var dpr = devicePixelRatio || 1, LANE = 16;
    var laneOf = function (s) { return spec.mode === "time" && s.state && s.states && s.states.length &&
      spec.signals.some(function (o) { return !o.state; }); };
    var lanes = spec.signals.filter(laneOf); self.laneOf = laneOf;
    var drawLanes = function (u) {
      var b = u.bbox, ctx = u.ctx, dark = document.documentElement.getAttribute("data-theme") === "dark";
      var pal = dark ? STATE_DARK : STATE_LIGHT, row = 0, x0 = u.scales.x.min, x1 = u.scales.x.max;
      ctx.save(); ctx.font = (10 * dpr) + "px " + getComputedStyle(document.body).fontFamily; ctx.textBaseline = "middle"; ctx.textAlign = "left";
      spec.signals.forEach(function (s, k) {
        if (!laneOf(s)) return;
        var top = b.top - (lanes.length - row) * (LANE + 2) * dpr, hgt = LANE * dpr; row++;
        if (self.hidden[k]) return;
        s.states.forEach(function (p, i) {
          var a = Math.max(p[0], x0), z = Math.min(i + 1 < s.states.length ? s.states[i + 1][0] : (s.statesEnd != null ? s.statesEnd : x1), x1);
          if (z <= a) return;
          var xa = u.valToPos(a, "x", true), xz = u.valToPos(z, "x", true), code = p[2] != null ? p[2] : i;
          ctx.fillStyle = pal[((Math.round(code) % pal.length) + pal.length) % pal.length];
          ctx.fillRect(xa, top, Math.max(1, xz - xa - dpr), hgt);
          var t = String(p[1]);
          if (ctx.measureText(t).width + 6 * dpr < xz - xa) { ctx.fillStyle = "#fff"; ctx.fillText(t, xa + 3 * dpr, top + hgt / 2); }
        });
      });
      ctx.restore();
    };
    var drawStates = function (u) {
      // A5: each name only over its own stretch (to the next change, or the plot's edge) - cut with "…" or left out
      // when not even two letters fit ("ALT_HOLD" under "LOITER" before); the full name is the legend's at the cursor.
      // A stretch begun before the view is named at its left edge.
      var b = u.bbox, ctx = u.ctx, r = devicePixelRatio || 1, right = b.left + b.width; ctx.save();
      ctx.font = 11 * r + "px " + getComputedStyle(document.body).fontFamily;
      spec.signals.forEach(function (s, k) {
        if (!s.states || self.hidden[k] || laneOf(s)) return;
        s.states.forEach(function (p, i) {
          var x = Math.round(u.valToPos(p[0], "x", true)) + 0.5;
          var xn = i + 1 < s.states.length ? Math.round(u.valToPos(s.states[i + 1][0], "x", true)) : right;
          if (x > right || xn <= b.left) return;
          if (i > 0 && x >= b.left) { ctx.globalAlpha = 0.55; ctx.strokeStyle = s.color; ctx.lineWidth = r;
            ctx.beginPath(); ctx.moveTo(x, b.top); ctx.lineTo(x, b.top + b.height); ctx.stroke(); ctx.globalAlpha = 1; }
          var xa = Math.max(x, b.left), t = cut(ctx, String(p[1]), Math.min(xn, right) - xa - 13 * r);
          if (t) flag(ctx, xa, b.top + (20 + k * 19) * r, t, s.color, "#fff", b);
        });
      });
      ctx.restore();
    };
    // B1: the user's notes on a time plot - a dashed line at its time, a note over a range shaded, its text beside it
    // (as the PDF and Word pictures); they were only listed under the summary
    var drawNotes = function (u) {
      var notes = spec.notes || [];
      if (!notes.length) return;
      var b = u.bbox, ctx = u.ctx, r = devicePixelRatio || 1, right = b.left + b.width; ctx.save();
      ctx.font = 10 * r + "px " + getComputedStyle(document.body).fontFamily; ctx.textBaseline = "top"; ctx.textAlign = "left";
      notes.forEach(function (n) {
        var t = +n.t, t2 = n.t2 != null ? +n.t2 : null;
        if (!isFinite(t)) return;
        var x = Math.round(u.valToPos(t, "x", true)) + 0.5;
        if (t2 !== null && isFinite(t2) && t2 > t) {
          var xa = Math.max(x, b.left), xz = Math.min(u.valToPos(t2, "x", true), right);
          if (xz > xa) { ctx.fillStyle = "rgba(61,139,253,0.1)"; ctx.fillRect(xa, b.top, xz - xa, b.height); }
        }
        if (x < b.left || x > right) return;
        ctx.strokeStyle = "#3D8BFD"; ctx.globalAlpha = 0.8; ctx.lineWidth = r; ctx.setLineDash([4 * r, 3 * r]);
        ctx.beginPath(); ctx.moveTo(x, b.top); ctx.lineTo(x, b.top + b.height); ctx.stroke(); ctx.setLineDash([]); ctx.globalAlpha = 1;
        // the words whole, in as many lines as they need, on the side with the room (cut to 40 letters half was lost)
        var left = x - b.left > right - x, room = Math.max((left ? x - b.left : right - x) - 8 * r, 60 * r), lines = [], ln = "";
        String(n.text || "").split(/\s+/).forEach(function (w) {
          if (ln && ctx.measureText(ln + " " + w).width > room) { lines.push(ln); ln = w; } else ln = ln ? ln + " " + w : w;
        });
        if (ln) lines.push(ln);
        ctx.fillStyle = "#3D8BFD"; ctx.textAlign = left ? "right" : "left";
        lines = lines.slice(0, 6);
        lines.forEach(function (q, i) { ctx.fillText(q, x + (left ? -3 : 3) * r, b.top + b.height - (14 * (lines.length - i)) * r); });
        ctx.textAlign = "left";
      });
      ctx.restore();
    };
    // RP (1.58): the conditions shown on the plot in the app (Find ▸ results, Investigate's, a gimbal lock) - shaded in
    // their colour over the plot's height, as the app and the PDF / Word pictures shade them
    var drawConds = function (u) {
      var cs = spec.conds || [];
      if (!cs.length) return;
      var b = u.bbox, ctx = u.ctx, right = b.left + b.width; ctx.save();
      cs.forEach(function (c) {
        ctx.fillStyle = c.color || "#E5534B"; ctx.globalAlpha = 0.14;
        (c.iv || []).forEach(function (iv) {
          var xa = Math.max(u.valToPos(+iv[0], "x", true), b.left), xz = Math.min(u.valToPos(+iv[1], "x", true), right);
          if (xz >= xa) ctx.fillRect(xa, b.top, Math.max(xz - xa, devicePixelRatio || 1), b.height);   // a moment: one pixel wide, never lost
        });
      });
      ctx.restore();
    };
    // LEAP C: the answer drawn on the signal, by the app's own files (answer.js, made from frontend/src/answerPlaces.ts and answerPaint.ts)
    var A = spec.answer && window.svAnswer ? spec.answer : null, answered = null, SA = window.svAnswer;
    var dark = function () { return document.documentElement.getAttribute("data-theme") === "dark"; };
    var answerColors = function () { return { bad: dark() ? "#ef6b73" : "#b9343e", ok: dark() ? "#4cc38a" : "#1a7a43", ink: css("--ink"), bg: css("--plot"), dark: dark() }; };
    var answerUnder = function (u) {
      answered = null;
      if (!A || self.hidden[A.signal]) return;
      var r = devicePixelRatio || 1, pts = function (si, of) { var xs = u.data[0], ys = u.data[si], out = [];
        for (var i = 0; i < xs.length; i++) if (ys[i] !== undefined) out.push(ys[i] === null ? null : [u.valToPos(xs[i], "x", true), of(ys[i])]); return out; };
      var py = function (v) { return u.valToPos(v, "y", true); }, hasRef = A.ref !== null && A.ref !== undefined, signal = pts(A.signal + 1, py), order = hasRef ? [pts(A.ref + 1, py)] : [];
      spec.signals.forEach(function (s, k) { if (k !== A.signal && k !== A.ref && !self.hidden[k] && !laneOf(s) && s.axis !== "right") order.push(pts(k + 1, py)); });
      order.push(signal);
      var g = { box: { left: u.bbox.left, top: u.bbox.top, width: u.bbox.width, height: u.bbox.height }, d: r, step: 4 * r,
        lines: order.map(function (p) { return SA.columnsOf(p, u.bbox.left, u.bbox.width, 4 * r); }), x: function (t) { return u.valToPos(t, "x", true); }, y: py,
        measure: function (t, big) { u.ctx.font = SA.answerFont(big, r); return u.ctx.measureText(t).width; } };
      answered = { g: g, at: SA.place(A, g), lines: { signal: signal, ref: hasRef ? pts(A.ref + 1, function (v) { return v; }) : [] } };
      SA.paintUnder(u.ctx, answered.at, g, answered.lines, answerColors(), r);
      u.ctx.canvas.dataset.answer = JSON.stringify(answered.at);
    };
    var answerOver = function (u) { if (answered) SA.paintOver(u.ctx, answered.at, answered.g, answerColors(), spec.lang === "he", function (t) { return t; }); };
    /** the value axis: the lines, the marks and room for their words */
    var answerRange = function (mn, mx) {
      var up = true;
      A.marks.forEach(function (m) { m.parts.forEach(function (p) {
        (p.type === "level" ? [p.y] : p.type === "peak" ? [p.y, p.from] : p.type === "band" || p.type === "corridor" ? [p.lo, p.hi] : []).forEach(function (v) { mn = Math.min(mn, v); mx = Math.max(mx, v); });
        if (p.type === "peak" && p.y < p.from) up = false; }); });
      var air = (mx - mn || Math.abs(mx) || 1) * 0.05, room = (mx - mn) * 0.12;
      return [mn - air - (up ? 0 : room), mx + air + (up ? room : 0)];
    };
    var DASH = { dash: [6, 4], dot: [1.5, 3], dashdot: [6, 3, 1.5, 3], longdash: [12, 4] };   // the app's (desired.ts)
    var series = [{}].concat(spec.signals.map(function (s, k) {
      var o = { stroke: s.color, width: s.width || 1.5, points: { show: false }, show: !self.hidden[k] && !laneOf(s), label: s.label };
      if (spec.mode === "time" && !s.state) o.points = { show: false, size: Math.max(5, (s.width || 1.5) * 2 + 3), fill: s.color, stroke: s.color,
        filter: function (u, si) { var r = u.series[0].idxs || []; return lonePoints(u, si, r[0], r[1]); } };
      if (spec.mode === "time" && DASH[s.style]) o.dash = DASH[s.style].map(function (d) { return d * (devicePixelRatio || 1); });   // N3 / MR2: the style as drawn in the app
      if (spec.mode === "xy") o.paths = orderedLines;
      else if (s.state) o.paths = uPlot.paths.stepped({ align: 1 });
      if (spec.mode === "time" && s.axis === "right") o.scale = "y2";   // T47: the second value axis
      return o;
    }));
    var hasRight = spec.mode === "time" && spec.signals.some(function (s) { return s.axis === "right"; });
    // Z1 (owner, 2026-11-22: "zoom on y too, everywhere"): XY, FFT, step response and envelope zoom both axes - a box
    // (its direction picks the axes), the wheel around the pointer, a double click shows everything. The zoom is kept
    // here and given back by each scale's range (uPlot re-ranges an auto y whenever x changes)
    self.xyZoom = null;
    var fit = function (key, pad, log) { return function (u, mn, mx) {
      if (self.xyZoom) return self.xyZoom[key];
      if (log) return uPlot.rangeLog(Math.max(mn, 1e-15), mx, 10, true);
      return pad ? uPlot.rangeNum(mn, mx, pad, true) : [mn, mx];
    }; };
    var boxSelect = function (u) {
      var sl = { left: u.select.left, top: u.select.top, width: u.select.width, height: u.select.height };   // a copy: cleared below
      if (sl.width < 4 && sl.height < 4) return;
      var x0 = u.posToVal(sl.left, "x"), x1 = u.posToVal(sl.left + sl.width, "x");
      var y0 = u.posToVal(sl.top + sl.height, "y"), y1 = u.posToVal(sl.top, "y");
      u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
      self.xyTo(sl.width >= 4 ? [x0, x1] : [u.scales.x.min, u.scales.x.max], sl.height >= 4 ? [y0, y1] : [u.scales.y.min, u.scales.y.max]);
    };
    var box = { x: true, y: true, uni: 20, setScale: false };
    // RE2: with a second axis, each axis says whose it is - its lines' names, the right one in its line's colour
    var sideNames = function (right) { return spec.signals.filter(function (s) { return (s.axis === "right") === right && !laneOf(s); })
      .map(function (s) { return s.unit ? s.label + " [" + s.unit + "]" : s.label; }).join(", "); };
    var rightColor = hasRight ? spec.signals.filter(function (s) { return s.axis === "right"; })[0].color : null;
    if (spec.mode === "time") {
      var r0 = spec.range;                             // a plot of one stretch (a finding's) opens on it, and is zoomed as any other
      data = this.timeData(r0 ? r0[0] : null, r0 ? r0[1] : null);
      opts = { width: w, height: h + lanes.length * (LANE + 2), padding: [8 + lanes.length * (LANE + 2), 12, 0, 4], legend: { show: false },
        cursor: { y: false, drag: box, bind: { dblclick: function () { return null; } } },
        scales: Object.assign({ x: { time: false, auto: !r0, range: r0 ? function () { return self.xZoom || [r0[0], r0[1]]; } : undefined },
          y: { auto: true, range: function (u, mn, mx) { return self.yZoom || (A ? answerRange(mn, mx) : uPlot.rangeNum(mn, mx, 0.1, true)); } } },   // Z1: the values
          hasRight ? { y2: { auto: true } } : {}),
        axes: [Object.assign({}, axis, { size: 34, values: xTicks, space: function (u) { return isClock(u.scales.x.min) ? 76 : 50; } }), Object.assign({}, axis, { size: 56, values: ticks },
            hasRight ? { label: sideNames(false), labelSize: 16, labelFont: "11px sans-serif" }
              : spec.yLabel ? { label: spec.yLabel, labelSize: 16, labelFont: "11px sans-serif" } : {})]   // RL-G: as the PDF's
          .concat(hasRight ? [Object.assign({}, axis, { scale: "y2", side: 1, size: 56, values: ticks, grid: { show: false },
            label: sideNames(true), labelSize: 16, labelFont: "bold 11px sans-serif", stroke: rightColor })] : []),
        series: series,
        hooks: { drawAxes: [answerUnder], draw: [drawConds, drawLanes, drawNotes, drawStates, answerOver, drawCursor], setSelect: [function (u) {
          // sideways: the time (every linked plot); up / down: this plot's values; diagonal: both
          var sl = { left: u.select.left, top: u.select.top, width: u.select.width, height: u.select.height };
          u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
          var W = u.over.clientWidth, H = u.over.clientHeight;
          var xs = sl.width >= 4 && sl.width < W - 1, ys = sl.height >= 4 && sl.height < H - 1;
          if (ys) { self.yZoom = [u.posToVal(sl.top + sl.height, "y"), u.posToVal(sl.top, "y")]; u.setScale("y", { min: self.yZoom[0], max: self.yZoom[1] }); }
          if (xs) self.zoom(u.posToVal(sl.left, "x"), u.posToVal(sl.left + sl.width, "x"));
        }] } };
    } else if (spec.mode === "env") {
      // T14b: envelope of many runs - min…max (faint), percentile band, median
      var E = spec.env, c = spec.envColor || "#3D8BFD";
      if (!E) return;
      var f32 = function (k) { return Array.from(dec(E[k], Float32Array), function (v) { return isFinite(v) ? v : null; }); };
      data = [Array.from(dec(E.t, Float64Array)), f32("min"), f32("max"), f32("lo"), f32("hi"), f32("median")];
      var faint = { stroke: c + "55", width: 0.75, points: { show: false } };
      opts = { width: w, height: h, padding: [8, 12, 0, 4], legend: { show: false },
        cursor: { y: false, drag: box },
        scales: { x: { time: false, auto: true, range: fit("x", 0) }, y: { auto: true, range: fit("y", 0.1) } },
        hooks: { setSelect: [boxSelect] },
        axes: [Object.assign({}, axis, { size: 34 }), Object.assign({}, axis, { size: 56, values: ticks })],
        series: [{}, faint, faint, faint, faint, { stroke: c, width: 2, points: { show: false } }],
        bands: [{ series: [2, 1], fill: c + "22" }, { series: [4, 3], fill: c + "55" }] };
    } else if (spec.mode === "xy") {
      // XY: a box zooms both axes, the wheel zooms both around the pointer, a double click shows everything again
      data = [null].concat(spec.signals.map(function (s) { var d = arr(s); return [Array.from(d[0]), Array.from(d[1], function (v) { return isFinite(v) ? v : null; })]; }));
      opts = { mode: 2, width: w, height: h, padding: [8, 12, 0, 4], legend: { show: false },
        cursor: { drag: box, points: { show: false } },
        scales: { x: { time: false, auto: true, range: fit("x", 0.02) }, y: { auto: true, range: fit("y", 0.05) } },
        hooks: { setSelect: [boxSelect] },
        axes: [Object.assign({}, axis, { size: 46, label: spec.xLabel, labelSize: 14, labelGap: 2 }), Object.assign({}, axis, { size: 56, values: ticks })],
        series: series };
    } else {
      // a log axis cannot reach far below 1e-15 (uPlot's tick search never ends): smaller values at a floor
      var top = 0;
      spec.signals.forEach(function (s) { arr(s)[1].forEach(function (v) { if (isFinite(v) && v > top) top = v; }); });
      var floor = Math.max(1e-15, top * 1e-12);
      var tables = spec.signals.map(function (s) { var d = arr(s); return [Array.from(d[0]), Array.from(d[1], function (v) { return !isFinite(v) ? null : !spec.log ? v : v > 0 ? Math.max(v, floor) : null; })]; });
      data = tables.length === 1 ? tables[0] : uPlot.join(tables, tables.map(function () { return [1]; }));
      opts = { width: w, height: h, padding: [8, 12, 0, 4], legend: { show: false },
        cursor: { y: false, drag: box },
        scales: { x: { time: false, auto: true, distr: spec.logx ? 3 : 1, range: fit("x", 0) }, y: { auto: true, distr: spec.log ? 3 : 1, range: fit("y", 0.1, spec.log) } },
        hooks: { setSelect: [boxSelect] },
        axes: [Object.assign({}, axis, { size: 46, label: spec.mode === "step" ? SEC : "Hz", labelSize: 14, labelGap: 2 }), Object.assign({}, axis, { size: 60, values: ticks })],
        series: series };
    }
    this.u = new uPlot(opts, data, this.canvas);
    var u = this.u;
    // Z1: the wheel around the pointer - inside the plot the time (x; an XY plot both axes); as in the app over the
    // value axis or with Shift the values, over the x axis or with Alt x only, with Ctrl both
    u.root.addEventListener("wheel", function (e) {
      var rc = u.over.getBoundingClientRect(), f = e.deltaY < 0 ? 0.8 : 1.25;
      var inside = e.clientX >= rc.left && e.clientX <= rc.right && e.clientY >= rc.top && e.clientY <= rc.bottom;
      var onY = !inside && e.clientX < rc.left && e.clientY >= rc.top && e.clientY <= rc.bottom;
      var onX = !inside && e.clientY > rc.bottom && e.clientX >= rc.left && e.clientX <= rc.right;
      if (!inside && !onY && !onX) return;
      // a report is a page to read (also one with a scene and a time bar in it): the wheel over a plot, its axes too, goes on down the page, with Ctrl (or Shift, Alt) it zooms; a replay is one screen
      if (!SCREEN && !(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey)) return;
      e.preventDefault();
      var both = spec.mode === "xy";
      var doY = onY || (inside && (e.shiftKey || (SCREEN && e.ctrlKey) || (both && !e.altKey)));
      var doX = onX || (inside && (e.altKey || (SCREEN && e.ctrlKey) || (!e.shiftKey && !doY) || (both && !e.shiftKey)));
      var cx = Math.min(Math.max(e.clientX - rc.left, 0), rc.width), cy = Math.min(Math.max(e.clientY - rc.top, 0), rc.height);
      var sx = u.scales.x, sy = u.scales.y, xv = u.posToVal(cx, "x"), yv = u.posToVal(cy, "y");
      var nx = doX ? [xv - (xv - sx.min) * f, xv + (sx.max - xv) * f] : [sx.min, sx.max];
      var ny = [sy.min, sy.max];
      if (doY) {
        if (sy.distr === 3 && sy.min > 0 && yv > 0) {          // a log axis: around the pointer in decades
          var l = Math.log10(yv), lo = Math.log10(sy.min), hi = Math.log10(sy.max);
          ny = [Math.pow(10, l - (l - lo) * f), Math.pow(10, l + (hi - l) * f)];
        } else ny = [yv - (yv - sy.min) * f, yv + (sy.max - yv) * f];
      }
      if (spec.mode === "time") {
        if (doY) { self.yZoom = ny; u.setScale("y", { min: ny[0], max: ny[1] }); }
        if (doX) self.zoom(nx[0], nx[1]);
      } else self.xyTo(nx, ny);
    }, { passive: false });
    if (spec.mode === "time") {
      u.over.addEventListener("dblclick", function () { self.yZoom = null; self.zoom(null, null); });
      var downX = 0;
      u.over.addEventListener("mousedown", function (e) { downX = e.clientX; });
      u.over.addEventListener("mouseup", function (e) {
        if (Math.abs(e.clientX - downX) > 3) return;
        var v = u.posToVal(e.clientX - u.over.getBoundingClientRect().left, "x");
        if (RP) { setTime(v, true); return; }                  // R1: every plot and map follows
        (linked() ? plots : [self]).forEach(function (p) {
          if (p.spec.mode !== "time" || !p.u) return;
          p.cursor = v; p.u.redraw(false); p.renderLegend();
        });
      });
    } else {
      u.over.addEventListener("dblclick", function () { self.xyTo(null, null); });
    }
    this.renderLegend();
  };
  Plot.prototype.xyTo = function (x, y) {         // XY: both axes to these ranges (null: everything)
    var u = this.u;
    this.xyZoom = x && y && x[1] > x[0] && y[1] > y[0] ? { x: x, y: y } : null;
    u.batch(function () { u.setData(u.data, true); });
  };
  Plot.prototype.zoom = function (a, b, solo) {
    if (linked() && !solo) { plots.forEach(function (p) { if (p.spec.mode === "time" && p.u) p.zoom(a, b, true); }); return; }   // one zoom (R1; a live report: each its own)
    var u = this.u, r0 = this.spec.range;
    this.xZoom = a === null ? null : [a, b];
    if (a === null && r0) {
      u.setData(this.timeData(r0[0], r0[1]), false);
      u.setScale("x", { min: r0[0], max: r0[1] });
    } else if (a === null) {
      u.setData(this.timeData(null, null), true);
    } else {
      u.setData(this.timeData(a, b), false);
      u.setScale("x", { min: a, max: b });
    }
  };
  Plot.prototype.renderLegend = function () {
    var self = this, spec = this.spec, html = "";
    spec.signals.forEach(function (s, k) {
      var val = "";
      if (spec.mode === "time" && self.cursor !== null) {
        val = fmt(valueAt(self.u.data[0], self.u.data[k + 1], self.cursor));
        if (s.states && s.states.length) {        // a state: its name at the cursor (A5: a name cut on the plot is whole here)
          var st = null;
          s.states.forEach(function (p) { if (p[0] <= self.cursor) st = p; });
          if (st) val = String(st[1]).replace(/</g, "&lt;");
        }
      } else if (spec.mode === "fft" && isFinite(s.peak)) val = fmt(s.peak, 4) + " Hz" + (s.peakAmp != null ? " · " + fmt(s.peakAmp, 4) : "");
      html += '<button class="chip' + (self.hidden[k] ? " off" : "") + '" data-k="' + k + '" title="' + T.toggle + '">' +
        '<span class="sw" style="background:' + s.color + '"></span><span class="nm">' + s.label.replace(/</g, "&lt;") + "</span>" +
        (val ? '<span class="val">' + val + "</span>" : "") + "</button>";
    });
    this.legend.innerHTML = html;
    Array.prototype.forEach.call(this.legend.querySelectorAll(".chip"), function (b) {
      b.onclick = function () {
        var k = +b.getAttribute("data-k"); self.hidden[k] = !self.hidden[k];
        if (self.laneOf && self.laneOf(self.spec.signals[k])) self.u.redraw(); else self.u.setSeries(k + 1, { show: !self.hidden[k] });
        self.renderLegend();
      };
    });
  };

  /* ------------------------------------------------------------- page */
  var plots = [];
  function renderTab(i) {
    plots.forEach(function (p) { p.u && p.u.destroy(); });
    plots = [];
    Array.prototype.forEach.call(document.querySelectorAll(".tabbtn"), function (b, j) { b.setAttribute("aria-selected", String(i === j)); });
    Array.prototype.forEach.call(document.querySelectorAll(".tabpane"), function (p, j) { p.hidden = i !== j; });
    var pane = document.querySelectorAll(".tabpane")[i];
    Array.prototype.forEach.call(pane.querySelectorAll(".plot"), function (host) {
      var spec = R.tabs[i].plots[+host.getAttribute("data-p")];
      // an image (a spectrogram, X-Y-Z, TB3 / TB4 a histogram, filled contours: no canvas to draw on) / the map's (or 3D view's) own page
      if (["spec", "xyz", "hist", "contour", "geo", "3d"].indexOf(spec.mode) >= 0) return;
      plots.push(new Plot(spec, host));
    });
    var lb = document.getElementById("link");               // the link matters with two time plots or more
    if (lb) lb.hidden = plots.filter(function (p) { return p.spec.mode === "time"; }).length < 2;
  }
  var current = 0;
  window.__svPage = { plots: function () { return plots; }, get linked() { return linked(); } };     // the tests reach each plot's uPlot here
  Array.prototype.forEach.call(document.querySelectorAll(".tabbtn"), function (b, j) { b.onclick = function () { current = j; renderTab(j); }; });
  var linkBtn = document.getElementById("link");
  if (linkBtn) linkBtn.onclick = function () {
    LINK.on = !LINK.on;
    linkBtn.setAttribute("aria-pressed", String(LINK.on)); linkBtn.title = LINK.on ? T.link : T.unlink;
    if (!LINK.on) return;
    // linked again: every time plot to the first one's range and cursor
    var first = plots.filter(function (p) { return p.spec.mode === "time" && p.u; })[0];
    if (!first) return;
    var sx = first.u.scales.x, c = first.cursor;
    first.zoom(sx.min, sx.max);
    plots.forEach(function (p) { if (p.spec.mode === "time" && p.u) { p.cursor = c; p.u.redraw(false); p.renderLegend(); } });
  };
  document.getElementById("theme").onclick = function () {
    root.setAttribute("data-theme", root.getAttribute("data-theme") === "dark" ? "light" : "dark");
    plots.forEach(function (p) { p.build(); });
    // the maps are pages of their own: light or dark as this one
    Array.prototype.forEach.call(document.querySelectorAll("iframe.mapframe"), function (f) { f.contentWindow.postMessage({ sv: "replay", dark: root.getAttribute("data-theme") === "dark" }, "*"); });
  };
  var resizeTimer = 0;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { plots.forEach(function (p) { p.u.setSize({ width: p.canvas.clientWidth, height: 340 }); }); }, 120);
  });
  window.addEventListener("beforeprint", function () { plots.forEach(function (p) { p.u.setSize({ width: 680, height: 300 }); }); });

  /* ------------------------------------------------------------- R1: the replay */
  var setTime = function () {};
  if (RP) (function () {
    // the recording's span: as the app gave it, else every time signal's first and last sample
    var lo = Infinity, hi = -Infinity;
    if (RP.extent) { lo = RP.extent[0]; hi = RP.extent[1]; }
    else R.tabs.forEach(function (tb) { tb.plots.forEach(function (sp) {
      if (sp.mode !== "time") return;
      sp.signals.forEach(function (s) { var x = arr(s.levels[0])[0]; if (x.length) { lo = Math.min(lo, x[0]); hi = Math.max(hi, x[x.length - 1]); } });
    }); });
    if (!(hi > lo)) { var bar0 = document.getElementById("rp"); if (bar0) bar0.hidden = true; return; }
    var span = hi - lo;
    var storyHash = /[#&]story=1/.test(location.hash || "");    // P10: a link that starts the Story
    var m = /[#&]t=(-?[\d.]+)/.exec(location.hash || "");      // a link to a later moment wins
    if (m && isFinite(+m[1])) RP.t = +m[1];
    if (RP.t === null || !isFinite(RP.t)) RP.t = lo;
    RP.t = Math.min(hi, Math.max(lo, RP.t));
    plots.forEach(function (p) { if (p.spec.mode === "time") { p.cursor = RP.t; p.u.redraw(false); p.renderLegend(); } });

    var track = document.getElementById("rp-track"), head = document.getElementById("rp-head"), fill = document.getElementById("rp-fill");
    var clock = document.getElementById("rp-clock"), playBtn = document.getElementById("rp-play"), speedSel = document.getElementById("rp-speed");
    var dec = span < 60 ? 2 : span < 3600 ? 1 : 0;
    var frac = function (v) { return Math.min(1, Math.max(0, (v - lo) / span)); };
    var frames = function () { return Array.prototype.slice.call(document.querySelectorAll("iframe.mapframe")); };
    var tell = function (f, extra) { try { f.contentWindow.postMessage(Object.assign({ sv: "replay", t: RP.t }, extra || {}), "*"); } catch (e) { /* not loaded yet */ } };
    frames().forEach(function (f) { f.addEventListener("load", function () { tell(f, { hideTime: true, dark: root.getAttribute("data-theme") === "dark" }); }); tell(f, { hideTime: true }); });
    var lastLegend = 0;
    setTime = function (v, settle) {
      RP.t = Math.min(hi, Math.max(lo, v));
      var now = performance.now(), legends = settle || now - lastLegend > 90;   // values: ~10 a second while playing
      if (legends) lastLegend = now;
      plots.forEach(function (p) {
        if (p.spec.mode !== "time" || !p.u) return;
        p.cursor = RP.t;
        var sx = p.u.scales.x;                                  // playing past the shown range: the window follows
        if (playing && sx && isFinite(sx.min) && (RP.t > sx.max || RP.t < sx.min) && (sx.max - sx.min) < span * 0.98) {
          var w = sx.max - sx.min, a = Math.max(lo, Math.min(hi - w, RP.t - w * 0.1));
          p.zoom(a, a + w, true);
        }
        p.u.redraw(false);
        if (legends) p.renderLegend();
      });
      frames().forEach(function (f) { tell(f); });
      head.style.left = frac(RP.t) * 100 + "%"; fill.style.width = frac(RP.t) * 100 + "%";
      clock.textContent = sayT(RP.t, dec);
      track.setAttribute("aria-valuetext", clock.textContent);
      if (settle) { try { history.replaceState(null, "", "#t=" + RP.t.toFixed(3)); } catch (e) { /* a frame without history */ } }
    };
    // the marks: the log's errors and warnings, the health check's findings, the user's notes
    var marks = document.getElementById("rp-marks");
    RP.events.forEach(function (ev) {
      if (ev.t < lo || ev.t > hi) return;
      var i = document.createElement("i");
      i.className = ev.level; i.style.left = frac(ev.t) * 100 + "%"; i.title = sayT(ev.t, dec) + " · " + ev.text;
      i.addEventListener("pointerdown", function (e) { e.stopPropagation(); stop(); setTime(ev.t, true); });
      marks.appendChild(i);
    });
    var timeAt = function (x) { var b = track.getBoundingClientRect(); return lo + Math.min(1, Math.max(0, (x - b.left) / b.width)) * span; };
    track.addEventListener("pointerdown", function (e) {
      if (e.button !== 0) return;
      endStory(); stop(); track.setPointerCapture(e.pointerId); setTime(timeAt(e.clientX));
      var move = function (ev) { setTime(timeAt(ev.clientX)); };
      var up = function (ev) { track.removeEventListener("pointermove", move); track.removeEventListener("pointerup", up); setTime(timeAt(ev.clientX), true); };
      track.addEventListener("pointermove", move); track.addEventListener("pointerup", up);
    });
    track.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault(); stop(); setTime(RP.t + (e.key === "ArrowRight" ? 1 : -1) * span / 200, true);
    });
    // play: the recording's own pace times the speed; at the end it stops
    var playing = false, raf = 0, last = 0;
    var tick = function (now) {
      var dt = (now - last) / 1000; last = now;
      var v = RP.t + dt * (+speedSel.value || 1);
      if (v >= hi) { setTime(hi, true); stop(); return; }
      setTime(v); raf = requestAnimationFrame(tick);
    };
    var label = function () { playBtn.innerHTML = playing ? "&#10074;&#10074;" : "&#9654;"; var l = playing ? T.rpPause : T.rpPlay; playBtn.title = l + " (Space, P)"; playBtn.setAttribute("aria-label", l); playBtn.setAttribute("aria-pressed", String(playing)); };
    function stop() { if (!playing) return; playing = false; cancelAnimationFrame(raf); label(); setTime(RP.t, true); }
    var play = function () { endStory(); if (playing) { stop(); return; } if (RP.t >= hi) RP.t = lo; playing = true; label(); last = performance.now(); raf = requestAnimationFrame(tick); };
    playBtn.addEventListener("click", play);
    document.getElementById("rp-start").addEventListener("click", function () { stop(); setTime(lo, true); });
    // Space plays anywhere but in a field - also right after a click on the bar's own buttons (a focused
    // button would otherwise take Space as a click: "to the start" again instead of Play)
    var spaceIsPlay = function (e) {
      var tg = e.target && e.target.tagName, inBar = e.target && e.target.closest && e.target.closest("#rp");
      return e.key === " " && tg !== "SELECT" && tg !== "INPUT" && tg !== "TEXTAREA" && (tg !== "BUTTON" || inBar);
    };
    document.addEventListener("keydown", function (e) { if (spaceIsPlay(e)) { e.preventDefault(); if (!e.repeat) play(); } });
    // RV11 (review B7): P plays here as in the app (where Space is the cursor)
    document.addEventListener("keydown", function (e) {
      var tg = e.target && e.target.tagName;
      if ((e.key === "p" || e.key === "P") && !e.ctrlKey && !e.metaKey && !e.altKey && tg !== "INPUT" && tg !== "TEXTAREA" && tg !== "SELECT" && !e.repeat) play();
    });
    document.addEventListener("keyup", function (e) { if (spaceIsPlay(e)) e.preventDefault(); });
    // another tab's plots are new objects: they start on the page's time
    var shown = renderTab;
    renderTab = function (i) { shown(i); setTime(RP.t, true); };
    // a map's or a 3D view's page asks for a moment (its relation box: "Closest in")
    addEventListener("message", function (e) { var m = e.data; if (m && m.sv === "replay-seek" && isFinite(m.t)) { stop(); setTime(+m.t, true); } });
    /* P10: Story mode - the flight tells itself. The time runs so the whole recording takes about
       RP.storyLength s (x1 to x60), at x1 from 3 s before a moment to 2 s after it, and stops 4 s on the moment
       with its card; the map frames fly to the moment's object (and back to the reader's camera at the end).
       Esc or a click on the timeline ends it; a click on the card stays there; #story=1 starts it. */
    var storyAll = RP.story || [], curTab = 0, story = { on: false, index: -1, next: 0, list: [], pauseUntil: 0, raf: 0, last: 0 };
    var sbtn = document.getElementById("rp-storybtn"), card = document.getElementById("rp-story");
    var CLOSE = { steepest: 1, largest_error: 1, takeoff: 1, landing: 1 };
    var focusFrames = function (m, keep) { frames().forEach(function (f) { tell(f, { focus: m ? { object: m.object, close: !!CLOSE[m.kind] } : null, keep: !!keep }); }); };
    var showCard = function (k) {
      var m = story.list[k]; if (!m) return;
      story.index = k;
      card.hidden = false; card.className = m.level || "info";
      document.getElementById("rp-story-title").textContent = m.title;
      document.getElementById("rp-story-text").textContent = m.kind === "event" ? sayT(m.t, dec) : m.text;
      document.getElementById("rp-story-n").textContent = (k + 1) + " / " + story.list.length;
      focusFrames(m);
    };
    var endStory = function (keep) {
      if (!story.on) return;
      story.on = false; cancelAnimationFrame(story.raf); sbtn.classList.remove("on"); sbtn.setAttribute("aria-pressed", "false");
      card.hidden = true; story.index = -1; focusFrames(null, keep); setTime(RP.t, true);
    };
    var storyTick = function (now) {
      var dt = Math.min(0.25, (now - story.last) / 1000); story.last = now;
      if (now < story.pauseUntil) { story.raf = requestAnimationFrame(storyTick); return; }
      var m = story.list[story.next], prev = story.list[story.next - 1];
      var rate = Math.min(60, Math.max(1, span / (RP.storyLength || 90)));
      var slow = (m && RP.t >= m.t - 3) || (prev && RP.t <= prev.t + 2);
      var v = RP.t + dt * (slow ? 1 : rate);
      if (m && v >= m.t) { setTime(m.t, true); showCard(story.next); story.next++; story.pauseUntil = now + 4000; }
      else if (v >= hi) { setTime(hi, true); endStory(); return; }
      else setTime(v);
      story.raf = requestAnimationFrame(storyTick);
    };
    var startStory = function () {
      if (!story.list.length) return;
      stop();
      if (story.on) { endStory(); return; }
      story.on = true; sbtn.classList.add("on"); sbtn.setAttribute("aria-pressed", "true");
      if (RP.t >= story.list[story.list.length - 1].t) setTime(lo, true);
      story.next = 0; while (story.next < story.list.length && story.list[story.next].t < RP.t - 1e-6) story.next++;
      story.pauseUntil = 0; story.last = performance.now(); story.raf = requestAnimationFrame(storyTick);
    };
    var goMoment = function (k) {
      if (k < 0 || k >= story.list.length) return;
      if (!story.on) { story.on = true; sbtn.classList.add("on"); story.last = performance.now(); story.raf = requestAnimationFrame(storyTick); }
      setTime(story.list[k].t, true); showCard(k); story.next = k + 1; story.pauseUntil = performance.now() + 4000;
    };
    var paintStory = function () {
      Array.prototype.slice.call(marks.querySelectorAll("i.story")).forEach(function (x) { x.remove(); });
      story.list = (storyAll[curTab] || []).filter(function (m) { return m.t >= lo && m.t <= hi; });
      sbtn.hidden = !story.list.length;
      story.list.forEach(function (m, k) {
        var i = document.createElement("i");
        i.className = "story"; i.style.left = frac(m.t) * 100 + "%"; i.title = sayT(m.t, dec) + " · " + m.title;
        i.addEventListener("pointerdown", function (e) { e.stopPropagation(); stop(); goMoment(k); });
        marks.appendChild(i);
      });
    };
    sbtn.textContent = "\u25B6 " + (T.rpStory || "Story"); sbtn.title = T.rpStoryHint || ""; sbtn.setAttribute("aria-pressed", "false");
    sbtn.addEventListener("click", startStory);
    document.getElementById("rp-story-prev").title = T.rpStoryPrev || ""; document.getElementById("rp-story-next").title = T.rpStoryNext || "";
    document.getElementById("rp-story-prev").addEventListener("click", function (e) { e.stopPropagation(); goMoment(story.index - 1); });
    document.getElementById("rp-story-next").addEventListener("click", function (e) { e.stopPropagation(); goMoment(story.index + 1); });
    card.title = T.rpStoryStay || "";
    card.addEventListener("click", function () { endStory(true); });                 // stay here and look around
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && story.on) endStory(); });
    var shownStory = renderTab;
    renderTab = function (i) { endStory(); curTab = i; shownStory(i); paintStory(); };
    paintStory();
    window.__replay = { get t() { return RP.t; }, lo: lo, hi: hi, get playing() { return playing; },
      get story() { return { on: story.on, index: story.index, count: story.list.length }; } };   // for tests
    setTime(RP.t, true);
    if (storyHash) setTimeout(startStory, 600);
  })();
  // RP2: the folded sections - Open all / Close all, a link to a heading (the TOC, the problems list) opens its section,
  // print opens them all; a plot drawn while its section was closed takes its width when the section opens
  (function () {
    var secs = Array.prototype.slice.call(document.querySelectorAll("details.sec"));
    var named = function (hash) { try { return decodeURIComponent(hash.slice(1)); } catch (e) { return hash.slice(1); } };
    var all = function (open) { secs.forEach(function (d) { d.open = open; }); };
    Array.prototype.forEach.call(document.querySelectorAll(".sec-ctl button"), function (b) {
      b.addEventListener("click", function () { all(b.getAttribute("data-sec") === "open"); });
    });
    var openTo = function (id) {
      var el = id && document.getElementById(id);
      for (var d = el && el.closest("details.sec"); d; d = d.parentElement && d.parentElement.closest("details.sec")) d.open = true;
      return el;
    };
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest('a[href^="#"]');
      if (!a) return;
      var to = openTo(named(a.getAttribute("href")));
      // a page shown inside another (the app's preview) has THAT page's address as its base: "#place" would load it here
      if (document.baseURI.split("#")[0] === location.href.split("#")[0]) return;
      e.preventDefault();
      if (to) to.scrollIntoView();
    });
    window.addEventListener("hashchange", function () { openTo(named(location.hash)); });
    if (location.hash) { var el = openTo(named(location.hash)); if (el) el.scrollIntoView(); }
    secs.forEach(function (d) { d.addEventListener("toggle", function () { if (d.open) window.dispatchEvent(new Event("resize")); }); });
    window.addEventListener("beforeprint", function () { all(true); });
    window.__svSections = { openTo: openTo, all: all };
  })();
  renderTab(0);
  if (RP) setTime(RP.t, true);
})();
