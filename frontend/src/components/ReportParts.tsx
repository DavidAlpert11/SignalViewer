/* RE2: the Report screen's library of ready-made parts and ready reports (reportReady.ts) - by category, each part
   a click (or a drag) into the text where the cursor is; the reference object and the baseline file guessed and
   changeable; the user's own report templates kept and offered again. */
import { useEffect, useState, type ReactNode } from "react";
import type { ReportScan } from "../api";
import { useApp } from "../store";
import { ltr, useT, type TKey } from "../i18n";
import { prompt } from "./Overlays";
import { sweepForReport } from "../reportDoc";
import { mapKinds } from "../mapProfile";
import { PROFILE_KINDS, deleteMyPart, mapProfile, reportScan, deleteMyReport, myParts, myReports, onMyReports, saveMyPart, type MyPart, partCategories, readyReports, type Choice, type MyReport, type ReadyReport } from "../reportReady";

const chosen: { files: string; choice: Choice } = { files: "", choice: {} };
const remember = (files: string, choice: Choice) => { Object.assign(chosen, { files, choice }); };

export default function ReportParts({ block, ready, selected, own_ }: { block: (s: string) => void; ready: (s: string, id?: string) => void;
  /** the text selected in the editor now ("" when none) - what *Save as my part* keeps */
  selected: () => string;
  /** RP-1: the user's own things (the session's tabs and plots, a value) - between the ready reports and the parts */
  own_?: ReactNode }) {
  const t = useT();
  const lang = useApp((s) => s.ws.report?.lang ?? s.lang);
  const appLang = useApp((s) => s.lang);
  const allConditions = useApp((s) => s.ws.conditions);
  const version = useApp((s) => s.runs.map((r) => r.id + ":" + (r.version ?? "")).join(","));
  const notes = useApp((s) => (s.ws.notes ?? []).length > 0);
  const aboutKey = useApp((s) => JSON.stringify(s.ws.report?.doc?.about ?? null));          // the recordings the report is about: what is offered is theirs
  const [scan, setScan] = useState<ReportScan | null>(null);
  // a flight whose tick was taken off stays off: the library is made anew each time it is shown, its choices hold for the files that are open
  const files = useApp((s) => s.runs.filter((r) => r.format !== "derived").map((r) => r.id).join(","));
  const [choice, choose] = useState<Choice>(() => (chosen.files === files ? chosen.choice : {}));
  const setChoice = (c: Choice) => { remember(files, c); choose(c); };
  const diffTop = useApp((s) => s.diffTop);
  const diffSmall = useApp((s) => s.diffSmall);
  const [mine, setMine] = useState<MyReport[]>(myReports);
  const [own, setOwn] = useState<MyPart[]>(myParts);
  const streamsKey = useApp((s) => JSON.stringify(s.ws.messageStreams ?? []));
  useEffect(() => onMyReports(() => { setMine(myReports()); setOwn(myParts()); }), []);
  // RP-1: what the session holds - [[verdict]], [[process]], [[investigation]] are offered only then
  const session = useApp((s) => JSON.stringify({ verdict: !!s.ws.report?.verdict, process: s.journal.length > 0,
    investigation: (s.ws.notes ?? []).some((n) => n.status) || (s.ws.conditions ?? []).length > 0 || s.journal.length > 0 }));
  useEffect(() => {
    let gone = false;
    reportScan().then((r) => { if (!gone) setScan(r); }).catch(() => { if (!gone) setScan(null); });
    return () => { gone = true; };
  }, [version, streamsKey, aboutKey]);
  // TM0: the ready reports and their texts come from the server (one builder with the command line)
  const [readyList, setReady] = useState<ReadyReport[]>([]);
  // TM4: the kinds the map's objects were set to choose the ready report's profile
  const kindsKey = useApp((s) => JSON.stringify(mapKinds(s.ws.tabs)));
  const readyChoice: Choice = { ...choice, top: choice.top ?? diffTop, small: choice.small ?? diffSmall, sweeps: sweepForReport()?.names() ?? [],
    profile: choice.profile ?? mapProfile(JSON.parse(kindsKey) as string[]) };
  const readyKey = JSON.stringify([readyChoice, lang, notes]);
  useEffect(() => {
    if (!scan) return;
    let gone = false;
    readyReports(scan, lang, JSON.parse(readyKey)[0] as Choice, notes).then((r) => { if (!gone) setReady(r); }).catch(() => { if (!gone) setReady([]); });
    return () => { gone = true; };
  }, [scan, readyKey]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!scan) return null;
  const item = (label: string, insert: string, title?: string, run?: () => void) => (
    <button key={label + insert} className="rd-lib-item" title={title ?? insert} draggable
      onDragStart={(e) => { e.dataTransfer.setData("application/x-sv-report", insert); e.dataTransfer.setData("text/plain", insert); }}
      onClick={run ?? (() => block(insert))}>{label}</button>
  );
  const savePart = async () => {
    const sel = selected().trim();
    if (!sel) { useApp.getState().toast({ kind: "error", text: t("rpMyPartNoSel") }); return; }
    const name = await prompt(t("rpMyPartSave"), t("rpMyPartAsk"), sel.split("\n")[0].replace(/^#+\s*/, "").slice(0, 40));
    if (!name?.trim()) return;
    setOwn(saveMyPart(name.trim(), sel));
    useApp.getState().toast({ kind: "info", text: t("rpMyPartSaved", { name: name.trim() }) });
  };
  // TR18: the differences' top N and tolerance - Settings' defaults, changed here for this report
  const conditions = (allConditions ?? []).filter((c) => !c.combine);
  const top = choice.top ?? diffTop, small = choice.small ?? diffSmall;
  const fromSweeps = useApp.getState().reportFrom === "sweeps";
  const cats = partCategories(scan, lang, { ...choice, profile: readyChoice.profile, top, small, sweep: sweepForReport()?.name() || null, conditions,
    session: JSON.parse(session) as Choice["session"] });
  const absent = cats.filter((c) => c.empty);
  const kindName = (k: string) => (k === "generic" ? t("rpProfileGeneric") : t(`obj_${k}` as TKey));
  return (
    <div className="rd-parts">
      <h3 className="eyebrow">{t("rpReady")}</h3>
      {/* review D-8: in a report of the other language the parts below are in its words, by design - said, so it does
          not look untranslated */}
      {lang !== appLang && <p className="hint rd-lang-hint">{t("rpLangHint", { lang: lang === "he" ? "עברית" : "English" })}</p>}
      <div className="rd-lib-tab rd-ready">
        {readyList.map((r) => item(r.label, r.text, r.hint, () => ready(r.text, r.id)))}
        {mine.map((m) => (
          <span key={m.name} className="rd-mine">
            {item("★ " + m.name, m.text, t("rpMineHint"), () => ready(m.text))}
            <button className="iconbtn rd-mine-del" title={t("rpMineDelete")} aria-label={t("rpMineDelete")} onClick={() => setMine(deleteMyReport(m.name))}>×</button>
          </span>
        ))}
        {(scan.chain ?? []).length >= 2 && (
          <fieldset className="rd-flights" title={t("rpFlightsPickHint")}>
            <legend className="hint">{t("rpFlightsPick").replace(/\*/g, "")}</legend>
            {(scan.chain ?? []).map((f) => {
              const on = !choice.flights || choice.flights.includes(f);
              return (
                <label key={f}><input type="checkbox" checked={on} data-flight={f}
                  onChange={() => {
                    const cur = choice.flights ?? scan.chain ?? [];
                    const next = on ? cur.filter((x) => x !== f) : [...cur, f];
                    if (next.length) setChoice({ ...choice, flights: next.length === (scan.chain ?? []).length ? undefined : next });
                  }} /> {f}</label>
              );
            })}
          </fieldset>
        )}
      </div>
      {own_}
      <h3 className="eyebrow">{t("rpParts")}</h3>
      {/* RP-1: a category with nothing found is not a closed fold saying "0 pairs found" - one line names them all */}
      {/* opened from Sweeps: its parts first */}
      {[...cats].sort((a, b) => (fromSweeps ? Number(b.id === "sweep") - Number(a.id === "sweep") : 0)).filter((c) => !c.empty).map((c) => (
        <details key={c.id} className={`rd-cat rd-cat-${c.id}`} open>
          <summary><b>{c.title}</b>{c.found && <span className="hint"> · {c.found}</span>}</summary>
          {c.id === "summary" && (
            <label className="afield rd-choice rd-judge" title={t("rpJudgeHint")}><span>{t("rpJudgeAs")}</span>
              <select value={readyChoice.profile ?? ""} onChange={(e) => setChoice({ ...choice, profile: e.target.value })}>
                <option value="">{scan.profile ? t("rpJudgeGuess", { k: kindName(scan.profile) }) : t("rpJudgeNone")}</option>
                {PROFILE_KINDS.map((k) => <option key={k} value={k}>{kindName(k)}{k === scan.profile ? ` - ${t("rpGuessed")}` : ""}</option>)}
              </select></label>
          )}
          {c.id === "navigation" && scan.objects.length >= 2 && (
            <label className="afield rd-choice"><span>{t("rpReference")}</span>
              <select value={choice.reference ?? scan.reference ?? ""} onChange={(e) => setChoice({ ...choice, reference: e.target.value })}>
                {scan.objects.map((o) => <option key={o.name} value={o.name}>{o.name} ({o.cls}){o.name === scan.reference ? ` - ${t("rpGuessed")}` : ""}</option>)}
              </select></label>
          )}
          {c.id === "compare" && scan.files.length >= 2 && (
            <label className="afield rd-choice"><span>{t("rpBaseline")}</span>
              <select value={choice.base ?? scan.base ?? scan.files[0].name} onChange={(e) => setChoice({ ...choice, base: e.target.value })}>
                {scan.files.map((f) => <option key={f.id} value={f.name}>{ltr(f.name, lang)}{f.name === scan.base ? ` - ${t("rpGuessed")}` : ""}</option>)}
              </select></label>
          )}
          {c.id === "compare" && scan.files.length >= 2 && (
            <div className="rd-diff-opts">
              <label className="afield rd-choice rd-diff-top" title={t("rpDiffTopHint")}><span>{t("rpDiffTopN")}</span>
                <input type="number" min={1} max={100} step={1} value={top}
                  onChange={(e) => { const v = Number(e.target.value); if (Number.isInteger(v) && v >= 1 && v <= 100) setChoice({ ...choice, top: v }); }} /></label>
              <label className="afield rd-choice rd-diff-small" title={t("rpDiffSmallHint")}><span>{t("rpDiffSmall")}</span>
                <input type="number" min={0.1} max={100} step={0.5} value={small}
                  onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v) && v > 0 && v <= 100) setChoice({ ...choice, small: v }); }} /></label>
            </div>
          )}
          <div className="rd-lib-tab">{c.parts.map((p) => item(p.label, p.insert, p.title))}</div>
        </details>
      ))}
      <details className="rd-cat rd-cat-mine" open>
        <summary><b>{t("rpMyParts")}</b>{own.length > 0 && <span className="hint"> · {own.length}</span>}</summary>
        {own.length === 0 && <p className="hint" title={t("rpMyPartsEmpty")}>{t("rpMyPartsEmptyShort")}</p>}
        <div className="rd-lib-tab">
          {own.map((m) => (
            <span key={m.name} className="rd-mine">
              {item(m.name, m.text, m.text.slice(0, 300))}
              <button className="iconbtn rd-mine-del" title={t("rpMineDelete")} aria-label={t("rpMineDelete")} onClick={() => setOwn(deleteMyPart(m.name))}>×</button>
            </span>
          ))}
          <button className="btn outline rd-save-part" onMouseDown={(e) => e.preventDefault()} onClick={savePart}>{t("rpMyPartSave")}</button>
        </div>
      </details>
      {absent.length > 0 && (
        <p className="hint rd-absent" title={[t("rpNotHereHint"), ...absent.map((c) => `${c.title}: ${c.empty}`)].join("\n")}>
          {t("rpNotHere", { list: absent.map((c) => c.title).join(", ") })}</p>
      )}
    </div>
  );
}
