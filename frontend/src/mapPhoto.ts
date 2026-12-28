/* A real photo of the place on the map (owner, 2026-12-25): one that is already on this computer - an MBTiles of *My maps*, satellite
   tiles seen before - is used by itself; one from the internet is offered once, in plain words, and never fetched by itself: a
   request for tiles tells a server where the vehicle was. */
import { useEffect, useState } from "react";
import type { Answers } from "./api";
import { useApp } from "./store";
import { hintOnce } from "./hints";
import { effectiveBase } from "./mapBase";
import { useMyMaps } from "./mapLayers";

export function useMapPhoto(at: { lat: number; lon: number } | null): string | null {
  const [found, setFound] = useState<{ key: string; src: string | null } | null>(null);
  const mine = useMyMaps(), base = useApp((s) => s.geoBase);
  const key = at ? `${at.lat.toFixed(3)},${at.lon.toFixed(3)}` : "";
  useEffect(() => {
    if (!key) return;
    let gone = false;
    const [lat, lon] = key.split(",");
    void fetch(`/api/photo/here?lat=${lat}&lon=${lon}`).then((r) => (r.ok ? r.json() : null)).then((d: Answers["GET /api/photo/here"] | null) => {
      if (gone) return;
      setFound({ key, src: d?.src ?? null });
      const st = useApp.getState(), off = st.offlineOnly || st.offlineForced;
      if (d && !d.src && !off && effectiveBase(st.geoBase, off) === "land")
        hintOnce("photo", "hintPhoto", { labelKey: "hintPhotoShow", run: () => useApp.setState({ geoBase: "satellite" }) });
    }).catch(() => { /* the drawn ground stays */ });
    return () => { gone = true; };
  }, [key, mine, base]);
  return key && found ? found.src : null;                 // (until the new place's answer: the last one - the ground went blank every few km)
}
