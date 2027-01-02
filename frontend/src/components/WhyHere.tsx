import { useEffect, useState, type ReactNode } from "react";
import { api, type JumpCandidate, type JumpHere } from "../api";
import { fmtNum, useT } from "../i18n";
import { ltrIn, nameIn } from "../i18n/drawn";
import { Icon } from "../icons";
import { openWhyHere } from "../investigation";
import { alsoSaid, bandSaid, countSaid, factSaid, firstSaid, folded, foldSaid, GROUP_KEY, GROUPS, groupSaid, joinedSaid, movingSaid, nearOnly, nearWhy, noneSaid, reasonSaid, relSaid, togetherSaid, topKey, topLines, whySaid } from "../jumpHere";
import { momentText } from "../moment";
import { analysisTargets, homeFile, inTarget, signalInTarget } from "../recordings";
import { usePlace } from "../shell/PanelFrame";
import { actions, signalName, useApp } from "../store";
import { showPlotsBeside } from "./rail";

/** What changed told which signal it is about: *Why did this jump here?* - one sentence, its jump in one quiet line (or that there is none), at most three
 *  lines worth a look, and the others folded with their counts, by when they moved. No score. The words: jumpHere.ts; the rule: svcore/jump_short.py. */
export default function WhyHere() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const cursor = useApp((s) => s.cursor);
  const q = useApp((s) => s.whatChanged)!;
  const about = q.about!;
  const [r, setR] = useState<JumpHere | null>(null);
  const [err, setErr] = useState("");
  const [rest, setRest] = useState(false);                     // the folded rest is open
  const [opened, setOpened] = useState<number[]>([]);          // the lines whose "more of it" are open
  const place = usePlace();
  const name = signalName(runs, about, false);
  useEffect(() => {
    let gone = false;
    setR(null); setErr(""); setRest(false); setOpened([]);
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
  /** A row of a list: when it moved, and what there is to say of it. */
  const row = (x: JumpCandidate, said: string[], extra?: ReactNode, when = relSaid(t, lang, x)) => (
    <li key={x.id} className="wh-row" data-name={x.name} data-group={x.group} data-said={x.count.said}>
      <button className="linklike wc-name" title={t("occDifferAdd")} onClick={() => actions.addSignalsToOneNewPlot([x.id])}><bdi>{x.name}</bdi></button>
      <span className="wh-rel num">{when}</span>
      {said.filter(Boolean).map((s, i) => <p key={i} className="hint">{s}</p>)}
      {extra}
    </li>);
  const plain = (x: JumpCandidate, why = "") => row(x, [why, alsoSaid(t, lang, x), countSaid(t, x)]);
  const groups = r?.jump ? GROUPS.filter((g) => r[g].length) : [];
  const top = r?.jump ? topLines(r) : [];
  const others = r?.jump ? folded(r) : [];
  const near = r?.jump && nearOnly(r) ? nearWhy(t, lang, r) : null;
  const line = ({ head: x, more }: (typeof top)[number]) => {
    const open = opened.includes(x.line);
    const apart = { ...x, together: x.together.filter((n) => !more.some((m) => m.name === n)) };
    const said = joinedSaid(t, more.length, x.name);
    const why = near ? near.on(x) : whySaid(t, lang, r!, x);
    return row(x, [reasonSaid(t, lang, x), why, alsoSaid(t, lang, x), x.tier === 1 ? "" : countSaid(t, x, !near), togetherSaid(t, apart)],
      more.length > 0 && <div className="wh-joined">
        <button className="linklike wh-more" aria-expanded={open} aria-label={t("whJoinedName", { said, name: nameIn(x.name) })}
          onClick={() => setOpened(open ? opened.filter((n) => n !== x.line) : [...opened, x.line])}>{said}</button>
        {open && <ul className="wh-list">{more.map((y) => plain(y))}</ul>}
      </div>, near ? bandSaid(t, lang, x) : undefined);
  };
  // one jump: what moved before it may be chance (a first sentence that names an event has said it already)
  const only = r?.others && r.others.n < 2 && groups.length > 0 ? [
    r.short?.said === "with" || r.short?.said === "before" ? "" : t("whOnly"),
    r.others.byChance >= 0.1 ? t("whByChance", { p: num(Math.round(100 * r.others.byChance)), s: num(r.looked!.seconds) }) : ""].filter(Boolean).join(" ") : "";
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
          <p className="card-title wh-first">{firstSaid(t, lang, r)}</p>
          <p className="card-meta wh-fact">{factSaid(t, lang, r, name)}</p>
          {r.jump.cameBack && <button className="btn outline sm wh-back" onClick={() => ask(r.jump!.cameBack!)}>{t("whAskThat")}</button>}
          {only && <p className="card-meta wh-only">{only}</p>}
        </div>
        {top.length > 0 && <div className="wh-top">
          <h4 className="eyebrow">{t(topKey(r))}</h4>
          {near?.notes.map((s, i) => <p key={i} className="hint wh-note">{s}</p>)}
          <ul className="wh-list">{top.map(line)}</ul>
        </div>}
        {others.length > 0 && <button className="btn outline sm wh-fold" aria-expanded={rest} onClick={() => setRest(!rest)}>{foldSaid(t, others)}</button>}
        {rest && others.map(({ group, rows }) => {
          const g = groupSaid(t, lang, r, rows);
          return <div key={group} className="wh-group" data-group={group}>
            <h4 className="eyebrow">{t(GROUP_KEY[group])}</h4>
            {g.notes.map((s, i) => <p key={i} className="hint wh-note">{s}</p>)}
            <ul className="wh-list">{rows.map((x) => plain(x, g.why[x.id]))}</ul>
          </div>;
        })}
        {r.made && <div className="wh-made">
          <h4 className="eyebrow" title={t("whMadeHint")}>{t("whMade", { name: nameIn(name) })}</h4>
          <ul className="wh-list">{r.made.inputs.map((x) => (
            <li key={x.id} className="wh-row" data-name={x.name} data-share={x.share ?? ""}><bdi className="wc-name">{x.name}</bdi>
              <span className="wh-rel num">{x.share === null ? t("whShareUnknown") : Math.abs(x.share) < 0.005 ? t("whShareNone") : t("whShare", { p: num(Math.round(1000 * x.share) / 10) })}</span></li>))}</ul>
          {r.made.rest !== null && Math.abs(r.made.rest) >= 0.02 && <p className="hint">{t("whRest", { p: num(Math.round(1000 * r.made.rest) / 10) })}</p>}
        </div>}
        {groups.length > 0 && <p className="hint wh-unseen">{t("whUnseen")}</p>}
        {r.busy.map((x) => <p key={x.id} className="hint wh-busy" data-name={x.name}>{t("whBusy", { name: nameIn(x.name), n: x.n, s: num(x.seconds) })}</p>)}
        {madeOf("recipe") && <p className="hint wh-madefrom">{t("whMadeFrom", { name: nameIn(name), names: madeOf("recipe") })}</p>}
        {madeOf("smoothed") && <p className="hint wh-madefrom">{t("whMadeSmoothed", { name: nameIn(name), names: madeOf("smoothed") })}</p>}
        {movingSaid(t, r) && <p className="hint wh-moving">{movingSaid(t, r)}</p>}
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
