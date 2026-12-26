import { api, type HealthFinding } from "../api";
import { momentText } from "../moment";
import { copyText } from "../errorReport";
import { issueMarkdown } from "../issue";
import { actions, useApp } from "../store";
import { dictionaries, translate, useT, type TKey } from "../i18n";

const fmtTime = (t: number, lang: "en" | "he") => momentText(t, lang, Math.abs(t) >= 1000 ? 7 : 5);

/** Its values as they are said: what was kept from before its band and its unit. */
function valsOf(f: HealthFinding): Record<string, string> {
  const vals: Record<string, string> = Object.fromEntries(Object.entries(f.vals).map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : String(v)]));
  if (/^step(Response|NoSettle)$/.test(f.code) && vals.band === undefined) vals.band = "5";              // kept from before RL 3.1
  if ((f.code === "tracking" || f.code === "oscillation") && vals.u === undefined) vals.u = "";               // kept from before its unit
  return vals;
}

/** A finding's sentence ("Vibration above 30 m/s² - highest 49.3 (VibeZ)"). */
export function findingText(t: (k: TKey, v?: Record<string, string | number>) => string, f: HealthFinding): string {
  const vals = valsOf(f);
  // RC4 (lecturer 3.6): a profile's limit that was left, said again from its numbers (the check writes English)
  const r = f.req;
  if (f.code === "rule" && r?.status === "fail" && r.worst != null && r.first != null && r.violations != null && vals.msg) {
    const w = Number(r.worst);
    vals.msg = vals.msg.split(": ", 1)[0] + ": " + t(r.violations === 1 ? "hRuleOutside_one" : "hRuleOutside", {
      n: r.violations, first: fmtTime(Number(r.first), useApp.getState().lang), w: Math.abs(w).toPrecision(4).replace(/\.?0+$/, ""),
      side: t(w > 0 ? "hRuleAbove" : "hRuleBelow"), t: fmtTime(Number(r.worstT ?? r.first), useApp.getState().lang) });
  }
  return t(healthKey(f, vals), vals);
}

/** A count of 1 has its own sentence where it counts something ("1 step", "lost once"): the key `h_<code>_<level>_one`. */
function healthKey(f: HealthFinding, vals: Record<string, string>): TKey {
  // the code is what a names file sets aside: it stays, the sentence says the case (backend/app/reportparts_health.py `sentence`)
  const word = f.code === "tracking" && vals.from !== undefined ? "trackingExcept" : f.code === "stepResponse" && vals.slow ? "stepSlow" : f.code;
  const key = `h_${word}_${f.level}`;
  const one = (vals.n ?? vals.count) === "1" && `${key}_one` in dictionaries.en;
  return (one ? `${key}_one` : key) as TKey;
}

/** U2: what a finding's "Plot" does - its signals in a new tab (else: to its moment). */
export function plotFinding(f: HealthFinding, runId: string, title: string) {
  const runs = useApp.getState().runs;
  const ids = f.signals.map((n) => `${runId}/${n}`).filter((id) => runs.some((r) => r.signals.some((x) => x.id === id)));
  if (ids.length) actions.plotSignalsInNewTab(ids, title);
  else if (f.t !== null) actions.goToTime(f.t);
}

/** OR-N7: the finding as Markdown for a team's tracker (issue.ts), on the clipboard - the thresholds in force read
 *  from the server at that moment. */
async function copyFindingAsIssue(f: HealthFinding, runId: string, sentence: string) {
  const st = useApp.getState();
  const tr = (k: TKey, v?: Record<string, string | number>) => translate(st.lang, k, v);
  const run = st.runs.find((r) => r.id === runId);
  const thr = await api.runThresholds(runId).catch(() => null);
  const diag = await api.diagnostics().catch(() => null);
  const md = issueMarkdown({
    sentence, level: tr(`level_${f.level}` as TKey), file: run?.name ?? runId, path: run?.path, t: f.t, spans: f.spans, signals: f.signals,
    changed: Object.fromEntries(Object.entries(thr?.changed ?? {}).map(([k, c]) => [k, [c.value, c.default, tr(c.from === "file" ? "issueFromFile" : "issueFromSettings")]])),
    thresholdsFile: thr?.file ?? null, version: diag?.version,
    words: { file: tr("issueFile"), level: tr("issueLevel"), when: tr("issueWhen"), signals: tr("issueSignals"), thresholds: tr("issueThresholds"),
      defaults: tr("issueDefaults"), found: tr("issueFound"), at: tr("issueAt") },
  });
  const ok = await copyText(md);
  st.toast({ kind: ok ? "info" : "error", text: tr(ok ? "issueCopied" : "issueCopyFailed") });
}

/** One finding of a flight log's health check: what was found, where (jump / zoom to it) and a
 *  plot of the signals behind it. Shared by the Log panel and the start card (T29). */
/** OR-N2: set a finding aside in the recording's names file (or take it back), then the check is read again */
async function aside(f: HealthFinding, runId: string, here: boolean, remove: boolean, onChanged?: () => void) {
  const st = useApp.getState();
  const tr = (k: TKey, v?: Record<string, string | number>) => translate(st.lang, k, v);
  const name = f.code === "rule" ? String(f.vals.name ?? "") || null : null;
  try {
    await api.asideFinding(runId, { code: f.code, signals: f.signals, name, here, remove });
    if (!remove) st.toast({ kind: "info", text: tr("asideDone"),
      action: { label: tr("undo"), run: () => { void aside(f, runId, here, true, onChanged); } } });
    onChanged?.();
  } catch (e) {
    st.toast({ kind: "error", text: tr("asideFailed", { e: e instanceof Error ? e.message : String(e) }) });
  }
}

export default function HealthRow({ f, runId, maxSpans = 4, onAside, aside: setAs }: { f: HealthFinding; runId: string; maxSpans?: number;
  onAside?: () => void; aside?: "here" | "always" }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const ids = f.signals.map((n) => `${runId}/${n}`).filter((id) => runs.some((r) => r.signals.some((x) => x.id === id)));
  const fmtT = (v: number) => fmtTime(v, lang);
  const vals = valsOf(f), calm = !!f.calm || !!f.said;
  return (
    <li className={`hrow ${calm ? "calm" : f.level}`}>
      <span title={f.said ? t("chkOfFound") : undefined} className={`hicon ${calm ? "calm" : f.level}`} aria-label={calm ? t(f.said ? "chkOfFound" : "chkNotes") : t(`level_${f.level}` as "level_ok")}>{calm ? "i" : f.level === "ok" ? "✓" : f.level === "warning" ? "!" : "✕"}</span>
      <div className="hbody">
        <div className="htext">{t(healthKey(f, vals), vals)}</div>
        <div className="hlinks">
          {f.t !== null && <button className="pchange" onClick={() => actions.goToTime(f.t!)} title={t("logGoTo")}><bdi dir="ltr">@ {fmtT(f.t)}</bdi></button>}
          {/* CC19: a time range reads left to right in Hebrew too (bdi) */}
          {f.spans.slice(0, maxSpans).map(([a, b], k) => b > a && (
            <button key={k} className="pchange span" onClick={() => actions.showSpan(a, b)} title={t("healthSpan")}>
              <bdi dir="ltr">{fmtT(a)}–{fmtT(b)}</bdi></button>
          ))}
          {f.spans.length > maxSpans && <span className="at">+{f.spans.length - maxSpans}</span>}
          {ids.length > 0 && (
            <button className="pchange plot" onClick={() => plotFinding(f, runId, t(`hTitle_${f.code}` as "hTitle_vibration"))}
              title={t("healthPlotHint")}>{t("healthPlot")}</button>
          )}
          {!setAs && <button className="pchange issue" onClick={() => { void copyFindingAsIssue(f, runId, t(healthKey(f, vals), vals)); }}
            title={t("issueCopyHint")}>{t("issueCopy")}</button>}
          {onAside && !setAs && f.level !== "ok" && <>
            <button className="pchange aside" data-testid="aside-here" onClick={() => { void aside(f, runId, true, false, onAside); }}
              title={t("asideHereHint")}>{t("asideHere")}</button>
            {f.signals.length > 0 && <button className="pchange aside" data-testid="aside-always" onClick={() => { void aside(f, runId, false, false, onAside); }}
              title={t("asideAlwaysHint")}>{t("asideAlways")}</button>}
          </>}
          {onAside && setAs && <>
            <span className="at">{t(setAs === "here" ? "asideHereTag" : "asideAlwaysTag")}</span>
            <button className="pchange" data-testid="aside-back" onClick={() => { void aside(f, runId, setAs === "here", true, onAside); }}>{t("asideBack")}</button>
          </>}
        </div>
      </div>
    </li>
  );
}
