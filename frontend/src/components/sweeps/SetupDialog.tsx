/* E5: a set-up taken into the study in hand - a template, another study, a columns file, a saved command: what is in it by
   part (Columns / Goal / Run, ticked), what goes, comes and changes, what happens to the rounds. One Undo. */
import { joined, marked } from "../../i18n/drawn";
import { isolated } from "../../sweeps/commandPresets";
import { useEffect, useState } from "react";
import { pickPath } from "../../store";
import { useT, type TFn, type TKey } from "../../i18n";
import { Icon } from "../../icons";
import { helpApi, type SetupParts } from "../../sweeps/helpApi";
import { PARTS, columnParts, deleteSetup, saveColumns, setupError, takeSetup, useSetupAsk, type Part, type Setup } from "../../sweeps/setups";
import { planColumns } from "../../sweeps/setup";
import { useStudyPanel } from "../../sweeps/studyStore";
import { STUDY_EXT } from "../../sweeps/studyFile";
import { notifyError } from "../../sweeps/notify";
import { goFlow } from "./FlowNav";
import { confirmAsk, useEscape } from "../Overlays";

const names = (xs: string[]) => marked`\u2068${xs.join(", ")}\u2069`;

/** What a part holds, in one line. */
function partText(t: TFn, p: SetupParts, part: Part): string {
  if (part === "columns") return joined(p.columns.map((c) => (c.text ? marked`\u2068${c.name} (${c.text})\u2069` : marked`\u2068${c.name}\u2069`)), ", ");
  if (part === "run") return (p.run.command as string[] | undefined)?.length ? marked`\u2066${isolated((p.run.command as string[]).join(" "))}\u2069` : t("ssSetupNoCommand");
  const g = p.goal as { optimize?: { column: string; direction: string }[]; formula?: string; limits?: string[]; requirements?: string[] };
  const best = [...(g.optimize ?? []).map((o) => t(o.direction === "max" ? "ssMax" : "ssMin", { name: marked`\u2068${o.column}\u2069` })), ...(g.formula ? [marked`\u2066${g.formula}\u2069`] : [])];
  const limits = [...(g.limits ?? []), ...(g.requirements ?? [])].map((x) => marked`\u2066${x}\u2069`);
  return [best.length ? t("ssSetupBest", { list: best.join(", ") }) : "", limits.length ? t("ssSetupLimits", { list: limits.join(", ") }) : ""].filter(Boolean).join(" · ") || t("ssSetupNoGoal");
}

export default function SetupDialog({ onClose }: { onClose: () => void }) {
  const t = useT();
  useEscape(onClose);
  const study = useStudyPanel((s) => s.study);
  const mode = useSetupAsk((s) => s.mode), saving = mode === "save";
  useEffect(() => () => useSetupAsk.setState({ mode: "take" }), []);          // (opened again from the menu: to take from one)
  const [all, setAll] = useState<Setup[] | null>(null);
  const [cur, setCur] = useState<Setup | null>(null);
  const [parts, setParts] = useState<SetupParts | null>(null), [error, setError] = useState("");
  const [on, setOn] = useState<Part[]>([]), [busy, setBusy] = useState(false);
  const list = () => helpApi.setups().then((r) => setAll(r.setups)).catch((e) => { setAll([]); notifyError(e); });
  useEffect(() => { void list(); }, []);
  useEffect(() => {
    setParts(null); setError("");
    if ((!cur && !saving) || !study) return;
    let live = true;
    helpApi.setupParts(cur ? { study, path: cur.path } : { setup: study }).then((p) => {
      if (!live) return;
      const e = (p as { error?: Parameters<typeof setupError>[1] }).error;
      if (e) setError(setupError(t, e)); else { setParts(p); setOn(mode === "take" ? p.has : columnParts(p.has)); }
    }).catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- another set-up chosen, or the study changed under the dialog
  }, [cur, study]);
  if (!study) return null;
  const fromFile = async () => {
    const p = await pickPath({ mode: "open", title: t("ssSetupFilePick"), exts: [STUDY_EXT, ".csv", ".txt", ".json"] });
    if (p) setCur({ name: p.split(/[\\/]/).pop() ?? p, path: p, has: [], kind: p.toLowerCase().endsWith(STUDY_EXT) ? "study" : "", whose: "example" });
  };
  const remove = async () => {
    if (!cur || !(await confirmAsk(t("ssDelete"), t("ssDeleteAsk", { name: marked`\u2068${cur.name}\u2069` })))) return;
    try { await deleteSetup(cur); setCur(null); await list(); } catch (e) { notifyError(e); }
  };
  const save = async () => { setBusy(true); try { if (await saveColumns(t, on)) onClose(); } finally { setBusy(false); } };
  const take = async (missing = false) => {
    if (!cur) return;
    setBusy(true);
    try { if (await takeSetup(t, { ...cur, kind: parts!.kind, name: cur.name || parts!.name }, on, missing)) { onClose(); if (!on.includes("columns") && on.includes("run")) goFlow("next"); else goFlow("columns"); } }
    catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  const columns = parts && !saving && on.includes("columns") ? parts : null;
  const mine = planColumns(study).length;
  const asks = mode === "load" && mine > 0 && on.includes("columns");      // (his columns are there: replace them, or add)
  const title = t(saving ? "ssSaveColumns" : mode === "load" ? "ssLoadColumns" : "ssSetupTitle");
  const change = (c: Record<string, string>) => marked`\u2068${c.name}\u2069 (\u2066${c.from || "-"}\u2069 → \u2066${c.to || "-"}\u2069)`;
  return (
    <div className="scrim" onMouseDown={onClose}>
      <div className="dialog su-setup" data-mode={mode} role="dialog" aria-label={title} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{title}</h2><button className="iconbtn" onClick={onClose} aria-label={t("close")}><Icon.X /></button></div>
        <div className="su-setup-body" data-one={saving ? "1" : undefined}>
          {!saving && <div className="su-setup-list" role="listbox" aria-label={title}>
            <button className="btn outline sm su-setup-file" onClick={() => { void fromFile(); }}>{t("ssSetupFile")}</button>
            {all && !all.some((x) => x.whose === "mine") && <p className="hint">{t("ssSetupNone")}</p>}
            {(["mine", "lab", "example"] as const).map((w) => {
              const xs = all?.filter((x) => x.whose === w && (mode !== "load" || x.has.includes("columns"))) ?? [];
              return xs.length > 0 && <div key={w} className="su-setup-group"><span className="eyebrow">{t(w === "mine" ? "ssSetupMine" : w === "lab" ? "ssSetupLab" : "ssSetupExample")}</span>
                {xs.map((x) => <button key={x.path} role="option" aria-selected={cur?.path === x.path} className={`sw-tpl-item${cur?.path === x.path ? " on" : ""}`} data-setup={x.name} title={x.path}
                  onClick={() => setCur(x)}><b>{x.name}</b><span className="hint">{x.has.length ? x.has.map((p) => t(`ssPart_${p}` as TKey)).join(" · ") : t("ssSetupBad")}</span></button>)}</div>;
            })}
          </div>}
          <div className="su-setup-what">
            {!cur && !saving ? <p className="hint">{t("ssSetupPick")}</p> : error ? <p className="sw-error" role="alert">{error}</p> : !parts ? <p className="hint">…</p> : <>
              {cur && <h3 dir="auto">{cur.name}</h3>}
              {PARTS.map((p) => {
                const has = parts.has.includes(p);
                return <label key={p} className={`acheck su-setup-part${has ? "" : " off"}`} data-part={p}>
                  <input type="checkbox" checked={on.includes(p)} disabled={!has} onChange={(e) => setOn(PARTS.filter((x) => (x === p ? e.target.checked : on.includes(x))))} />
                  <span><b>{t(`ssPart_${p}` as TKey)}</b> <span className="hint">{has ? partText(t, parts, p) : t("ssPartNot")}</span></span></label>;
              })}
              <div className="su-setup-does" role="status">
                {columns && <>
                  {columns.go.length > 0 && <p className="su-goes">{t("ssGo", { list: names(columns.go) })}</p>}
                  {columns.come.length > 0 && <p>{t("ssCome", { list: names(columns.come) })}</p>}
                  {columns.change.length > 0 && <p>{t("ssChange", { list: columns.change.map(change).join(", ") })}</p>}
                  {!columns.go.length && !columns.come.length && !columns.change.length && <p className="hint">{t("ssSame")}</p>}
                </>}
                {parts.rounds > 0 && <p>{columns?.go.length ? t("ssRounds", { n: parts.rounds, list: names(columns.go) }) : t("ssRoundsKept", { n: parts.rounds })}</p>}
                {parts.not_taken.length > 0 && <p className="hint">{t("ssLeft", { list: parts.not_taken.map((x) => t(`ssLeft_${x}` as TKey)).join(", ") })}</p>}
              </div>
            </>}
          </div>
        </div>
        <div className="dialog-foot">
          {!saving && cur?.whose === "mine" && <button className="btn outline su-setup-del" onClick={() => { void remove(); }}>{t("ssDelete")}</button>}
          <span className="spacer" />
          <button className="btn outline" onClick={onClose}>{t("cancel")}</button>
          {saving ? <button className="btn primary su-setup-save" disabled={busy || !parts || !on.length} onClick={() => { void save(); }}>{t("ssSaveGo")}</button>
            : asks ? <>
              <button className="btn outline su-setup-missing" disabled={busy || !parts} onClick={() => { void take(true); }}>{t("ssAddMissing")}</button>
              <button className="btn primary su-setup-take" disabled={busy || !parts} onClick={() => { void take(); }}>{t("ssReplace")}</button></>
              : <button className="btn primary su-setup-take" disabled={busy || !parts || !on.length} onClick={() => { void take(); }}>{t("ssTake")}</button>}
        </div>
      </div>
    </div>
  );
}
