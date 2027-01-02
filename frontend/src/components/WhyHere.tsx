import { useEffect, useRef, useState } from "react";
import { api, type JumpCandidate, type JumpHere } from "../api";
import { fmtNum, useT } from "../i18n";
import { ltrIn, nameIn } from "../i18n/drawn";
import { Icon } from "../icons";
import { openWhyHere } from "../investigation";
import { alsoSaid, bandSaid, countSaid, factSaid, firstSaid, folded, foldSaid, groupKey, GROUPS, groupSaid, joinedSaid, jumpBefore, lineSaid, lookedSaid, movingSaid, nearBeside, nearOnly, nearWhy, noneSaid, relSaid, stillSaid, togetherSaid, topKey, topLines, whySaid } from "../jumpHere";
import { momentText } from "../moment";
import { analysisTargets, homeFile, inTarget, signalInTarget } from "../recordings";
import type { SpreadRow } from "../spread";
import { actions, signalName, useApp } from "../store";
import MomentInput from "./MomentInput";
import { useEscape } from "./Overlays";
import Spread from "./Spread";

/** *Why did this jump here?*, in the plots' place: one sentence, then the picture (Spread.tsx) - the signal asked about and at most three lines worth a look, in the order of time,
 *  each with the band in which it began - and the others folded with their counts. No score, and no order of one jump. Leaving it (a press, Esc) leaves the plots as they
 *  were. The words: jumpHere.ts; the rule: svcore/jump_short.py. */
export default function WhyHere() {
  const q = useApp((s) => s.why);
  const runs = useApp((s) => s.runs);
  const open = !!q && runs.some((x) => x.signals.some((s) => s.id === q.about));
  useEffect(() => { if (q && !open) useApp.setState({ why: null }); }, [q, open]);            // (its recording was closed)
  return q && open ? <Answer q={q} /> : null;
}

const close = () => useApp.setState({ why: null });

function Answer({ q }: { q: { about: string; a: number; b: number; at?: number } }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const about = q.about;
  const [r, setR] = useState<JumpHere | null>(null);
  const [err, setErr] = useState("");
  const [rest, setRest] = useState(false);                     // the folded rest is open
  const page = useRef<HTMLElement>(null);
  const name = signalName(runs, about, false);
  useEscape(close);
  useEffect(() => {
    const was = document.activeElement as HTMLElement | null;
    page.current?.focus({ preventScroll: true });
    return () => { if (was?.isConnected && was !== document.body) was.focus({ preventScroll: true }); };
  }, []);
  useEffect(() => {
    let gone = false;
    setR(null); setErr(""); setRest(false);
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
  const ask = (x: { lo: number; hi: number }) => openWhyHere(about, { span: { a: x.lo - (q.b - q.a) / 2, b: x.hi + (q.b - q.a) / 2 } });
  const toPlot = (id: string) => { close(); actions.addSignalsToOneNewPlot([id]); };
  const num = (v: number) => ltrIn(fmtNum(v, lang, 3));
  /** A row of a list: when it moved, and what there is to say of it. */
  const plain = (x: JumpCandidate, why = "") => (
    <li key={x.id} className="wh-row" data-name={x.name} data-group={x.group} data-said={x.count.said}>
      <button className="linklike wc-name" title={t("occDifferAdd")} onClick={() => toPlot(x.id)}><bdi>{x.name}</bdi></button>
      <span className="wh-rel num">{relSaid(t, lang, x)}</span>
      {[why, alsoSaid(t, lang, x), countSaid(t, x)].filter(Boolean).map((s, i) => <p key={i} className="hint">{s}</p>)}
    </li>);
  const groups = r?.jump ? GROUPS.filter((g) => r[g].length) : [];
  const top = r?.jump ? topLines(r) : [];
  const others = r?.jump ? folded(r) : [];
  const near = r?.jump && nearOnly(r) ? nearWhy(t, lang, r) : null;
  /** What is said beside a row of the picture: where it was seen, one line under it, and the rest of it once it is opened. */
  const said = ({ of: x, more }: SpreadRow) => {
    if (!x) {
      const was = jumpBefore(t, lang, r!), back = r!.jump!.cameBack;
      return { bold: t("spHere"), line: "", rest: was.length > 0 && <>{was.map((s, i) => <p key={i}>{s}</p>)}
        {back && <button className="btn outline sm wh-back" onClick={() => ask(back)}>{t("whAskThat")}</button>}</> };
    }
    const apart = { ...x, together: x.together.filter((n) => !more.some((m) => m.name === n)) };
    const { line, rest } = lineSaid(t, lang, x, !near);
    const all = [...rest, near ? near.on(x) : whySaid(t, lang, r!, x), alsoSaid(t, lang, x), togetherSaid(t, apart, top.map((l) => l.head.name)), nearBeside(t, r!, apart)].filter(Boolean);
    return { bold: near ? bandSaid(t, lang, x) : relSaid(t, lang, x), line, rest: (all.length > 0 || more.length > 0) && <>
      {all.map((s, i) => <p key={i}>{s}</p>)}
      {more.length > 0 && <div className="wh-joined"><p>{joinedSaid(t, more.length, x.name)}</p><ul className="wh-list">{more.map((y) => plain(y))}</ul></div>}</> };
  };
  // one jump: what was seen before it may be chance (a first sentence that names an event has said it already)
  const single = !!r?.others && r.others.n < 2 && groups.length > 0;
  const only = single && r.short?.said !== "with" && r.short?.said !== "before" ? t("whOnly") : "";
  const rare = single && r.others!.byChance >= 0.1 ? t("whByChance", { p: num(Math.round(100 * r.others!.byChance)), s: num(r.looked!.seconds) }) : "";
  const madeOf = (how: "recipe" | "smoothed") => (r?.madeFrom ?? []).filter((x) => x.how === how).map((x) => nameIn(x.name)).join(", ");
  return (
    <section className="page why" ref={page} tabIndex={-1} aria-label={t("whTitle", { name: nameIn(name) })}>
      <div className="page-head">
        <h2 className="page-title"><Icon.Search aria-hidden="true" />{t("whTitle", { name: nameIn(name) })}</h2>
        <span className="spacer" />
        <button className="btn outline sm wh-leave" title="Esc" onClick={close}>{t("spBack")}</button>
      </div>
      <div className="page-main wh-section" data-about={about} data-ready={r ? "1" : ""}>
        {err && <p className="hint err">{err}</p>}
        {!r && !err && <p className="hint" role="status">{t("loading")}</p>}
        {r && !r.jump && <div className="wh-none" data-none={r.none}>
          <p className="wh-first">{noneSaid(t, lang, r)}</p>
          {r.nearest !== null && r.nearest !== undefined && <p className="wh-fact">{t("whNearest", { t: momentText(r.nearest, lang) })}{" "}
            <button className="btn outline sm wh-nearest" onClick={() => ask({ lo: r.nearest!, hi: r.nearest! })}>{t("whAskThat")}</button></p>}
        </div>}
        {r?.jump && r.looked && <div className="wh-jump" data-t={r.jump.t} data-lo={r.jump.lo} data-hi={r.jump.hi}>
          <p className="wh-first">{firstSaid(t, lang, r)}</p>
          <p className="wh-fact">{factSaid(t, lang, r, name, runs.flatMap((x) => x.signals).find((x) => x.id === r.about.id)?.labels)}</p>
        </div>}
        {r && <div className="wh-top">
          {top.length > 0 && <h3 className="eyebrow">{t(topKey(r))}</h3>}
          {near?.notes.map((s, i) => <p key={i} className="hint wh-note">{s}</p>)}
          <Spread r={r} said={said} onName={toPlot} />
        </div>}
        {r?.jump && r.looked && <>
          {groups.length > 0 && <p className="hint wh-unseen">{[t("whUnseen"), only].filter(Boolean).join(" ")}</p>}
          {r.made && <div className="wh-made">
            <h3 className="eyebrow" title={t("whMadeHint")}>{t("whMade", { name: nameIn(name) })}</h3>
            <ul className="wh-list">{r.made.inputs.map((x) => (
              <li key={x.id} className="wh-row" data-name={x.name} data-share={x.share ?? ""}><bdi className="wc-name">{x.name}</bdi>
                <span className="wh-rel num">{x.share === null ? t("whShareUnknown") : Math.abs(x.share) < 0.005 ? t("whShareNone") : t("whShare", { p: num(Math.round(1000 * x.share) / 10) })}</span></li>))}</ul>
            {r.made.rest !== null && Math.abs(r.made.rest) >= 0.02 && <p className="hint">{t("whRest", { p: num(Math.round(1000 * r.made.rest) / 10) })}</p>}
          </div>}
          <button className="btn outline sm wh-fold" aria-expanded={rest} onClick={() => setRest(!rest)}>{foldSaid(t, others, r)}</button>
          {rest && <div className="wh-rest">
            {others.map(({ group, rows }) => {
              const g = groupSaid(t, lang, r, rows);
              return <div key={group} className="wh-group" data-group={group}>
                <h3 className="eyebrow">{t(groupKey(group, rows))}</h3>
                {g.notes.map((s, i) => <p key={i} className="hint wh-note">{s}</p>)}
                <ul className="wh-list">{rows.map((x) => plain(x, g.why[x.id]))}</ul>
              </div>;
            })}
            <p className="hint wh-looked">{[lookedSaid(t, lang, r, name), rare].filter(Boolean).join(" ")}</p>
            {r.busy.map((x) => <p key={x.id} className="hint wh-busy" data-name={x.name}>{t("whBusy", { name: nameIn(x.name), n: x.n, s: num(x.seconds) })}</p>)}
            {madeOf("recipe") && <p className="hint wh-madefrom">{t("whMadeFrom", { name: nameIn(name), names: madeOf("recipe") })}</p>}
            {madeOf("smoothed") && <p className="hint wh-madefrom">{t("whMadeSmoothed", { name: nameIn(name), names: madeOf("smoothed") })}</p>}
            {movingSaid(t, r) && <p className="hint wh-moving">{movingSaid(t, r)}</p>}
            {r.still > 0 && <p className="hint wh-still">{stillSaid(t, r)}</p>}
            {r.noData.length > 0 && <p className="hint">{t("whNoData", { names: r.noData.map(nameIn).join(", ") })}</p>}
          </div>}
          {r.others && <div className="wh-others">
            <p className="hint">{r.others.n > 1 ? t("whOthers", { n: r.others.n }) : t("whOthersOne")}{r.others.against ? ` · ${t("whAgainst", { n: r.others.against })}` : ""}</p>
            {r.others.n > 1 && <div className="wh-jumps">{r.others.jumps.slice(0, 40).map((x) => (
              <button key={x.t} className={`btn outline sm${x.asked ? " on" : ""}`} aria-pressed={x.asked} title={t("whAt", { t: momentText(x.t, lang) })} onClick={() => ask(x)}><bdi dir="ltr">{momentText(x.t, lang)}</bdi></button>))}{r.others.n > 40 ? " …" : ""}</div>}
          </div>}
        </>}
        {(r || err) && <Another key={`${q.a} ${q.b}`} a={q.a} b={q.b} ask={(a, b) => openWhyHere(about, { span: { a, b } })} />}
      </div>
    </section>
  );
}

/** Another stretch of the same signal: from, to - in the app's own field for a moment, which reads a clock's time too. */
function Another({ a, b, ask }: { a: number; b: number; ask: (a: number, b: number) => void }) {
  const t = useT();
  const now = useRef({ a, b });                                // (a field gives its value as it is left: at the press itself)
  const [at, setAt] = useState({ a, b });
  const [same, setSame] = useState(false);
  const stood = useRef("");
  const put = (q: Partial<{ a: number; b: number }>) => { now.current = { ...now.current, ...q }; setAt(now.current); setSame(false); };
  return <form className="wh-another" onSubmit={(e) => { e.preventDefault(); const { a: x, b: y } = now.current; if (x === y) setSame(true); else ask(Math.min(x, y), Math.max(x, y)); }}
    // Esc in a field gives back what stood in it; only then does it leave the picture
    onFocus={(e) => { if (e.target instanceof HTMLInputElement) stood.current = e.target.value; }}
    onKeyDown={(e) => { if (e.key === "Escape" && e.target instanceof HTMLInputElement && e.target.value !== stood.current) e.stopPropagation(); }}>
    <span>{t("spAnother")}</span>
    <label>{t("spFrom")} <MomentInput label={t("spFrom")} value={at.a} onCommit={(v) => { if (v !== null) put({ a: v }); }} /></label>
    <label>{t("spTo")} <MomentInput label={t("spTo")} value={at.b} onCommit={(v) => { if (v !== null) put({ b: v }); }} /></label>
    <button className="btn outline sm wh-again">{t("spAsk")}</button>
    {same && <span role="alert">{t("spSame")}</span>}
  </form>;
}
