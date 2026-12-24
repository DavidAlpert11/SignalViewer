/* Rule N: a table from outside, in the middle of a study with rounds - one card in place, under the strip. The study stays
   as it is and the file is never changed. What the server asks (units, a column the file lacks) is asked here; one line says
   what will happen before anything is pressed; *Join* / *Only compare* / open it separately. Nothing is marked at first. */
import { useEffect, useRef, useState } from "react";
import { fmtInt, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import type { Study } from "../../sweeps/state";
import { useSweeps } from "../../sweeps/state";
import { editStudy, putAside, useStudyPanel } from "../../sweeps/studyStore";
import { notify, notifyError } from "../../sweeps/notify";
import type { Asked } from "../../sweeps/strip";
import { iso, matchText, valueText } from "../../sweeps/stripText";
import { answeredWith, stripApi, type Answers, type TableCheck, type TableQuestion } from "../../sweeps/stripApi";

export default function StripTable({ asked, more, study, onDone }: { asked: Asked; more: number; study: Study; onDone: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const cs = useStudyPanel((x) => x.study), path = useStudyPanel((x) => x.path);
  const [answers, setAnswers] = useState<Answers>(asked.answers ?? {});
  const [c, setC] = useState<TableCheck | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const seq = useRef(0);
  const of = { study: cs!, study_path: path, table: study.studyTable ?? "" };
  useEffect(() => {
    const my = ++seq.current;
    setBusy(true);
    stripApi.tableCheck(of, asked.file, answers).then((r) => {
      if (my !== seq.current) return;
      if (r.refused) setError(matchText(t, r.refused)); else { setC(r); setError(""); }
    }).catch((e) => { if (my === seq.current) setError((e as Error).message); }).finally(() => { if (my === seq.current) setBusy(false); });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- asked again with each answer
  }, [answers, asked.file]);
  const [changing, setChanging] = useState(false);
  const answer = (q: TableQuestion, a: Answers) => setAnswers((x) => answeredWith(x, q, a));
  const matchTo = (f: string, name: string) => setAnswers((x) => ({ ...x, match: { ...Object.fromEntries(Object.entries(x.match ?? {}).filter(([, v]) => v !== name)), ...(f ? { [f]: name } : {}) } }));
  const apply = async (as_: "join" | "compare") => {
    setBusy(true);
    try {
      const r = await stripApi.tableApply(of, { file: asked.file, answers, as_, ...(asked.id ? { id: asked.id } : {}) });
      if (r.refused) { setError(matchText(t, r.refused)); setBusy(false); return; }
      editStudy(() => r.study!);
      onDone();
    } catch (e) { notifyError(e); setBusy(false); }
  };
  const separately = async () => {
    putAside();
    try { await useSweeps.getState().open(asked.file); } catch (e) { notify((e as Error).message, "error"); }
  };
  const file = asked.file.split(/[\\/]/).pop() ?? asked.file;
  const open = !c || c.questions.length > 0;
  // what was matched with something to say: another name, a unit converted, a value given
  const told = (c?.columns ?? []).filter((x) => x.file_column && x.file_column !== x.name || x.convert || x.how === "value" || x.how === "not_known")
    .map((x) => iso(x.how === "value" ? `${x.name} = ${valueText(x.value)}` : x.how === "not_known" ? `${x.name} = ?` : `${x.file_column} → ${x.name}${x.convert ? ` (x ${valueText(x.convert.scale)})` : ""}`));
  const lack = (c?.columns ?? []).filter((x) => x.kind === "output" && (x.read_by.length > 0 && !x.file_column || changing && x.how === "said"));
  const given = !!(Object.keys(answers.match ?? {}).length || Object.keys(answers.unit ?? {}).length || Object.keys(answers.values ?? {}).length);
  return (
    <div className="tp-panel tp-card" role="region" aria-label={file} data-busy={busy ? "1" : "0"}>
      <div className="tp-panel-head"><b><bdi>{c ? t("tpCdTitle", { name: iso(file), n: fmtInt(c.rows, lang) }) : file}</bdi></b>
        {more > 0 && <span className="hint">{t("tpCdNext", { n: more })}</span>}
        <button className="iconbtn sm" aria-label={t("close")} onClick={onDone}>×</button></div>
      {error && <p className="sw-error" role="alert">{error}</p>}
      {!c && !error && <span className="hint">{t("swReading")}</span>}
      {c && <>
        {c.questions.length > 0 && <b className="tp-first">{t("tpCdFirst")}</b>}
        {c.questions.map((q) => <Question key={`${q.code}${String(q.args?.column)}`} q={q} free={c.only_in_file} onAnswer={(a) => answer(q, a)} />)}
        {/* the answers given stay until another is pressed */}
        {changing && (c.answered ?? []).map((q) => <Question key={`${q.code}${String(q.args?.column)}${JSON.stringify(q.given)}`} q={q} free={(q.args?.file_columns as string[] | undefined) ?? c.only_in_file} onAnswer={(a) => answer(q, a)} />)}
        {lack.map((x) => <label key={x.name} className="tp-q tp-lack">{t("tpCdIsColumn", { c: iso(x.name) })}{" "}
          <select value={x.file_column ?? ""} onChange={(e) => matchTo(e.target.value, x.name)}><option value="">{t("tpCdPick")}</option>{[...(x.file_column ? [x.file_column] : []), ...c.only_in_file].map((f) => <option key={f}>{f}</option>)}</select></label>)}
        {told.length > 0 && <p className="hint tp-told">{t("tpCdColumns", { list: told.join(", ") })}{given && <> <button className="linklike" aria-expanded={changing} onClick={() => setChanging(!changing)}>{t(changing ? "tpCdAgainDone" : "tpCdAgain")}</button></>}</p>}
        {c.line && <p className="tp-line"><b>{matchText(t, c.line)}</b> {c.compare && matchText(t, c.compare.said)}</p>}
        {(c.doubles?.said ?? []).map((x, i) => <p key={i} className="hint">{matchText(t, x, "tpDb")}</p>)}
        <div className="tp-ways">
          <div className="tp-way"><button className="btn outline tp-join" disabled={busy || open || !c.join.allowed} onClick={() => { void apply("join"); }}>{t("tpJoin")}</button>
            <span>{t("tpCdJoinWhat")} <span className="hint">{t("tpCdJoinHow")}</span>
              {c.join.why.filter((w) => w.code !== "questions").map((w, i) => <span key={i} className="sw-warn-txt tp-no-join"> {matchText(t, w)}</span>)}</span></div>
          <div className={`tp-way${c.marked === "compare" ? " marked" : ""}`} data-marked={c.marked === "compare" ? "1" : undefined}>
            <button className={`btn ${c.marked === "compare" ? "primary" : "outline"} tp-compare`} disabled={busy || open} onClick={() => { void apply("compare"); }}>{t("tpCompare")}</button>
            <span>{t("tpCdCompareWhat")} <span className="hint">{t("tpCdCompareHow")}</span>{c.notes.map((w, i) => <span key={i} className="sw-warn-txt"> {matchText(t, w)}</span>)}</span></div>
        </div>
      </>}
      {!asked.id && <button className="linklike tp-separately" onClick={() => { void separately(); }}>{t("tpSeparate")}</button>}
    </div>
  );
}

/** One question of the check, a button per answer; a value or a number to multiply by is typed. */
function Question({ q, free, onAnswer }: { q: TableQuestion; free: string[]; onAnswer: (a: Answers) => void }) {
  const t = useT();
  const column = String(q.args?.column ?? ""), g = q.given;
  const was = g?.values?.[column] ?? (typeof g?.unit?.[column] === "number" ? g.unit[column] : undefined);
  const [v, setV] = useState(was === undefined || was === null ? "" : String(was));
  const on = (a: Answers) => !!g && JSON.stringify(a) === JSON.stringify(g);
  const value = q.choices.some((x) => x.code === "value"), unit = q.choices.some((x) => x.code === "same");
  const num = (x: string): string | number => (x.trim() !== "" && Number.isFinite(Number(x)) ? Number(x) : x.trim());
  const put = () => { if (!v.trim()) return; if (value) onAnswer({ values: { [column]: num(v) } }); else if (typeof num(v) === "number" && num(v) !== 0) onAnswer({ unit: { [column]: num(v) as number } }); };
  return (
    <div className="tp-q" data-q={q.code} data-column={column} data-given={g ? "1" : undefined}>
      <span>{matchText(t, q)}</span>
      <span className="tp-q-ways">
        {q.choices.filter((x) => x.code !== "value").map((x, i) => <button key={i} className={`btn outline sm${on(x.answer) ? " on" : ""}`} data-answer={x.code} aria-pressed={g ? on(x.answer) : undefined} onClick={() => onAnswer(x.answer)}>
          {t(`tpAn_${x.code}` as TKey, Object.fromEntries(Object.entries(x.args ?? {}).map(([k, y]) => [k, iso(valueText(y))])))}</button>)}
        {value && free.length > 0 && <select value={Object.keys(g?.match ?? {})[0] ?? ""} aria-label={t("tpCdIsColumn", { c: column })} onChange={(e) => e.target.value && onAnswer({ match: { [e.target.value]: column } })}><option value="">{t("tpCdPick")}</option>{free.map((f) => <option key={f}>{f}</option>)}</select>}
        {(value || unit) && <><input className="tp-q-in" dir="ltr" value={v} aria-label={value ? t("tpCdValue") : t("tpCdNumber")} placeholder={value ? t("tpCdValue") : t("tpCdNumber")}
          onChange={(e) => setV(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") put(); }} />
          <button className="btn outline sm" data-answer="put" disabled={!v.trim()} onClick={put}>{t("tpCdPut")}</button></>}
      </span>
    </div>
  );
}
