/* Data's card while two tables or more are open: merge them into one - the rows one under the other, or side by side on
   key columns - with what it will give (rows, double rows, columns missing in one) and the button. The tables are those of
   the study on screen and of the other tabs (read from files); the result is a new table, the tables merged stay. */
import { marked } from "../../i18n/drawn";
import { useEffect, useState } from "react";
import { useT } from "../../i18n";
import { getPref, setPref } from "../../prefs";
import { sweepApi, type MergeSpec } from "../../sweeps/api";
import { notify, notifyError } from "../../sweeps/notify";
import { togetherOf } from "../../sweeps/readyTables";
import { useSweeps, type Study } from "../../sweeps/state";
import { mergeable } from "../../sweeps/mergeable";

const FOLDED = "sv3.swMergeFold";

export default function MergeCard({ study }: { study: Study }) {
  const studies = useSweeps((s) => s.studies), active = useSweeps((s) => s.active);
  const all = mergeable(studies, active);
  return all.length < 2 ? null : <Card key={study.tableId} study={study} all={all} />;
}

function Card({ study, all }: { study: Study; all: ReturnType<typeof mergeable> }) {
  const t = useT();
  const local = all.filter((x) => !x.path).length;
  // ticked: this tab's own; another tab's when this one alone has nothing to merge with - a press changes either
  const [flip, setFlip] = useState<string[]>([]);
  const ticked = (x: (typeof all)[number]) => (!x.path || local < 2) !== flip.includes(x.table.id);
  const parts = all.filter(ticked);
  const [folded, setFolded] = useState(() => getPref(FOLDED) === "true");
  // already one under the other: the other way is what there is to ask for
  const [chosen, setHow] = useState<"concat" | "join" | null>(null);
  const how = chosen ?? (togetherOf(study) ? "join" : "concat");
  const [keys, setKeys] = useState<string[]>([]);
  const [addSource, setAddSource] = useState(true);
  const [source, setSource] = useState("_source");
  const [dedupe, setDedupe] = useState(false);
  const [busy, setBusy] = useState(false);
  const [pv, setPv] = useState<{ rows: number; partial: string[]; common: string[]; error: string; repeated?: { name: string; rows: number }[] } | null>(null);
  const spec: MergeSpec = { names: parts.map((x) => x.table.name), how, keys, source: how === "concat" && addSource ? source.trim() : "", dedupe };
  const key = JSON.stringify([parts.map((x) => x.table.id), spec]);
  useEffect(() => {
    if (folded || parts.length < 2) { setPv(null); return; }
    let live = true;
    const h = window.setTimeout(() => sweepApi.combinePreview(parts.map((x) => x.table.id), spec).then((r) => live && setPv(r)).catch(() => live && setPv(null)), 150);
    return () => { live = false; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, folded]);
  const create = async () => {
    setBusy(true);
    try {
      // a table of another tab is read into this one first
      const ids: string[] = [];
      for (const x of parts) {
        if (!x.path) { ids.push(x.table.id); continue; }
        await useSweeps.getState().addTable(x.path);
        const st = useSweeps.getState(), s = st.studies[st.active];
        ids.push(s.tables[s.use].id);
      }
      await useSweeps.getState().mergeTables(ids, spec);
      notify(t("swMergedNew", { n: parts.length }));
    } catch (e) { notifyError(e); }
    finally { setBusy(false); }
  };
  const fold = () => { setPref(FOLDED, !folded); setFolded(!folded); };
  return (
    <section className="sw-merge" aria-label={t("swMergeTitle")}>
      <button className="sw-merge-head" aria-expanded={!folded} onClick={fold}><b>{t("swMergeCard", { n: all.length })}</b><span aria-hidden="true">{folded ? "▾" : "▴"}</span></button>
      {!folded && <>
        <div className="sw-merge-row">
          <div className="tp-merge-tables" role="group" aria-label={t("swMergeWhich")}>{all.map((x) => <label key={x.table.id} className="acheck"><input type="checkbox" checked={ticked(x)}
            onChange={() => setFlip(flip.includes(x.table.id) ? flip.filter((k) => k !== x.table.id) : [...flip, x.table.id])} /> <bdi>{x.table.name}</bdi></label>)}</div>
          <div className="sw-merge-ways" role="radiogroup" aria-label={t("swMergeHow")}>
            {(["concat", "join"] as const).map((w) => <label key={w} className="acheck"><input type="radio" name="sw-merge-how" value={w} checked={how === w} onChange={() => setHow(w)} /> {t(w === "concat" ? "swMergeConcat" : "swMergeJoin")}</label>)}
          </div>
        </div>
        <div className="sw-merge-row">
          {how === "join" && (
            <div className="sw-join-keys"><span className="hint">{t("swJoinKeys")}</span>
              {(pv?.common ?? []).map((c) => {
                const on = keys.includes(c);
                return <button key={c} className={`sw-pill${on ? " on" : ""}`} aria-pressed={on} title={c}
                  onClick={() => setKeys(on ? keys.filter((x) => x !== c) : [...keys, c])}>{c}</button>;
              })}</div>
          )}
          {how === "concat" && (
            <label className="acheck" title={t("swAddSourceHint")}>
              <input type="checkbox" checked={addSource} onChange={(e) => setAddSource(e.target.checked)} /> {t("swAddSource")}
              {addSource && <input className="sw-source-name" value={source} aria-label={t("swSourceName")} spellCheck={false} dir="ltr"
                onChange={(e) => setSource(e.target.value)} />}
            </label>
          )}
          <label className="acheck"><input type="checkbox" checked={dedupe} onChange={(e) => setDedupe(e.target.checked)} /> {t("tpDbOnce")}</label>
        </div>
        <div className="sw-merge-row">
          <button className="btn outline sm sw-merge-go" disabled={busy || parts.length < 2 || !!pv?.error || (how === "join" && !keys.length) || (how === "concat" && addSource && !source.trim())}
            onClick={create}>{t("swCreateMerged")}</button>
          {parts.length < 2 ? <span className="hint">{t("swMergeTickTwo")}</span> : pv && (pv.error ? <span className="sw-warn">{pv.error}</span> : (
            <span className="hint sw-merge-preview">{t("swMergePreview", { n: pv.rows.toLocaleString() })}
              {pv.partial.length > 0 && <> {t("swMergePartial", { list: pv.partial.join(", ") })}</>}</span>
          ))}
          {how === "join" && pv?.repeated?.map((x) => <span key={x.name} className="sw-warn">{t("tpDtRepeated", { name: marked`\u2068${x.name}\u2069`, rows: x.rows.toLocaleString() })}</span>)}
        </div>
      </>}
    </section>
  );
}
