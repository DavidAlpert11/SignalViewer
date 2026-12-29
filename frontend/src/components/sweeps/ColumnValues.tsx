/* The parts of a row of the columns editor that talk with the user (PlanColumns; owner, 2026-12-23: "20-80" was taken as
   one value without a word): the values cell with what was understood under it while typing, the question which kind an
   input is (D5), and what a change in the middle of the rounds does to the table of all rounds (K4), with the one
   question an added input has - the value the earlier rounds had. */
import { marked } from "../../i18n/drawn";
import { useEffect, useReducer, useRef, useState } from "react";
import { useT } from "../../i18n";
import { helpApi, type ReadValues } from "../../sweeps/helpApi";
import { saidText } from "../../sweeps/helpText";
import { afterPress } from "../../sweeps/afterPress";
import { inCommand, roundsText, typed } from "../../sweeps/midStudy";
import { isOwnValues, planColumns, setEnvelope, setFill, wordsOnly } from "../../sweeps/setup";
import type { MidStudy } from "../../sweeps/studyTypes";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { sayKind } from "../../sweeps/useHelp";
import { notifyError } from "../../sweeps/notify";
import { roleName } from "../../sweeps/columnRoles";
import { Field } from "./Field";
import { ReadLine } from "./FieldHelp";
import { Example } from "./Example";
import SearchedSaid from "./SearchedSaid";

const READ_MS = 250;
/** as many characters as the field shows */
const FITS = 48;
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
 *  values are values here. none: said while there are no values. onDone: written after a choice (the caller puts the focus back). */
export function ValuesCell({ name, value, words, held, label, seen, choices, none, onEnter, onDone }: { name: string; value: string; words: boolean; held: boolean; label: string; seen?: string; choices: boolean; none: string; onEnter: () => void; onDone: () => void }) {
  const t = useT();
  const input = useRef<HTMLInputElement>(null);
  const turn = useRef(0);                                  // a later typing, or a choice, makes an earlier answer late
  const [live, setLive] = useState<string | null>(null);
  const [, redraw] = useReducer((n: number) => n + 1, 0);
  const draft = drafts.get(draftKey(name)) ?? null;
  // words typed (*0.5 to 2 step 0.5*) stay in the field; what they were read as is said beside it
  const words_ = useStudyPanel((x) => (held ? undefined : x.study?.search?.params?.[name]?.typed));
  const shown = draft ?? words_ ?? value;
  const text = live ?? shown;
  // the study's value changed under the field (an answer of the server, an Undo): shown, but never in place of what is being typed
  useEffect(() => { if (live === null && input.current && input.current.value !== shown) input.current.value = shown; }, [shown, live]);
  const said = words || wordsOnly(text);                  // words one after another are values of any input
  const reading = useReading(text, said, live !== null);
  // a list short enough to be seen whole in its field says itself: a line under it only when it adds something
  const plain = !!reading && !reading.ask && !reading.error && (reading.kind === "list" || reading.kind === "text") && !/\d\s*:\s*[-+.\d]/.test(text) && text.length <= FITS && (isOwnValues(text) || !/\d/.test(text));
  const write = (x: string, typedAs?: string) => {
    drafts.delete(draftKey(name));
    editStudy((s) => {
      const next = setEnvelope(s, name, x), p = next.search?.params?.[name];
      if (p && !held && typedAs && typedAs.trim() !== x) p.typed = typedAs.trim();
      return next;
    });
    setLive(null);
    // the same values said otherwise ("0,5" for "0, 5"): no edit - the field shows them as they are kept
    const now = useStudyPanel.getState().study, col = now && planColumns(now).find((c) => c.name === name);
    if (input.current && col) input.current.value = now?.search?.params?.[name]?.typed ?? col.text;
  };
  const commit = (x: string) => {
    if (x === shown) { setLive(null); return; }
    // (words without a number in them can be no range)
    if (isOwnValues(x) || (words && !/\d/.test(x))) { turn.current++; write(x); return; }
    const mine = ++turn.current, was = value;
    read(x, words).then((r) => {
      const now = useStudyPanel.getState().study;
      const col = now && planColumns(now).find((c) => c.name === name);
      if (mine !== turn.current) return;                               // typed again: this is late
      if (col?.text !== was) { setLive(null); return; }                // changed meanwhile (an Undo): the field shows what is kept
      if (r.text !== null) write(r.text, x);
      else if (r.choice) write(r.choice);                             // words: values of the column, whatever its kind
      else if (!held) write(x);                                        // kept as typed: no round goes until it is answered
      else { drafts.set(draftKey(name), x); setLive(null); redraw(); }
    }).catch(notifyError);
  };
  const put = (x: string) => { turn.current++; if (x === value) { drafts.delete(draftKey(name)); setLive(null); redraw(); } else write(x); onDone(); };
  return (
    <>
      <input ref={input} className={`su-in pl-text${none ? " warn" : ""}`} defaultValue={shown} aria-label={label} dir="ltr"
        onChange={(e) => { turn.current++; setLive(e.target.value); }}
        onBlur={(e) => { const v = e.target.value; if (live !== null) afterPress(() => commit(v)); }}
        onKeyDown={(e) => { if (e.key === "Enter") { e.currentTarget.blur(); if (!e.ctrlKey && !e.metaKey) onEnter(); } }} />
      {seen ? <Example say="seen" text={seen} /> : choices ? <Example say="option" text="A, B" /> : <Example say={held ? "scenario" : "values"} field="values" column={name} />}
      {/* a choice is pressed with the caret still in the field: leaving it would write the text the choice replaces */}
      {!!text.trim() && reading && !reading.choice && !plain && <span className="pl-read" onMouseDown={(e) => { if ((e.target as HTMLElement).closest("button")) e.preventDefault(); }}><ReadLine reading={reading} onPut={put} /></span>}
      {words_ && live === null && !draft && <span className="hint pl-read-as" data-read-as={value}>{t("plReadAs", { v: marked`\u2066${value}\u2069` })}</span>}
      {!held && !said && !draft && <SearchedSaid name={name} text={words_ && live === null ? value : text} />}
      {/* (while something is typed, what was understood is said - not that there is nothing) */}
      {none && !text.trim() && <span className="sw-warn pl-no-values">{none}</span>}
      {draft !== null && value && <span className="sw-warn pl-not-taken">{t("ecNotTaken", { v: marked`\u2068${value}\u2069` })}</span>}
    </>
  );
}

/** D5: an input that varies and whose kind nobody said. */
export function KindAsk({ name }: { name: string }) {
  const t = useT();
  return (
    <span className="rl warning ec-kind" role="group" data-ask="kind">{t("ecKindAsk")}{" "}
      {(["param", "hold"] as const).map((r) => <button key={r} type="button" className="btn outline sm" data-kind={r}
        onClick={() => sayKind(name, r)}>{t(roleName(r).one)}</button>)}</span>
  );
}

/** T2.10: a working assumption with several values - which of them is assumed. */
export function AssumeAsk({ values, onPick }: { values: (number | string)[]; onPick: (v: number | string) => void }) {
  const t = useT();
  return (
    <span className="rl warning ec-kind" role="group" data-ask="assumed">{t("ecAssumeAsk")}{" "}
      {values.slice(0, 6).map((v) => <button key={String(v)} type="button" className="btn outline sm" data-assumed={String(v)} onClick={() => onPick(v)}>{String(v)}</button>)}{" "}<span className="hint">{t("ecAssumeShort")}</span></span>
  );
}

/** An input added after rounds ran: what was its value in them - the one in its file or in the command is offered. */
export function AddedAsk({ a, inFile }: { a: MidStudy["added"][number]; inFile: string | null }) {
  const t = useT();
  const command = useStudyPanel((x) => inCommand(x.study?.launcher?.submit, a.column));
  const [other, setOther] = useState(false);
  const c = marked`\u2068${a.column}\u2069`, r = roundsText(a.rounds);
  const fill = (v: string) => { setOther(false); editStudy((s) => setFill(s, a.column, typed(v))); };
  const offers = [...(inFile ? [{ v: inFile, k: "ecAddedFile" as const }] : []), ...(command && command !== inFile ? [{ v: command, k: "ecAddedCommand" as const }] : [])];
  const box = <Field num value={a.fill === null ? "" : String(a.fill)} label={t("ecAddedAsk", { c, r })} className="ec-fill" ph={t("msAddedPh")} onDone={fill} />;
  if (a.fill !== null) return <span className="rl pl-added" data-added={a.column} data-fill={String(a.fill)}>{t("ecAddedAsk", { c, r })} {box}</span>;
  return (
    <span className="rl warning pl-added" data-added={a.column}>{t("ecAddedAsk", { c, r })}{" "}
      {offers.map((o) => <button key={o.k} type="button" className="btn outline sm" data-offer={o.v} onClick={() => fill(o.v)}>{t(o.k, { v: marked`\u2068${o.v}\u2069` })}</button>)}{" "}
      {offers.length > 0 && !other ? <button type="button" className="linklike ec-other" onClick={() => setOther(true)}>{t("ecAddedOther")}</button> : box}</span>
  );
}

/** K4: what the columns changed since the last round do to the one table of all rounds, a line each. */
export function TableChanges() {
  const t = useT();
  const list = useStudyPanel((x) => x.loopProgress?.table_changes);
  if (!list?.length) return null;
  const said = (x: (typeof list)[number]) => {
    const k = Array.isArray(x.args.rounds) ? x.args.rounds as number[] : [];
    return saidText(t, "loop", { ...x, args: { ...x.args, rounds: t(k.length === 1 ? "hxRoundOne" : "hxRoundMany", { r: marked`\u2066${roundsText(k)}\u2069` }) } });
  };
  return <div className="pl-changes" role="note">{list.map((x) => <p key={`${x.code} ${String(x.args.column)}`} className="hint" data-code={x.code} data-column={String(x.args.column)}>{said(x)}</p>)}</div>;
}
