/* IV6: the investigation's cases - the Investigate panel's list (in place of *Asked before*), and the line at the top of
   an answer that says which case it is and how it differs from what the case kept. A case's row: its status (a
   dropdown), its name (a click opens it again: it runs on the data as it is now), what it looked at and its first
   signal; the case open (or unfolded) shows the files it read (or which are not open, with *Which recordings?*), the
   difference from its snapshot, and the user's name, notes and conclusion. Every change of a case is one Undo step
   (cases.ts). */
import { joined, marked } from "../i18n/drawn";
import { useEffect, useState } from "react";
import { dictionaries, fmtNum, useT, type Lang, type TKey } from "../i18n";
import { Icon } from "../icons";
import { useApp, type Case, type CaseEvent, type CaseStatus, type MenuItem } from "../store";
import { kindOf } from "../investigationKinds";
import { fmtSec } from "../partedStory";
import { cancelCheck, checkAllCases, deleteCase, editCase, keepAnswer, missingFiles, openCase, reportItems, runCaseOn, saveTemplate,
  showCaseInPlots, templatesMenu, type CaseCheck, type CaseDiff } from "../cases";
import { openMenu } from "./Overlays";

type T = ReturnType<typeof useT>;
const STATUSES: CaseStatus[] = ["open", "explained", "unknown"];
const dateOf = (at: number, lang: Lang) => new Date(at).toLocaleString(lang === "he" ? "he-IL" : "en-US", { dateStyle: "short", timeStyle: "short" });
const iso = (s: string) => marked`\u2068${s}\u2069`;

/** The difference from the snapshot, part by part (cases.ts CaseDiff) - each one a sentence. */
function diffLines(t: T, lang: Lang, d: CaseDiff): string[] {
  const n = (v: number) => fmtSec(v, lang, 6);          // moments (U1: an epoch clock keeps its hundredths)
  return [
    ...(d.first ? [d.first.now ? t("csDiffFirst", { now: iso(d.first.now), was: iso(d.first.was) }) : t("csDiffFirstNone", { was: iso(d.first.was) })] : []),
    ...(d.order ? [t("csDiffOrder", { a: iso(d.order[0]), b: iso(d.order[1]) })] : []),
    ...d.moved.map((m) => t("csDiffMoved", { name: iso(m.name), now: n(m.now), was: n(m.was), u: m.u ? t("csDiffU", { u: fmtNum(m.u, lang, 3) }) : "" })),
    ...(d.gone.length ? [t("csDiffGone", { list: joined(d.gone.map(iso), ", ") })] : []),
    ...(d.added.length ? [t("csDiffAdded", { list: joined(d.added.map(iso), ", ") })] : []),
    ...(d.n ? [t("csDiffN", { now: d.n.now, was: d.n.was })] : []),
    ...(d.event ? [t("csDiffEvent", { now: eventWords(t, lang, d.event.now), was: eventWords(t, lang, d.event.was) })] : []),
    ...(d.kinds ? [t("csDiffKinds", { now: d.kinds.now.map((k) => kindWord(t, k)).join(" → "), was: d.kinds.was.map((k) => kindWord(t, k)).join(" → ") })] : []),
  ];
}
/** an account's kind in words (a kind this version does not know: its name) */
const kindWord = (t: T, k: string) => { const key = `csEv_${k}`; return key in dictionaries.en ? t(key as TKey) : k; };
const eventWords = (t: T, lang: Lang, e: CaseEvent | null) => (e ? t("csEvent", { kind: kindWord(t, e.kind),
  signals: joined(e.signals.slice(0, 3).map(iso), ", ") + (e.signals.length > 3 ? " …" : ""), t: fmtSec(e.t, lang, 6) }) : t("csNoEvent"));

/** How an answer differs from what its case kept, and *Keep this answer*. */
function DiffBlock({ id, check }: { id: string; check: CaseCheck }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  if (check.error) return <p className="hint warn cs-failed"><bdi>{check.error}</bdi></p>;
  if (!check.diff) return null;
  const c = (useApp.getState().ws.cases ?? []).find((x) => x.id === id);
  return <div className="card warn differs cs-diffbox">
    <p className="card-title cs-diff-head">{t("csDiffHead", { date: dateOf(c?.snapshot?.at ?? c?.at ?? 0, lang) })}</p>
    <ul className="cs-diff">{diffLines(t, lang, check.diff).map((x, i) => <li key={i}><bdi>{x}</bdi></li>)}</ul>
    <button className="btn outline sm cs-keep" title={t("csKeepHint")} onClick={() => keepAnswer(id)}>{t("csKeep")}</button>
  </div>;
}

/** At the top of an answer: the case it is, and - when it was asked again - whether it is still the answer kept. */
export function CaseNotice() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const id = useApp((s) => s.caseOpen);
  const c = useApp((s) => (s.ws.cases ?? []).find((x) => x.id === id));
  const check = useApp((s) => (id ? s.caseDiff[id] : undefined));
  if (!c) return null;
  const when = dateOf(c.snapshot?.at ?? c.at, lang);
  return (
    <div className="cs-notice" data-case={c.id} data-differs={check ? (check.diff ? "1" : "0") : ""}>
      <p className="cs-notice-name"><bdi>{t("csNotice", { name: c.name })}</bdi>
        {check && !check.diff && !check.error && <span className="cs-same"> · {t("csSame", { date: when })}</span>}</p>
      {check && <DiffBlock id={c.id} check={check} />}
    </div>
  );
}

/** The list of cases (newest first), with *My investigations* - the cases kept as templates. */
export default function CaseList() {
  const t = useT();
  const cases = useApp((s) => s.ws.cases) ?? [];
  const open = useApp((s) => s.caseOpen);
  const checking = useApp((s) => s.caseChecking);
  const [unfolded, setUnfolded] = useState<string[]>([]);
  const [only, setOnly] = useState<CaseStatus | "">("");
  const shown = [...cases].reverse().filter((c) => !only || (c.status ?? "open") === only);
  // a case opened (from the journal, Ctrl+K, or by asking) comes into sight
  useEffect(() => {
    if (open) document.querySelector(`.cs-row[data-id="${CSS.escape(open)}"]`)?.scrollIntoView({ block: "nearest" });
  }, [open]);
  return (
    <section className="cs-list" aria-label={t("csList")}>
      <div className="cond-head">
        <h3 className="eyebrow">{t("csList")}</h3>
        <button className="btn outline sm cs-mine caret" title={t("csMineHint")}
          onClick={(e) => { const x = e.clientX, y = e.clientY; e.stopPropagation();
            void templatesMenu().then((items) => useApp.setState({ menu: { x, y, items } })); }}>{t("csMine")}</button>
      </div>
      {cases.length > 0 && (
        <div className="cs-tools">
          {checking
            ? <span className="cs-checking" role="status">{t("csChecking", checking)}{" "}
                <button className="linklike cs-check-stop" onClick={cancelCheck}>{t("csCheckCancel")}</button></span>
            : <button className="btn outline sm cs-check" title={t("csCheckHint")} onClick={() => { void checkAllCases(); }}>{t("csCheck")}</button>}
          {cases.length > 1 && (
            <span className="seg cs-filter" role="radiogroup" aria-label={t("csStatus")}>
              {(["", ...STATUSES] as const).map((x) => (
                <button key={x || "all"} role="radio" aria-checked={only === x} className={only === x ? "on" : ""} data-status={x || "all"}
                  onClick={() => setOnly(x)}>{x ? t(`cs_${x}` as TKey) : t("csFilterAll")}</button>))}
            </span>
          )}
        </div>
      )}
      {!cases.length && <p className="empty-state cs-empty">{t("csEmpty")}</p>}
      <ul className="cs-rows">
        {shown.map((c) => (
          <CaseRow key={c.id} c={c} open={c.id === open} unfolded={c.id === open || unfolded.includes(c.id)}
            toggle={() => setUnfolded((u) => (u.includes(c.id) ? u.filter((x) => x !== c.id) : [...u, c.id]))} />
        ))}
      </ul>
    </section>
  );
}

function CaseRow({ c, open, unfolded, toggle }: { c: Case; open: boolean; unfolded: boolean; toggle: () => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const kind = kindOf(c.kind);
  const missing = missingFiles(c, runs);
  const first = c.snapshot?.top[0];
  // those that cannot be ordered are said together, as the answer says them (a snapshot from before has only the list)
  const tie = (c.snapshot?.detail as { first?: { signals: string[]; t0: number; t1: number } } | undefined)?.first;
  const check = useApp((s) => s.caseDiff[c.id]);
  const mark = missing.length ? "gone" : check ? (check.error ? "failed" : check.diff ? "differs" : "same") : "";
  const menu = (e: React.MouseEvent) => {
    e.stopPropagation();
    const items: MenuItem[] = [
      { label: t("csShow"), run: () => showCaseInPlots(c.id), disabled: !kind },
      { label: t("csRunOn"), run: () => runCaseOn(c.id), disabled: !kind },
      { label: t("csReport"), run: () => {}, disabled: !kind, items: reportItems(c.id) },
      { label: t("csSaveTpl"), run: () => { void saveTemplate(c.id); }, disabled: !kind },
      { label: "", run: () => {}, sep: true },
      { label: t("csDelete"), run: () => deleteCase(c.id), danger: true },
    ];
    openMenu(e, items);
  };
  return (
    <li className={`cs-row${open ? " open" : ""}${kind ? "" : " unknown"}`} data-id={c.id} data-kind={c.kind} data-status={c.status ?? "open"}>
      <div className="cs-line">
        <button className="iconbtn sm cs-fold fold" aria-expanded={unfolded} title={t("csExpand")} aria-label={t("csExpand")} onClick={toggle} />
        <button className="linklike cs-name" title={t("csOpenHint")} onClick={() => openCase(c.id)}><bdi>{c.name}</bdi></button>
        <select className="cs-status" value={c.status ?? "open"} aria-label={t("csStatus")} title={t("csStatus")}
          onChange={(e) => editCase(c.id, { status: e.target.value as CaseStatus })}>
          {STATUSES.map((x) => <option key={x} value={x}>{t(`cs_${x}` as TKey)}</option>)}
        </select>
        <button className="iconbtn sm cs-more" aria-label={t("csMore")} title={t("csMore")} onClick={menu}><Icon.More /></button>
      </div>
      {mark && <button className={`linklike cs-mark ${mark}`} data-mark={mark} onClick={() => { if (!unfolded) toggle(); }}>
        {t(({ gone: "csMarkGone", failed: "csMarkFailed", differs: "csMarkDiffers", same: "csMarkSame" } as const)[mark])}</button>}
      <div className="cs-sub muted">
        {kind ? t(kind.label) : c.kind} · <bdi>{kind ? kind.where(kind.settings(c.settings), lang) : ""}</bdi>
        {c.snapshot && <> · <bdi>{tie && tie.signals.length > 1
          ? t("csFirstMany", { names: joined(tie.signals.slice(0, 2).map(iso), ", ") + (tie.signals.length > 2 ? ` +${tie.signals.length - 2}` : ""),
            a: fmtSec(tie.t0, lang, 6), b: fmtSec(tie.t1, lang, 6) })
          : first ? t("csFirst", { name: iso(first.name), t: fmtSec(first.t, lang, 6) }) : t("csNone")}</bdi></>}
      </div>
      {c.conclusion && !unfolded && <div className="cs-concl-line"><bdi>{c.conclusion}</bdi></div>}
      {unfolded && <CaseBody c={c} missing={missing.map((f) => f.name)} />}
    </li>
  );
}

/** A case unfolded: the files it read, the user's name, notes and conclusion - each kept when the field is left. */
function CaseBody({ c, missing }: { c: Case; missing: string[] }) {
  const t = useT();
  const [name, setName] = useState(c.name);
  const [notes, setNotes] = useState(c.notes ?? "");
  const [concl, setConcl] = useState(c.conclusion ?? "");
  // changed from outside (Undo, another row's edit): the fields follow - set while drawing, React's way for props
  const saved = `${c.name}\u0000${c.notes ?? ""}\u0000${c.conclusion ?? ""}`;
  const [seen, setSeen] = useState(saved);
  if (seen !== saved) { setSeen(saved); setName(c.name); setNotes(c.notes ?? ""); setConcl(c.conclusion ?? ""); }
  const check = useApp((s) => s.caseDiff[c.id]);
  const open = useApp((s) => s.caseOpen === c.id);
  const keep = (k: "name" | "notes" | "conclusion", v: string) => {
    const now = k === "name" ? c.name : (c[k] ?? "");
    if (v.trim() === now.trim() || (k === "name" && !v.trim())) { if (k === "name") setName(c.name); return; }
    editCase(c.id, { [k]: k === "name" ? v.trim() : v });
  };
  return (
    <div className="cs-body">
      {missing.length
        ? <p className="hint cs-missing">{t("csMissing", { files: joined(missing.map(iso), ", ") })}{" "}
            <button className="btn outline sm cs-which" title={t("csWhichHint")} onClick={() => runCaseOn(c.id)}>{t("csWhich")}</button></p>
        : <p className="hint cs-files">{t("csFiles", { files: joined(c.files.map((f) => iso(f.name)), ", ") })}</p>}
      {/* the difference found by Check every case again (the answer shown says it at its top) */}
      {check && !open && <DiffBlock id={c.id} check={check} />}
      <label className="afield"><span>{t("csName")}</span>
        <input className="cs-name-in" value={name} onChange={(e) => setName(e.target.value)} onBlur={() => keep("name", name)}
          onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} /></label>
      <label className="afield"><span>{t("csNotes")}</span>
        <textarea className="cs-notes" rows={3} value={notes} placeholder={t("csNotesPh")} onChange={(e) => setNotes(e.target.value)}
          onBlur={() => keep("notes", notes)} /></label>
      <label className="cs-notes-rep"><input type="checkbox" checked={!!c.notesInReport}
        onChange={(e) => editCase(c.id, { notesInReport: e.target.checked })} /> {t("csNotesInReport")}</label>
      <label className="afield"><span>{t("csConclusion")}</span>
        <input className="cs-conclusion" value={concl} placeholder={t("csConclusionPh")} onChange={(e) => setConcl(e.target.value)}
          onBlur={() => keep("conclusion", concl)} onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} /></label>
    </div>
  );
}
