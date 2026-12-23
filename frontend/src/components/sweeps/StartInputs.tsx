/* D5: an input's row on the start screen - its values to run (as people say them, understood beside the box) and who
   sets it: *It is chosen* / *Must hold in all* / it stays as it is. The app never picks; what is open is said by the
   way on. Used under a pasted line (StartCommand) and in *Build it with me* (StartBuild). */
import { useEffect } from "react";
import { useT, type TFn } from "../../i18n";
import type { ReadValues } from "../../sweeps/helpApi";
import { useReadValues } from "../../sweeps/useHelp";
import { ReadLine } from "./FieldHelp";

export type Kind = "param" | "hold" | "stays";
/** what was said about an input; `count`: how many values were understood (null: not yet, or not understood) */
export interface Answer { kind?: Kind; values?: string; count?: number | null }

/** What of an input is still open: its kind, or values that are typed and not understood ("" when nothing is). */
export function openOf(name: string, a: Answer | undefined, stays: boolean): "" | "kind" | "values" {
  if (a?.kind === "stays") return "";
  if (a?.values?.trim() && !a.count) return "values";
  // a value typed once more, or nothing typed yet: only one that will vary is asked about - in *Build it* (stays: false)
  return a?.kind || (!stays && (a?.count ?? 0) < 2) ? "" : name ? "kind" : "";
}

/** The answers as the server takes them. */
export const wireAnswers = (names: string[], answers: Record<string, Answer>): Record<string, { role?: string; values?: string }> =>
  Object.fromEntries(names.map((n) => {
    const a = answers[n];
    return [n, !a || a.kind === "stays" ? {} : { ...(a.kind ? { role: a.kind } : {}), ...(a.values?.trim() ? { values: a.values.trim() } : {}) }];
  }));

export function InputAnswer({ name, value, answer, onAnswer, now }: { name: string; answer?: Answer; onAnswer: (a: Answer) => void;
  /** the value it has in the line; none in *Build it with me*, where nothing can stay */
  value?: string; now?: boolean }) {
  const t = useT();
  const typed = answer?.values ?? "";
  const reading = useReadValues(typed, answer?.kind === "hold");           // (a scenario's values can be words)
  useEffect(() => {
    if (reading && reading.typed.trim() === typed.trim() && (answer?.count ?? null) !== countOf(reading)) onAnswer({ ...answer, count: countOf(reading) });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when what was understood changes
  }, [reading]);
  const kinds: [Kind, string][] = [["param", t("hxKind_param")], ["hold", t("hxKind_hold")], ...(value !== undefined ? [["stays", t("ssKeep", { value })] as [Kind, string]] : [])];
  return (
    <div className="ss-input" data-input={name} data-open={now ? "1" : undefined}>
      <div className="ss-input-row">
        <input className="su-in ss-values" dir="ltr" value={typed} placeholder={value ?? t("ssValuesPh")} aria-label={t("ssValuesFor", { name })} title={t("ssValuesPh")}
          onChange={(e) => onAnswer({ ...answer, values: e.target.value, count: null, kind: answer?.kind === "stays" ? undefined : answer?.kind })} />
        <span className="seg" role="group" aria-label={t("ssKindFor", { name })}>
          {kinds.map(([k, label]) => <button key={k} type="button" className={`btn sm${answer?.kind === k ? " on" : ""}`} data-kind={k} aria-pressed={answer?.kind === k}
            onClick={() => onAnswer(k === "stays" ? { kind: k } : { ...answer, kind: k })}>{label}</button>)}
        </span>
      </div>
      {typed.trim() && <ReadLine reading={reading} onPut={(text) => onAnswer({ ...answer, values: text, count: null })} />}
    </div>
  );
}
const countOf = (r: ReadValues): number | null => (r.error || r.ask ? null : r.count);

/** What the way on waits for, in one line beside it. */
export function OpenLine({ open }: { open: string[] }) {
  const t = useT() as TFn;
  return open.length ? <span className="hint ss-open" role="status">{t("ssOpen")} {open.join(" · ")}</span> : null;
}
