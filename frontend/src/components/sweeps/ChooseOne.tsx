/* *Choose one…* (T, T3.11): ★, another good place, the one the line shows, or any row that is open - and why, in one sentence.
   The field starts empty: the app never writes the reason. Kept with the study; one Undo. */
import { joined, marked } from "../../i18n/drawn";
import { useEffect, useRef, useState } from "react";
import { ltr, useT } from "../../i18n";
import { useApp } from "../../store";
import { choose, goalsSaid, numbered, said, setSaid, val, type Conclusion, type ConclusionPlace, type SetValues } from "../../sweeps/conclusion";
import { partOf } from "../../sweeps/coverage";
import { inOrder, nameValue, ofTable } from "../../sweeps/naming";
import { setsExact } from "../../sweeps/exactSets";
import { notifyError } from "../../sweeps/notify";
import { setScreen, useScreen } from "../../sweeps/screen";
import { useSweeps, type Study } from "../../sweeps/state";
import { useEscape } from "../Overlays";
import { assumeWords, besideWords } from "./resultsHead";

const TICKS = 5;                             // more ticked than this: a list to run, not a choice
interface Way { key: string; /** it cannot be judged now, so it cannot be taken */ gone?: boolean; mark: string; values: SetValues; note?: string; /** pointed at: ticked, open, asked for */ mine?: boolean }

export default function ChooseOne({ study, c, line, primary, bare, uncounted }: { /** J13: its round is not counted, and the way to count it again */ uncounted?: { name: string; count: () => void }; study: Study; c: Conclusion | null; /** the one the open line shows (gain 1) */ line?: SetValues | null; primary: boolean;
  /** opened by another button (*Edit*): no button of its own */ bare?: boolean }) {
  const t = useT();
  const open = useScreen(study.tableId).choosing;
  const set = (choosing: boolean) => setScreen(study.tableId, { choosing, want: null });
  return (
    <span className="cho">
      {!bare && <button className={`btn ${primary ? "primary sw-main-act" : "outline"} cho-btn`} data-act="choose" aria-haspopup="dialog" aria-expanded={open} onClick={() => set(!open)}>{t("rvChoose")}</button>}
      {open && <Box study={study} c={c} line={line} edit={bare} uncounted={uncounted} close={() => set(false)} />}
    </span>
  );
}

function Box({ study, c, line, edit, uncounted, close }: { uncounted?: { name: string; count: () => void }; study: Study; c: Conclusion | null; line?: SetValues | null; /** the choice is edited: it is the one that is taken */ edit?: boolean; close: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const box = useRef<HTMLDivElement>(null), first = useRef<HTMLTextAreaElement>(null);
  const pinned = study.view.pinned, ticks = study.view.rerun, want = useScreen(study.tableId).want ?? null;
  const [row, setRow] = useState<SetValues | null>(null), [ticked, setTicked] = useState<SetValues[]>([]);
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
  useEffect(() => {
    if (!ticks.length || ticks.length > TICKS) { setTicked([]); return; }
    let live = true;
    setsExact(study, ticks).then((v) => { if (live) setTicked(v); }).catch(() => {});
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- by their numbers in this answer
  }, [ticks, study.answer?.sets]);
  const by = partOf(study), goal = study.question.goal?.column ?? "";
  // every limit with its value, how it stands, and what an assumption does to it: each piece in its own direction
  const iso = (v: string) => marked`\u2068${v}\u2069`;
  const placeSaid = (p: ConclusionPlace) => joined([p.goal !== null ? goalsSaid(t, goal, p.goal, p.goals) : "", ...(p.limits ?? []).filter((x) => x.column !== goal && !(x.column in (p.goals ?? {})) && x.value !== null).map((x) => inOrder(nameValue(x.column, val(x.value)))),
    ...assumeWords(t, study, p), besideWords(t, study, p) || said(t, p.measured?.said)].filter(Boolean).map(iso), " · ");
  // what was asked for by its own button, ticked, open or shown by the open line comes first: it is what one looks at
  const all: Way[] = [
    ...(want ? [{ key: "want", mark: "", values: want, mine: true }] : []),
    ...(edit && c?.chosen ? [{ key: "chosen", mark: "✓", values: ofTable(c.chosen.set as SetValues, c.chosen.table), note: c.chosen.now ? placeSaid(c.chosen.now as unknown as ConclusionPlace) : said(t, c.chosen.said), mine: true, gone: !c.chosen.now }] : []),
    ...ticked.map((values, i) => ({ key: `t${i}`, mark: "", values, note: t("rvChooseTicked"), mine: true })),
    ...(row ? [{ key: "row", mark: "", values: row, note: t("rvChooseOpen"), mine: true }] : []),
    ...(line ? [{ key: "line", mark: "", values: line, note: t("rvChooseLine"), mine: true }] : []),
    // (they meet the limits, and what they give is only known as below something)
    ...(c?.only_known ?? []).filter((x) => x.holds !== false).slice(0, TICKS).map((x) => ({ key: `b${x.set}`, mark: "", values: ofTable(x.values as SetValues, x.table), note: nameValue(x.column, ltr(x.text, lang)) })),
    ...(c?.places ?? []).map((p) => ({ key: `p${p.n}`, mark: p.n === 1 ? "★" : numbered(c!, p) ? String(p.n) : "", values: ofTable(p.values as SetValues, p.table), note: placeSaid(p) })),
    // (each value that is preferred for other reasons: the answer the page shows for it, by its name)
    ...(c?.preferred ?? []).filter((p) => p.values && p.goal !== null).map((p) => ({ key: `f:${p.column}`, mark: "", values: ofTable(p.values as SetValues, p.place?.table), note: p.place ? placeSaid(p.place) : goalsSaid(t, goal, p.goal, p.goals) })),
    ...(by ? by.each.flatMap((x, i) => (x.best ? [{ key: `s${i}`, mark: "★", values: x.best.params as SetValues, note: joined([x.best.goal !== null ? goalsSaid(t, goal, x.best.goal, x.best.goals) : "", Object.entries(x.at).map(([k, v]) => `${k} ${v}`).join(", ")].filter(Boolean).map(iso), " · ") }] : [])) : []),
  ];
  // each once, with the mark it has among the good places
  const id = (v: SetValues) => JSON.stringify(Object.entries(v).sort()), marks = new Map((c?.places ?? []).map((p) => [id(ofTable(p.values as SetValues, p.table)), p.n === 1 ? "★" : numbered(c!, p) ? String(p.n) : ""]));
  const seen = new Set<string>(), ways = all.filter((w) => { const k = id(w.values); if (seen.has(k)) return false; seen.add(k); return true; }).map((w) => ({ ...w, mark: w.mark || marks.get(id(w.values)) || "" }));
  // ★ alone is taken for granted only while it is solid, or nothing else is
  const at = ways.find((w) => w.key === key && !w.gone) ?? (!ways[0]?.gone && (ways[0]?.mine || (c?.best && !c.lead)) ? ways[0] : undefined);
  // (what was ticked or is open is on its way: Enter must not take another one meanwhile)
  const waits = (ticks.length > 0 && ticks.length <= TICKS && !ticked.length) || (pinned !== null && !row);
  const ok = async () => {
    if (!at || waits) return;
    setBusy(true);
    try { await choose(study, at.values, why); if (at.key.startsWith("t")) useSweeps.getState().setView({ rerun: [], rerunSplit: [] }); close(); } catch (e) { notifyError(e); setBusy(false); }
  };
  return (
    <div className="popover cho-box" role="dialog" aria-label={t("rvChoose")} ref={box}>
      {ways.map((w) => <label key={w.key} className="cho-way"><input type="radio" name="cho" disabled={w.gone} checked={at === w} onChange={() => setKey(w.key)} /> <span>{w.mark && <b className={w.mark === "★" ? "fr-star ok" : ""}>{w.mark}</b>}<bdi>{setSaid(w.values)}</bdi>{w.note && <span className="hint cho-note">{w.note}</span>}{w.gone && uncounted && <button className="btn outline sm" data-act="count-it" onClick={uncounted.count}>{t("rhCountIt", { name: iso(uncounted.name) })}</button>}</span></label>)}
      <label className="cho-why"><span>{t("rvChooseWhy")}</span>
        <textarea ref={first} className="input" rows={2} dir="auto" value={why} onChange={(e) => setWhy(e.target.value.replace(/\n/g, " "))} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void ok(); } }} /></label>
      <button className="btn primary cho-ok" disabled={busy || waits || !at} onClick={() => { void ok(); }}>{t("rvChooseThis")}</button>
    </div>
  );
}
