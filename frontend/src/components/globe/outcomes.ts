/* PT-1 (owner, 2026-12-26): what became of each point aimed at - reached, or passed how far - and how the recording ended. The answers are
   the server's (svcore/outcomes.py, the rule of the Checks); here they are drawn, each from the moment it happened: before it a point is
   only its number. An impact has its mark only where there is evidence of one; a recording cut in the air says just that. */
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Outcomes } from "../../api";
import { fmtNum, translate, type Lang } from "../../i18n";
import { fmtDistance, visualOrder } from "../../mapObjects";
import { useApp, type MapObject } from "../../store";
import { heightAt, isCoarse } from "../globe3dParts";
import type { GlobeView } from "./view";

type Cart = import("cesium").Cartesian3;
interface Tag { label: import("cesium").Label; k: number; many: boolean; p: Outcomes["points"][number] | null; color: string }
interface End { mark: import("cesium").Billboard; label: import("cesium").Label; t: number }

const burst = (() => { const p: string[] = []; for (let i = 0; i < 20; i++) { const r = i % 2 ? 10 : 20, a = (i * Math.PI) / 10 - Math.PI / 2; p.push(`${(22 + r * Math.cos(a)).toFixed(1)},${(22 + r * Math.sin(a)).toFixed(1)}`); } return p.join(" "); })();
/** Where the recording ends: a burst (it hit the ground), or a cut line (it stops there, in the air). */
export const endSvg = (kind: "impact" | "air") => `<svg xmlns="http://www.w3.org/2000/svg" width="44" height="44">${kind === "impact"
  ? `<polygon points="${burst}" fill="#e5484d" stroke="#fff" stroke-width="2.5" stroke-linejoin="round"/><circle cx="22" cy="22" r="4" fill="#fff"/>`
  : `<circle cx="22" cy="22" r="13" fill="#0b1118" fill-opacity=".75" stroke="#fff" stroke-width="2.5"/><path d="M18 16v12M26 16v12" stroke="#fff" stroke-width="3" stroke-linecap="round"/>`}</svg>`;

/** What a point's tag says at a moment: its number, then what became of it once it is behind (`at` null: the whole recording). */
export function tagText(k: number, many: boolean, p: Outcomes["points"][number] | null, at: number | null, lang: string): { text: string; missed: boolean } {
  const n = many ? String(k) : "", known = p && p.state !== "open" && p.t !== null && (at === null || p.t <= at + 1e-6);
  if (!known) return { text: n, missed: false };
  const far = p.pass === null ? "" : fmtDistance(p.pass, lang);
  if (p.target) return { text: [n, far].filter(Boolean).join(" · "), missed: p.state === "missed" };
  return { text: p.state === "reached" ? `${p.last ? "⚑ " : ""}${n} ✓` : [n, far || "✕"].join(" · "), missed: p.state === "missed" };
}

/** What is said where the recording ends in the air: how high it was over the ground the map knows there, the number of the data box - else over where it
 *  began ("-120 m up" was said of one 700 m over the ground, 120 m lower than it began). */
export const endUp = (h: number, ground: number | undefined, step: number | null | undefined, overStart: number, lang: Lang): string =>
  (ground !== undefined && h >= ground ? translate(lang, "endAirOver", { h: `${isCoarse(step) ? "≈ " : ""}${fmtDistance(h - ground, lang)}` }) : translate(lang, "endAir", { h: fmtDistance(overStart, lang) }));

/** Where each tag stands: the first of its places (below its point, above, lower, higher, to the sides) that no earlier tag has. `at`: the
 *  points on the screen (null: behind the camera); -1: none is free, it keeps the first. */
export function spread(at: ({ x: number; y: number; w: number } | null)[]): { dx: number; dy: number }[] {
  const taken: { x: number; y: number; w: number }[] = [], H = 17;
  return at.map((p) => {
    const first = { dx: 0, dy: 14 };
    if (!p) return first;
    const side = p.w / 2 + 12, places = [first, { dx: 0, dy: -16 }, { dx: side, dy: 0 }, { dx: -side, dy: 0 }, { dx: 0, dy: 32 }, { dx: 0, dy: -34 }, { dx: side, dy: 18 }, { dx: -side, dy: 18 }];
    const free = places.find(({ dx, dy }) => taken.every((b) => Math.abs(b.x - p.x - dx) > (b.w + p.w) / 2 || Math.abs(b.y - p.y - dy) > H)) ?? first;
    taken.push({ x: p.x + free.dx, y: p.y + free.dy, w: p.w });
    return free;
  });
}

/** Draws them; the returned function sets them to a moment (called with every move of the time). */
export function useOutcomes({ cz, widgetRef, scene3, updateRef, plot, objects, objKey, objLook, tracks, clean }: GlobeView, { refId }: { refId: string | null | undefined }) {
  const lang = useApp((s) => s.lang), dataVersion = useApp((s) => s.dataVersion), units = useApp((s) => s.mapPrefs.units);
  const [got, setGot] = useState<Record<string, Outcomes>>({});
  const flown = objects.filter((o) => !o.aim && o.track !== "dash" && o.track !== "points" && !o.id.startsWith("line-") && tracks[o.id]);
  const aimsOf = (o: MapObject) => objects.filter((a) => a.aim && a.aim !== "impact" && (a.aimFrom ?? refId) === o.id);
  const ask = flown.filter((o) => flown.length <= 6 || o.id === refId || aimsOf(o).length);
  const askKey = ask.map((o) => [o.id, o.lat, o.lon, o.alt, ...aimsOf(o).map((a) => `${a.id}:${a.aim}:${a.lat}:${a.lon}:${a.alt}`)].join()).join("|");
  useEffect(() => {
    if (clean || plot.ground === "grid" || !askKey) { setGot({}); return; }
    let live = true;
    void Promise.all(ask.map(async (o) => [o.id, await api.outcomes({ lat: o.lat, lon: o.lon, alt: o.alt ?? null,
      aims: aimsOf(o).map((a) => ({ id: a.id, role: a.aim!, lat: a.lat, lon: a.lon, alt: a.alt ?? null })) }).catch(() => null)] as const))
      .then((r) => { if (live) setGot(Object.fromEntries(r.filter((x) => x[1])) as Record<string, Outcomes>); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [askKey, dataVersion, clean, plot.ground]);

  const tags = useRef<Tag[]>([]), ends = useRef<End[]>([]), last = useRef<number | null>(null);
  const place = useCallback((at: number | null) => {
    last.current = at;
    if (!cz) return;
    for (const g of tags.current) {
      const { text, missed } = tagText(g.k, g.many, g.p, at, useApp.getState().lang);
      const show = !!text;
      if (g.label.show !== show) g.label.show = show;
      if (!show || g.label.text === visualOrder(text)) continue;
      g.label.text = visualOrder(text);
      // by its shape and its words first: a missed one is hollow, its distance said
      g.label.backgroundColor = missed ? cz.Color.fromCssColorString("#0b1118").withAlpha(0.88) : cz.Color.fromCssColorString(g.color).withAlpha(0.95);
      g.label.fillColor = missed ? cz.Color.fromCssColorString("#ffb84d") : cz.Color.WHITE;
    }
    for (const e of ends.current) e.mark.show = e.label.show = at === null || at >= e.t - 0.05;
  }, [cz]);

  useEffect(() => {
    const w = widgetRef.current;
    if (!cz || !w) return;
    const labels = w.scene.primitives.add(new cz.LabelCollection()) as import("cesium").LabelCollection;
    const marks = w.scene.primitives.add(new cz.BillboardCollection()) as import("cesium").BillboardCollection;
    const font = `600 12px ${getComputedStyle(document.body).fontFamily}`, L = useApp.getState().lang;
    const tag = (position: Cart, text: string, dy: number) => labels.add({ position, text, font, fillColor: cz.Color.WHITE, showBackground: true, backgroundColor: cz.Color.fromCssColorString("#0b1118").withAlpha(0.88),
      backgroundPadding: new cz.Cartesian2(4, 2), pixelOffset: new cz.Cartesian2(0, dy), horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER,
      disableDepthTestDistance: Number.POSITIVE_INFINITY });
    const answers = Object.values(got).flatMap((g) => g.points);
    tags.current = [];
    for (const o of objects) {
      const pos = o.aim === "waypoint" || o.aim === "target" || o.aim === "command" ? scene3.current.drawn.get(o.id)?.pos : undefined;
      if (!pos) continue;
      const held = pos.filter((p, i) => !i || !cz.Cartesian3.equalsEpsilon(p, pos[i - 1], 0, 0.01));
      const mine = answers.filter((p) => p.id === o.id);
      if (held.length > 60 || (o.aim === "command" && !mine.length)) continue;      // (a path with hundreds is no list)
      held.forEach((p, i) => {
        const c = cz.Cartographic.fromCartesian(p), lat = cz.Math.toDegrees(c.latitude), lon = cz.Math.toDegrees(c.longitude);
        const p1 = mine.filter((m) => Math.abs(m.lat - lat) < 1e-5 && Math.abs(m.lon - lon) < 1e-5);
        const answer = p1.length > 1 && mine.length === held.length ? mine[i] : p1[0] ?? null;
        if (o.aim === "command" && !answer) return;
        tags.current.push({ label: tag(p, " ", o.aim === "target" ? 20 : 14), k: o.aim === "command" ? answer!.k : i + 1, many: held.length > 1, p: answer, color: o.color });
      });
    }
    ends.current = [];
    if (plot.showEvents !== false) for (const [id, g] of Object.entries(got)) {
      const o = objects.find((x) => x.id === id), tr = tracks[id], e = g.end;
      if (!o || !tr || !e || e.kind === "landed") continue;
      let i = 0;
      while (i < tr.t.length - 1 && tr.t[i + 1] <= e.t + 1e-6) i++;
      const h = heightAt(o, tr, i);
      if (!Number.isFinite(h) || !Number.isFinite(tr.lat[i])) continue;
      const at = cz.Cartesian3.fromDegrees(tr.lon[i], tr.lat[i], h);
      const text = e.kind === "air" ? endUp(h, tr.ground?.[i], tr.groundStep, e.up ?? 0, L)
        : e.by === "message" ? translate(L, "endCrash", { x: (e.text ?? "").slice(0, 60) })
        : translate(L, "endImpact", { v: fmtNum(Math.round(Math.hypot(e.speed ?? 0, e.sink ?? 0)), L) });
      const said = tag(at, visualOrder(text), -30);
      said.horizontalOrigin = cz.HorizontalOrigin.RIGHT;                 // (the vehicle's own name is on the other side)
      said.pixelOffset = new cz.Cartesian2(14, -30);
      ends.current.push({ t: e.t, label: said, mark: marks.add({ id: `end-${id}`, position: at, image: `data:image/svg+xml;utf8,${encodeURIComponent(endSvg(e.kind))}`, width: e.kind === "impact" ? 34 : 24, height: e.kind === "impact" ? 34 : 24, eyeOffset: new cz.Cartesian3(0, 0, -5),
        disableDepthTestDistance: Number.POSITIVE_INFINITY }) });
    }
    scene3.current.tags = [...tags.current.map((g) => g.label), ...ends.current.map((e) => e.label)];
    (window as unknown as { __svOutcomes?: unknown }).__svOutcomes = { tags: tags.current, ends: ends.current };   // for tests
    place(last.current);
    // the tags keep off each other as the camera and the time move; a missed one takes its place first
    let seen = "";
    const offSpread = !tags.current.length ? () => {} : w.scene.postRender.addEventListener(() => {
      const shown = tags.current.filter((g) => g.label.show).sort((a, b) => Number(b.p?.state === "missed") - Number(a.p?.state === "missed"));
      const at = shown.map((g) => { const s = cz.SceneTransforms.worldToWindowCoordinates(w.scene, g.label.position); return s ? { x: Math.round(s.x), y: Math.round(s.y), w: g.label.text.length * 7 + 8 } : null; });
      const key = at.map((p) => (p ? `${p.x},${p.y},${p.w}` : "")).join("|");
      if (key === seen) return;
      seen = key;
      let moved = false;
      spread(at).forEach(({ dx, dy }, i) => { const l = shown[i].label; if (l.pixelOffset.x !== dx || l.pixelOffset.y !== dy) { l.pixelOffset = new cz.Cartesian2(dx, dy); moved = true; } });
      if (moved) w.scene.requestRender();
    });
    updateRef.current();
    w.scene.requestRender();
    return () => { scene3.current.tags = []; tags.current = []; ends.current = [];      // (another part may set the moment before these are made again: a change of language took the map down)
      if (!w.isDestroyed()) { offSpread(); w.scene.primitives.remove(labels); w.scene.primitives.remove(marks); } };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, got, tracks, objKey, objLook, plot.showEvents, lang, units, place]);
  return place;
}
