import { useMemo, useState } from "react";
import { actions, activeTab, posToTail, recordingExtent, TAIL_STEPS, tailToPos, useApp } from "../store";
import { isMapPlot } from "../mapObjects";
import { useT } from "../i18n";

/* The objects' trail, under the timeline (owner, 2026-12-08: "as in Tacview - a row under the time slider"; it moved
   here from each map's bar). Off: the maps draw the whole track (as the timeline's Show). On: every map of the tab
   draws its objects' tracks only up to where they are at the time - the slider from no trail (left) through the last
   seconds (a log scale) to the whole way from the start (right), the exact seconds typed beside it, the rest faint
   when asked. Dragging redraws at once (tailPreview, UI only); letting go saves it with the maps (one Undo). */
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
  const on = own !== null;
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
    <div className="tl-trail" role="group" aria-label={t("mapTail")}>
      <button type="button" className="btn tl-trail-on" aria-pressed={on} title={t("tlTrailHint")}
        onClick={() => set(on ? { tail: undefined, tailGhost: undefined } : { tail: 0 })}>{t("mapTail")}</button>
      {on && <>
        <input type="range" className="tl-trail-range" dir="ltr" min={0} max={TAIL_STEPS} step={1} value={tailToPos(cur, len)}
          aria-label={t("mapTail")} aria-valuetext={label} title={t("tlTrailSlideHint")}
          onChange={(e) => useApp.setState({ tailPreview: { plotIds: ids, tail: posToTail(+e.target.value, len) } })}
          onPointerUp={done} onKeyUp={done} onBlur={done} />
        <input type="number" className="tl-trail-sec" min={0.1} step="any" value={draft ?? (cur > 0 ? String(cur) : "")}
          placeholder={label} aria-label={t("tlTrailSecHint")} title={t("tlTrailSecHint")}
          onChange={(e) => setDraft(e.target.value)} onBlur={typed} onKeyDown={(e) => { if (e.key === "Enter") typed(); }} />
        <span className="hint">{cur > 0 ? t("mapTailSec") : label}</span>
        <label className="check tl-trail-ghost" title={t("mapTailGhostHint")}>
          <input type="checkbox" checked={!!first.tailGhost} onChange={(e) => set({ tailGhost: e.target.checked || undefined })} />{t("mapTailGhost")}</label>
      </>}
    </div>
  );
}
