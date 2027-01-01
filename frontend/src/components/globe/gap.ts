/* The gap between navigation and truth, said from the first look at the whole track (M4, 2027-01-01: at that zoom a gap of 6 m is under a pixel). The number
   is the server's, the one the line over the map and the report say (backend/app/gap_seen.py, svcore/track_gap.py); here are its words. Never a verdict. */
import { useEffect, useRef, useState } from "react";
import { api } from "../../api";
import type { TrackGap } from "../../api.gen";
import { fmtNum, type Lang, type TFn } from "../../i18n";
import { fmtDistance, recordingOf } from "../../mapObjects";
import { quantity } from "../../i18n/held";
import { momentFull } from "../../moment";
import { pairOf } from "../../relation";
import { useApp, type MapObject } from "../../store";
import type { GlobeView } from "./view";

export function useGaps({ plot, objects, tracks }: Pick<GlobeView, "plot" | "objects" | "tracks">): TrackGap[] {
  const runs = useApp((s) => s.runs), streaming = useApp((s) => s.streaming), [got, setGot] = useState<{ r: TrackGap[]; of: string }>({ r: [], of: "" });
  const pair = pairOf(plot), paper = plot.ground === "grid" && !plot.relief;
  const ask = objects.filter((o) => tracks[o.id] && !o.aim).map((o) => ({ id: o.id, run: recordingOf(o.lat, runs) ?? "", name: o.name, lat: o.lat, lon: o.lon, alt: o.alt ?? null, altRef: o.altRef ?? null, cls: o.cls ?? null }));
  const key = JSON.stringify([ask, pair.primary, plot.relPlace ? null : pair.secondary, paper]), any = ask.length > 1;
  const was = useRef<{ of: ArrayLike<number>[]; n: number }>({ of: [], n: 0 }), now = ask.map((o) => tracks[o.id].t);
  if (now.length !== was.current.of.length || now.some((t, i) => t !== was.current.of[i])) was.current = { of: now, n: was.current.n + 1 };
  const data = was.current.n;
  useEffect(() => {
    if (!any) return;
    let alive = true;
    // (after the first picture: nothing of it waits for this; a recording that comes in: when it rests)
    const later = window.setTimeout(() => void api.trackGaps({ objects: ask, reference: pair.primary, compared: plot.relPlace ? null : pair.secondary, paper }).then((r) => { if (alive) setGot({ r, of: key }); }).catch(() => {}), streaming ? 1500 : 0);
    return () => { alive = false; window.clearTimeout(later); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, data, streaming]);
  return any && got.of === key ? got.r : [];
}

/** A size as the line over the map writes it (backend/app/departures.py num): 150, 25.9, 8.01 - a whole metre hides what is under one. */
export function gapSize(m: number, lang: Lang): string {
  const a = Math.abs(m);
  if (useApp.getState().mapPrefs.units === "imperial" || a >= 1000) return fmtDistance(a, lang);
  return quantity(fmtNum(Number(a >= 100 ? a.toFixed(0) : a >= 10 ? a.toFixed(1) : a >= 1 ? a.toFixed(2) : a.toPrecision(2)), lang, 4), "m", lang);
}

/** One solution's words: the lasting gap, then what it must not be read without. */
export function gapSaid(g: TrackGap, nameOf: (id: string) => string, t: TFn, lang: Lang): string {
  const name = nameOf(g.id), ref = g.of ? nameOf(g.of) : "", at = (x: number) => momentFull(x, lang), d = gapSize(g.d, lang), h = g.height, secs = (s: number) => fmtNum(Math.abs(s), lang, 2);
  const way = h ? t(h.max > 0 ? "gapHigher" : "gapLower") : "";
  const head = !g.of ? t("gapOdd", { name, d, t: at(g.t) }) : h && h.all !== null ? t("gapAll", { name, ref, way, d: gapSize(h.all, lang), side: d, t: at(g.t) })
    : h ? t("gapHeight", { name, ref, way, d: gapSize(h.max, lang), t: at(h.t), side: d }) : t(g.upright ? "gapSaid" : "gapSideways", { name, ref, d, t: at(g.t) });
  const wild = g.far[0], n = g.far.filter((x) => x.of === wild?.of).reduce((k, x) => k + x.n, 0), more = [
    wild ? t(n > 1 ? "gapWildN" : "gapWild", { n: String(n), of: nameOf(wild.of), d: gapSize(wild.d, lang), t: at(wild.t) }) : "",
    g.shift ? t(g.shift.s > 0 ? "gapLate" : "gapEarly", { d: gapSize(g.shift.left, lang), s: secs(g.shift.s) }) : "",
    g.shared !== null ? t("gapShared", { p: String(Math.round(g.shared * 100)) }) : "",
    g.scatter && g.scatter >= 0.1 * g.d ? t("gapScatter", { d: gapSize(g.scatter, lang), ref }) : "",
    g.lag ? t("gapLag", { s: secs(g.lag) }) : ""].filter(Boolean);
  return [head, ...more].join("; ");
}

/** The line: the largest, and the second where there are two; more are counted. */
export function gapLine(gaps: TrackGap[], objects: MapObject[], t: TFn, lang: Lang): { g: TrackGap; text: string }[] {
  const nameOf = (id: string) => objects.find((o) => o.id === id)?.name ?? id, [a, b] = gaps;
  if (!a) return [];
  const out = [{ g: a, text: gapSaid(a, nameOf, t, lang) + (gaps.length > 2 ? ` ${t("gapMore", { n: String(gaps.length - 1) })}` : "") }];
  if (gaps.length === 2) out.push({ g: b, text: t("gapAlso", { name: nameOf(b.id), d: gapSize(b.d, lang), t: momentFull(b.t, lang) }) });
  return out;
}
