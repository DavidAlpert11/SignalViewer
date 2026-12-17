/* IV2: the local recording / file selector of an analysis (What changed, and the modes that build on it). Owner,
   2026-12-17: links act on work, analyses choose locally - this choice never changes the links or the groups, and a
   joined recording never stops the analysis from choosing one of its files. The choices come from
   recordings.ts `analysisTargets` (a recording, and indented under a joined one *whole recording* and each file);
   what to send for the one chosen: its `runIds` (`recording`), its id (`runs`), `signalInTarget` / `inTarget`. */
import { useT } from "../i18n";
import { targetName, type Target } from "../recordings";

/** Is the event in this target (the file it is in, and the joined recording that file belongs to)? */
const holds = (t: Target, ev: string | null) => !!ev && (t.id === ev || t.members.includes(ev));

export default function TargetSelect({ targets, value, onChange, className, label, none, word, event }: {
  targets: Target[]; value: string; onChange: (id: string) => void; className: string; label: string;
  /** a first choice for "none" (Compare with: none) */
  none?: string;
  /** each choice's words around its name (Compare with {rec}) */
  word?: (name: string) => string;
  /** the file the event is in: marked "(the event is here)" */
  event?: string | null;
}) {
  const t = useT();
  const byId = new Map(targets.map((x) => [x.id, x]));
  const name = (x: Target) => {
    const n = x.joined ? t("mrwWhole", { rec: targetName(x) }) : targetName(x);
    const w = word ? word(n) : n;
    return holds(x, event ?? null) ? t("mrwEventHere", { rec: w }) : w;
  };
  return (
    <select className={className} value={value} aria-label={label} onChange={(e) => onChange(e.target.value)}>
      {none !== undefined && <option value="">{none}</option>}
      {targets.map((x) => (
        // a file of a joined recording, indented under it (an em space: <option> takes no padding everywhere)
        <option key={x.id} value={x.id} data-of={x.of ?? ""} title={x.of ? t("mrwFileOf", { file: x.label, rec: targetName(byId.get(x.of) ?? x) }) : undefined}>
          {x.of ? `\u2003${name(x)}` : name(x)}</option>
      ))}
    </select>
  );
}
