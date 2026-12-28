/* What is said beside the points where the objects would come down: how each was worked out, how far it is from the real landing, and what
   is not in it (comesDown.ts draws them) */
import { fmtNum, useT } from "../../i18n";
import { fmtDistance } from "../../mapObjects";
import { actions, useApp } from "../../store";
import { isCoarse, stepWords } from "../globe3dParts";
import { howSaid, type Shown } from "./comesDown";

export function ComesDownBox({ plotId, shown }: { plotId: string; shown: Shown[] }) {
  const t = useT(), lang = useApp((s) => s.lang), n = (v: number) => fmtNum(v, lang, 3);
  const ground = shown[0]?.e.ground, off = () => actions.updatePlot(plotId, { comesDown: undefined });
  return (
    <div className="globe3d-readout comes-down" dir={lang === "he" ? "rtl" : "ltr"} aria-live="off">
      <b>{t("downTitle")}<button className="comes-down-x" aria-label={t("downOff")} title={t("downOff")} onClick={off}>×</button></b>
      {shown.map(({ o, e, k }) => {
        const { key, glide } = howSaid(e, k), far = k >= 0 ? e.landing?.off[k] ?? null : null;
        return <span key={o.id} data-state={k < 0 ? "unknown" : e.state[k]}>
          <i className="hud-dot" style={{ background: o.color }} /> {shown.length > 1 && <><bdi>{o.name}</bdi>: </>}
          {t(key, glide ? { g: n(glide[0]), r: `\u2066${n(glide[1])}\u00a0-\u2060\u00a0${n(glide[2])}\u2069` } : {})}
          {far !== null && <> · <b className="comes-down-off">{t(e.landing!.kind === "impact" ? "downOffHit" : "downOffLanded", { d: fmtDistance(far, lang) })}</b></>}
        </span>;
      })}
      <details><summary>{t("downHow")}</summary>
      {shown.some(({ e, k }) => k >= 0 && e.area[k]) && <span className="mi-k">{t("downLines")}</span>}
      <span className="mi-k">{t("downNote")}{ground?.by === "first" ? ` ${t("downFirst")}` : isCoarse(ground?.step) ? ` ${t("downCoarse", { d: stepWords(ground!.step!, lang) })}` : ""}</span>
      </details>
    </div>
  );
}
