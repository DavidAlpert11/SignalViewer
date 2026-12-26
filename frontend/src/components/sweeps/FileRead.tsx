/* How a table's file is read, where it is not simply "the names, then a run in each row": what the app found by itself is said with its row (the
   server's sentences, svcore/sweep/noticed.py), one line of it is always there, what can be read in two ways is asked with a button for each, and *How the
   file is read* lets a person choose every one of the readings otherwise. The file is never changed; the choice is kept with the table (its recipe) and a wrong one is taken back here. */
import { marked } from "../../i18n/drawn";
import { useEffect, useState } from "react";
import { useT } from "../../i18n";
import { sweepApi, type FileRows, type HowRead } from "../../sweeps/api";
import type { TKey } from "../../i18n";
import { canChoose, rowsOf, rowsSaid } from "../../sweeps/fileRead";
import { said } from "../../sweeps/conclusion";
import { notifyError } from "../../sweeps/notify";
import { useSweeps, type Study } from "../../sweeps/state";
import { useEscape } from "../Overlays";
import { Icon } from "../../icons";

const WIDE = 9;

export function FileReadLink() {
  const t = useT();
  return <button className="linklike" data-act="file-read" onClick={() => useSweeps.setState({ readAsOpen: true })}>{t("frdLink")}</button>;
}

/** What the file was taken for, in one line - on Columns, where a file is met first, and on Results. */
export function ReadAsLine({ study, more }: { study: Study; more?: React.ReactNode }) {
  const t = useT(), xs = study.summary.readAs ?? [];
  if (!xs.length || study.studyTable) return null;
  return <p className="hint sw-read-as" data-testid="sw-read-as">{t("frdLine")} {xs.map((x) => <bdi key={x.text}>{said(t, x)}</bdi>).reduce<React.ReactNode[]>((l, x, i) => (i ? [...l, " · ", x] : [x]), [])}{canChoose(study) && <> · <FileReadLink /></>}{more && <> · {more}</>}</p>;
}

/** The file can be read in two ways: the question, and a button for each - the one taken until somebody answers says so. */
export function ReadAsks({ study }: { study: Study }) {
  const t = useT(), [busy, setBusy] = useState(false), asks = study.summary.asks ?? [];
  if (!asks.length || study.studyTable) return null;
  const take = async (table: string | undefined, read: HowRead) => { setBusy(true); try { await useSweeps.getState().readAs("", read, table ?? "", true); } catch (e) { notifyError(e); } finally { setBusy(false); } };
  return <div className="sw-warn sw-asks" role="group" aria-label={t("frdAsks")} data-testid="sw-asks">{asks.map((q) => (
    <div key={q.ask.text + (q.table ?? "")} className="sw-ask" data-code={q.ask.code}><span>{said(t, q.ask)}{q.table ? marked` (\u2068${q.table}\u2069)` : ""}</span>
      <span className="sw-ask-ways">{q.options.map((o, i) => <button key={o.say.text} className="btn outline sm" disabled={busy} data-now={i === q.now ? 1 : 0} onClick={() => { void take(q.table, o.read); }}>{said(t, o.say)}{i === q.now && <small> ({t("frdNow")})</small>}</button>)}</span></div>))}</div>;
}

/** ... and each thing in whole sentences, with its row, for who wants to see. */
export function FileReadNote({ study }: { study: Study }) {
  const t = useT(), [all, setAll] = useState(false);
  const xs = (study.tables[study.use]?.opened.read ?? []).filter((x) => x.code !== "n_asked");
  return <><ReadAsks study={study} /><ReadAsLine study={study} more={xs.length > 0 && <button className="linklike" data-act="file-read-all" aria-expanded={all} onClick={() => setAll(!all)}>{t(all ? "frdLess" : "frdWhat")}</button>} />
    {all && xs.length > 0 && <p className="hint sw-file-read" data-testid="sw-file-read">{xs.map((x) => `${said(t, x)}. `)}</p>}</>;
}

const LEFT: Record<string, TKey> = { sum: "frdSum", total: "frdSum", mean: "frdMean", limit: "frdLimit", heading: "frdText", note: "frdText", noinputs: "frdNoInputs", chosen: "frdByHand" };
const numbers = (x: string): number[] => x.split(/[,;\s]+/).map((v) => Number(v.replace("\u2212", "-"))).filter((v, i, l) => l[i] !== undefined && Number.isFinite(v));

export default function FileReadDialog({ study, onClose }: { study: Study; onClose: () => void }) {
  const t = useT();
  useEscape(onClose);
  const [path, setPath] = useState(""), [got, setGot] = useState<FileRows | null>(null), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  // what is chosen by hand: the file's own `read`, changed here a key at a time
  const [read, setRead] = useState<HowRead>({}), [drop, setDrop] = useState(""), [missing, setMissing] = useState(""), [unitOf, setUnitOf] = useState("");
  useEffect(() => {
    let live = true;
    sweepApi.fileRows(study.tableId, path).then((r) => { if (!live) return; setGot(r); setRead(r.read); setDrop(rowsSaid(r.read.drop ?? [])); setMissing((r.read.missing ?? r.found.missing?.map((x) => x.value) ?? []).filter((x, i, l) => l.indexOf(x) === i).join(", ")); setUnitOf(r.columns[0] ?? ""); setError(""); }).catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [study.tableId, path]);
  const set = <K extends keyof HowRead>(k: K, v: HowRead[K]) => setRead((x) => { const y = { ...x }; if (v === undefined) delete y[k]; else y[k] = v; return y; });
  const take = async (r: HowRead) => {
    if (!got) return;
    setBusy(true); setError("");
    try { await useSweeps.getState().readAs(got.path, r); onClose(); } catch (e) { setError((e as Error).message); notifyError(e); setBusy(false); }
  };
  const row = read.header ?? got?.header ?? 0, f = got?.found;
  const shownMissing = (f?.missing ?? []).map((x) => x.value).filter((x, i, l) => l.indexOf(x) === i).join(", ");
  const mine = (): HowRead => {
    const y = { ...read }, rows = rowsOf(drop), codes = numbers(missing);
    if (rows.length) y.drop = rows; else delete y.drop;
    if (read.missing !== undefined || missing.trim() !== shownMissing) y.missing = codes;
    return y;
  };
  const blanks = f?.filled ?? f?.blanks, iso = (x: string | number) => marked`\u2068${x}\u2069`;
  // rows the app left out, and those a person already said are runs
  const left = [...(f?.left ?? []).filter((x) => x.kind !== "chosen"), ...(read.keep ?? []).filter((r) => !(f?.left ?? []).some((x) => x.row === r)).map((r) => ({ row: r, kind: "", first: "" }))].sort((a, b) => a.row - b.row);
  const cells = (c: string, as: "numbers" | "words" | "yesno" | undefined) => { const y = { ...(read.cells ?? {}) }; if (as) y[c] = as; else delete y[c]; set("cells", Object.keys(y).length ? y : undefined); };
  const unit = read.units?.[unitOf] ?? got?.units_of[unitOf] ?? "";
  return (
    <div className="scrim" onMouseDown={onClose}>
      <div className="dialog frd" role="dialog" aria-label={t("frdTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("frdTitle")}</h2><button className="iconbtn" aria-label={t("close")} onClick={onClose}><Icon.X /></button></div>
        <div className="dialog-body">
          {got && got.files.length > 1 && <select className="su-in" aria-label={t("tpDtTable")} value={got.path} onChange={(e) => setPath(e.target.value)}>{got.files.map((x) => <option key={x} value={x}>{x.split(/[\\/]/).pop()}</option>)}</select>}
          {f?.sheets && <label className="frd-way"><span>{t("frdSheet")}</span><select className="su-in" data-act="frd-sheet" value={f.sheets.name} disabled={busy} onChange={(e) => { void take({ sheet: e.target.value }); }}>{f.sheets.names.map((x) => <option key={x} value={x}>{x}</option>)}</select></label>}
          <p>{t("frdPick")}</p>
          {got && <div className="frd-rows" dir="ltr"><table>
            <tbody>{got.rows.map((r, i) => <tr key={i} data-row={i + 1} className={i + 1 === row ? "names" : i + 1 < row ? "above" : got.units === i + 1 && row === got.header ? "units" : (f?.left ?? []).some((x) => x.row === i + 1) && !read.keep?.includes(i + 1) ? "above" : ""} onClick={() => set("header", i + 1)}>
              <th><label><input type="radio" name="frd-row" checked={i + 1 === row} aria-label={t("frdRow", { n: i + 1 })} onChange={() => set("header", i + 1)} /> {i + 1}</label></th>
              {r.slice(0, WIDE).map((c, k) => <td key={k}><bdi>{c}</bdi></td>)}{r.length > WIDE && <td>…</td>}</tr>)}</tbody></table></div>}
          {got && f && <div className="frd-ways">
            <label className="frd-way"><span>{t("frdMark")}</span>
              <select className="su-in" data-act="frd-mark" value={read.decimal ?? ""} onChange={(e) => { set("decimal", (e.target.value || undefined) as HowRead["decimal"]); set("marks", undefined); set("each", undefined); }}><option value="">{t("frdAutoMark", { mark: iso(got.decimal) })}</option><option value=",">{t("frdMarkComma")}</option><option value=".">{t("frdMarkPoint")}</option></select></label>
            {left.map((x) => <label key={x.row} className="frd-check"><input type="checkbox" data-left={x.row} checked={!read.keep?.includes(x.row)} onChange={(e) => { const y = (read.keep ?? []).filter((r) => r !== x.row); if (!e.target.checked) y.push(x.row); set("keep", y.length ? y : undefined); }} />
              <span>{t("frdLeft", { row: x.row })}{LEFT[x.kind] && ` (${t(LEFT[x.kind])})`}{x.first && <>: <bdi>{x.first}</bdi></>}</span></label>)}
            <label className="frd-way"><span>{t("frdDrop")}</span><input className="su-in" dir="ltr" data-act="frd-drop" placeholder="21, 30-32" value={drop} onChange={(e) => setDrop(e.target.value)} /></label>
            {(blanks || read.fill !== undefined) && <label className="frd-check"><input type="checkbox" data-act="frd-fill" checked={read.fill ?? !!f.filled} onChange={(e) => set("fill", e.target.checked)} /> <span>{blanks ? t("frdFill", { list: iso(blanks.columns.join(", ")) }) : t("frdFillAny")}</span></label>}
            {(f.joined || read.join !== undefined) && <label className="frd-check"><input type="checkbox" data-act="frd-join" checked={read.join ?? true} onChange={(e) => set("join", e.target.checked)} /> <span>{t("frdJoin")}{f.joined?.[0] && <>: <bdi>{f.joined[0].was} = {f.joined[0].to}</bdi></>}</span></label>}
            {(f.blocks || read.blocks !== undefined) && <label className="frd-check"><input type="checkbox" checked={read.blocks ?? true} onChange={(e) => set("blocks", e.target.checked)} /> <span>{t("frdBlocks")}</span></label>}
            {[...(f.undressed ?? []).map((x) => ({ c: x.column, cell: x.cell })), ...(f.as_words ?? []).map((c) => ({ c, cell: "" }))].map((x) => <label key={x.c} className="frd-check"><input type="checkbox" data-cells={x.c} checked={read.cells?.[x.c] !== "words"} onChange={(e) => cells(x.c, e.target.checked ? undefined : "words")} /> <span>{t("frdNumbers", { c: iso(x.c) })}{x.cell && <>: <bdi>{x.cell}</bdi></>}</span></label>)}
            {(f.words ?? []).filter((x) => x.cell).map((x) => <label key={x.column} className="frd-check"><input type="checkbox" data-cells={x.column} checked={read.cells?.[x.column] === "numbers"} onChange={(e) => cells(x.column, e.target.checked ? "numbers" : undefined)} /> <span>{t("frdNumbers", { c: iso(x.column) })}: <bdi>{x.cell}</bdi></span></label>)}
            {[...new Set([...got.verdicts, ...(f.yesno ?? [])])].map((c) => <label key={c} className="frd-check"><input type="checkbox" data-cells={c} checked={read.cells?.[c] === "yesno"} onChange={(e) => cells(c, e.target.checked ? "yesno" : undefined)} /> <span>{t("frdYesNo", { c: iso(c) })}</span></label>)}
            <label className="frd-way"><span>{t("frdMissing")}</span><input className="su-in" dir="ltr" data-act="frd-missing" placeholder="-999" value={missing} onChange={(e) => setMissing(e.target.value)} /></label>
            <div className="frd-way"><span>{t("frdUnit")}</span><select className="su-in" aria-label={t("swColumn")} value={unitOf} onChange={(e) => setUnitOf(e.target.value)}>{got.columns.map((c) => <option key={c} value={c}>{c}</option>)}</select>
              <input className="su-in frd-unit" dir="ltr" data-act="frd-unit" aria-label={t("frdUnit")} value={unit} onChange={(e) => set("units", { ...(read.units ?? {}), [unitOf]: e.target.value })} /></div>
          </div>}
          {error && <p className="sw-warn" role="alert">{error}</p>}
          <p className="hint">{t("frdKept")}</p>
        </div>
        <div className="dialog-foot">
          {!!got && Object.keys(got.read).length > 0 && <button className="btn" disabled={busy} data-act="frd-auto" onClick={() => { void take({}); }}>{t("frdBack")}</button>}
          <button className="btn" onClick={onClose}>{t("cancel")}</button>
          <button className="btn primary" disabled={busy || !got} data-act="frd-take" onClick={() => { void take(mine()); }}>{t("frdTake")}</button></div>
      </div>
    </div>
  );
}
