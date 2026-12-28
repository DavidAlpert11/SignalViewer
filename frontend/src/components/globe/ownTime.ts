/* The view's own time: shown and played here (every frame), written to the plot only when it settles (pause, end of a drag, detaching) -
   not into the undo history at 60 per second */
import { useEffect, useMemo, useRef, useState } from "react";
import { actions, useApp, type Plot } from "../../store";
import type { Track3 } from "../globe3dParts";
import type { Live } from "./view";

export function useOwnTime(plot: Plot, live: Live) {
  const detached = plot.ownTime !== null && plot.ownTime !== undefined;
  const [ownT, setOwnT] = useState<number | null>(detached ? plot.ownTime! : null);
  live.own = detached ? ownT : null;
  const ownTRef = useRef(ownT);
  ownTRef.current = ownT;
  const [ownPlaying, setOwnPlaying] = useState(false);
  const [ownSpeed, setOwnSpeed] = useState(1);
  useEffect(() => { if (!detached) { setOwnT(null); setOwnPlaying(false); } else if (ownT === null) setOwnT(plot.ownTime!); },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [detached]);
  return { detached, ownT, setOwnT, ownTRef, ownPlaying, setOwnPlaying, ownSpeed, setOwnSpeed };
}
export type OwnTime = ReturnType<typeof useOwnTime>;

/** It plays over the span of the objects' own tracks. */
export function useOwnPlaying(plot: Plot, tracks: Record<string, Track3>, { detached, setOwnT, ownTRef, ownPlaying, setOwnPlaying, ownSpeed }: OwnTime) {
  const ownExt = useMemo((): [number, number] | null => {
    let lo = Infinity, hi = -Infinity;
    for (const tr of Object.values(tracks)) if (tr.t.length) { lo = Math.min(lo, tr.t[0]); hi = Math.max(hi, tr.t[tr.t.length - 1]); }
    return hi > lo ? [lo, hi] : null;
  }, [tracks]);
  useEffect(() => {
    if (!ownPlaying || !ownExt) return;
    let raf = 0, last = performance.now();
    let v = ownTRef.current ?? ownExt[0];
    const step = (now: number) => {
      const dt = (now - last) / 1000; last = now;
      v = Math.min(ownExt[1], v + dt * ownSpeed);
      setOwnT(v);
      if (v >= ownExt[1]) { setOwnPlaying(false); actions.updatePlot(plot.id, { ownTime: v }); return; }   // at the end: stop, keep it
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ownPlaying, ownSpeed, ownExt]);
  const detach = () => {
    const c = useApp.getState().cursor;
    const t0 = c.on && c.t1 !== null ? c.t1 : ownExt?.[0] ?? 0;
    setOwnT(t0);
    actions.updatePlot(plot.id, { ownTime: t0 });
  };
  const attach = () => { setOwnPlaying(false); actions.updatePlot(plot.id, { ownTime: null }); };
  return { ownExt, toggleOwn: () => (detached ? attach() : detach()) };
}
