/* CMP-1 (d): tolerances learned from the good runs that are open - proposed, shown, and set only when accepted. A signal that has a
   tolerance of its own keeps it. (Its key in the panel is the files compared: other runs, another proposal.) */
import { useState } from "react";
import { api, type CompareAllRow, type Tolerances, type TolProposal } from "../api";
import { fmtNum, translate, useT } from "../i18n";
import { useApp } from "../store";
import { signalUnit } from "../units";

const SHOWN = 8;

export default function TolPropose({ runs, rows, windows, tols, setTols }: {
  runs: string[]; rows: CompareAllRow[]; windows: Record<string, [number, number]> | null; tols: Tolerances; setTols: (t: Tolerances) => void;
}) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const all = useApp((s) => s.runs);
  const [got, setGot] = useState<TolProposal[] | null>(null);
  const [busy, setBusy] = useState(false);
  const ask = async () => {
    setBusy(true);
    try { setGot((await api.proposeTolerances(runs, rows.flatMap((r) => (r.sigs && !r.error ? [r.sigs] : [])), windows)).proposed); }
    catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    finally { setBusy(false); }
  };
  const mine = (p: TolProposal) => { const e = tols.signals[p.name]; return !!e && (e.abs !== undefined || e.pct !== undefined || e.pct_range !== undefined || !!e.time || !!e.skip); };
  const accept = () => {
    const set = (got ?? []).filter((p) => !mine(p));
    setTols({ ...tols, signals: { ...tols.signals, ...Object.fromEntries(set.map((p) => [p.name, { ...tols.signals[p.name], abs: p.abs }])) } });
    setGot(null);
    useApp.getState().toast({ kind: "info", text: translate(lang, "tolProposeSet", { n: set.length }),
      action: { label: t("undo"), run: () => {                      // (what was typed since stays)
        const now = useApp.getState().compareTol, signals = { ...now.signals };
        for (const p of set) if (signals[p.name]?.abs === p.abs) { const { abs: _, ...rest } = signals[p.name]; if (Object.keys(rest).length) signals[p.name] = rest; else delete signals[p.name]; }
        setTols({ ...now, signals });
      } } });
  };
  const unit = (p: TolProposal) => { const rid = runs.find((r) => all.some((x) => x.id === r && x.signals.some((s) => s.name === p.name))); return rid ? signalUnit(all, `${rid}/${p.name}`) : null; };
  if (!got) return (
    <button className="btn outline sm tol-propose" disabled={busy || runs.length < 2 || !rows.length} title={t("tolProposeHint")} onClick={() => void ask()}>{t("tolPropose")}</button>
  );
  const n = Math.max(0, ...got.map((p) => p.n)), byRuns = got.some((p) => p.by === "runs"), kept = got.filter(mine).length;
  return (
    <section className="card tol-proposed" aria-label={t("tolPropose")}>
      <p className="card-meta">{t(byRuns ? "tolProposeRuns" : "tolProposeNoise", { n })}</p>
      <table className="data"><tbody>{got.slice(0, SHOWN).map((p) => (
        <tr key={p.name}><td>{p.name}</td><td className="num"><bdi dir="ltr">±{fmtNum(p.abs, lang, 6)}{unit(p) ? ` ${unit(p)}` : ""}</bdi></td></tr>))}
      </tbody></table>
      {got.length > SHOWN && <p className="hint">{t("tolProposeMore", { n: got.length - SHOWN })}</p>}
      {kept > 0 && <p className="hint">{t("tolProposeKept", { n: kept })}</p>}
      <div className="card-next">
        <button className="btn primary" disabled={got.length === kept} onClick={accept}>{t("tolProposeYes", { n: got.length - kept })}</button>
        <button className="btn outline" onClick={() => setGot(null)}>{t("cancel")}</button>
      </div>
    </section>
  );
}
