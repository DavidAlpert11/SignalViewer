/* I1 (owner, 2026-12-23: "maybe there should be places of help that say what to write?"): the help beside a field, without
   leaving the screen - what goes here in one sentence, an example made of the study's own columns and program, the common
   mistake, *Put it in* (one Undo: the caller's edit). And ReadLine: what was understood, asked or wrong, with its fix. */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useT } from "../../i18n";
import { helpApi, type Check, type FieldHelpAnswer, type ReadValues, type Said } from "../../sweeps/helpApi";
import { fixButtons, helpText, readText, saidText, stepLabel, type Area } from "../../sweeps/helpText";
import { useStudyPanel } from "../../sweeps/studyStore";

/** The "?" of a field. field: one of svcore/field_help.py WORDS; column: whose field it is; onPut: writes the example; more: what else is said there. */
export function FieldHelp({ field, column, more, onPut }: { field: string; column?: string; more?: ReactNode; onPut?: (put: string) => void }) {
  const t = useT();
  const [at, setAt] = useState<DOMRect | null>(null);
  const btn = useRef<HTMLButtonElement>(null);
  return (
    <>
      <button ref={btn} type="button" className={`fh-open${at ? " on" : ""}`} data-help={field} aria-label={`${t("hxOpen")} ${column ?? ""}`.trim()} title={t("hxOpen")} aria-expanded={!!at}
        onMouseDown={(e) => e.stopPropagation()}
        onClick={(e) => { e.preventDefault(); e.stopPropagation(); setAt(at ? null : e.currentTarget.getBoundingClientRect()); }}>?</button>
      {at && <HelpBox field={field} column={column ?? ""} more={more} at={at} of={btn} onPut={onPut} onClose={() => setAt(null)} />}
    </>
  );
}

function HelpBox({ field, column, more, at, of, onPut, onClose }: { field: string; column: string; more?: ReactNode; at: DOMRect; of: React.RefObject<HTMLButtonElement | null>; onPut?: (put: string) => void; onClose: () => void }) {
  const t = useT();
  const box = useRef<HTMLDivElement>(null);
  const [a, setA] = useState<FieldHelpAnswer | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    helpApi.fieldHelp(useStudyPanel.getState().study, field, column).then((x) => { if (live) setA(x); }).catch((e: unknown) => { if (live) setError(e instanceof Error ? e.message : String(e)); });
    return () => { live = false; };
  }, [field, column]);
  useEffect(() => {
    const off = (e: Event) => { if (!box.current?.contains(e.target as Node)) onClose(); };
    // closed when its field scrolls away from it - not by any scroll (the end of the one that brought the field into view)
    const gone = () => { const b = of.current?.getBoundingClientRect(); if (!b || Math.abs(b.top - at.top) > 8 || Math.abs(b.left - at.left) > 8) onClose(); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); onClose(); } };
    window.addEventListener("mousedown", off); window.addEventListener("keydown", esc, true); window.addEventListener("scroll", gone, true);
    return () => { window.removeEventListener("mousedown", off); window.removeEventListener("keydown", esc, true); window.removeEventListener("scroll", gone, true); };
  }, [onClose, at, of]);
  const w = 340, up = at.bottom > window.innerHeight - 260;
  const left = Math.max(8, Math.min(at.left + at.width / 2 - w / 2, window.innerWidth - w - 8));
  const said = a && helpText(t, a);
  // (in the page's body: a card or a table's cell would clip it)
  return createPortal(
    <div className="popover fh-box" ref={box} role="dialog" aria-label={t("hxOpen")} data-help={field}
      style={{ left, width: w, ...(up ? { bottom: window.innerHeight - at.top + 6 } : { top: at.bottom + 6 }) }} onClick={(e) => e.stopPropagation()}>
      {error ? <p className="sw-error">{error}</p> : !said ? <p className="hint">…</p> : <>
        <p className="fh-what">{said.what}</p>
        <p className="fh-example"><span className="hint">{t("hxExample")}</span> <code dir="auto">{said.example}</code>
          {onPut && a.put !== null && <button type="button" className="btn outline sm fh-put" onClick={() => { onPut(String(a.put)); onClose(); }}>{t("hxPut")}</button>}</p>
        <p className="hint fh-mistake">{t("hxMistake")}: {said.mistake}</p>
        {more}
      </>}
    </div>, document.body);
}

/** One small line at a field. `reading`: the values understood, or the question / the error with what to put in (onPut).
 *  `check`: one of the study's checks with its fix (onFix: useHelp.ts takeFix, or the screen's own). `said`: any other
 *  thing the server said, of its area. Red: wrong; amber: a question or a warning; grey: understood. */
export function ReadLine({ reading, check, said, area = "command", onPut, onFix, busy }: { reading?: ReadValues | null; check?: Check | null; said?: Said | null; area?: Area;
  onPut?: (text: string) => void; onFix?: (c: Check, choice?: string) => void; busy?: boolean }) {
  const t = useT();
  if (reading) {
    const { ask, error } = reading;
    const put = (text: string, label: string) => onPut && <button key={text} type="button" className="btn outline sm rl-fix" data-put={text} onClick={() => onPut(text)}>{label}</button>;
    if (error) return <p className="rl error" role="alert" data-code={error.code}>{saidText(t, "values", error)} {error.fix && put(error.fix, t("hxPutValues", { values: error.fix }))}</p>;
    if (ask) return <p className="rl warning" role="status" data-code={ask.code}>{saidText(t, "values", ask)} {ask.choices.map((c) => put(c.text, stepLabel(t, c)))}</p>;
    return <p className="rl" role="status" data-count={reading.count ?? ""}>{readText(t, reading)}</p>;
  }
  if (check) {
    return <p className={`rl ${check.level}`} role={check.level === "error" ? "alert" : "status"} data-code={check.code}>{saidText(t, "check", check)}{" "}
      {onFix && fixButtons(t, check).map((b) => <button key={b.label} type="button" className="btn outline sm rl-fix" disabled={busy} data-fix={check.fix?.code} data-choice={b.choice} onClick={() => onFix(check, b.choice)}>{b.label}</button>)}</p>;
  }
  return said ? <p className="rl warning" role="status" data-code={said.code}>{saidText(t, area, said)}</p> : null;
}
