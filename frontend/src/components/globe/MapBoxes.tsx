/* What is written over the 3D map: the reference's numbers, the position under the pointer, what is measured, what a ring means */
import { plainXY } from "../../flatGround";
import { fmtNum, useT } from "../../i18n";
import { fmtCoord, fmtHud } from "../../mapDefaults";
import { derivedAttitude, fmtDistance } from "../../mapObjects";
import { useApp, type MapObject } from "../../store";
import FlightNumbers from "../FlightNumbers";
import { isCoarse, stepWords, type Readout } from "../globe3dParts";
import { PairIcon } from "../RelationPanel";
import { saidHeights } from "./heights";
import type { MouseAt, RingTip } from "./pointer";
import type { GlobeView } from "./view";

/** in the UI's direction; every number set left-to-right on its own (Hebrew names around them) */
export function DataBox({ view: { plot, objects, allObjs, live }, readout, secondaryName, kindOf }: { view: GlobeView; readout: Readout; /** in the relation box: not said again here */ secondaryName: string | null | undefined; kindOf: (o: MapObject) => string }) {
  const t = useT(), lang = useApp((s) => s.lang), primaryObj = objects.find((x) => x.id === readout.primary.id), [said] = saidHeights(readout.primary);
  return (
    <div className="globe3d-readout" dir={lang === "he" ? "rtl" : "ltr"} aria-live="off">
      <b><i className="hud-dot" style={{ background: readout.primary.color }} />{readout.primary.name}</b>
      <span>{plot.ground === "grid" ? (() => { const p = plainXY(readout.primary.lat, readout.primary.lon); return <bdi dir="ltr" className="num" title={t("flatXY")}>→ {fmtDistance(p.x, lang)} &nbsp; ↑ {fmtDistance(p.y, lang)}</bdi>; })()
        : <bdi dir="ltr" className="num">{fmtNum(readout.primary.lat, lang, 7)}°, {fmtNum(readout.primary.lon, lang, 7)}°</bdi>}</span>
      {(plot.ground !== "grid" || primaryObj?.alt) && <span><span className="mi-k">{t("globeAlt")}</span> <bdi dir="ltr" className="num">{fmtHud(said.v, "height", lang)}</bdi>{plot.ground !== "grid" && (primaryObj?.altGuess
          ? <button type="button" className="linklike alt-guess" title={t("hGuessHint")} onClick={() => useApp.setState({ objectDialog: { plotId: plot.id, objectId: primaryObj.id } })}>{t("hGuess")}</button>
          : <span className="mi-k"> {t(`hOver_${said.ref}`)}</span>)}
        {readout.primary.agl !== null && said.ref !== "agl" && <> · {readout.primary.coarse === null ? <span className="mi-k">{t("globeAgl")}</span> : "≈"} <bdi dir="ltr" className="num">{fmtHud(readout.primary.agl, "height", lang)}</bdi>
          {readout.primary.coarse !== null && <> <span className="mi-k">{t("terrainOver", { d: stepWords(readout.primary.coarse, lang) })}</span></>}</>}</span>}
      {/* with no angles of its own the heading and the pitch are the way's, not measured: said where they are read */}
      {readout.primary.hdg !== null && <span>{(() => { const o = objects.find((x) => x.id === readout.primary.id); return o && derivedAttitude(o, allObjs) ? <span className="mi-k hud-motion" title={t("objAttFromMotion")}>{t("g3FromMotion")} </span> : null; })()}<span className="mi-k">{t("g3Hdg")}</span> <bdi dir="ltr" className="num">{fmtHud((readout.primary.hdg + 360) % 360, "angle", lang)}</bdi>
        {readout.primary.pitch !== null && <> · <span className="mi-k">{t("g3Pitch")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.pitch, "angle", lang)}</bdi></>}
        {readout.primary.roll !== null && <> · <span className="mi-k">{t("g3Roll")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.roll, "angle", lang)}</bdi></>}</span>}
      {(readout.primary.gs !== null || readout.primary.vs !== null) && <span>
        {readout.primary.gs !== null && <><span className="mi-k">{t("g3Gs")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.gs, "speed", lang)}</bdi></>}
        {readout.primary.vs !== null && <> · <span className="mi-k">{t("g3Vs")}</span> <bdi dir="ltr" className="num">{fmtHud(readout.primary.vs, "speed", lang)}</bdi></>}</span>}
      {/* 1.26: the compared object is in the relation box; a third one stays here */}
      {readout.rel.filter((r) => r.name !== secondaryName).map((r) => (
        <span key={r.name} className="g3-rel">
          <i style={{ background: r.color }} />{r.name}: <bdi dir="ltr" className="num">{fmtDistance(r.horiz, lang)}</bdi>
          {" "}· Δh <bdi dir="ltr" className="num">{fmtDistance(r.dz, lang, true)}</bdi>
          {" "}· <span className="mi-k">{t("g3Slant")}</span> <bdi dir="ltr" className="num">{fmtDistance(r.slant, lang)}</bdi> · <bdi dir="ltr" className="num">{fmtNum(r.brg, lang, 4)}°</bdi>
          {r.closure !== null && <>{" "}· <span className="mi-k">{t("relClosure")}</span> <bdi dir="ltr" className="num">{fmtNum(r.closure, lang, 4)} m/s</bdi></>}
          {r.aspect !== null && <>{" "}· <span className="mi-k">{t("relAspect")}</span> <bdi dir="ltr" className="num">{fmtNum(r.aspect, lang, 4)}°{r.side ? ` ${r.side}` : ""}</bdi></>}
        </span>
      ))}
      <FlightNumbers plot={plot} object={primaryObj} kind={primaryObj ? kindOf(primaryObj) : ""} t={live.own ?? (useApp.getState().cursor.on ? useApp.getState().cursor.t1 : null)} />
    </div>
  );
}

export function PointerBox({ mouseAt, groundSeen }: { mouseAt: MouseAt; groundSeen: { ground: number; step: number | null } | null }) {
  const t = useT(), lang = useApp((s) => s.lang);
  return (
    <div className="geo-readout g3-readout" role="status">
      <bdi dir="ltr">{fmtCoord(mouseAt.lat, mouseAt.lon, mouseAt.prec)}</bdi>
      {groundSeen && <> · {t("mapReadoutGround")} {isCoarse(groundSeen.step) ? `≈ ${fmtDistance(groundSeen.ground, lang)} (${t("terrainCoarse", { d: stepWords(groundSeen.step, lang) })})` : fmtDistance(groundSeen.ground, lang)}</>}
      {mouseAt.from && <> · {t("mapReadoutFrom", { name: mouseAt.from.name })} {fmtDistance(mouseAt.from.d, lang)} <bdi dir="ltr">{Math.round(mouseAt.from.brg)}°</bdi></>}
      {mouseAt.place && <> · {t("plFrom", { d: fmtDistance(mouseAt.place.d, lang), name: mouseAt.place.name })}</>}
    </div>
  );
}

export function MeasureBox({ points, measured, measureCoarse }: { points: number; measured: { ground: number; straight: number; dh: number } | null; measureCoarse: number | null }) {
  const t = useT(), lang = useApp((s) => s.lang);
  return (
    <div className="g3-measure" dir={lang === "he" ? "rtl" : "ltr"} role="status">
      {!measured ? t(points ? "g3MeasureSecond" : "g3MeasureFirst") : <>
        {t("g3MeasureGround")} <bdi dir="ltr">{fmtDistance(measured.ground, lang)}</bdi> · {t("g3Slant")} <bdi dir="ltr">{fmtDistance(measured.straight, lang)}</bdi>
        {" "}· Δh {measureCoarse !== null && "≈ "}<bdi dir="ltr">{fmtDistance(measured.dh, lang, true)}</bdi>
        {measureCoarse !== null && <> ({t("terrainCoarse", { d: stepWords(measureCoarse, lang) })})</>}</>}
    </div>
  );
}

export function RingTipBox({ ringTip }: { ringTip: RingTip }) {
  const t = useT();
  return (
    <div className="ring-tip" role="tooltip" style={{ left: ringTip.x + 14, top: ringTip.y + 14 }}>
      {ringTip.kind !== "None" && <PairIcon kind={ringTip.kind} />}<b>{ringTip.name}</b><span>{ringTip.aimed ? t("aimTip", { name: ringTip.name, from: ringTip.aimed }) : t(ringTip.kind === "None" ? "relRingTipNone" : `relRingTip_${ringTip.kind}`)}</span></div>
  );
}
