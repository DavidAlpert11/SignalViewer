import { useEffect, useRef, useState } from "react";
import { momentFull } from "../moment";
import { createPortal } from "react-dom";
import { api, type StoryMoment } from "../api";
import { recordingExtent, useApp, type MapObject, type Plot } from "../store";
import { useT } from "../i18n";
import { pairOf } from "../relation";
import { recordingOf, trackRequest } from "../mapObjects";
import { isTarget } from "../movingParts";
import { placesSpec } from "../plotSpec";
import { replayInfo } from "../replay";
import { ensureAutoEvents } from "../autoEvents";
import { mapCameraNow, mapFly, mapObjectAt, type FlyTarget } from "../globeBridge";

/* P10: Story mode in the app - the same moments as the live page's (POST /api/story: svcore/story.py), played
   the same way: the app's cursor runs so the recording takes about Settings' length (x1 to x60), x1 from 3 s
   before a moment to 2 s after, a 4 s stop on it with its card over the Map, the camera flying to the moment's
   object; Esc ends it and the reader's camera comes back; a click on the card stays there. Only the cursor and
   the camera move - nothing goes into Undo. */
/** the plot as it is now (the story's closures outlive a render) */
const activeTabPlot = (id: string): Plot | undefined => {
  for (const tb of useApp.getState().ws.tabs) { const p = tb.plots.find((x) => x.id === id); if (p) return p; }
  return undefined;
};
const CLOSE: Record<string, boolean> = { steepest: true, largest_error: true, takeoff: true, landing: true };

export default function MapStory({ plot, objects }: { plot: Plot; objects: MapObject[] }) {
  const t = useT();
  const on = useApp((s) => s.mapPrefs.story === "on");
  const lang = useApp((s) => s.lang);
  const [list, setList] = useState<StoryMoment[] | null>(null);
  const [idx, setIdx] = useState(-1);
  const [playing, setPlaying] = useState(false);
  const btn = useRef<HTMLButtonElement>(null);
  const run = useRef({ raf: 0, last: 0, pauseUntil: 0, next: 0, rewind: false, saved: null as FlyTarget | null, list: [] as StoryMoment[] });
  const setCursor = (v: number) => { const c = useApp.getState().cursor; useApp.setState({ cursor: { ...c, on: true, t1: v, active: 1 } }); };
  /** The reader chose the camera On the object: the story only
   *  moves the time - the camera goes on doing what was chosen (it used to fly back to a general view). */
  const bound = () => {
    const p = activeTabPlot(plot.id) ?? plot;
    return !!p.followObject;
  };
  const focus = (m: StoryMoment) => {
    if (bound()) return;
    // after the cursor moved, the view has the object's position: fly there (On the object ~400 m, or near)
    window.setTimeout(() => {
      const id = objects.find((o) => o.name === m.object)?.id ?? pairOf(plot).primary ?? objects[0]?.id;
      const at = id ? mapObjectAt.get(plot.id)?.(id) : null;
      // a target it met or missed: the two of them in the picture, above the card
      const aim = m.kind === "finding" ? objects.find((o) => o.id !== id && (o.aim === "target" || isTarget(o.name))) : undefined, to = aim && mapObjectAt.get(plot.id)?.(aim.id);
      const d = at && to ? Math.hypot((at.lat - to.lat) * 111320, (at.lon - to.lon) * 111320 * Math.cos((at.lat * Math.PI) / 180), (at.alt ?? 0) - (to.alt ?? 0)) : Infinity;
      if (at && to && d < 2000) {
        mapFly.get(plot.id)?.({ lat: (at.lat + to.lat) / 2, lon: (at.lon + to.lon) / 2, alt: at.alt != null && to.alt != null ? (at.alt + to.alt) / 2 : undefined, range: Math.max(60, 7 * d), pitch: -20 });
        return;
      }
      if (at) mapFly.get(plot.id)?.({ lat: at.lat, lon: at.lon, alt: at.alt ?? undefined, range: CLOSE[m.kind] ? 120 : 400, pitch: CLOSE[m.kind] ? -15 : -30 });
    }, 60);
  };
  const show = (k: number) => { const m = run.current.list[k]; if (!m) return; setIdx(k); setCursor(m.t); focus(m); };
  const end = (keep = false) => {
    cancelAnimationFrame(run.current.raf); window.clearTimeout(run.current.raf);
    setPlaying(false); setIdx(-1);
    const s = run.current.saved; run.current.saved = null;
    if (s && !keep && !bound()) mapFly.get(plot.id)?.(s);
  };
  const ext = () => recordingExtent(useApp.getState().runs) ?? [0, 0];
  const tick = (now: number) => {
    const R = run.current, dt = Math.min(0.25, (now - R.last) / 1000);
    R.last = now;
    const slowed = dt > 0.1;                             // (drawn in software: each step of the time is a whole picture)
    if (now >= R.pauseUntil) {
      if (R.rewind) { R.rewind = false; setIdx(-1); setCursor(ext()[0]); }      // (its card is of its moment, not of the way there)
      const [lo, hi] = ext(), span = Math.max(1e-9, hi - lo);
      const len = useApp.getState().mapPrefs.storyLength || 90;
      const rate = Math.min(60, Math.max(1, span / len));
      const cur = useApp.getState().cursor.t1 ?? lo, m = R.list[R.next], prev = R.list[R.next - 1];
      const slow = (m && cur >= m.t - 3) || (prev && cur <= prev.t + 2);
      const v = cur + dt * (slow ? 1 : rate);
      if (m && v >= m.t) { show(R.next); R.next++; R.pauseUntil = now + 4000; }
      else if (v >= hi) { setCursor(hi); end(); return; }
      else setCursor(v);
    }
    // room between two pictures for a press: one after the other with none, the arrows were not answered for seconds
    if (slowed) R.raf = window.setTimeout(() => { R.raf = requestAnimationFrame(tick); }, 120); else R.raf = requestAnimationFrame(tick);
  };
  const start = async () => {
    if (playing) { end(); return; }
    let ms = list;
    if (!ms) {
      await ensureAutoEvents().catch(() => {});        // N8: the files' own warnings among the story's moments
      const st = useApp.getState(), pair = pairOf(plot), nm = (id?: string | null) => objects.find((o) => o.id === id)?.name ?? null;
      try {
        ms = (await api.story({ objects: objects.filter((o) => !o.hidden).map((o) => ({ ...trackRequest(o, plot.objects ?? []), name: o.name })),
          places: placesSpec(), primary: nm(pair.primary), secondary: nm(pair.secondary), events: replayInfo(st.lang, true).events,
          units: st.mapPrefs.units, lang: st.lang })).moments;
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); return; }
      // what the run came to is told first - the one list's first finding, as the line over the map says it; then the way there, in time
      const top = useApp.getState().runMark, by = top && objects.find((o) => recordingOf(o.lat, st.runs) === top.run);
      if (top?.mark.t != null && by) ms = [{ t: top.mark.t, kind: "finding", level: "finding", title: top.mark.head || top.mark.what, text: "", object: by.name }, ...ms];
      setList(ms);
    }
    if (!ms.length) { useApp.getState().toast({ kind: "info", text: t("storyNone") }); return; }
    const R = run.current;
    R.list = ms;
    R.saved = mapCameraNow.get(plot.id)?.() ?? null;
    const cur = useApp.getState().cursor.t1;
    if (cur === null || cur >= ms[ms.length - 1].t) setCursor(ext()[0]);
    const c0 = useApp.getState().cursor.t1 ?? ext()[0];
    if (ms[0].kind === "finding") { setPlaying(true); show(0); R.next = 1; R.rewind = true; R.pauseUntil = performance.now() + 8000; R.last = performance.now(); R.raf = requestAnimationFrame(tick); return; }
    R.next = 0; while (R.next < ms.length && ms[R.next].t < c0 - 1e-6) R.next++;
    R.pauseUntil = 0; R.last = performance.now();
    setPlaying(true);
    R.raf = requestAnimationFrame(tick);
  };
  const go = (k: number) => { const R = run.current; if (k < 0 || k >= R.list.length) return; R.rewind = k === 0 && R.list[0].kind === "finding"; show(k); R.next = k + 1; R.pauseUntil = performance.now() + 4000; };
  useEffect(() => {
    if (!playing) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") end(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [playing]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { cancelAnimationFrame(run.current.raf); window.clearTimeout(run.current.raf); }, []);
  useEffect(() => { setList(null); }, [objects.map((o) => o.id).join("|")]);   // eslint-disable-line react-hooks/exhaustive-deps
  (window as unknown as { __svStory?: unknown }).__svStory = { on: playing, index: idx, count: list?.length ?? 0 };   // for tests
  if (!on || !objects.length) return null;
  const m = idx >= 0 ? list?.[idx] : null;
  const host = btn.current?.closest(".globe3d, .plot-canvas") as HTMLElement | null;
  return <>
    <button ref={btn} className={`g3-toggle map-story${playing ? " on" : ""}`} aria-pressed={playing} title={t(playing ? "storyStopHint" : "storyHint")} aria-label={t(playing ? "storyStop" : "storyBtn")} onClick={() => void start()}>{playing ? "■"
      // LM-1: its own picture - a route with its stops (a bare ▶ read as the timeline's Play)
      : <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M3 12.5 6.5 6l3.5 4 3-6.5" strokeDasharray="2 1.6" /><circle cx="3" cy="12.5" r="1.5" fill="currentColor" /><circle cx="13" cy="3.5" r="1.5" fill="currentColor" /><circle cx="6.5" cy="6" r="1" fill="currentColor" /><circle cx="10" cy="10" r="1" fill="currentColor" /></svg>}<span className="story-txt"> {t(playing ? "storyStop" : "storyBtn")}</span></button>
    {m && host && createPortal(
      <div className={`map-story-card ${m.level}`} role="status" aria-live="polite" title={t("storyStay")} onClick={() => end(true)}
        onMouseDown={(e) => e.stopPropagation()} dir={lang === "he" ? "rtl" : "ltr"}>
        <b>{m.title}</b>
        <span>{m.kind === "event" || m.kind === "finding" ? momentFull(Math.round(m.t * 10) / 10, lang) : m.text}</span>
        <span className="map-story-nav" onClick={(e) => e.stopPropagation()}>
          <button className="iconbtn sm" aria-label={t("storyPrev")} title={t("storyPrev")} disabled={idx === 0} onClick={() => go(idx - 1)}><span className="story-arrow">◀</span></button>
          <bdi dir="ltr">{idx + 1} / {list?.length}</bdi>
          <button className="iconbtn sm" aria-label={t("storyNext")} title={t("storyNext")} disabled={idx === (list?.length ?? 0) - 1} onClick={() => go(idx + 1)}><span className="story-arrow">▶</span></button>
        </span>
      </div>, host)}
  </>;
}
