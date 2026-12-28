/* H1 *Build it with me*: no line at hand - the program, then the names of what it gets; the command is written by the
   server as they are filled (svcore/command_reader.py build), with run 1 as it will be started beside it. */
import { marked } from "../../i18n/drawn";
import { useRef, useState } from "react";
import { pickPath } from "../../store";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { helpApi } from "../../sweeps/helpApi";
import { studyApi } from "../../sweeps/studyApi";
import { startFromStudy } from "../../sweeps/studyStore";
import { useLate } from "../../sweeps/useHelp";
import { notifyError } from "../../sweeps/notify";
import { OPEN_WORDS, openOf, wireAnswers, type Answer } from "../../sweeps/startLine";
import { InputAnswer, OpenLine } from "./StartInputs";
import { Example } from "./Example";
import { CommandText } from "./CommandText";

const PROGRAM_EXTS = [".exe", ".bat", ".cmd", ".py", ".sh", ".jar", ".m", ""];

export default function StartBuild({ onDone, onBack }: { onDone: () => void; onBack: () => void }) {
  const t = useT();
  const [program, setProgram] = useState(""), [style, setStyle] = useState<"pairs" | "flags">("pairs");
  const [rows, setRows] = useState<{ id: number; name: string; answer?: Answer }[]>([{ id: 0, name: "" }]);
  const [busy, setBusy] = useState(false);
  const next = useRef(1), list = useRef<HTMLDivElement>(null);
  const named = rows.filter((x) => x.name.trim());
  const answers = Object.fromEntries(named.map((x) => [x.name.trim(), x.answer ?? {}]));
  const wire = wireAnswers(Object.keys(answers), answers);
  // values not understood yet are not sent: the line is written all the same
  const names = Object.entries(wire).map(([name, a]) => ({ name, ...(a.role ? { role: a.role } : {}), ...(a.values && answers[name].count ? { values: a.values } : {}) }));
  const ask = { program: program.trim(), names, style };
  const made = useLate(JSON.stringify(ask), ask, async (q) => {
    const b = await helpApi.buildCommand(q);
    if (b.refused) return { b, run1: "" };
    const run = q.program && q.names.length ? await studyApi.commands({ study: b.study }).catch(() => null) : null;
    return { b, run1: run?.runs[0]?.command_text ?? "" };
  });
  const [now, setNow] = useState(made);
  if (made && made !== now) setNow(made);            // the last line written stays until the next one is here
  const open = [...(program.trim() ? [] : [t("ssOpenProgram")]), ...(named.length ? [] : [t("ssOpenNames")]),
    ...named.map((x) => [x, openOf(x.name, x.answer, false)] as const).filter(([, o]) => o)
      .map(([x, o]) => t(OPEN_WORDS[o || "kind"], { name: marked`\u2068${x.name.trim()}\u2069` }))];
  const set = (id: number, p: Partial<{ name: string; answer: Answer }>) => setRows((xs) => {
    const out = xs.map((x) => (x.id === id ? { ...x, ...p } : x));
    return out[out.length - 1].name.trim() ? [...out, { id: next.current++, name: "" }] : out;     // always an empty line to go on in
  });
  const browse = async () => {
    const p = await pickPath({ mode: "open", title: t("ssPickProgram"), exts: PROGRAM_EXTS });
    if (p) setProgram(/\s/.test(p) ? `"${p}"` : p);
  };
  const go = async () => {
    setBusy(true);
    try {
      const b = await helpApi.buildCommand({ ...ask, names: Object.entries(wire).map(([name, a]) => ({ name, ...a })) });
      if (b.refused) throw new Error(b.refused.text ?? b.refused.code);
      startFromStudy(b.study);
      onDone();
    } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  return (
    <section className="ss-build">
      <header className="ss-head"><h2>{t("ssBuildTitle")}</h2><button type="button" className="btn ghost sm ss-back" onClick={onBack}>{t("ssBack")}</button></header>
      <div className="ss-build-cols">
        <div className="ss-build-form">
          <label className="ss-field"><b>{t("ssBuildProgram")}</b>
            <span className="ss-input-row"><input autoFocus className="su-in ss-program" dir="ltr" value={program} onChange={(e) => setProgram(e.target.value)} />
              <Example say="program" text={"C:\\work\\bin\\Program.exe"} />
              <button type="button" className="btn outline sm ss-browse" onClick={() => { void browse(); }}>{t("ssBrowse")}</button></span></label>
          <div className="ss-field" ref={list}><b>{t("ssBuildNames")}</b>
            {rows.map((x, i) => (
              <div key={x.id} className="ss-build-row">
                <input className="su-in ss-name" dir="ltr" value={x.name} aria-label={t("ssNameOf")} onChange={(e) => set(x.id, { name: e.target.value })}
                  onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); list.current?.querySelectorAll<HTMLInputElement>(".ss-name")[i + 1]?.focus(); } }} />
                <Example say="column" text={["azimuth", "distance", "wind"][i] ?? "gain"} />
                {x.name.trim() && <InputAnswer name={x.name.trim()} answer={x.answer} onAnswer={(a) => set(x.id, { answer: a })} now={openOf(x.name, x.answer, false) === "kind"} first />}
                {x.name.trim() && <button type="button" className="iconbtn sm" aria-label={t("ssBuildRemove", { name: x.name })} title={t("ssBuildRemove", { name: x.name })}
                  onClick={() => setRows((xs) => xs.filter((y) => y.id !== x.id))}><Icon.X width={12} height={12} /></button>}
              </div>
            ))}
          </div>
          <div className="ss-field"><b>{t("ssBuildStyle")}</b>
            <span className="seg" role="group" aria-label={t("ssBuildStyle")}>
              {(["pairs", "flags"] as const).map((s) => <button key={s} type="button" className={`btn sm${style === s ? " on" : ""}`} data-style={s} aria-pressed={style === s} onClick={() => setStyle(s)}>
                <code dir="ltr">{t(s === "pairs" ? "ssStylePairs" : "ssStyleFlags")}</code></button>)}
            </span></div>
        </div>
        <div className="ss-build-out">
          <b>{t("ssBuildLine")}</b>
          {now?.b.refused ? <p className="rl error" role="alert">{now.b.refused.text}</p> : <pre className="ss-line-out" dir="ltr"><CommandText text={now?.b.command_text ?? "…"} /></pre>}
          {named.length > 0 && <><b>{t("ssBuildRun1")}</b>{now?.run1 ? <pre className="ss-run1" dir="ltr"><CommandText text={now.run1} /></pre> : <span className="hint">{t("ssBuildRun1Wait")}</span>}</>}
        </div>
      </div>
      <div className="ss-go-row">
        <button type="button" className="btn primary ss-go" disabled={busy || open.length > 0 || !!now?.b.refused} onClick={() => { void go(); }}>{t("ssContinue")}</button>
        <OpenLine open={open} />
      </div>
    </section>
  );
}
