/* *Choose one…* (T, T3.11): ★, another good place, the one the line shows, or any row that is open - and why, in one sentence.
   The field starts empty: the app never writes the reason. Kept with the study; one Undo. */
import { useEffect, useRef, useState } from "react";
import { useT } from "../../i18n";
import { choose, goalsSaid, numbered, said, setSaid, val, type Conclusion, type ConclusionPlace, type SetValues } from "../../sweeps/conclusion";
import { partOf } from "../../sweeps/coverage";
import { setsExact } from "../../sweeps/exactSets";
import { notifyError } from "../../sweeps/notify";
import { setScreen, useScreen } from "../../sweeps/screen";
import { useSweeps, type Study } from "../../sweeps/state";
import { useEscape } from "../Overlays";
import { assumeWords, besideWords } from "./resultsHead";

/** The inputs, without which of several tables it is from - that is said by the table's own name. */
const sourceOf = (s: Study): string => s.columns.find((c) => c.why?.code === "source")?.name ?? "";
const inputsOf = (s: Study, v: SetValues): SetValues => Object.fromEntries(Object.entries(v).filter(([k]) => k !== sourceOf(s)));
const fromOf = (s: Study, v: SetValues): string => { const x = v[sourceOf(s)]; return x === undefined ? "" : ` \u2068${String(x).replace(/\.[a-z0-9]{2,8}$/i, "")}\u2069`; };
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
  const iso = (v: string) => `\u2068${v}\u2069`;
  const placeSaid = (p: ConclusionPlace) => [p.goal !== null ? goalsSaid(t, goal, p.goal, p.goals) : "", ...(p.limits ?? []).filter((x) => x.column !== goal && !(x.column in (p.goals ?? {})) && x.value !== null).map((x) => `${x.column} ${val(x.value)}`),
    ...assumeWords(t, study, p), besideWords(t, study, p) || said(t, p.measured?.said)].filter(Boolean).map(iso).join(" · ");
  // what was asked for by its own button, ticked, open or shown by the open line comes first: it is what one looks at
  const all: Way[] = [
    ...(want ? [{ key: "want", mark: "", values: want, mine: true }] : []),
    ...(edit && c?.chosen ? [{ key: "chosen", mark: "✓", values: c.chosen.set as SetValues, note: c.chosen.now ? placeSaid(c.chosen.now as unknown as ConclusionPlace) : said(t, c.chosen.said), mine: true, gone: !c.chosen.now }] : []),
    ...ticked.map((values, i) => ({ key: `t${i}`, mark: "", values, note: t("rvChooseTicked"), mine: true })),
    ...(row ? [{ key: "row", mark: "", values: row, note: t("rvChooseOpen"), mine: true }] : []),
    ...(line ? [{ key: "line", mark: "", values: line, note: t("rvChooseLine"), mine: true }] : []),
    ...(c?.places ?? []).map((p) => ({ key: `p${p.n}`, mark: p.n === 1 ? "★" : numbered(c!, p) ? String(p.n) : "", values: p.values as SetValues, note: placeSaid(p) })),
    // (each value that is preferred for other reasons: the answer the page shows for it, by its name)
    ...(c?.preferred ?? []).filter((p) => p.values && p.goal !== null).map((p) => ({ key: `f:${p.column}`, mark: "", values: p.values as SetValues, note: p.place ? placeSaid(p.place) : goalsSaid(t, goal, p.goal, p.goals) })),
    ...(by ? by.each.flatMap((x, i) => (x.best ? [{ key: `s${i}`, mark: "★", values: x.best.params as SetValues, note: [x.best.goal !== null ? goalsSaid(t, goal, x.best.goal, x.best.goals) : "", Object.entries(x.at).map(([k, v]) => `${k} ${v}`).join(", ")].filter(Boolean).map(iso).join(" · ") }] : [])) : []),
  ];
  // each once, with the mark it has among the good places
  const id = (v: SetValues) => JSON.stringify(Object.entries(v).sort()), marks = new Map((c?.places ?? []).map((p) => [id(p.values as SetValues), p.n === 1 ? "★" : numbered(c!, p) ? String(p.n) : ""]));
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
      {ways.map((w) => <label key={w.key} className="cho-way"><input type="radio" name="cho" disabled={w.gone} checked={at === w} onChange={() => setKey(w.key)} /> <span>{w.mark && <b className={w.mark === "★" ? "fr-star ok" : ""}>{w.mark}</b>}<bdi>{setSaid(inputsOf(study, w.values))}</bdi>{fromOf(study, w.values)}{w.note && <span className="hint cho-note">{w.note}</span>}{w.gone && uncounted && <button className="btn outline sm" data-act="count-it" onClick={uncounted.count}>{t("rhCountIt", { name: iso(uncounted.name) })}</button>}</span></label>)}
      <label className="cho-why"><span>{t("rvChooseWhy")}</span>
        <textarea ref={first} className="input" rows={2} dir="auto" value={why} onChange={(e) => setWhy(e.target.value.replace(/\n/g, " "))} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void ok(); } }} /></label>
      <button className="btn primary cho-ok" disabled={busy || waits || !at} onClick={() => { void ok(); }}>{t("rvChooseThis")}</button>
    </div>
  );
}
