/* *Choose one…* (T, T3.11): ★, another good place, the one the line shows, or any row that is open - and why, in one sentence.
   The field starts empty: the app never writes the reason. Kept with the study; one Undo. */
import { useEffect, useRef, useState } from "react";
import { useT } from "../../i18n";
import { choose, setSaid, type Conclusion, type SetValues } from "../../sweeps/conclusion";
import { partOf } from "../../sweeps/coverage";
import { setsExact } from "../../sweeps/exactSets";
import { notifyError } from "../../sweeps/notify";
import { setScreen, useScreen } from "../../sweeps/screen";
import type { Study } from "../../sweeps/state";
import { useEscape } from "../Overlays";

interface Way { key: string; mark: string; values: SetValues; note?: string }

export default function ChooseOne({ study, c, line, primary, bare }: { study: Study; c: Conclusion | null; /** the one the open line shows (gain 1) */ line?: SetValues | null; primary: boolean;
  /** opened by another button (*Edit*): no button of its own */ bare?: boolean }) {
  const t = useT();
  const open = useScreen(study.tableId).choosing;
  const set = (choosing: boolean) => setScreen(study.tableId, { choosing });
  return (
    <span className="cho">
      {!bare && <button className={`btn ${primary ? "primary sw-main-act" : "outline"} cho-btn`} data-act="choose" aria-haspopup="dialog" aria-expanded={open} onClick={() => set(!open)}>{t("rvChoose")}</button>}
      {open && <Box study={study} c={c} line={line} close={() => set(false)} />}
    </span>
  );
}

function Box({ study, c, line, close }: { study: Study; c: Conclusion | null; line?: SetValues | null; close: () => void }) {
  const t = useT();
  const box = useRef<HTMLDivElement>(null), first = useRef<HTMLInputElement>(null);
  const pinned = study.view.pinned;
  const [row, setRow] = useState<SetValues | null>(null);
  const [key, setKey] = useState("");
  const [why, setWhy] = useState(c?.chosen?.why ?? "");
  const [busy, setBusy] = useState(false);
  useEscape(close);
  useEffect(() => {
    first.current?.focus();
    const off = (e: MouseEvent) => { if (!box.current?.parentElement?.contains(e.target as Node)) close(); };
    window.addEventListener("mousedown", off);
    return () => window.removeEventListener("mousedown", off);
  }, [close]);
  useEffect(() => {
    if (pinned === null) { setRow(null); return; }
    let live = true;
    setsExact(study, [pinned]).then(([v]) => { if (live) setRow(v); }).catch(() => {});
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- by its number in this answer
  }, [pinned, study.answer?.sets]);
  const by = partOf(study);
  const all: Way[] = [
    ...(row ? [{ key: "row", mark: "", values: row, note: t("rvChooseOpen") }] : []),
    ...(c?.places ?? []).map((p) => ({ key: `p${p.n}`, mark: p.n === 1 ? "★" : String(p.n), values: p.values as SetValues })),
    ...(line ? [{ key: "line", mark: "", values: line, note: t("rvChooseLine") }] : []),
    ...(by ? by.each.flatMap((x, i) => (x.best ? [{ key: `s${i}`, mark: "★", values: x.best.params as SetValues, note: Object.entries(x.at).map(([k, v]) => `${k} ${v}`).join(", ") }] : [])) : []),
  ];
  const seen = new Set<string>(), ways = all.filter((w) => { const k = JSON.stringify(Object.entries(w.values).sort()); if (seen.has(k) && w.key !== "row") return false; seen.add(k); return true; });
  const at = ways.find((w) => w.key === key) ?? ways[0];
  const ok = async () => {
    if (!at) return;
    setBusy(true);
    try { await choose(study, at.values, why); close(); } catch (e) { notifyError(e); setBusy(false); }
  };
  return (
    <div className="popover cho-box" role="dialog" aria-label={t("rvChoose")} ref={box}>
      {ways.map((w) => <label key={w.key} className="cho-way"><input type="radio" name="cho" checked={at === w} onChange={() => setKey(w.key)} /> <span>{w.mark && <b className={w.mark === "★" ? "fr-star ok" : ""}>{w.mark}</b>}<bdi>{setSaid(w.values)}</bdi>{w.note && <span className="hint"> {w.note}</span>}</span></label>)}
      <label className="cho-why"><span>{t("rvChooseWhy")}</span>
        <input ref={first} className="input" value={why} onChange={(e) => setWhy(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") void ok(); }} /></label>
      <button className="btn primary cho-ok" disabled={busy || !at} onClick={() => { void ok(); }}>{t("rvChooseThis")}</button>
    </div>
  );
}
