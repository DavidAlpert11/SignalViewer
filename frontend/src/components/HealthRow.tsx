import type { HealthFinding } from "../api";
import { actions, useApp } from "../store";
import { dictionaries, fmtNum, useT, type TKey } from "../i18n";

const fmtTime = (t: number, lang: "en" | "he") => fmtNum(t, lang, Math.abs(t) >= 1000 ? 7 : 5);

/** A finding's sentence ("Vibration above 30 m/s² - highest 49.3 (VibeZ)"). */
export function findingText(t: (k: TKey, v?: Record<string, string | number>) => string, f: HealthFinding): string {
  const vals = Object.fromEntries(Object.entries(f.vals).map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : String(v)]));
  return t(healthKey(f, vals), vals);
}

/** A count of 1 has its own sentence where it counts something ("1 step", "lost once"): the key `h_<code>_<level>_one`. */
function healthKey(f: HealthFinding, vals: Record<string, string>): TKey {
  const key = `h_${f.code}_${f.level}`;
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

/** One finding of a flight log's health check: what was found, where (jump / zoom to it) and a
 *  plot of the signals behind it. Shared by the Log panel and the start card (T29). */
export default function HealthRow({ f, runId, maxSpans = 4 }: { f: HealthFinding; runId: string; maxSpans?: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const ids = f.signals.map((n) => `${runId}/${n}`).filter((id) => runs.some((r) => r.signals.some((x) => x.id === id)));
  const fmtT = (v: number) => fmtTime(v, lang);
  const vals = Object.fromEntries(Object.entries(f.vals).map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : String(v)]));
  return (
    <li className={`hrow ${f.level}`}>
      <span className={`hicon ${f.level}`} aria-label={t(`level_${f.level}` as "level_ok")}>{f.level === "ok" ? "✓" : f.level === "warning" ? "!" : "✕"}</span>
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
        </div>
      </div>
    </li>
  );
}
