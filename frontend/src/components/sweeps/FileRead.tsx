/* How a table's file is read, where it is not simply "the names, then a run in each row": what the app found by itself is said with its row (the
   server's sentences, svcore/sweep/layout.py), and *How the file is read* lets a person choose otherwise - the row of the names, what a comma is,
   blanks that mean "as above". The file is never changed; the choice is kept with the table (its recipe) and a wrong one is taken back here. */
import { useEffect, useState } from "react";
import { useT } from "../../i18n";
import { sweepApi, type FileRows, type HowRead } from "../../sweeps/api";
import { said } from "../../sweeps/conclusion";
import { notifyError } from "../../sweeps/notify";
import { useSweeps, type Study } from "../../sweeps/state";
import { useEscape } from "../Overlays";
import { Icon } from "../../icons";

const FEW = 2, WIDE = 9;

export function FileReadLink() {
  const t = useT();
  return <button className="linklike" data-act="file-read" onClick={() => useSweeps.setState({ readAsOpen: true })}>{t("frdLink")}</button>;
}

/** On Columns, where a file is met first: what of it is no run, and the way to say otherwise. */
export function FileReadNote({ study }: { study: Study }) {
  const t = useT(), [all, setAll] = useState(false);
  const xs = study.tables[study.use]?.opened.read ?? [];
  if (!xs.length) return null;
  return <p className="hint sw-file-read" data-testid="sw-file-read">{(all ? xs : xs.slice(0, FEW)).map((x) => `${said(t, x)}. `)}
    {!all && xs.length > FEW && <><button className="linklike" onClick={() => setAll(true)}>{t("frdMore", { n: xs.length - FEW })}</button> · </>}<FileReadLink /></p>;
}

export default function FileReadDialog({ study, onClose }: { study: Study; onClose: () => void }) {
  const t = useT();
  useEscape(onClose);
  const [path, setPath] = useState(""), [got, setGot] = useState<FileRows | null>(null), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [row, setRow] = useState(0), [comma, setComma] = useState<"" | "," | ".">(""), [fill, setFill] = useState<boolean | null>(null);
  useEffect(() => {
    let live = true;
    sweepApi.fileRows(study.tableId, path).then((r) => { if (!live) return; setGot(r); setRow(r.header); setComma(r.read.decimal ?? ""); setFill(r.read.fill ?? null); setError(""); }).catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [study.tableId, path]);
  const take = async (read: HowRead) => {
    if (!got) return;
    setBusy(true); setError("");
    try { await useSweeps.getState().readAs(got.path, read); onClose(); } catch (e) { setError((e as Error).message); notifyError(e); setBusy(false); }
  };
  const blanks = got?.found.filled ?? got?.found.blanks, asked = !!got && Object.keys(got.read).length > 0, mine = (): HowRead => ({ ...(got && (row !== got.header || got.read.header) ? { header: row } : {}), ...(comma ? { decimal: comma } : {}), ...(fill !== null ? { fill } : {}) });
  return (
    <div className="scrim" onMouseDown={onClose}>
      <div className="dialog frd" role="dialog" aria-label={t("frdTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("frdTitle")}</h2><button className="iconbtn" aria-label={t("close")} onClick={onClose}><Icon.X /></button></div>
        <div className="dialog-body">
          {got && got.files.length > 1 && <select className="su-in" aria-label={t("tpDtTable")} value={got.path} onChange={(e) => setPath(e.target.value)}>{got.files.map((f) => <option key={f} value={f}>{f.split(/[\\/]/).pop()}</option>)}</select>}
          <p>{t("frdPick")}</p>
          {got && <div className="frd-rows" dir="ltr"><table>
            <tbody>{got.rows.map((r, i) => <tr key={i} data-row={i + 1} className={i + 1 === row ? "names" : i + 1 < row ? "above" : got.units === i + 1 && row === got.header ? "units" : ""} onClick={() => setRow(i + 1)}>
              <th><label><input type="radio" name="frd-row" checked={i + 1 === row} aria-label={t("frdRow", { n: i + 1 })} onChange={() => setRow(i + 1)} /> {i + 1}</label></th>
              {r.slice(0, WIDE).map((c, k) => <td key={k}><bdi>{c}</bdi></td>)}{r.length > WIDE && <td>…</td>}</tr>)}</tbody></table></div>}
          {got && (got.found.commas || comma) && <label className="sw-field">{t("frdComma", { cell: `\u2066${got.found.commas?.cell ?? "1,234"}\u2069` })}
            <select className="su-in" value={comma} onChange={(e) => setComma(e.target.value as "" | "," | ".")}><option value="">{t("frdAuto")}</option><option value=",">{t("frdDecimal")}</option><option value=".">{t("frdThousands")}</option></select></label>}
          {got && (blanks || fill !== null) && <label className="frd-check"><input type="checkbox" checked={fill ?? !!got.found.filled} onChange={(e) => setFill(e.target.checked)} /> {t("frdFill", { list: `\u2068${(blanks?.columns ?? []).join(", ")}\u2069` })}</label>}
          {error && <p className="sw-warn" role="alert">{error}</p>}
          <p className="hint">{t("frdKept")}</p>
        </div>
        <div className="dialog-foot">
          {asked && <button className="btn" disabled={busy} data-act="frd-auto" onClick={() => { void take({}); }}>{t("frdBack")}</button>}
          <button className="btn" onClick={onClose}>{t("cancel")}</button>
          <button className="btn primary" disabled={busy || !got} data-act="frd-take" onClick={() => { void take(mine()); }}>{t("frdTake")}</button></div>
      </div>
    </div>
  );
}
