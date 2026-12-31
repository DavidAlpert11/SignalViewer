import { useState } from "react";
import { fmtNum, useT, type TKey } from "../i18n";
import { fileLabel, signalName, useApp } from "../store";
import { closeWhereElse, keepAsCheck, lookFor, LOOSEST_R, setStrictness, shownPlaces, stepPlace, STRICTEST_R, tally } from "../whereElse";

const WHY = ["state", "made", "flat", "short", "gaps"];

/** The answer to "Where else does it look like this?": one line over the plots, not a dialog (whereElse.ts). */
export default function WhereElseBar() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const w = useApp((s) => s.whereElse);
  const runs = useApp((s) => s.runs);
  const [keep, setKeep] = useState<{ name: string; none: boolean; n: number } | null>(null);
  if (!w) return null;
  const close = <button className="iconbtn sm we-close" onClick={() => { setKeep(null); closeWhereElse(); }} title={t("close")} aria-label={t("close")}>×</button>;
  const bar = (body: React.ReactNode) => <div className="we-bar" role="region" aria-label={t("weAsk")}>{body}{close}</div>;
  if (w.choose) return bar(<>
    <span>{t("weWhich")}</span>
    {w.choose.map((id) => <button key={id} className="btn sm we-line" dir="ltr" onClick={() => void lookFor(id)}>{signalName(runs, id, runs.length > 1)}</button>)}
  </>);
  if (w.code) return bar(<span className="we-why" dir="auto">{WHY.includes(w.code) ? t(`weNo_${w.code}` as TKey) : w.code}</span>);
  if (!w.places) return bar(<span className="hint" role="status">{t("weLooking")}</span>);
  const shown = shownPlaces(w);
  const { others, files, perFile, upside } = tally(w);
  const listed = shown.length - 1;
  const here = shown[w.at];
  const n = fmtNum(others, lang);
  const head = !others ? t("weNone") : others > listed ? t("weCapped", { k: fmtNum(listed, lang), n })
    : t(others === 1 ? (files > 1 ? "weOneFiles" : "weOne") : files > 1 ? "weManyFiles" : "weMany", { n, f: files });
  const sug = `${w.sig!.slice(w.sig!.indexOf("/") + 1)} ${t("weLike")}`;
  const missed = (w.missed ?? []).reduce((sum, m) => sum + m.s, 0);
  return bar(<>
    <b className="we-count" role="status">{head}</b>
    {listed > 0 && <span className="we-step">
      <button className="iconbtn sm we-prev" onClick={() => stepPlace(-1)} title={`${t("wePrev")} [`} aria-label={t("wePrev")}>‹</button>
      <span className="we-at">{here?.self ? t("weThis") : t("weAt", { k: w.at + 1, n: shown.length })}
        {!here?.self && (here?.x ?? 1) >= 1.5 && <> · {t("weBigger", { x: fmtNum(Number(here!.x!.toPrecision(2)), lang) })}</>}
        {here && runs.length > 1 && <> · <bdi dir="ltr">{fileLabel(runs, here.rid)}</bdi></>}</span>
      <button className="iconbtn sm we-next" onClick={() => stepPlace(1)} title={`${t("weNext")} ]`} aria-label={t("weNext")}>›</button>
    </span>}
    <label className="we-slider">{t("weLooser")}
      <input type="range" min={LOOSEST_R} max={STRICTEST_R} step={0.01} value={w.r} aria-label={t("weHow")} onChange={(e) => setStrictness(Number(e.target.value))} />
      {t("weStricter")}</label>
    {!keep && <button className="btn sm we-keep" onClick={() => setKeep({ name: sug, none: true, n: perFile })}>{t("weKeep")}</button>}
    {keep && <form className="we-form" onSubmit={(e) => { e.preventDefault(); void keepAsCheck(keep.name, keep.none ? 0 : keep.n).then((ok) => { if (ok) setKeep(null); }); }}>
      <input className="we-name" autoFocus value={keep.name} aria-label={t("weName")} dir="auto" onChange={(e) => setKeep({ ...keep, name: e.target.value })} />
      <label><input type="radio" checked={keep.none} onChange={() => setKeep({ ...keep, none: true })} />{t("weAllowNone")}</label>
      <label><input type="radio" checked={!keep.none} onChange={() => setKeep({ ...keep, none: false })} />{t("weAllowMost")}
        <input type="number" className="we-n" min={0} step={1} value={keep.n} aria-label={t("weAllowMost")}
          onChange={(e) => setKeep({ ...keep, none: false, n: Math.max(0, Math.round(Number(e.target.value))) })} />{t("weEach")}</label>
      <button type="submit" className="btn sm primary we-save">{t("weSave")}</button>
      <button type="button" className="linklike" onClick={() => setKeep(null)}>{t("cancel")}</button>
    </form>}
    {upside > 0 && <span className="hint we-upside">{t("weUpside", { m: fmtNum(upside, lang) })}</span>}
    {missed > 0 && <span className="hint we-missed">{t("weMissed", { s: fmtNum(Number(missed.toPrecision(3)), lang) })}</span>}
    {!!w.skipped?.length && <span className="hint we-skipped">{t("weSkipped")} {w.skipped.map((s, i) => <span key={s.rid}>{i > 0 && ", "}<bdi dir="ltr">{fileLabel(runs, s.rid)}</bdi> ({t(`weSkip_${s.code}` as TKey)})</span>)}</span>}
  </>);
}
