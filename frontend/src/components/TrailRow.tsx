import { useMemo, useState } from "react";
import { actions, activeTab, posToTail, recordingExtent, TAIL_STEPS, tailToPos, useApp } from "../store";
import { isMapPlot } from "../mapObjects";
import { useT } from "../i18n";

/* The objects' trail, under the timeline (owner, 2026-12-08: "as in Tacview - a row under the time slider"; it moved
   here from each map's bar). The slider is always there (owner, 2026-12-09: "always, under the time slider; and the
   whole track when wanted"): every map of the tab draws its objects' tracks only up to where they are at the time -
   from no trail (left) through the last seconds (a log scale) to the whole way from the start (right), the exact
   seconds typed beside it, the rest faint when asked. *Whole track* (pressed to begin with) draws all of it, what is
   still ahead too (as the timeline's Show); moving the slider leaves it. Dragging redraws at once (tailPreview, UI
   only); letting go saves it with the maps (one Undo). */
export default function TrailRow() {
  const t = useT();
  const tab = useApp((s) => activeTab(s.ws));
  const runs = useApp((s) => s.runs);
  const maps = useMemo(() => tab.plots.filter(isMapPlot), [tab]);
  const ids = useMemo(() => maps.map((p) => p.id), [maps]);
  const first = maps[0];
  const preview = useApp((s) => (s.tailPreview && first && s.tailPreview.plotIds.includes(first.id) ? s.tailPreview.tail : null));
  const len = useMemo(() => { const e = recordingExtent(runs); return e ? e[1] - e[0] : 600; }, [runs]);
  const own = first?.tail ?? null;
  const [draft, setDraft] = useState<string | null>(null);         // the seconds while typed (else the saved length)
  if (!first) return null;
  const whole = own === null && preview === null;                 // the whole track: no trail of the map's own
  const cur = preview ?? own ?? 0;
  const label = cur < 0 ? t("mapTailNone") : cur === 0 ? t("mapTailAllShort") : `${cur < 10 ? cur.toFixed(1) : Math.round(cur)} s`;
  const set = (patch: { tail?: number; tailGhost?: boolean }) => actions.updatePlots(ids, patch);
  const done = () => {
    const pv = useApp.getState().tailPreview;
    if (!pv) return;
    useApp.setState({ tailPreview: null });
    if (pv.tail !== own) set({ tail: pv.tail });
  };
  const typed = () => { const v = Number(draft); setDraft(null); if (draft !== null && v > 0 && v !== own) set({ tail: v }); };
  return (
    <div className="tl-trail" role="group" aria-label={t("mapTail")} title={t("tlTrailHint")}>
      <span className="tl-trail-name">{t("mapTail")}</span>
      <input type="range" className={`tl-trail-range${whole ? " whole" : ""}`} dir="ltr" min={0} max={TAIL_STEPS} step={1} value={tailToPos(cur, len)}
        aria-label={t("mapTail")} aria-valuetext={whole ? t("tlTrailWhole") : label} title={t("tlTrailSlideHint")}
        onChange={(e) => useApp.setState({ tailPreview: { plotIds: ids, tail: posToTail(+e.target.value, len) } })}
        onPointerUp={done} onKeyUp={done} onBlur={done} />
      {/* OR-D3: the words beside the field say "no trail" - the field does not say them again as its placeholder.
          RW-1.13: "all" (the trail from the start) is said IN the field, once - an empty box stood beside the word */}
      <input type="number" className="tl-trail-sec" min={0.1} step="any" value={draft ?? (!whole && cur > 0 ? String(cur) : "")}
        placeholder={!whole && cur === 0 ? label : ""} aria-label={t("tlTrailSecHint")} title={t("tlTrailSecHint")}
        onChange={(e) => setDraft(e.target.value)} onBlur={typed} onKeyDown={(e) => { if (e.key === "Enter") typed(); }} />
      <span className="hint tl-trail-now">{whole || cur === 0 ? "" : cur > 0 ? t("mapTailSec") : label}</span>
      <button type="button" className="btn tl-trail-all" aria-pressed={whole} title={t("tlTrailWholeHint")}
        onClick={() => set(own === null ? { tail: 0 } : { tail: undefined, tailGhost: undefined })}>{t("tlTrailWhole")}</button>
      {!whole && <label className="check tl-trail-ghost" title={t("mapTailGhostHint")}>
        <input type="checkbox" checked={!!first.tailGhost} onChange={(e) => set({ tailGhost: e.target.checked || undefined })} />
        {/* D-9: the words in a box of their own - a bare text node in the inline-flex label could not end in "…" */}
        <span className="tl-trail-ghost-text">{t("mapTailGhost")}</span></label>}
    </div>
  );
}
