/* Several tables of a study side by side on key columns, or one under the other: today's merge (it was the navigator's), in
   the strip's Details. Its result is a new table; the tables merged stay. */
import { marked } from "../../i18n/drawn";
import { useEffect, useState } from "react";
import { useT } from "../../i18n";
import { sweepApi, type MergeSpec } from "../../sweeps/api";
import { notify, notifyError } from "../../sweeps/notify";
import { useSweeps, type Study } from "../../sweeps/state";

export default function MergeBox({ study }: { study: Study }) {
  const t = useT();
  const [off, setOff] = useState<string[]>([]);
  const all = study.tables, parts = all.filter((x) => !off.includes(x.id) && (!x.merged || study.picked.includes(x.id)));
  const [how, setHow] = useState<"concat" | "join">("join");
  const [keys, setKeys] = useState<string[]>([]);
  const [addSource, setAddSource] = useState(true);
  const [source, setSource] = useState("_source");
  const [dedupe, setDedupe] = useState(false);
  const [busy, setBusy] = useState(false);
  const [pv, setPv] = useState<{ rows: number; partial: string[]; common: string[]; error: string; repeated?: { name: string; rows: number }[] } | null>(null);
  const spec: MergeSpec = { names: parts.map((x) => x.name), how, keys, source: how === "concat" && addSource ? source.trim() : "", dedupe };
  const key = JSON.stringify([parts.map((x) => x.id), spec]);
  useEffect(() => {
    if (parts.length < 2) { setPv(null); return; }
    let live = true;
    const h = window.setTimeout(() => sweepApi.combinePreview(parts.map((x) => x.id), spec).then((r) => live && setPv(r)).catch(() => live && setPv(null)), 150);
    return () => { live = false; window.clearTimeout(h); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const create = async () => {
    setBusy(true);
    try { await useSweeps.getState().mergeTables(parts.map((x) => x.id), spec); notify(t("swMergedNew", { n: parts.length })); }
    catch (e) { notifyError(e); }
    finally { setBusy(false); }
  };
  return (
    <section className="sw-merge" aria-label={t("swMergeTitle")}>
      <div className="tp-merge-tables" role="group">{all.filter((x) => !x.merged || study.picked.includes(x.id)).map((x) => <label key={x.id} className="acheck"><input type="checkbox" checked={!off.includes(x.id)}
        onChange={(e) => setOff(e.target.checked ? off.filter((k) => k !== x.id) : [...off, x.id])} /> <bdi>{x.name}</bdi></label>)}</div>
      {parts.length < 2 && <p className="hint">{t("swMergeTickTwo")}</p>}
      <label className="sw-row">{t("swMergeHow")}
        <select value={how} onChange={(e) => setHow(e.target.value as "concat" | "join")} aria-label={t("swMergeHow")}>
          <option value="join">{t("swMergeJoin")}</option><option value="concat">{t("swMergeConcat")}</option>
        </select></label>
      {how === "join" && (
        <div className="sw-join-keys"><span className="hint">{t("swJoinKeys")}</span>
          <div className="sw-hold-values">{(pv?.common ?? []).map((c) => {
            const on = keys.includes(c);
            return <button key={c} className={`sw-pill${on ? " on" : ""}`} aria-pressed={on} title={c}
              onClick={() => setKeys(on ? keys.filter((x) => x !== c) : [...keys, c])}>{c}</button>;
          })}</div></div>
      )}
      {how === "concat" && (
        <label className="acheck" title={t("swAddSourceHint")}>
          <input type="checkbox" checked={addSource} onChange={(e) => setAddSource(e.target.checked)} /> {t("swAddSource")}
          {addSource && <input className="sw-source-name" value={source} aria-label={t("swSourceName")} spellCheck={false} dir="ltr"
            onChange={(e) => setSource(e.target.value)} />}
        </label>
      )}
      <label className="acheck"><input type="checkbox" checked={dedupe} onChange={(e) => setDedupe(e.target.checked)} /> {t("tpDbOnce")}</label>
      {pv && (pv.error ? <p className="sw-warn">{pv.error}</p> : (
        <p className="hint sw-merge-preview">{t("swMergePreview", { n: pv.rows.toLocaleString() })}
          {pv.partial.length > 0 && <> {t("swMergePartial", { list: pv.partial.join(", ") })}</>}</p>
      ))}
      {how === "join" && pv?.repeated?.map((x) => <p key={x.name} className="sw-warn">{t("tpDtRepeated", { name: marked`\u2068${x.name}\u2069`, rows: x.rows.toLocaleString() })}</p>)}
      <button className="btn outline" disabled={busy || parts.length < 2 || !!pv?.error || (how === "join" && !keys.length) || (how === "concat" && addSource && !source.trim())}
        onClick={create}>{t("swCreateMerged")}</button>
    </section>
  );
}
