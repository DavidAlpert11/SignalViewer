/* What the log (or the run's own modes) says happened, where the vehicle was at that moment */
import { useEffect, useRef } from "react";
import type { LogInfo } from "../../api";
import { angleUnitOf, objectAt, visualOrder } from "../../mapObjects";
import { heightAt } from "../globe3dParts";
import type { GlobeView } from "./view";

export function useEventMarks({ cz, widgetRef, scene3, plot, objects, allObjs, objKey, objLook, tracks, clean }: GlobeView, { logs, modes: checkModes, refId }: { logs: Record<string, LogInfo>; modes: { t: number; name: string }[] | undefined; refId: string | null | undefined }) {
  const eventsAt = useRef<{ pos: import("cesium").Cartesian3; text: string }[]>([]);
  /* the log's events on the tracks: a mark where the object was at each event (errors red, warnings
     amber, mode changes blue), with its text */
  useEffect(() => {
    const w = widgetRef.current;
    const S = scene3.current;
    if (!cz || !w) return;
    if (S.events) w.scene.primitives.remove(S.events);
    if (S.eventLabels) w.scene.primitives.remove(S.eventLabels);
    const pts = new cz.PointPrimitiveCollection(), labs = new cz.LabelCollection();
    S.events = w.scene.primitives.add(pts);
    S.eventLabels = w.scene.primitives.add(labs);
    eventsAt.current = [];
    if (plot.showEvents === false || clean) { w.scene.requestRender(); return; }
    const font = `500 11px ${getComputedStyle(document.body).fontFamily}`;
    const col = { error: "#e5534b", warning: "#f2a93b", mode: "#4f8cff" } as Record<string, string>;
    for (const o of objects) {
      const tr = tracks[o.id];
      const L = logs[o.lat.slice(0, o.lat.indexOf("/"))];
      const modes = !L && o.id === refId ? checkModes?.map((m) => ({ kind: "mode", level: undefined, t: m.t, text: m.name })) : undefined;
      if (!tr || (!L && !modes)) continue;
      for (const ev of modes ?? L.events) {
        const kind = ev.kind === "mode" ? "mode" : ev.level === "error" ? "error" : ev.level === "warning" ? "warning" : null;
        if (!kind) continue;
        const te = ev.t + (L?.timeOffset || 0);
        const p = objectAt(tr, te, angleUnitOf(o, allObjs));
        if (!p) continue;
        let i = 0;
        while (i < tr.t.length - 1 && tr.t[i + 1] <= te) i++;
        const hh = heightAt(o, tr, i);
        if (!Number.isFinite(hh)) continue;
        const pos = cz.Cartesian3.fromDegrees(p.lon, p.lat, hh);
        eventsAt.current.push({ pos, text: ev.text });
        pts.add({ id: `event-${eventsAt.current.length - 1}`, position: pos, pixelSize: 9, color: cz.Color.fromCssColorString(col[kind]), outlineColor: cz.Color.WHITE, outlineWidth: 1.5,
          disableDepthTestDistance: Number.POSITIVE_INFINITY });
        // the modes' names are on the strip over the map: here their dots, the name on a hover (Events: Names writes them)
        if (plot.showEvents === "dots" || (kind === "mode" && plot.showEvents !== true)) continue;
        const lab = labs.add({ position: pos, text: visualOrder(ev.text.length > 40 ? ev.text.slice(0, 39) + "…" : ev.text), font, fillColor: cz.Color.WHITE,
          outlineColor: cz.Color.fromCssColorString("#0b1118"), outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new cz.Cartesian2(8, 10),
          verticalOrigin: cz.VerticalOrigin.CENTER, showBackground: true, backgroundColor: cz.Color.fromCssColorString("#0b1118").withAlpha(0.45),
          disableDepthTestDistance: Number.POSITIVE_INFINITY, ...(plot.relief ? {} : { translucencyByDistance: new cz.NearFarScalar(2e3, 1, 6e4, 0) }) });
        (lab as unknown as { svPrio: number }).svPrio = kind === "mode" ? 1 : 2;      // W9: declutter by priority
      }
    }
    w.scene.requestRender();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, objKey, objLook, logs, plot.showEvents, checkModes, refId, clean]);
  return eventsAt;
}
