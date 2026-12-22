/* EV0c (owner, 2026-12-12): the Columns step of a study run from the app - the definition. The columns its runs will
   write, before any table exists (or beside the table it was started from): each one's role, and for the inputs the
   envelope - the values to run as typed (MATLAB-style: `1:1:15, 18`) and their count; the tiles *In the envelope* and
   *Not run yet*; the side holds the linked parameters and the conditions on the inputs. Every edit is the study
   file's own blocks (sweeps/setup.ts) through editStudy - one Undo with the tables. Only what the runs are: how to
   run them and round 1 are Next runs' (after the Goal - owner, 2026-12-12). */
import { useState } from "react";
import { fmtInt, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notifyError } from "../../sweeps/notify";
import { useCommands } from "../../sweeps/commands";
import { goFlow } from "../../sweeps/goFlow";
import { usePool } from "../../sweeps/pool";
import { addColumns, badLinks, headerNames, linkGroups, mcOf, paramNames, parseValues, planColumns, readiness, removeColumn, seedsText, setEnvelope, setLink, setPlanRole, setSource,
  type PlanRole } from "../../sweeps/setup";
import MonteCarloSection from "./MonteCarloSection";
import { baseOf, roleList, thClass } from "../../sweeps/columnRoles";
import { chooseMany, prompt } from "../Overlays";
import { Stat } from "./Shape";
import { Field } from "./Field";
import { SourceCell } from "./CommandPreview";
import { ColumnsFileButton } from "./ColumnsFile";
import { TreeEditor } from "./OptionsEditor";

/** The opened table's roles (sweeps/columnRoles.ts), identifiers left out: the app makes the run ids. */
const ROLES = roleList("plan") as { r: PlanRole; key: TKey; tip: TKey }[];
/** an input: its envelope (values to run) is typed here */
const isInput = (r: PlanRole) => baseOf(r) === "param" || baseOf(r) === "hold";

/** A text field written when it is left; the stored value shown again after an undo (key = the value). */
function Cell({ value, onDone, label, ph, className }: { value: string; onDone: (v: string) => void; label: string; ph?: string; className?: string }) {
  return <input key={value} className={`su-in${className ? " " + className : ""}`} defaultValue={value} aria-label={label} placeholder={ph} dir="ltr"
    onBlur={(e) => { if (e.target.value !== value) onDone(e.target.value); }} onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />;
}

export default function PlanColumns() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((x) => x.study);
  const guess = useStudyPanel((x) => x.guess);
  const path = useStudyPanel((x) => x.path);
  const [adding, setAdding] = useState(false);
  const [files, setFiles] = useState(false);              // the File column, for a program whose values are fields of a file
  // EV1: the envelope counted by the server (linked parameters, the conditions, what was proposed) - never listed here
  const { pool, error: poolError } = usePool(study, path);
  const found = useCommands(Object.keys(study?.launcher?.sources ?? {}).length > 0).p?.sources ?? [];
  if (!study) return null;
  const cols = planColumns(study), r = readiness(study), mc = mcOf(study);
  const src = study.launcher?.sources ?? {}, withFiles = files || Object.keys(src).length > 0;
  const inputs = cols.filter((c) => isInput(c.role)).map((c) => c.name);
  const width = ROLES.length + (withFiles ? 5 : 4);
  const sent = (study.history ?? []).reduce((a, h) => a + (h.proposals?.length ?? 0), 0) * r.combos;
  const about = (n: number) => (pool?.estimated ? t("plAbout", { n: fmtInt(n, lang) }) : fmtInt(n, lang));
  // a parameter with no values typed yet is not "continuous" (the student's review C2): say what is missing
  const inEnvelope = r.missing.includes("range") ? t("plNoValuesYet")
    : pool ? (pool.runs !== null ? about(pool.runs) : t("plContinuous"))
    : r.fullRuns !== null ? fmtInt(r.fullRuns, lang) : paramNames(study).length ? t("plContinuous") : "–";
  const notRun = pool ? (pool.remaining_runs !== undefined && pool.runs !== null ? about(pool.remaining_runs) : "–")
    : r.fullRuns !== null ? fmtInt(Math.max(0, r.fullRuns - sent), lang) : "–";
  const countOf = (c: { name: string; count: number | null }) => pool?.params.find((x) => x.name === c.name)?.count ?? c.count;
  const seen = Object.fromEntries([...(guess?.params ?? []), ...(guess?.scenarios ?? [])].map((x) => [x.name, x.values]));
  const paste = async () => {
    const line = await prompt(t("plPasteTitle"), t("plPasteLabel"), "");
    const names = line ? headerNames(line) : [];
    if (!names.length) return;
    try {
      const { roles } = await studyApi.fromHeader(names);
      editStudy((x) => addColumns(x, Object.fromEntries(names.map((n) => [n, ({ param: "param", hold: "hold", output: "output", mc_seed: "mc_seed" } as Record<string, PlanRole>)[roles[n]] ?? "ignore"]))));
    } catch (e) { notifyError(e); }
  };
  return (
    <div className="sw-study sw-plan" data-part="setup" data-missing={r.missing.join(" ")} style={{ gridTemplateColumns: "280px minmax(0, 1fr)" }}>
      <aside className="side sw-left" aria-label={t("swStepColumns")}><div className="sw-left-body"><PlanSide /></div></aside>
      <main className="sw-center sw-plan-center">
        <div className="sw-toolrow" role="toolbar" aria-label={t("swStepColumns")}>
          <button className="btn outline pl-add" onClick={() => setAdding(true)}><Icon.Plus width={14} height={14} /> {t("plAddColumn")}</button>
          <button className="btn outline pl-paste" onClick={() => { void paste(); }}>{t("plPaste")}…</button>
          <ColumnsFileButton />
          {/* off by default: only for a program whose values are fields of a file; with one set it stays */}
          {!Object.keys(src).length && <button className={`btn outline pl-files${files ? " on" : ""}`} aria-pressed={files} title={t("suSourcesTip")} onClick={() => setFiles(!files)}>{t("plFiles")}</button>}
          <span className="spacer" />
          <Field value={study.name ?? ""} label={t("suName")} ph={t("suNamePh")} className="su-name pl-name" onDone={(v) => editStudy((x) => ({ ...x, name: v }))} />
        </div>
        <div className="sw-shape sw-shape-bar">
          <Stat label={t("plInEnvelope")} value={<span className="pl-in-envelope">{inEnvelope}</span>} />
          <Stat label={t("plNotRun")} value={<span className="pl-not-run">{notRun}</span>} />
          <Stat label={t("swRoleParam")} value={cols.filter((c) => baseOf(c.role) === "param").length} />
          <Stat label={t("swCombos")} value={r.combos} />
        </div>
        <div className="sw-table-wrap">
          <table className="sw-table sw-roles pl-cols">
            <thead><tr><th>{t("swColumn")}</th>
              {ROLES.map(({ r: role, key, tip }) => <th key={role} className={thClass(role)} title={t(tip)}>{t(key)}</th>)}
              <th title={t("plEnvelopeTip")}>{t("plEnvelope")}</th><th>{t("plCount")}</th>{withFiles && <th title={t("suSourcesTip")}>{t("plFile")}</th>}<th /></tr></thead>
            <tbody>
              {cols.map((c) => (
                <tr key={c.name} data-col={c.name} data-role={c.role} className={c.role === "ignore" ? "sw-unused" : ""}>
                  <td className="sw-col-name"><Cell value={c.name} label={t("swColumn")} onDone={(v) => {
                    const n = v.trim();
                    if (!n || n === c.name) return;
                    editStudy((x) => { const text = c.text; x = removeColumn(x, c.name); x = setPlanRole(x, n, c.role); if (src[c.name]) x = setSource(x, n, src[c.name]); return text ? setEnvelope(x, n, text) : x; });
                  }} /></td>
                  {ROLES.map(({ r: role }) => (
                    <td key={role} className="sw-radio"><input type="radio" name={`plan-${c.name}`} checked={c.role === role} aria-label={`${c.name}: ${role}`}
                      onChange={() => editStudy((x) => { x = setPlanRole(x, c.name, role); return isInput(role) ? x : setSource(x, c.name, ""); })} /></td>
                  ))}
                  <td className="pl-envelope">{isInput(c.role)
                    ? <Cell value={c.text} label={t("plEnvelope")} className="pl-text"
                        ph={seen[c.name] ? t("plSeen", { list: seen[c.name]!.slice(0, 6).join(", ") }) : c.role === "param" ? "1:1:15, 18" : c.role === "option" ? "A, B" : "0, 5, 10"}
                        onDone={(v) => editStudy((x) => setEnvelope(x, c.name, v))} />
                    : <span className="hint">{t(c.role === "output" ? "plWritten" : "plNotUsed")}</span>}</td>
                  <td className="num pl-count">{isInput(c.role) ? (countOf(c) === null ? (c.text ? t("plContinuous") : "–") : fmtInt(countOf(c)!, lang)) : ""}</td>
                  {withFiles && <td className="pl-file">{isInput(c.role) && <SourceCell name={c.name} all={inputs} found={found} />}</td>}
                  <td><button className="iconbtn" aria-label={t("suRemove", { name: c.name })} title={t("suRemove", { name: c.name })}
                    onClick={() => editStudy((x) => removeColumn(x, c.name))}>×</button></td>
                </tr>
              ))}
              {/* MC: the seed column is the app's - its values are Monte Carlo's seeds (at the side), never typed here */}
              {mc && <tr className="pl-mc-row" data-col={mc.column} data-role="mc_seed" title={t("mcSeedRowHint")}>
                <td className="sw-col-name"><span className="sw-ellipsis">{mc.column}</span></td>
                {ROLES.map(({ r: role }) => <td key={role} className="sw-radio"><input type="radio" disabled checked={role === "mc_seed"} aria-label={`${mc.column}: ${role}`} /></td>)}
                <td className="pl-envelope hint pl-mc-seeds">{t("mcSeedRow", { seeds: "" })}<bdi dir="ltr">{seedsText(mc.seeds)}</bdi></td>
                <td className="num pl-count">{fmtInt(mc.count, lang)}</td>{withFiles && <td />}<td /></tr>}
              {adding && <tr><td colSpan={width}><Cell value="" label={t("swColumn")} ph={t("plNewColumn")} className="pl-new"
                onDone={(v) => { setAdding(false); const n = v.trim(); if (n) editStudy((x) => setPlanRole(x, n, "param")); }} /></td></tr>}
              {!cols.length && !adding && <tr><td colSpan={width} className="hint pl-empty">{t("plEmpty")}</td></tr>}
            </tbody>
          </table>
        </div>
        {poolError && <p className="sw-warn pl-pool-error" role="alert">{poolError}</p>}
        <p className="hint pl-hint">{t("plHint")}</p>
        <p className="hint pl-round-where">{t("plRoundWhere")} <button className="linklike pl-to-next" onClick={() => goFlow("next")}>{t("swCenterNext")} →</button></p>
        <div className="card-next pl-next"><button className="btn outline pl-to-goal" onClick={() => goFlow("goal")}>{t("plToGoal")} →</button></div>
      </main>
    </div>
  );
}

/** The side: parameters that move together, and the conditions the inputs must meet. */
function PlanSide() {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const groups = linkGroups(study), bad = new Set(badLinks(study));
  const free = paramNames(study).filter((n) => !study.search?.params?.[n]?.link);
  const link = async () => {
    const names = await chooseMany(t("plLinkTitle"), t("plLinkLabel"), paramNames(study).map((n) => ({ value: n, label: n })), []);
    if (!names || names.length < 2) return;
    const used = new Set(Object.keys(groups));
    const g = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").find((x) => !used.has(x)) ?? String(used.size + 1);
    editStudy((x) => setLink(x, names, g));
  };
  return (
    <div className="sw-side-step">
      <p className="sw-step-intro">{t("plLead")}</p>
      <details className="sw-fold pl-links" open>
        <summary><b>{t("plLinked")}</b> <span className="hint">{Object.keys(groups).length}</span></summary>
        {Object.entries(groups).map(([g, ns]) => (
          <div key={g} className={`pl-link${bad.has(g) ? " warn" : ""}`} data-link={g}>
            <span>{ns.join(" ↔ ")}</span>
            <button className="linklike" onClick={() => editStudy((x) => setLink(x, ns, null))}>{t("plUnlink")}</button>
            {bad.has(g) && <p className="sw-warn">{t("plLinkCounts")}</p>}
          </div>
        ))}
        {!Object.keys(groups).length && <p className="hint">{t("plLinkedHint")}</p>}
        <button className="btn outline sm pl-link-add" disabled={paramNames(study).length < 2 || free.length + Object.keys(groups).length < 2}
          onClick={() => { void link(); }}>{t("plLink")}…</button>
      </details>
      {/* SX3: the design choices of a study run from the app - values from each parameter's envelope as typed */}
      <MonteCarloSection />
      <TreeEditor tree={study.options} params={planColumns(study).filter((c) => c.role === "param").map((c) => ({ name: c.name, values: parseValues(c.text) }))}
        onChange={(tree) => editStudy((x) => { const n = { ...x }; if (tree) n.options = tree; else delete n.options; return n; })} />
      <details className="sw-fold pl-conds" open>
        <summary><b>{t("plConditions")}</b> <span className="hint">{(study.search?.constraints ?? []).length}</span></summary>
        <p className="hint">{t("plConditionsHint")}</p>
        <textarea key={(study.search?.constraints ?? []).join("\n")} className="su-in pl-cond-text" dir="ltr" rows={3} spellCheck={false}
          aria-label={t("plConditions")} placeholder={t("suConstraintsPh")} defaultValue={(study.search?.constraints ?? []).join("\n")}
          onBlur={(e) => {
            const v = e.target.value.split(/[\n;]/).map((c) => c.trim()).filter(Boolean);
            if (v.join("\n") !== (study.search?.constraints ?? []).join("\n"))
              editStudy((x) => ({ ...x, search: { params: x.search?.params ?? {}, ...x.search, constraints: v } }));
          }} />
      </details>
    </div>
  );
}

