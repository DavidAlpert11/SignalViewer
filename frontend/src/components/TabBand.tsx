import { countRender } from "../perf";
import { stretchText } from "../moment";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api, latest } from "../api";
import { actions, activeTab, isHiddenRec, onTimeAxis, tabBandLanes, useApp } from "../store";
import { fmtNum, useT } from "../i18n";
import { inkOn, labelsOf, labelText, stateColor } from "../values";
import { bandMenuItems } from "../lanes";
import { SIGNAL_MIME } from "./PlotView";
import { addStateRows, droppedIds, laneName } from "../stripRows";
import { openMenu } from "./Overlays";

type Marks = Record<string, { points: [number, number | null][]; tooMany: boolean; end: number | null }>;
type Seg = { a: number; b: number; v: number | null };

/** The stretches of a state's marks (a value and where it holds; null = too many changes to show). */
function segsOf(m: Marks[string] | undefined): Seg[] {
  if (!m) return [];
  return m.points.map(([a, v], i) => ({ a, b: i + 1 < m.points.length ? m.points[i + 1][0] : (m.end ?? a), v }));
}
const at = (segs: Seg[], t: number) => segs.find((s) => t >= s.a && t < s.b) ?? (segs.length && t === segs[segs.length - 1].b ? segs[segs.length - 1] : undefined);

/** U3 (owner, 2026-11-07): the tab's state lanes - the flight mode on an ArduPilot tab - ONCE above
 *  its plots instead of at the bottom of each (they get the height back). It lines up with the
 *  plots' time axis and follows their zoom; cursors 1 / 2 and the pointer over a plot are lines on
 *  it, and the state under each is outlined and named. A click on a stretch puts the cursors on its
 *  edges, Shift+click zooms to it (as a lane in a plot does); right-click: where the lane is shown.
 *  A plot can show the lanes again itself (its ⋯ menu). */
export default function TabBand() {
  // PERF-5: most tabs have no lanes - then nothing here follows the cursor, the hover or the data (the band
  // subscribed to them all and re-rendered on every cursor frame only to draw nothing)
  const show = useApp((s) => {
    const tab = activeTab(s.ws);
    return tabBandLanes(s.ws.globalStates, tab).some((id) => !s.stripLanes.includes(id) && s.runs.some((r) => r.signals.some((x) => x.id === id)));
  });
  return show ? <Band /> : null;
}

function Band() {
  countRender("TabBand");
  const t = useT();
  const lang = useApp((s) => s.lang);
  const theme = useApp((s) => s.theme);
  const runs = useApp((s) => s.runs);
  const ws = useApp((s) => s.ws);
  const dataVersion = useApp((s) => s.dataVersion);
  const cursor = useApp((s) => s.cursor);
  const tab = activeTab(ws);
  // the lanes the overview strip shows already are drawn there (with the cursors), not twice
  const inStrip = useApp((s) => s.stripLanes);
  const hiddenRecs = useApp((s) => s.hiddenRecs);          // LY4: a hidden recording's lanes are not drawn
  const lanes = tabBandLanes(ws.globalStates, tab).filter((id) => runs.some((r) => r.signals.some((x) => x.id === id)) && !inStrip.includes(id) && !isHiddenRec(runs, hiddenRecs, id));
  const first = tab.plots.find(onTimeAxis);
  const tabSigs = tab.plots.flatMap((p) => p.signals.map((s) => s.sig));
  const view = useApp((s) => (first ? s.xViews[first.id] : undefined));
  const hover = useApp((s) => (s.hover && tab.plots.some((p) => p.id === s.hover!.plotId) ? s.hover.t : null));
  const [marks, setMarks] = useState<Marks>({});
  const ref = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState<{ left: number; width: number } | null>(null);
  const laneKey = lanes.join("|");
  // B3: inside the top time plot's card (its slot under the head), unless Settings put it above the plots
  const inCard = useApp((s) => s.bandInCard);
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (!inCard || !first) { setSlot(null); return; }
    const find = () => setSlot((cur) => {
      const el = document.querySelector<HTMLElement>(`[data-plot="${first.id}"] .band-slot`);
      return cur === el ? cur : el;
    });
    find();
    const id = window.setInterval(find, 400);       // the card can be re-made (a layout change)
    return () => window.clearInterval(id);
  }, [inCard, first?.id]);

  // where the plots' drawing area is (the first time plot's; all of them share it in one column)
  useEffect(() => {
    if (!first) return;
    const measure = () => {
      const el = ref.current;
      const over = document.querySelector(`[data-plot="${first.id}"] .u-over`);
      if (!el || !over) { setBox((b) => (b ? null : b)); return; }
      const r = el.getBoundingClientRect(), o = over.getBoundingClientRect();
      const left = Math.round(o.left - r.left), width = Math.round(o.width);
      setBox((b) => (b && b.left === left && b.width === width ? b : { left, width }));
    };
    measure();
    const id = window.setInterval(measure, 400);
    window.addEventListener("resize", measure);
    return () => { window.clearInterval(id); window.removeEventListener("resize", measure); };
  }, [first?.id, laneKey]);

  useEffect(() => {
    if (!lanes.length || !view) { setMarks({}); return; }
    let gone = false;
    const h = window.setTimeout(async () => {
      try {
        const r = await latest(`band:${first?.id ?? ""}`, () => api.states(lanes, view[0], view[1], Math.max(200, Math.round(box?.width ?? 800))));
        if (!gone) setMarks(r.states);
      } catch { /* the plots still work without it */ }
    }, 80);
    return () => { gone = true; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [laneKey, view?.[0], view?.[1], dataVersion, Math.round((box?.width ?? 0) / 100)]);

  if (!lanes.length || !first) return null;
  const [x0, x1] = view ?? [0, 1];
  const span = Math.max(x1 - x0, 1e-12);
  const pct = (x: number) => `${((Math.min(Math.max(x, x0), x1) - x0) / span) * 100}%`;
  const inView = (x: number | null): x is number => x !== null && x >= x0 && x <= x1;
  const lines: { t: number; tag: string; cls: string }[] = [
    ...(cursor.on && inView(cursor.t1) ? [{ t: cursor.t1, tag: "1", cls: "c1" }] : []),
    ...(cursor.on && cursor.dual && inView(cursor.t2) ? [{ t: cursor.t2, tag: "2", cls: "c2" }] : []),
    ...(!cursor.on && inView(hover) ? [{ t: hover, tag: "", cls: "hover" }] : []),
  ];
  const valueText = (id: string, v: number | null) => (v === null ? "…" : labelText(labelsOf(runs, id), v) ?? fmtNum(v, lang, 5));
  const pick = (e: React.MouseEvent, s: Seg) => {
    if (s.v === null || !(s.b > s.a)) return;
    if (e.shiftKey) actions.showSpan(s.a, s.b);
    else useApp.setState({ cursor: { ...useApp.getState().cursor, on: true, dual: true, t1: s.a, t2: s.b, active: 1 } });
  };

  const band = (
    <div className={`tab-band${slot ? " in-card" : ""}`} ref={ref} role="group" aria-label={t("bandTitle")}
      onDragOver={(e) => { if (e.dataTransfer.types.includes(SIGNAL_MIME)) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; e.currentTarget.classList.add("drop"); } }}
      onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) e.currentTarget.classList.remove("drop"); }}
      onDrop={(e) => {
        e.currentTarget.classList.remove("drop");
        const id = e.dataTransfer.getData(SIGNAL_MIME);
        if (!id) return;
        e.preventDefault();
        void addStateRows("tab", droppedIds(id));
      }}
      style={box ? ({ "--band-left": `${box.left}px`, "--band-width": `${box.width}px` } as React.CSSProperties) : undefined}>
      {lanes.map((id) => {
        const segs = segsOf(marks[id]);
        const name = laneName(runs, id, tabSigs);      // WA: whose lane, when the tab shows several recordings
        const under = lines.map((l) => ({ ...l, seg: at(segs, l.t) }));
        return (
          <div key={id} className="band-row" data-lane={id}>
            <button className="band-label linklike" dir="auto" title={`${name} · ${t("bandLaneMenu")}`}
              onClick={(e) => openMenu(e, bandMenuItems(first.id, id))}
              onContextMenu={(e) => { e.preventDefault(); openMenu(e, bandMenuItems(first.id, id)); }}>{name}</button>
            <div className="band-track">
              {segs.map((s, k) => {
                if (s.b < x0 || s.a > x1) return null;
                const bg = s.v === null ? undefined : stateColor(s.v, theme);
                const txt = valueText(id, s.v);
                const hit = under.some((u) => u.seg === s);
                return (
                  <button key={k} className={`band-seg${s.v === null ? " many" : ""}${hit ? " at" : ""}`}
                    style={{ left: pct(s.a), width: `calc(${pct(s.b)} - ${pct(s.a)})`, background: bg, color: bg ? inkOn(bg) : undefined }}
                    title={`${name}: ${txt} · ${stretchText(s.a, s.b, lang)}\n${t("bandSegHint")}`}
                    onClick={(e) => pick(e, s)}><span>{txt}</span></button>
                );
              })}
              {under.map((l) => (
                <div key={l.cls} className={`band-line ${l.cls}${(l.t - x0) / span > 0.8 ? " flip" : ""}`} style={{ left: pct(l.t) }}>
                  {l.seg && <span className="band-tag" dir="auto">{l.tag ? `${l.tag} · ` : ""}{valueText(id, l.seg.v)}</span>}
                </div>
              ))}
            </div>
          </div>
        );
      })}
      {/* MR5: the picker - several states ticked at once, texts and numeric phases */}
      <button className="band-add linklike" title={`${t("bandAddTip")}\n${t("mrsDropHint")}`} onClick={() => useApp.setState({ stripPick: "tab" })}>{t("bandAdd")}</button>
    </div>
  );
  return slot ? createPortal(band, slot) : band;
}
