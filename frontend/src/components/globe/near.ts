/* The object the camera is on: its flight display (a toggle; by default shown while sitting on it) and the mini-map (P9) */
import { useMemo } from "react";
import { mapCamera } from "../../mapObjects";
import { saidHeights } from "./heights";
import type { GlobeView } from "./view";

export function useNear({ cz, widgetRef, scene3, live, plot, objects, tracks, lightMode }: GlobeView, { sitting, errInfo }: { sitting: boolean; errInfo: { p95: number; shown: boolean } | null }) {
  const close = mapCamera(plot) === "object";
  const dispOn = close && (plot.display ?? sitting);
  const dispSrc = plot.followObject ? live.states.get(plot.followObject) : undefined;
  const dispState = dispOn && dispSrc ? { name: dispSrc.name, roll: dispSrc.roll, pitch: dispSrc.pitch, hdg: dispSrc.hdg, gs: dispSrc.gs, alt: saidHeights(dispSrc)[0].v, agl: dispSrc.coarse === null ? dispSrc.agl : null } : null;
  const miniTracks = useMemo(() => objects.filter((o) => tracks[o.id]).map((o) => ({ color: o.color, lat: tracks[o.id].lat, lon: tracks[o.id].lon })), [objects, tracks]);
  const wc = widgetRef.current && !widgetRef.current.isDestroyed() ? widgetRef.current : null, cc = wc ? wc.camera.positionCartographic : null;
  const fovNow = wc ? ((wc.camera.frustum as import("cesium").PerspectiveFrustum).fov ?? 1) : 1;
  const camNow = cz && wc && cc ? { lat: cz.Math.toDegrees(cc.latitude), lon: cz.Math.toDegrees(cc.longitude), heading: wc.camera.heading,
    fov: fovNow * Math.max(1, wc.canvas.clientWidth / Math.max(1, wc.canvas.clientHeight)) } : null;
  // for tests: what the wow shows (P9) - every GPU effect is off in the light mode
  const wowAll = (window as unknown as { __svWow?: Record<string, unknown> });
  wowAll.__svWow = { ...wowAll.__svWow, [plot.id]: {
    light: lightMode, sky: !!wc?.scene.skyAtmosphere && !lightMode, lighting: !!wc?.scene.globe.enableLighting, shadows: !!wc?.scene.shadowMap?.enabled,
    sunMs: Number.isFinite(live.sunMs) ? live.sunMs : null, drop: [...scene3.current.drawn.values()].some((d) => d.drop?.show),
    recent: [...scene3.current.drawn.values()].some((d) => d.recent?.show), fov: (fovNow * 180) / Math.PI,
    display: !!dispState, mini: close && miniTracks.length > 0, errorSurface: errInfo } };
  return { close, dispOn, dispSrc, dispState, miniTracks, camNow };
}
