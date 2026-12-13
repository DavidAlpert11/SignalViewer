import { useState } from "react";
import type { RunInfo, Tolerances } from "../api";
import { useT } from "../i18n";
import { Icon } from "../icons";

/** M2 (student review): pair a signal of the baseline file with one named differently in the other files (y in a
 *  simulation, pitch_deg in a measurement), with a gain / offset onto the baseline's scale. Kept in the tolerances
 *  as {"as": name, "gain": .., "offset": ..} - the file Compare saves and `cli compare` reads. */
export default function ComparePairs({ runs, base, others, tols, setTols }: {
  runs: RunInfo[]; base: string; others: string[]; tols: Tolerances; setTols: (t: Tolerances) => void;
}) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const [gain, setGain] = useState("");
  const [offset, setOffset] = useState("");
  const names = (rid: string) => runs.find((r) => r.id === rid)?.signals.map((s) => s.name) ?? [];
  const aNames = names(base);
  const bNames = Array.from(new Set(others.flatMap(names))).sort((x, y) => x.localeCompare(y));
  const pairs = Object.entries(tols.signals).filter(([, e]) => typeof e.as === "string" && e.as);
  const num = (s: string) => (s.trim() === "" || !Number.isFinite(Number(s)) ? undefined : Number(s));
  const ok = !!a && !!b && a !== b && (gain.trim() === "" || (num(gain) !== undefined && num(gain) !== 0)) && (offset.trim() === "" || num(offset) !== undefined);
  const add = () => {
    if (!ok) return;
    const e = { ...(tols.signals[a] ?? {}), as: b } as Tolerances["signals"][string];
    delete e.gain; delete e.offset;
    if (num(gain) !== undefined && num(gain) !== 1) e.gain = num(gain);
    if (num(offset)) e.offset = num(offset);
    setTols({ ...tols, signals: { ...tols.signals, [a]: e } });
    setA(""); setB(""); setGain(""); setOffset("");
  };
  const remove = (k: string) => {
    const e = { ...tols.signals[k] };
    delete e.as; delete e.gain; delete e.offset;
    const signals = { ...tols.signals };
    if (Object.keys(e).length) signals[k] = e; else delete signals[k];
    setTols({ ...tols, signals });
  };
  return (
    <div className="cmp-pairs">
      <button className="sim-settings-toggle cmp-pairs-toggle" aria-expanded={open} onClick={() => setOpen(!open)} title={t("cmpPairsHint")}>
        <Icon.Chevron className="chev" /> {t("cmpPairs")}{pairs.length > 0 && <span className="tag">{pairs.length}</span>}
      </button>
      {open && <>
        <p className="hint">{t("cmpPairsHint")}</p>
        {pairs.length > 0 && <ul className="cmp-pair-list">
          {pairs.map(([k, e]) => (
            <li key={k} data-pair={k}><bdi dir="ltr">{k} ↔ {String(e.as)}{typeof e.gain === "number" ? ` × ${e.gain}` : ""}{typeof e.offset === "number" ? ` + ${e.offset}` : ""}</bdi>
              <button className="iconbtn sm" aria-label={t("remove")} title={t("remove")} onClick={() => remove(k)}><Icon.Trash /></button></li>))}
        </ul>}
        <div className="cmp-pair-add">
          <label className="afield"><span>{t("cmpPairA")}</span>
            <select className="cmp-pair-a" value={a} onChange={(e) => setA(e.target.value)}>
              <option value="" />{aNames.map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
          <label className="afield"><span>{t("cmpPairB")}</span>
            <select className="cmp-pair-b" value={b} onChange={(e) => setB(e.target.value)}>
              <option value="" />{bNames.map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
          <label className="afield"><span>{t("cmpPairGain")}</span>
            <input className="cmp-pair-gain" inputMode="decimal" dir="ltr" placeholder="1" value={gain} onChange={(e) => setGain(e.target.value)} /></label>
          <label className="afield"><span>{t("cmpPairOffset")}</span>
            <input className="cmp-pair-offset" inputMode="decimal" dir="ltr" placeholder="0" value={offset} onChange={(e) => setOffset(e.target.value)} /></label>
        </div>
        <button className="btn outline sm cmp-pair-btn" disabled={!ok} onClick={add}>{t("cmpPairAdd")}</button>
      </>}
    </div>
  );
}
