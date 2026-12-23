/* The parts of a row of the columns editor that talk with the user (PlanColumns; owner, 2026-12-23: "20-80" was taken as
   one value without a word): the values cell with what was understood under it while typing, the question which kind an
   input is (D5), and what a change in the middle of the rounds does to the table of all rounds (K4), with the one
   question an added input has - the value the earlier rounds had. */
import { useEffect, useReducer, useRef, useState } from "react";
import { fmtNum, useT } from "../../i18n";
import { helpApi, type ReadValues } from "../../sweeps/helpApi";
import { roundsText, typed } from "../../sweeps/midStudy";
import { answerKind, isOwnValues, planColumns, setEnvelope, setFill } from "../../sweeps/setup";
import type { MidStudy, Study } from "../../sweeps/studyTypes";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { notifyError } from "../../sweeps/notify";
import { Field } from "./Field";
import { ReadLine } from "./FieldHelp";

const READ_MS = 250;
/** what the server read already, by the text and whether words are values here: every row asks when the screen opens */
const answers = new Map<string, Promise<ReadValues>>();
function read(text: string, words: boolean): Promise<ReadValues> {
  const key = `${words ? 1 : 0}|${text}`;
  let a = answers.get(key);
  if (!a) {
    if (answers.size > 500) answers.clear();
    a = helpApi.readValues(text, words);
    answers.set(key, a);
    a.catch(() => answers.delete(key));
  }
  return a;
}

/** The answer for a text, after a pause while it is typed; one for an older text is dropped. */
function useReading(text: string, words: boolean, typing: boolean): ReadValues | null {
  const [out, setOut] = useState<{ key: string; r: ReadValues } | null>(null);
  const key = `${words}|${text}`;
  useEffect(() => {
    if (!text.trim()) return;
    let live = true;
    const timer = window.setTimeout(() => { read(text, words).then((r) => { if (live) setOut({ key, r }); }).catch(() => { /* no answer: nothing is said */ }); }, typing ? READ_MS : 0);
    return () => { live = false; window.clearTimeout(timer); };
  }, [text, words, typing, key]);
  return out?.key === key ? out.r : null;
}

/** Scenario values typed that are a question yet ("0-10"): kept here, as typed, until answered - a scenario's values are
 *  a list in the study, where "0-10" would be one value. By the study's table list and the column. */
const drafts = new Map<string, string>();
const draftKey = (name: string): string => `${useStudyPanel.getState().path}|${useStudyPanel.getState().study?.name ?? ""}|${name}`;

/** The values to run of one input. A text in the app's own syntax is written as it is; other words are read by the
 *  server and written in it, one Undo step; a question is asked under the field, never taken as one value. `words`: text
 *  values are values here. onDone: written after a choice (the caller puts the focus back). */
export function ValuesCell({ name, value, words, held, label, ph, warn, onEnter, onDone }: { name: string; value: string; words: boolean; held: boolean; label: string; ph: string; warn: boolean; onEnter: () => void; onDone: () => void }) {
  const t = useT();
  const input = useRef<HTMLInputElement>(null);
  const turn = useRef(0);                                  // a later typing, or a choice, makes an earlier answer late
  const [live, setLive] = useState<string | null>(null);
  const [, redraw] = useReducer((n: number) => n + 1, 0);
  const draft = drafts.get(draftKey(name)) ?? null;
  const shown = draft ?? value;
  const text = live ?? shown;
  const reading = useReading(text, words, live !== null);
  const write = (x: string) => {
    drafts.delete(draftKey(name));
    editStudy((s) => setEnvelope(s, name, x));
    setLive(null);
    // the same values said otherwise ("0,5" for "0, 5"): no edit - the field shows them as they are kept
    const now = useStudyPanel.getState().study, col = now && planColumns(now).find((c) => c.name === name);
    if (input.current && col) input.current.value = col.text;
  };
  const commit = (x: string) => {
    if (x === shown) { setLive(null); return; }
    // (words without a number in them can be no range)
    if (isOwnValues(x) || (words && !/\d/.test(x))) { turn.current++; write(x); return; }
    const mine = ++turn.current, was = value;
    read(x, words).then((r) => {
      const now = useStudyPanel.getState().study;
      const col = now && planColumns(now).find((c) => c.name === name);
      if (mine !== turn.current || col?.text !== was) return;          // typed again, or changed (an Undo): this is late
      if (r.text !== null) write(r.text);
      else if (!held) write(x);                                        // kept as typed: no round goes until it is answered
      else { drafts.set(draftKey(name), x); setLive(null); redraw(); }
    }).catch(notifyError);
  };
  const put = (x: string) => { turn.current++; if (x === value) { drafts.delete(draftKey(name)); setLive(null); redraw(); } else write(x); onDone(); };
  return (
    <>
      <input key={shown} ref={input} className={`su-in pl-text${warn ? " warn" : ""}`} defaultValue={shown} aria-label={label} placeholder={ph} dir="ltr"
        onChange={(e) => { turn.current++; setLive(e.target.value); }}
        onBlur={(e) => { if (live !== null) commit(e.target.value); }}
        onKeyDown={(e) => { if (e.key === "Enter") { e.currentTarget.blur(); if (!e.ctrlKey && !e.metaKey) onEnter(); } }} />
      {/* a choice is pressed with the caret still in the field: leaving it would write the text the choice replaces */}
      {!!text.trim() && reading && <span className="pl-read" onMouseDown={(e) => { if ((e.target as HTMLElement).closest("button")) e.preventDefault(); }}><ReadLine reading={reading} onPut={put} /></span>}
      {draft !== null && value && <span className="sw-warn pl-not-taken">{t("ecNotTaken", { v: `\u2068${value}\u2069` })}</span>}
    </>
  );
}

/** D5: an input that varies and whose kind nobody said. */
export function KindAsk({ name }: { name: string }) {
  const t = useT();
  return (
    <span className="rl warning pl-kind" role="group" data-ask="kind">{t("ecKindAsk", { c: `\u2068${name}\u2069` })}{" "}
      {(["param", "hold"] as const).map((r) => <button key={r} type="button" className="btn outline sm" data-kind={r}
        onClick={() => editStudy((s) => answerKind(s, name, r))}>{t(r === "param" ? "ecKindParam" : "ecKindHold")}</button>)}</span>
  );
}

/** The value of an input written in the command as it is: `gain 0.8`, `-gain 0.8`, `--gain=0.8`, `../model.xml:gain 0.8`. */
export function inCommand(submit: string[] | undefined, name: string): string | null {
  const num = /^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/;
  for (const [i, a] of (submit ?? []).entries()) {
    const own = a.slice(a.lastIndexOf(":") + 1).replace(/^-+/, ""), next = submit![i + 1] ?? "";
    if (own === name && num.test(next)) return next;
    if (own.startsWith(`${name}=`) && num.test(own.slice(name.length + 1))) return own.slice(name.length + 1);
  }
  return null;
}

/** An input added after rounds ran: what was its value in them - the one in its file or in the command is offered. */
export function AddedAsk({ a, inFile }: { a: MidStudy["added"][number]; inFile: string | null }) {
  const t = useT();
  const command = useStudyPanel((x) => inCommand(x.study?.launcher?.submit, a.column));
  const [other, setOther] = useState(false);
  const c = `\u2068${a.column}\u2069`, r = roundsText(a.rounds);
  const fill = (v: string) => { setOther(false); editStudy((s) => setFill(s, a.column, typed(v))); };
  const offers = [...(inFile ? [{ v: inFile, k: "ecAddedFile" as const }] : []), ...(command && command !== inFile ? [{ v: command, k: "ecAddedCommand" as const }] : [])];
  const box = <Field num value={a.fill === null ? "" : String(a.fill)} label={t("ecAddedAsk", { c, r })} className="ec-fill" ph={t("msAddedPh")} onDone={fill} />;
  if (a.fill !== null) return (
    <span className="rl pl-added" data-added={a.column} data-fill={String(a.fill)}>{t("ecAddedSet", { c, r, v: typeof a.fill === "number" ? fmtNum(a.fill, "en", 6) : a.fill })} {box}</span>
  );
  return (
    <span className="rl warning pl-added" data-added={a.column}>{t("ecAddedAsk", { c, r })}{" "}
      {offers.map((o) => <button key={o.k} type="button" className="btn outline sm" data-offer={o.v} onClick={() => fill(o.v)}>{t(o.k, { v: `\u2068${o.v}\u2069` })}</button>)}{" "}
      {offers.length > 0 && !other ? <button type="button" className="linklike ec-other" onClick={() => setOther(true)}>{t("ecAddedOther")}</button> : box}
      <span className="hint"> {t("ecAddedEmpty", { c, r })}</span></span>
  );
}

/** K4: what the columns taken out or renamed since the first rounds do to the one table of all rounds, a line each. */
export function TableChanges({ study, removed }: { study: Study; removed: MidStudy["removed"] }) {
  const t = useT();
  const renamed = study.history?.length ? Object.entries(study.tables[0]?.rename ?? {}) : [];
  if (!removed.length && !renamed.length) return null;
  return (
    <div className="pl-changes" role="note">
      {removed.map((x) => <p key={x.column} className="hint" data-removed={x.column}>{t("ecRemoved", { c: `\u2068${x.column}\u2069`, r: roundsText(x.rounds) })}</p>)}
      {renamed.map(([a, b]) => <p key={a} className="hint" data-renamed={a}>{t("ecRenamed", { a: `\u2068${a}\u2069`, b: `\u2068${b}\u2069` })}</p>)}
    </div>
  );
}
