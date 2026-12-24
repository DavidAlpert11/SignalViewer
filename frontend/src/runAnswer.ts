/* WA-6 (owner, 2026-12-24): the bottom line of a run over the tabs of its check - the map: how it ended and how far the
   navigation went; each stage: what is off in it - and the step to take next. Pure (runAnswer.test.ts); the numbers are
   the server's (svcore/chain_answer.py, svcore/chain.py). It never says why: an order of events is not a cause. */
import type { ChainResult } from "./api";
import type { CheckStep } from "./store/model";
import type { Lang, TKey } from "./i18n";
import { fmtNum, translate } from "./i18n";

export interface Answer { head: string; lead: string; next: CheckStep | null }
const ORDER: CheckStep[] = ["map", "navigation", "sensors", "guidance", "control", "actuators", "mixer", "sixdof"];
const iso = (s: string) => `\u2068${s}\u2069`;

/** A length as it is worth reading: 150, 26, 2.5 */
const metres = (v: number, lang: Lang) => fmtNum(v >= 10 ? Math.round(v) : Math.round(v * 10) / 10, lang, 6);

/** Is the largest navigation gap worth its own look first? Against the vehicle's own GNSS error where it is known, else
 *  against what is usual in this run - never a fixed distance (owner: "it depends on the situation, the speed"). */
export function navFirst(ch: ChainResult): boolean {
  const n = ch.answer?.nav[0];
  if (!n) return false;
  return n.times !== null ? n.times > 1.5 : n.max > 5 * Math.max(n.usual, 0.5);
}

export function answerOf(ch: ChainResult, step: CheckStep, have: CheckStep[], lang: Lang): Answer | null {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const after = (s: CheckStep) => ORDER.slice(ORDER.indexOf(s) + 1).find((x) => have.includes(x)) ?? null;
  if (step === "look") return null;                      // any recording: the server's own line (RunAnswerBar LookLine)
  if (step === "map") {
    const a = ch.answer;
    if (!a) return null;
    const head: string[] = [], lead: string[] = [];
    if (a.end) head.push(t(a.end.closing ? "raEndClosing" : "raEndPassed", { d: metres(a.end.d, lang), t: fmtNum(Math.round(a.end.t * 10) / 10, lang, 6) }));
    const n = a.nav[0];
    if (n) {
      head.push(t("raNav", { name: iso(n.name), d: metres(n.max, lang), t: fmtNum(Math.round(n.t), lang, 6) }));
      const as = [n.seconds !== null ? t("raNavSeconds", { s: fmtNum(Math.round(n.seconds * 10) / 10, lang, 3) }) : "",
        n.times !== null && a.gnss ? t("raNavTimes", { k: fmtNum(n.times >= 3 ? Math.round(n.times) : Math.round(n.times * 10) / 10, lang, 3), ref: iso(a.gnss.name) }) : ""].filter(Boolean);
      if (a.why) lead.push(a.why);
      if (as.length) lead.push(t("raNavIs", { name: iso(n.name), as: as.join(", ") }));
      if (!a.truth && a.ref) lead.push(t("raRefGnss", { ref: iso(a.ref) }));
    }
    const w = a.waypoint;
    if (w) lead.unshift(w.believed !== null ? t("raWpBelieved", { k: w.k, d: metres(w.d, lang), b: metres(w.believed, lang) }) : t("raWpMissed", { k: w.k, d: metres(w.d, lang), t: fmtNum(Math.round(w.t), lang, 6) }));
    // INS-L: judged against the site beside the recording - what it came too near to, what it missed, before the rest
    const site = (ch.stages.mission?.elements ?? []).filter((e) => e.status === "error" || e.status === "limit").sort((x, y) => Number(y.status === "error") - Number(x.status === "error"));
    if (site.length) { head.unshift(`${site[0].text.split("; ")[0]}.`); if (site[1]) lead.unshift(`${site[1].text.split("; ")[0]}.`); }
    if (!head.length && lead.length) head.push(lead.shift()!);
    if (!head.length) return null;
    const next = navFirst(ch) && have.includes("navigation") ? "navigation" : (["guidance", "control"] as const).find((x) => have.includes(x)) ?? after("map");
    return { head: head.join(" "), lead: lead.join(" "), next };
  }
  const els = ch.stages[step]?.elements ?? [];
  if (!els.length) return null;
  const by = (st: string) => els.filter((e) => e.status === st);
  const off = [...by("error"), ...by("limit"), ...by("doubt")];
  // a check's reasons are joined by "; ": the first is the headline, the second its reason under it, the rest the report's
  const said = (e: (typeof els)[number]) => { const [first, second] = e.text.split("; "); return { head: `${iso(e.label)}: ${first}`, more: second ?? "" }; };
  const judged = els.filter((e) => e.status !== "none" && e.status !== "inactive");
  if (!off.length) return { head: judged.length ? t("raAllOk", { n: judged.length }) : t("raNotJudged"), lead: "", next: after(step) };
  const rest = off.slice(1);
  const top = said(off[0]);
  const others = rest.length ? t(rest.length === 1 ? "raAlsoOne" : "raAlso", { n: rest.length, list: rest.slice(0, 4).map((e) => iso(e.label)).join(", ") + (rest.length > 4 ? " …" : "") }) : "";
  return { head: top.head, lead: [top.more && `${top.more}.`, others && `${others}.`].filter(Boolean).join(" "), next: after(step) };
}
