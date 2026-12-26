import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { useT } from "../i18n";
import { plotSpec } from "../plotSpec";
import { activeTab, useApp, type Plot } from "../store";
import { runsDataKey } from "../values";
import HeightProfile from "./HeightProfile";
import MapLayers from "./MapLayers";
import { pairOf } from "../relation";
import { useSize } from "./chartUtil";

/* The Map on a computer that cannot draw 3D (no WebGL: a virtual machine, a remote desktop, a blocked graphics driver): the
   same 3D scene as a picture, made by the server (app/scene3d.py - the one PDF and Word get), at an angle or from above, at
   the cursor's time; drawn again when the time rests or the map changes. The line under it says why, and what to do. */
export default function MapStill({ plot, index, why, emptyText }: { plot: Plot; index: number; why: string; emptyText: string }) {
  const t = useT();
  const lang = useApp((s) => s.lang), theme = useApp((s) => s.theme), base = useApp((s) => s.geoBase), prefs = useApp((s) => s.mapPrefs);
  const at = useApp((s) => (s.cursor.on && !s.playing ? s.cursor.t1 : null));
  const data = useApp((s) => `${s.dataVersion}|${runsDataKey(s.runs)}`);
  const places = useApp((s) => s.ws.places), mine = useApp((s) => s.myPlaces);
  const [above, setAbove] = useState(plot.mode === "geo");         // (a map saved flat by an older version)
  const [pic, setPic] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLDivElement>(null), size = useSize(box);
  const aspect = size.h > 50 ? Math.round((size.w / size.h) * 10) / 10 : 0;            // (the picture made for the pane)
  const any = (plot.objects ?? []).some((o) => !o.hidden);
  // (everything of the plot the picture is made from - all but its words)
  const key = useMemo(() => JSON.stringify({ ...plot, title: "", caption: "" }), [plot]);
  useEffect(() => {
    if (!any) { setPic(null); return; }
    if (!aspect) return;
    let live = true;
    setBusy(true);
    const h = window.setTimeout(() => {
      const spec = plotSpec(activeTab(useApp.getState().ws), plot, index, "");
      api.imageBytes({ ...spec, title: "", scene: { ...("scene" in spec ? spec.scene : {}), above, aspect } }, theme, 1.5, lang)
        .then((b) => { if (live) { setPic(URL.createObjectURL(b)); setError(""); } })
        .catch((e: Error) => { if (live) { setPic(null); setError(e.message); } })
        .finally(() => { if (live) setBusy(false); });
    }, 300);
    return () => { live = false; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, any, above, aspect, at, data, theme, lang, base, prefs, places, mine]);
  useEffect(() => () => { if (pic) URL.revokeObjectURL(pic); }, [pic]);
  const profiled = plot.objects?.find((o) => o.id === pairOf(plot).primary) ?? plot.objects?.[0];
  return (
    <div className="map-still">
      <div className="map-still-pic" ref={box}>
        {pic && <img src={pic} alt={t("mapStillAlt")} />}
        {!pic && <div className="plot-empty">{error || (any ? t("mapStillWait") : emptyText)}</div>}
        <MapLayers where={() => null} areaOf={() => null} />
        {busy && pic && <span className="map-still-busy">{t("loading")}</span>}
      </div>
      <div className="map-still-foot">
        {any && <span className="seg" role="radiogroup" aria-label={t("g3Camera")}>
          {([[false, "g3CamAngle"], [true, "g3CamAbove"]] as const).map(([v, label]) => (
            <button key={label} role="radio" aria-checked={above === v} className={above === v ? "on" : ""} onClick={() => setAbove(v)}>{t(label)}</button>))}
        </span>}
        <p className="map-still-why" role="status" title={why}>{t("mapStillWhy")}</p>
      </div>
      {plot.showProfile && profiled && <HeightProfile key={profiled.id} obj={profiled} />}
    </div>
  );
}
