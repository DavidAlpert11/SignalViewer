import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { actions, useApp, type Plot } from "../store";
import { fmtNum, useT, type TKey } from "../i18n";
import { isPredicted, shownObjects, trackRequest, trackTime } from "../mapObjects";
import { attitudeAt, BODIES, camera, rad, rotate, VIEWS, wrap, type AttTrack, type V3 } from "../attitude";
import { AttitudeGl, type GlItem } from "../attitudeGl";
import { shownKind } from "../movingParts";
import { ownGlb } from "../ownVehicle";
import { pairOf } from "../relation";
import { dpr, PLOT_THEME, useSize } from "./chartUtil";

/* N11 (owner, 2026-12-08: "to compare angles easily - the objects in one place, no motion, only their turning"): every
   object of the plot at one centre, its model in its own colour, turned by its roll / pitch / yaw at the time - nothing
   moves, so the differences of attitude are what is seen. The camera turns by dragging (Behind / Side / Top / 3/4 one
   click); *Relative to* turns the reference's heading to 0 so only the differences of heading remain. A box gives each
   object's three angles and its differences from the reference. Drawn on a canvas (no 3D library): a small aircraft in
   body axes (x forward, y right, z down) rotated z-y-x and projected orthographically; over it, where the computer has
   WebGL 2, the map's own 3D models in its place (attitudeGl.ts) - each object as its own kind
   (aircraft, missile, drone...: attitude.ts BODIES), so changing its icon changes it here too. */

export default function AttitudeChart({ plot, onLoading }: { plot: Plot; onLoading: (b: boolean) => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const theme = useApp((s) => s.theme);
  const cursor = useApp((s) => s.cursor);
  const streaming = useApp((s) => s.streaming);
  const runs = useApp((s) => s.runs);
  const wrapRef = useRef<HTMLDivElement>(null);
  const cvRef = useRef<HTMLCanvasElement>(null), glRef = useRef<HTMLCanvasElement>(null);
  const gl = useRef<AttitudeGl | null>(null);
  const [tick, redraw] = useState(0);
  const [own, setOwn] = useState<Record<string, string>>({});                   // a person's own 3D file: its address, by object
  const size = useSize(wrapRef);
  // what turns: not a point aimed at, nor a fall that was worked out (it has no angles) - each of the kind the map shows it as
  const objects = useMemo(() => shownObjects(plot).filter((o) => !o.aim && !isPredicted(o)).map((o) => ({ ...o, kind: shownKind(o, runs) })), [plot, runs]);
  const [tracks, setTracks] = useState<Record<string, AttTrack>>({});
  const view = { az: plot.attAz ?? VIEWS.iso.az, el: plot.attEl ?? VIEWS.iso.el };
  const [drag, setDrag] = useState<{ x: number; y: number; az: number; el: number } | null>(null);
  const [live, setLive] = useState<{ az: number; el: number } | null>(null);      // while dragging: not yet in Undo
  const cam = live ?? view;
  const ref = pairOf(plot).primary;
  const relative = !!plot.attRelative;
  const objKey = objects.map((o) => [o.id, o.lat, o.lon, o.yaw, o.pitch, o.roll, o.qw, o.attitudeSource ? JSON.stringify(o.attitudeSource) : ""].join(":")).join("|");

  useEffect(() => {
    let cancelled = false;
    onLoading(true);
    (async () => {
      const out: Record<string, AttTrack> = {};
      for (const o of objects) {
        try {
          const r = await api.objectTrack(trackRequest(o, plot.objects ?? []));
          if (r.valid === 0) continue;
          out[o.id] = { t: r.t, lat: r.lat, lon: r.lon, yaw: r.yaw, course: r.course, units: r.units, alt: r.alt, pitch: r.pitch, roll: r.roll };
        } catch { /* a closed file: left out */ }
      }
      if (!cancelled) { setTracks(out); onLoading(false); }
    })();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [objKey, runs.length]);

  // its 3D context, given back with the view (its canvas is there once there is an object)
  const some = objects.length > 0;
  useEffect(() => { const cv = glRef.current; if (cv) gl.current = AttitudeGl.on(cv); redraw((x) => x + 1); return () => { gl.current?.dispose(); gl.current = null; }; }, [some]);
  const ownKey = objects.map((o) => (o.model ? `${o.id}:${JSON.stringify(o.model)}` : "")).join("|");
  useEffect(() => {
    let live = true;
    const made: string[] = [];
    void Promise.all(objects.filter((o) => o.model).map(async (o) => { const g = await ownGlb(o).catch(() => null); if (g) made.push(g.url); return [o.id, g?.url] as const; }))
      .then((r) => { if (live) setOwn(Object.fromEntries(r.filter((x) => x[1])) as Record<string, string>); });
    return () => { live = false; window.setTimeout(() => made.forEach((u) => URL.revokeObjectURL(u)), 5000); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ownKey]);

  const now = (tr: AttTrack) => trackTime(tr, cursor.on ? cursor.t1 : null, streaming);
  const states = objects.map((o) => {
    const tr = tracks[o.id];
    return { o, a: tr ? attitudeAt(tr, o, plot.objects ?? [], now(tr)) : null };
  });
  const refA = states.find((s) => s.o.id === ref)?.a ?? null;

  useEffect(() => {
    const cv = cvRef.current;
    if (!cv || !size.w || !size.h) return;
    const k = dpr();
    cv.width = Math.round(size.w * k); cv.height = Math.round(size.h * k);
    const ctx = cv.getContext("2d")!;
    ctx.setTransform(k, 0, 0, k, 0, 0);
    ctx.clearRect(0, 0, size.w, size.h);
    const pt = PLOT_THEME[theme];
    const proj = camera(cam.az, cam.el);
    const S = Math.min(size.w, size.h) * 0.3, cx = size.w / 2, cy = size.h / 2;
    const P = (p: V3) => { const q = proj(p); return { x: cx + q.x * S, y: cy - q.y * S, d: q.d }; };
    const yaw0 = relative && refA?.yaw != null ? refA.yaw : 0;
    // the ground ring (north / east / south / west, turned with Relative) and the down axis
    ctx.lineWidth = 1; ctx.strokeStyle = pt.grid; ctx.fillStyle = pt.axis;
    ctx.beginPath();
    for (let i = 0; i <= 72; i++) { const a = (i / 72) * Math.PI * 2, q = P([1.6 * Math.cos(a), 1.6 * Math.sin(a), 0]); if (i) ctx.lineTo(q.x, q.y); else ctx.moveTo(q.x, q.y); }
    ctx.strokeStyle = pt.axis; ctx.globalAlpha = 0.5; ctx.stroke(); ctx.globalAlpha = 1;
    ctx.font = `600 11px ${getComputedStyle(document.body).fontFamily}`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    (["N", "E", "S", "W"] as const).forEach((l, i) => {
      const a = rad(i * 90 - yaw0), q = P([1.8 * Math.cos(a), 1.8 * Math.sin(a), 0]);
      ctx.fillText(relative && refA ? (["0°", "90°", "180°", "−90°"][i]) : l, q.x, q.y);
    });
    const o0 = P([0, 0, 0]), dn = P([0, 0, 0.9]);
    ctx.setLineDash([3, 4]); ctx.beginPath(); ctx.moveTo(o0.x, o0.y); ctx.lineTo(dn.x, dn.y); ctx.stroke(); ctx.setLineDash([]);
    // every object's model: its faces back to front (all objects together), then its lines
    const faces: { d: number; pts: { x: number; y: number }[]; color: string; ref: boolean }[] = [];
    const lines: { a: { x: number; y: number }; b: { x: number; y: number }; color: string; ref: boolean }[] = [];
    // the map's models; those not read yet (or with no WebGL 2, all) as outlines
    const solid = states.filter((s) => s.a), items = solid.map(({ o, a }): GlItem => {
      const T = (p: V3) => rotate(p, a!.roll ?? 0, a!.pitch ?? 0, (a!.yaw ?? 0) - yaw0);
      return { model: own[o.id] ?? `/models/${o.kind}.glb`, color: o.color, ref: o.id === ref, axes: [T([1, 0, 0]), T([0, 1, 0]), T([0, 0, 1])] };
    });
    const g = glRef.current;
    if (g && gl.current) { const w = Math.round(size.w * k), h = Math.round(size.h * k); if (g.width !== w || g.height !== h) { g.width = w; g.height = h; } }
    const right = [proj([1, 0, 0]).x, proj([0, 1, 0]).x, proj([0, 0, 1]).x] as V3, up = [proj([1, 0, 0]).y, proj([0, 1, 0]).y, proj([0, 0, 1]).y] as V3, into = [proj([1, 0, 0]).d, proj([0, 1, 0]).d, proj([0, 0, 1]).d] as V3;
    const drawn = gl.current?.draw(items, [right, up, into], S, size.w, size.h, () => redraw((x) => x + 1)) ?? [];
    const asModel = new Set(solid.filter((_, i) => drawn[i]).map((s) => s.o.id));
    for (const { o, a } of states) {
      if (!a || asModel.has(o.id)) continue;
      const R = (p: V3) => P(rotate(p, a.roll ?? 0, a.pitch ?? 0, (a.yaw ?? 0) - yaw0));
      const body = BODIES[o.kind] ?? BODIES.aircraft;       // the object's own kind, as on the maps
      for (const f of body.faces) { const ps = f.map(R); faces.push({ d: ps.reduce((s, q) => s + q.d, 0) / ps.length, pts: ps, color: o.color, ref: o.id === ref }); }
      for (const [p, q] of body.lines) lines.push({ a: R(p), b: R(q), color: o.color, ref: o.id === ref });
    }
    faces.sort((x, y) => y.d - x.d);
    for (const f of faces) {
      ctx.beginPath(); f.pts.forEach((q, i) => (i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y))); ctx.closePath();
      ctx.globalAlpha = f.ref ? 0.45 : 0.28; ctx.fillStyle = f.color; ctx.fill();
      ctx.globalAlpha = 0.95; ctx.lineWidth = f.ref ? 2.2 : 1.5; ctx.strokeStyle = f.color; ctx.stroke();
    }
    ctx.globalAlpha = 1;
    for (const l of lines) { ctx.lineWidth = l.ref ? 3 : 2; ctx.strokeStyle = l.color; ctx.beginPath(); ctx.moveTo(l.a.x, l.a.y); ctx.lineTo(l.b.x, l.b.y); ctx.stroke(); }
    (window as unknown as { __svAttitude?: unknown }).__svAttitude = states.map((s) => ({ id: s.o.id, kind: s.o.kind, solid: asModel.has(s.o.id), ...s.a }));   // for tests
  }, [size.w, size.h, theme, cam.az, cam.el, relative, JSON.stringify(states.map((s) => [s.o.kind, s.o.color, s.a])), objects, own, tick]);    // eslint-disable-line react-hooks/exhaustive-deps

  const setView = (v: { az: number; el: number }) => actions.updatePlot(plot.id, { attAz: Math.round(v.az), attEl: Math.round(v.el) });
  const f1 = (v: number | null) => (v === null ? "—" : `${fmtNum(v, lang, 3)}°`);
  const d1 = (v: number | null, r: number | null) => (v === null || r === null ? "" : `${wrap(v - r) >= 0 ? "+" : ""}${fmtNum(wrap(v - r), lang, 3)}°`);
  // the wrapper is always the same element, so useSize(wrapRef) is attached from the first render (the empty state too)
  if (!objects.length) return <div className="plot-canvas att-view" ref={wrapRef}><div className="plot-empty">{t("attNeedsObjects")}</div></div>;
  return (
    <div className="plot-canvas att-view" ref={wrapRef}
      onPointerDown={(e) => { if ((e.target as HTMLElement).closest("button, select, input, table")) return; (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId); setDrag({ x: e.clientX, y: e.clientY, ...cam }); }}
      onPointerMove={(e) => { if (drag) setLive({ az: drag.az - (e.clientX - drag.x) * 0.5, el: Math.max(-89, Math.min(89, drag.el + (e.clientY - drag.y) * 0.4)) }); }}
      onPointerUp={() => { if (live) setView(live); setDrag(null); setLive(null); }}>
      <canvas ref={cvRef} style={{ width: size.w, height: size.h, display: "block", cursor: drag ? "grabbing" : "grab" }} />
      <canvas ref={glRef} className="att-gl" style={{ width: size.w, height: size.h }} aria-hidden="true" />
      <div className="att-bar" role="toolbar" aria-label={t("attView")}>
        {(["behind", "side", "top", "iso"] as const).map((v) => (
          <button key={v} className={`att-view-${v}`} onClick={() => setView(VIEWS[v])}>{t(`attView_${v}` as TKey)}</button>))}
        <label className="check" title={t("attRelativeHint")}><input type="checkbox" className="att-relative" checked={relative}
          onChange={(e) => actions.updatePlot(plot.id, { attRelative: e.target.checked || undefined })} />{t("attRelative")}</label>
      </div>
      <table className="att-table" aria-label={t("attTable")}>
        <thead><tr><th /><th>{t("g3Roll")}</th><th>{t("g3Pitch")}</th><th>{t("g3Hdg")}</th></tr></thead>
        <tbody>{states.map(({ o, a }) => (
          <tr key={o.id} className={o.id === ref ? "att-ref" : ""}>
            <td><span className="att-dot" style={{ background: o.color }} /><bdi>{o.name}</bdi></td>
            {(["roll", "pitch", "yaw"] as const).map((k) => (
              <td key={k} className="num"><bdi dir="ltr">{f1(a?.[k] ?? null)}</bdi>
                {o.id !== ref && refA && <small dir="ltr"> {d1(a?.[k] ?? null, refA[k])}</small>}</td>))}
          </tr>))}</tbody>
      </table>
    </div>
  );
}
