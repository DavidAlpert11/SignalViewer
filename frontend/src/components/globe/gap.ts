/* The gap between navigation and truth, said from the first look at the whole track (M4, 2027-01-01: at that zoom a gap of 6 m is under a pixel). The number
   is the server's, the one the line over the map and the report say (backend/app/gap_seen.py, svcore/track_gap.py); here are its words. Never a verdict. */
import { useEffect, useRef, useState } from "react";
import { api } from "../../api";
import type { GapsAnswer, TrackGap } from "../../api.gen";
import { fmtNum, type Lang, type TFn } from "../../i18n";
import { quantity } from "../../i18n/held";
import { fmtDistance, recordingOf } from "../../mapObjects";
import { momentFull } from "../../moment";
import { pairOf } from "../../relation";
import { useApp, type MapObject } from "../../store";
import type { GlobeView } from "./view";

const NONE: GapsAnswer = { gaps: [], lost: {} };

/** Asked once the first picture is there (`arrived`): over a million samples the work of it held the picture back by half a second. What was said of another pair, or of tracks read anew, is not said while the answer is on its way. */
export function useGaps({ plot, objects, tracks }: Pick<GlobeView, "plot" | "objects" | "tracks">, arrived: boolean): GapsAnswer {
  const runs = useApp((s) => s.runs), streaming = useApp((s) => s.streaming), [got, setGot] = useState({ r: NONE, of: "" });
  const pair = pairOf(plot), paper = plot.ground === "grid" && !plot.relief, compared = plot.relPlace ? null : pair.secondary;
  const ask = objects.filter((o) => tracks[o.id] && !o.aim).map((o) => ({ id: o.id, run: recordingOf(o.lat, runs) ?? "", name: o.name, lat: o.lat, lon: o.lon, alt: o.alt ?? null, altRef: o.altRef ?? null, cls: o.cls ?? null }));
  const chosen = [...new Set(ask.map((o) => o.run))].map((id) => runs.find((r) => r.id === id)?.names?.reference ?? null);      // (what the navigation is compared with, by a person's choice)
  const was = useRef<{ of: ArrayLike<number>[]; n: number }>({ of: [], n: 0 }), now = ask.map((o) => tracks[o.id].t);
  if (now.length !== was.current.of.length || now.some((t, i) => t !== was.current.of[i])) was.current = { of: now, n: was.current.n + 1 };
  const same = JSON.stringify([ask, pair.primary, compared, paper, chosen]), key = `${was.current.n} ${same}`, any = ask.length > 1 || ask.some((o) => o.cls === "navigation");
  useEffect(() => {
    if (!any || !arrived) return;
    let alive = true;
    const go = () => void api.trackGaps({ objects: ask, reference: pair.primary, compared, paper }).then((r) => { if (alive) setGot({ r: r.gaps.length || Object.keys(r.lost).length ? r : NONE, of: key }); }).catch(() => {});      // (none: the map as it was)
    const later = window.setTimeout(go, streaming ? 1500 : 0);          // (a recording that comes in: when it rests, not with every sample)
    return () => { alive = false; window.clearTimeout(later); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, any, arrived, streaming]);
  return any && gapHolds(got.of, key, streaming) ? got.r : NONE;
}

/** Is an answer about `of` still one about `key` (the tracks' number, then what was asked)? While a recording comes in the tracks are new with every look, and
 *  what was largest so far was so far the largest. */
export const gapHolds = (of: string, key: string, streaming: boolean): boolean => of === key || (streaming && of.slice(of.indexOf(" ")) === key.slice(key.indexOf(" ")));

/** A size as the line over the map writes it (backend/app/departures.py num): 150, 25.9, 8.01 - a whole metre hides what is under one. */
export function gapSize(m: number, lang: Lang): string {
  const a = Math.abs(m);
  if (useApp.getState().mapPrefs.units === "imperial" || a >= 1000) return fmtDistance(a, lang);
  return quantity(fmtNum(Number(a >= 100 ? a.toFixed(0) : a >= 10 ? a.toFixed(1) : a >= 1 ? a.toFixed(2) : a.toPrecision(2)), lang, 4), "m", lang);
}

/** One solution's words: the lasting gap, then each fact it must not be read without. */
export function gapParts(g: TrackGap, nameOf: (id: string) => string, t: TFn, lang: Lang): string[] {
  const name = nameOf(g.id), ref = g.of ? nameOf(g.of) : "", at = (x: number) => momentFull(x, lang), d = gapSize(g.d, lang), h = g.height, secs = (s: number) => fmtNum(Math.abs(s), lang, 2);
  const way = h ? t(h.max > 0 ? "gapHigher" : "gapLower") : "";
  const head = !g.of ? t("gapOdd", { name, d, t: at(g.t) }) : h && h.all !== null ? t("gapAll", { name, ref, way, d: gapSize(h.all, lang), side: d, t: at(g.t) })
    : h ? t("gapHeight", { name, ref, way, d: gapSize(h.max, lang), t: at(h.t), side: d }) : t(g.upright ? "gapSaid" : "gapSideways", { name, ref, d, t: at(g.t) });
  const alone = [...new Set(g.far.map((x) => x.of))].map((of) => {
    const mine = g.far.filter((x) => x.of === of), n = mine.reduce((k, x) => k + x.n, 0);
    return t(n > 1 ? "gapWildN" : "gapWild", { n: String(n), of: nameOf(of), d: gapSize(mine[0].d, lang), t: at(mine[0].t) });
  });
  return [head, ...alone,
    g.shift ? t(g.shift.s > 0 ? "gapLate" : "gapEarly", { d: gapSize(g.shift.left, lang), s: secs(g.shift.s) }) : "",
    g.shared !== null ? t(g.sparse ? "gapSparse" : "gapShared", { ref, p: String(Math.round(g.shared * 100)) }) : "",
    g.scatter && g.scatter >= 0.1 * g.d ? t("gapScatter", { d: gapSize(g.scatter, lang), ref }) : "",
    g.lag ? t("gapLag", { s: secs(g.lag) }) : ""].filter(Boolean);
}

/** The line: the largest with its facts, the second where there are two - its size alone where nothing more has to be said of it; more are counted. */
export function gapLine(gaps: TrackGap[], objects: Pick<MapObject, "id" | "name">[], t: TFn, lang: Lang): { g: TrackGap; parts: string[] }[] {
  const nameOf = (id: string) => objects.find((o) => o.id === id)?.name ?? id, [a, b] = gaps;
  if (!a) return [];
  const one = (g: TrackGap) => ({ g, parts: gapParts(g, nameOf, t, lang) }), out = [one(a)];
  if (!a.height || a.height.all === null) out[0].parts[0] = t("gapLargest", { x: out[0].parts[0] });      // (what stands all along is not where it was largest)
  if (gaps.length === 2) { const q = one(b), plain = q.parts.length === 1 && !b.height && b.of === a.of && b.upright === a.upright; out.push(plain ? { g: b, parts: [t("gapSecond", { name: nameOf(b.id), d: gapSize(b.d, lang) })] } : q); }
  if (gaps.length > 2) out[0].parts.push(t("gapMore", { n: String(gaps.length - 1) }));
  return out;
}
export const gapText = (line: ReturnType<typeof gapLine>): string => line.map((x) => x.parts.join("; ")).join(" · ");
