/* NC-7: the average before and after a moment (or a stretch: before, during, after), in one press - from a plot's
   right-click, a finding's card or Ctrl+K - of every line the Inspector shows. It takes the place of the statistics until
   closed; two cursors do not have to be dragged to four places for it. Whole samples, on the server, over the shown window. */
import { useEffect, useState } from "react";
import { api, latest, type Stats } from "../api";
import { copyText } from "../errorReport";
import { fmtNum, useT } from "../i18n";
import { Icon } from "../icons";
import { momentText, stretchText } from "../moment";
import { shownStats } from "../shownStats";
import { signalName, useApp, type PlotSignal } from "../store";
import { recordingExtent } from "../store/selectors";
import { labelsOf } from "../values";

type Part = "before" | "during" | "after";
/** just beside a time: a clock's 1.8e9 s is known to a quarter of a microsecond */
const beside = (v: number) => Math.max(1e-9, Math.abs(v) * 1e-15);

export default function BeforeAfter({ lines, visible }: { lines: PlotSignal[]; visible: [number, number] | null }) {
  const t = useT();
  const lang = useApp((s) => s.lang), runs = useApp((s) => s.runs), version = useApp((s) => s.dataVersion);
  const { a, b, whole } = useApp((s) => s.statsSplit)!;
  const ext = recordingExtent(runs);
  // (of a finding: the whole recording - the plots have just zoomed to the finding itself)
  // the shown window when the moment is in it with something on both sides, else the whole recording
  const [lo, hi] = !whole && visible && visible[0] < a && visible[1] > b ? visible : ext ?? [a, b];
  const own = lines.filter((s, i) => !s.state && !labelsOf(runs, s.sig) && lines.findIndex((x) => x.sig === s.sig) === i);
  const parts: [Part, number, number][] = [["before", lo, a - beside(a)], ...(b > a ? [["during", a, b] as [Part, number, number]] : []), ["after", b > a ? b + beside(b) : b, hi]];
  const key = `${lo}|${a}|${b}|${hi}|${version}|${own.map((s) => `${s.sig}:${s.tOffset ?? 0}`).join(",")}`;
  const [answer, setAnswer] = useState<{ key: string; stats: Record<string, Partial<Record<Part, Stats>>> } | null>(null);
  const got = answer?.key === key ? answer.stats : null;           // (one asked before is not shown for this question)
  useEffect(() => {
    let gone = false;
    const offs = [...new Set(own.map((s) => s.tOffset ?? 0))];
    void Promise.all(offs.flatMap((o) => parts.map(([p, x, y]) => {
      const ids = own.filter((s) => (s.tOffset ?? 0) === o).map((s) => s.sig);
      return latest(`split:${o}:${p}`, () => api.stats(ids, x - o, y - o)).then((r) => [p, r.stats] as const);
    }))).then((rs) => {
      if (gone) return;
      const out: Record<string, Partial<Record<Part, Stats>>> = {};
      for (const [p, st] of rs) for (const [sig, v] of Object.entries(st)) (out[sig] ??= {})[p] = v;
      setAnswer({ key, stats: out });
    }).catch(() => { if (!gone) setAnswer({ key, stats: {} }); });
    return () => { gone = true; };
  }, [key]);                 // eslint-disable-line react-hooks/exhaustive-deps
  const rows = own.map((s) => {
    const of = (p: Part) => { const v = got?.[s.sig]?.[p]; return v ? shownStats(v, s.scale, s.offset) : null; };
    const x = of("before"), y = of("after");
    return { s, name: s.label || signalName(runs, s.sig, false), x, d: b > a ? of("during") : null, y, diff: x && y ? y.mean - x.mean : null };
  });
  const num = (v: number | null | undefined) => (got ? fmtNum(v ?? null, lang, 4) : "…");
  const tip = (v: { min: number; max: number; std: number; samples: number } | null) => (v ? t("baTip", { min: fmtNum(v.min, lang, 4), max: fmtNum(v.max, lang, 4), std: fmtNum(v.std, lang, 3), n: v.samples }) : "");
  const copy = async () => {
    const head = ["signal", ...parts.map(([p]) => p), "after - before"];
    const ok = await copyText([head.join("\t"), ...rows.map((r) => [r.name, r.x?.mean ?? "", ...(b > a ? [r.d?.mean ?? ""] : []), r.y?.mean ?? "", r.diff ?? ""].join("\t"))].join("\n"));
    useApp.getState().toast({ kind: ok ? "info" : "error", text: t(ok ? "copiedTable" : "copyTextFailed") });
  };
  return (
    <div className="ba" data-a={a} data-b={b}>
      <p className="ba-head"><b>{b > a ? t("baTitleSpan", { at: stretchText(a, b, lang) }) : t("baTitle", { t: momentText(a, lang) })}</b>
        <button className="iconbtn sm" title={t("copyStats")} aria-label={t("copyStats")} onClick={copy}><Icon.Copy /></button>
        <button className="iconbtn sm ba-close" title={t("baClose")} aria-label={t("baClose")} onClick={() => useApp.setState({ statsSplit: null })}><Icon.X /></button></p>
      <table className="vals dualtbl ba-table"><thead><tr><th></th>{parts.map(([p]) => <th key={p}>{t(`ba_${p}`)}</th>)}<th>Δ</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.s.sig}><td title={r.name}><span className="sw" style={{ background: r.s.color }} />{r.name}</td>
            <td className="num" title={tip(r.x)}>{num(r.x?.mean)}</td>{b > a && <td className="num" title={tip(r.d)}>{num(r.d?.mean)}</td>}
            <td className="num" title={tip(r.y)}>{num(r.y?.mean)}</td><td className="num">{got ? fmtNum(r.diff, lang, 3) : "…"}</td></tr>))}</tbody></table>
      <p className="hint">{t("baOver", { x: stretchText(lo, a, lang), y: stretchText(b, hi, lang) })}</p>
    </div>
  );
}
