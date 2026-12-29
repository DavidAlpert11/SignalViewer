/* D5: an input's row on the start screen - its values to run (as people say them, understood beside the box) and who
   sets it: *It is chosen* / *Must hold in all* / it stays as it is. The app never picks; what is open is said by the
   way on. Used under a pasted line (StartCommand) and in *Build it with me* (StartBuild). */
import { roleName } from "../../sweeps/columnRoles";
import { useEffect, useMemo } from "react";
import { useT, type TFn } from "../../i18n";
import type { ReadValues } from "../../sweeps/helpApi";
import { oneInput } from "../../sweeps/example";
import type { Answer, Kind } from "../../sweeps/startLine";
import { oneWord, wordsOnly } from "../../sweeps/setup";
import { useReadValues } from "../../sweeps/useHelp";
import { ReadLine } from "./FieldHelp";
import { Example } from "./Example";

export function InputAnswer({ name, value, answer, onAnswer, now, first }: { name: string; answer?: Answer; onAnswer: (a: Answer) => void;
  /** the value it has in the line; none in *Build it with me*, where nothing can stay */
  value?: string; now?: boolean;
  /** the first one still to be said: its kinds are explained, a line each */
  first?: boolean }) {
  const t = useT();
  const typed = answer?.values ?? "";
  const own = useMemo(() => oneInput(name, value), [name, value]);             // the example is made of the line's own value
  // words are values of a scenario, and of any input when they stand one after another, or when the line has a word there
  const reading = useReadValues(typed, answer?.kind === "hold" || answer?.kind === "assume" || wordsOnly(typed) || (!!value && oneWord(value)));
  useEffect(() => {
    if (reading && reading.typed.trim() === typed.trim() && (answer?.count ?? null) !== countOf(reading)) onAnswer({ ...answer, count: countOf(reading) });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when what was understood changes
  }, [reading]);
  const kinds: [Kind, string][] = [["param", t(roleName("param").one)], ["hold", t(roleName("hold").one)], ["assume", t(roleName("assume").one)], ...(value !== undefined ? [["stays", t("ssKeep", { value })] as [Kind, string]] : [])];
  const explain = !!first && !!now && !answer?.kind;
  const say = (k: Kind) => t(k === "stays" ? "ssSayStays" : (`ecSay_${k}` as "ecSay_param"));
  const choose = (k: Kind) => onAnswer(k === "stays" ? { kind: k } : { ...answer, kind: k });
  return (
    <div className="ss-input" data-input={name} data-open={now ? "1" : undefined}>
      <div className="ss-input-row">
        <input className="su-in ss-values" dir="auto" value={typed} placeholder={t("plEnvelope")} aria-label={t("ssValuesFor", { name })} title={t("ssValuesPh")}
          onChange={(e) => onAnswer({ ...answer, values: e.target.value, count: null, assumed: undefined, kind: answer?.kind === "stays" ? undefined : answer?.kind })} />
        <Example say="values" field="values" column={name} study={own} />
        {!explain && <span className="seg" role="group" aria-label={t("ssKindFor", { name })}>
          {kinds.map(([k, label]) => <button key={k} type="button" className={`btn sm${answer?.kind === k ? " on" : ""}`} data-kind={k} aria-pressed={answer?.kind === k} title={say(k)} onClick={() => choose(k)}>{label}</button>)}
        </span>}
      </div>
      {explain && <div className="ss-kinds" role="group" aria-label={t("ssKindFor", { name })}>
        {kinds.map(([k, label]) => <button key={k} type="button" className="ss-kind" data-kind={k} aria-pressed={false} onClick={() => choose(k)}><b>{label}</b> <span className="hint">{say(k)}</span></button>)}</div>}
      {answer?.kind === "assume" && (reading?.count ?? 0) > 1 && <div className="ss-assumed" role="group" aria-label={t("ecAssumeAsk")}><span>{t("ecAssumeAsk")}</span>
        {reading!.values.slice(0, 12).map((v) => <button key={String(v)} type="button" className={`chipbtn${answer.assumed === String(v) ? " on" : ""}`} data-assumed={String(v)} aria-pressed={answer.assumed === String(v)}
          onClick={() => onAnswer({ ...answer, assumed: String(v) })}><bdi>{String(v)}</bdi></button>)}</div>}
      {typed.trim() && <ReadLine reading={reading} onPut={(text) => onAnswer({ ...answer, values: text, count: null, assumed: undefined })} />}
    </div>
  );
}
const countOf = (r: ReadValues): number | null => (r.error || r.ask ? null : r.count);

/** What the way on waits for, in one line beside it. */
export function OpenLine({ open }: { open: string[] }) {
  const t = useT() as TFn;
  return open.length ? <span className="hint ss-open" role="status">{t("ssOpen")} {open.join(" · ")}</span> : null;
}
