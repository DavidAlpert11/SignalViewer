import { useEffect, useState } from "react";
import { api, type JumpCandidate, type JumpHere } from "../api";
import { fmtNum, useT } from "../i18n";
import { ltrIn, nameIn } from "../i18n/drawn";
import { Icon } from "../icons";
import { openWhyHere } from "../investigation";
import { alsoSaid, countSaid, GROUP_KEY, GROUPS, jumpNotes, jumpSaid, noneSaid, relSaid, togetherSaid, whySaid } from "../jumpHere";
import { momentText } from "../moment";
import { analysisTargets, homeFile, inTarget, signalInTarget } from "../recordings";
import { usePlace } from "../shell/PanelFrame";
import { actions, signalName, useApp } from "../store";
import { showPlotsBeside } from "./rail";

/** What changed told which signal it is about: *Why did this jump here?* - its jump (or that there is none), and the others by when they moved, as far as
 *  the times are known. No score: with one jump there is none to give, and with several the count says it. The words: jumpHere.ts. */
export default function WhyHere() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const cursor = useApp((s) => s.cursor);
  const q = useApp((s) => s.whatChanged)!;
  const about = q.about!;
  const [r, setR] = useState<JumpHere | null>(null);
  const [err, setErr] = useState("");
  const place = usePlace();
  const name = signalName(runs, about, false);
  useEffect(() => {
    let gone = false;
    setR(null); setErr("");
    // the recording the signal is in, whole (a joined one: by the names it gives), and what was made of it
    const targets = analysisTargets(runs);
    const home = homeFile(runs, about) ?? about.slice(0, about.indexOf("/"));
    const rec = targets.find((x) => !x.of && x.runIds.includes(home)) ?? targets.find((x) => x.runIds.includes(home));
    const made = (runs.find((x) => x.format === "derived")?.signals ?? []).map((s) => s.id).filter((id) => !rec || inTarget(runs, rec, id));
    const signal = rec && !about.startsWith("derived/") ? signalInTarget(runs, rec, about) ?? about : about;
    api.jumpHere({ signal, a: q.a, b: q.b, at: q.at, sigs: made, runs: rec ? [rec.id] : [home] })
      .then((x) => { if (!gone) setR(x); })
      .catch((e) => { if (!gone) setErr(String((e as Error).message)); });
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [about, q.a, q.b, q.at]);
  // the moments, as dashed lines on the plots
  useEffect(() => {
    if (r?.jump) useApp.setState({ changeMarks: Object.fromEntries([[about, r.jump.t], ...GROUPS.flatMap((g) => r[g].map((x) => [x.id, x.change.t]))]) });
    return () => useApp.setState({ changeMarks: null });
  }, [r, about]);
  const close = () => useApp.setState({ whatChanged: null, changeMarks: null });
  const ask = (x: { lo: number; hi: number }) => openWhyHere(about, { span: { a: x.lo - (q.b - q.a) / 2, b: x.hi + (q.b - q.a) / 2 } });
  // the stretch can be dragged: the cursors stand on it, and another one is asked about by a press
  const c = cursor.on && cursor.dual && cursor.t1 !== null && cursor.t2 !== null && cursor.t1 !== cursor.t2 ? { a: Math.min(cursor.t1, cursor.t2), b: Math.max(cursor.t1, cursor.t2) } : null;
  const num = (v: number) => ltrIn(fmtNum(v, lang, 3));
  const row = (x: JumpCandidate) => (
    <li key={x.id} className="wh-row" data-name={x.name} data-group={x.group} data-said={x.count.said}>
      <button className="linklike wc-name" title={t("occDifferAdd")} onClick={() => actions.addSignalsToOneNewPlot([x.id])}><bdi>{x.name}</bdi></button>
      <span className="wh-rel num">{relSaid(t, lang, x)}</span>
      {[whySaid(t, lang, r!, x), alsoSaid(t, lang, x), countSaid(t, x), togetherSaid(t, x)].filter(Boolean).map((s, i) => <p key={i} className="hint">{s}</p>)}
    </li>);
  const groups = r?.jump ? GROUPS.filter((g) => r[g].length) : [];
  const madeOf = (how: "recipe" | "smoothed") => (r?.madeFrom ?? []).filter((x) => x.how === how).map((x) => nameIn(x.name)).join(", ");
  return (
    <section className="wc-section wh-section" data-about={about} data-ready={r ? "1" : ""}>
      <div className="wc-head">
        <h3>{t("whTitle", { name: nameIn(name) })}</h3>
        {place === "stage" && <button className="btn outline sm wc-back" title={t("wcBackHint")} onClick={showPlotsBeside}>{t("wcBackToPlots")}</button>}
        <button className="iconbtn wc-close" aria-label={t("close")} onClick={close}><Icon.X /></button>
      </div>
      {c && (c.a !== q.a || c.b !== q.b) && <button className="btn primary sm wh-again" onClick={() => openWhyHere(about, { span: c })}>{t("whStretch", { a: momentText(c.a, lang), b: momentText(c.b, lang) })}</button>}
      {err && <p className="hint err">{err}</p>}
      {!r && !err && <p className="hint">{t("loading")}</p>}
      {r && !r.jump && <div className="card wh-none" data-none={r.none}>
        <p className="card-title">{noneSaid(t, lang, r)}</p>
        {r.nearest !== null && r.nearest !== undefined && <p className="card-meta">{t("whNearest", { t: momentText(r.nearest, lang) })}{" "}
          <button className="btn outline sm wh-nearest" onClick={() => ask({ lo: r.nearest!, hi: r.nearest! })}>{t("whAskThat")}</button></p>}
      </div>}
      {r?.jump && r.looked && <>
        <div className="card wh-jump" data-t={r.jump.t} data-lo={r.jump.lo} data-hi={r.jump.hi}>
          <p className="card-title">{jumpSaid(t, lang, name, r.jump)}</p>
          {jumpNotes(t, lang, r).map((s, i) => <p key={i} className="card-meta">{s}</p>)}
          {r.jump.cameBack && <button className="btn outline sm wh-back" onClick={() => ask(r.jump!.cameBack!)}>{t("whAskThat")}</button>}
          <p className="card-meta">{r.looked.cut ? `${t("whLookedCut", { name: nameIn(name), s: num(r.jump.t - r.looked.begins) })} ` : ""}{t("whLooked", { from: momentText(r.looked.from, lang), s: num(r.looked.seconds), to: momentText(r.looked.to, lang) })}</p>
          {r.others && r.others.n < 2 && groups.length > 0 && <p className="card-meta wh-only">{t("whOnly")}{r.others.byChance >= 0.1 ? ` ${t("whByChance", { p: num(Math.round(100 * r.others.byChance)), s: num(r.looked.seconds) })}` : ""}</p>}
        </div>
        {r.made && <div className="wh-made">
          <h4 className="eyebrow" title={t("whMadeHint")}>{t("whMade", { name: nameIn(name) })}</h4>
          <ul className="wh-list">{r.made.inputs.map((x) => (
            <li key={x.id} className="wh-row" data-name={x.name} data-share={x.share ?? ""}><bdi className="wc-name">{x.name}</bdi>
              <span className="wh-rel num">{x.share === null ? t("whShareUnknown") : Math.abs(x.share) < 0.005 ? t("whShareNone") : t("whShare", { p: num(Math.round(1000 * x.share) / 10) })}</span></li>))}</ul>
          {r.made.rest !== null && Math.abs(r.made.rest) >= 0.02 && <p className="hint">{t("whRest", { p: num(Math.round(1000 * r.made.rest) / 10) })}</p>}
        </div>}
        {groups.map((g) => <div key={g} className="wh-group" data-group={g}>
          <h4 className="eyebrow">{t(GROUP_KEY[g])}</h4>
          <ul className="wh-list">{r[g].map(row)}</ul>
        </div>)}
        {!groups.length && <p className="hint">{t("whNothing")}</p>}
        {groups.length > 0 && <p className="hint wh-unseen">{t("whUnseen")}</p>}
        {r.busy.map((x) => <p key={x.id} className="hint wh-busy" data-name={x.name}>{t("whBusy", { name: nameIn(x.name), n: x.n, s: num(x.seconds) })}</p>)}
        {madeOf("recipe") && <p className="hint wh-madefrom">{t("whMadeFrom", { name: nameIn(name), names: madeOf("recipe") })}</p>}
        {madeOf("smoothed") && <p className="hint wh-madefrom">{t("whMadeSmoothed", { name: nameIn(name), names: madeOf("smoothed") })}</p>}
        {r.still > 0 && <p className="hint wh-still">{r.still === 1 ? t("whStillOne") : t("whStill", { n: r.still })}</p>}
        {r.noData.length > 0 && <p className="hint">{t("whNoData", { names: r.noData.map(nameIn).join(", ") })}</p>}
        {r.others && <div className="wh-others">
          <p className="hint">{r.others.n > 1 ? t("whOthers", { n: r.others.n }) : t("whOthersOne")}{r.others.against ? ` · ${t("whAgainst", { n: r.others.against })}` : ""}</p>
          {r.others.n > 1 && <div className="wh-jumps">{r.others.jumps.slice(0, 40).map((x) => (
            <button key={x.t} className={`btn outline sm${x.asked ? " on" : ""}`} aria-pressed={x.asked} title={t("whAt", { t: momentText(x.t, lang) })} onClick={() => ask(x)}><bdi dir="ltr">{momentText(x.t, lang)}</bdi></button>))}{r.others.n > 40 ? " …" : ""}</div>}
        </div>}
      </>}
    </section>
  );
}
