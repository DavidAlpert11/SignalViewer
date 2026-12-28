/* The objects' places as the server gives them, which of them are one vehicle, and the colours of their tracks */
import { useEffect, useMemo, useState } from "react";
import { api, type MovingParts } from "../../api";
import { fmtNum } from "../../i18n";
import { hasOwnAttitude, positionOpen, recordingOf, shownObjects, trackColors, trackRequest, type TrackColors } from "../../mapObjects";
import { isTarget, movingRun, shownKind } from "../../movingParts";
import { markNoPosition } from "../../noPosition";
import { errorAlong, errorColor, pairOf } from "../../relation";
import { useApp, type MapObject, type Plot } from "../../store";
import { labelsOf, runsDataKey, stateColor } from "../../values";
import { heightAt, type Track3 } from "../globe3dParts";
import type { GlobeView, Live } from "./view";

export function useTracks({ plot, live, objKey, kindKey, failed }: { plot: Plot; live: Live; objKey: string; kindKey: string; failed: string | null }) {
  const dataVersion = useApp((s) => s.dataVersion), runsKey = useApp((s) => runsDataKey(s.runs));
  const [tracks, setTracks] = useState<Record<string, Track3>>({});
  useEffect(() => {
    if (failed) return;                                 // (the still picture is made by the server)
    let cancelled = false;
    (async () => {
      const out: Record<string, Track3> = {};
      const empty: string[] = [];
      const open = useApp.getState().runs;
      for (const o of shownObjects(plot)) {
        if (!positionOpen(o, open)) continue;                         // its file closed: nothing to ask for
        try {
          const r = await api.objectTrack(trackRequest(o, plot.objects ?? []));
          if (r.valid === 0) { empty.push(o.id); continue; }           // P2: no position - drawn as nothing, not in Fit
          out[o.id] = { t: r.t, lat: r.lat, lon: r.lon, yaw: r.yaw, course: r.course, units: r.units, alt: r.alt, pitch: r.pitch, roll: r.roll, ground: r.ground, groundStep: r.groundStep, color: r.color };
        } catch { /* a signal no longer open */ }
      }
      // WA-14: the recording's own surfaces, rotors and wheels; none found - the model stands as it is
      const parts = new Map<string, MovingParts>(), asked = new Map<string, Promise<MovingParts | null>>();
      for (const o of shownObjects(plot)) {
        const run = out[o.id] && !plot.partsStill ? movingRun(o, plot.objects ?? [], open) : null, kind = shownKind(o, open), key = `${run}|${kind}`;
        if (!run) continue;
        if (!asked.has(key)) asked.set(key, api.moving(run, kind).catch(() => null));
        const got = await asked.get(key)!;
        if (got?.parts.length) parts.set(o.id, got);
      }
      if (!cancelled) { live.moving = parts; live.tracksRead = true; setTracks(out); markNoPosition(shownObjects(plot).map((o) => o.id), empty); }
    })();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [objKey, dataVersion, runsKey, failed, plot.partsStill, kindKey]);
  return { tracks, setTracks };
}

/** XY-1: on a plain ground a person made, a few metres apart is two objects side by side, not one by two sources - unless they are named so. */
export const mayBeOne = (plot: Plot, a: MapObject, b: MapObject) => plot.ground !== "grid" || !!plot.relief || [a, b].every((o) => ["truth", "navigation", "receiver"].includes(o.cls ?? ""));

/** Which objects are one vehicle, and what each is drawn as. */
export function useKinds({ plot, objects, tracks, objKey, live }: Pick<GlobeView, "plot" | "objects" | "tracks" | "objKey" | "live">) {
  /* a track coloured by a mode or a value (as on the map) */
  const allRuns = useApp((s) => s.runs);
  /** the pairs that are one vehicle: under 20 m apart most of the time; a truth and what measures it, of one recording, also when
   *  the one is late or far off (100 m) */
  const oneVehicle = useMemo(() => {
    const out = new Set<string>(), list = objects.filter((o) => !o.aim && tracks[o.id]);
    const own = (o: MapObject) => (["truth", "navigation", "receiver"].includes(o.cls ?? "") ? recordingOf(o.lat, allRuns) : null);
    list.forEach((a, i) => list.slice(i + 1).forEach((b) => {
      const ta = tracks[a.id], tb = tracks[b.id];
      const e = errorAlong(ta, (k) => heightAt(a, ta, k), tb, (k) => heightAt(b, tb, k));
      if (e && mayBeOne(plot, a, b) && (e.same || (e.median < 100 && own(a) && own(a) === own(b)))) { out.add(`${a.id}|${b.id}`); out.add(`${b.id}|${a.id}`); }
    }));
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tracks, objKey, plot.ground]);
  live.oneVehicle = oneVehicle;
  /** a "target" that goes where the vehicle goes is where it was told to be: the vehicle's own shape - a ball there would cover it */
  const setpoints = objects.filter((o) => !o.kindSet && isTarget(o.name) && objects.some((q) => oneVehicle.has(`${o.id}|${q.id}`))).map((o) => o.id).join("|");
  const kindOf = (o: MapObject) => shownKind(setpoints.split("|").includes(o.id) ? { ...o, name: undefined } : o, allRuns);
  return { setpoints, kindOf };
}

/** a track coloured by a mode or a value */
export function useTrackColors({ plot, objects, tracks, lightMode }: GlobeView): Record<string, TrackColors> {
  const lang = useApp((s) => s.lang), theme = useApp((s) => s.theme), allRuns = useApp((s) => s.runs);
  return useMemo(() => {
    const out: Record<string, TrackColors> = {};
    for (const o of objects) {
      const tr = tracks[o.id];
      if (!tr?.color || !o.trackColor || o.trackColor === "object" || !o.colorSig) continue;
      const c = trackColors(o.trackColor, tr.color, labelsOf(allRuns, o.colorSig) ?? null, (x) => fmtNum(x, lang, 4), (x) => stateColor(x, theme));
      if (c) out[o.id] = c;
    }
    // P9: the pair is one vehicle - without a graphics card the error surface is not drawn: the compared track is coloured
    // by its distance from the reference instead
    const pr = pairOf(plot), P = pr.primary ? tracks[pr.primary] : undefined, Q = pr.secondary ? tracks[pr.secondary] : undefined;
    if (lightMode && P && Q && pr.secondary && !plot.relHidden && !plot.relPlace && plot.errorSurface !== false && !out[pr.secondary]) {
      const alt = (tr: Track3) => (i: number) => (tr.alt ? tr.alt[i] : NaN);
      const e = errorAlong(Q, alt(Q), P, alt(P), Q.t.length);
      const [a, b] = [pr.primary, pr.secondary].map((id) => objects.find((o) => o.id === id));
      if (e?.same && a && b && mayBeOne(plot, a, b)) {
        const at: (string | null)[] = new Array(Q.t.length).fill(null);
        for (const r of e.rows) at[r.i] = errorColor(e.p95 > 0 ? r.d / e.p95 : 0);
        out[pr.secondary] = { at, key: [], ramp: { lo: 0, hi: e.p95, colors: [errorColor(0), errorColor(0.5), errorColor(1)] } };
      }
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [objects, tracks, allRuns, lang, theme, lightMode, plot.primaryObject, plot.relatedObjects, plot.relHidden, plot.relPlace, plot.errorSurface]);
}

/** The object the view is read by: the plot's reference - compared with a receiver, which has no attitude, the solution beside it. */
export function referenceOf(plot: Plot, objects: MapObject[]) {
  const flown = pairOf(plot), held = (id: string | null | undefined) => !!objects.find((x) => x.id === id && (x.roll || x.pitch || x.qw));
  const refId = !held(flown.primary) && held(flown.secondary) ? flown.secondary : flown.primary;
  // only an attitude that was recorded: not one worked out from the way it went, nor another object's
  const refObj = objects.find((x) => x.id === refId) ?? objects.find((x) => !x.aim), canAlong = !!refObj && !refObj.aim && hasOwnAttitude(refObj);
  return { refId, refObj, canAlong };
}
