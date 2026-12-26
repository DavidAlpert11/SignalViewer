/* WA-6 (owner, 2026-12-24): the bottom line of a run over the tabs of its check - the map: how it ended and how far the
   navigation went; each stage: what is off in it - and the step to take next. Pure (runAnswer.test.ts); the numbers are
   the server's (svcore/chain_answer.py, svcore/chain.py). It never says why: an order of events is not a cause. */
import { joined, marked } from "./i18n/drawn";
import type { ChainResult, StageCard } from "./api";
import { momentText } from "./moment";
import type { CheckStep, Tab } from "./store/model";
import type { Lang, TKey } from "./i18n";
import { fmtNum, translate } from "./i18n";

/** `short`: the largest finding alone, "" when nothing was found (Settings: one short line) */
export interface Answer { head: string; lead: string; short: string; next: CheckStep | "report" | null; /** the stages it was not judged by: what is not in the recording - in front, not behind a press */ absent?: string; /** what else was not as usual in the same seconds: a fact, under the headline */ meanwhile?: string; /** a stage's small table: a row per aim, per loop, per actuator */ card?: StageCard }
const ORDER: CheckStep[] = ["map", "navigation", "sensors", "guidance", "control", "actuators", "mixer", "sixdof"];
const iso = (s: string) => marked`\u2068${s}\u2069`;

/** Does a tab have its line: what was pressed on the tab itself, else Settings (a tab no check made has none until asked for). */
export const runLineOn = (tab: Pick<Tab, "check" | "runLine">, as: "full" | "short" | "none") => (tab.runLine ? tab.runLine === "shown" : as !== "none" && !!tab.check);

/** A length as it is worth reading: 150, 26, 2.5 */
const metres = (v: number, lang: Lang) => fmtNum(v >= 10 ? Math.round(v) : Math.round(v * 10) / 10, lang, 6);

/** Is the largest navigation gap worth its own look first? Against the vehicle's own GNSS error where it is known, else
 *  against what is usual in this run - never a fixed distance (owner: "it depends on the situation, the speed").
 *  (backend/app/run_nav.py `leads` is the same rule.) */
export function navFirst(ch: ChainResult): boolean {
  const n = ch.answer?.nav[0];
  if (!n) return ch.answer?.said?.leads ?? false;        // several solutions and no reference: one left the others
  if (ch.answer!.kind !== "truth") return n.stands;      // a receiver: beyond what is usual between the two
  return n.times !== null ? n.times > 1.5 : n.max > 5 * Math.max(n.usual, 0.5);
}

/** The steps in the order they are gone through: the map, then where the largest finding is (else the navigation, where it stands out), then every
 *  other one in his order - none is passed over: from the map to guidance, and the navigation was never offered. */
export function stepsInOrder(ch: ChainResult | null, have: CheckStep[]): CheckStep[] {
  const f = ch?.answer?.front, found = f?.lines.length ? (f.stage as CheckStep | undefined) : undefined;
  const lead = ch && navFirst(ch) && have.includes("navigation") ? "navigation" : found && have.includes(found) ? found : undefined;
  const all = ORDER.filter((x) => have.includes(x)), top = all[0];
  return lead && lead !== top ? [top, lead, ...all.filter((x) => x !== top && x !== lead)] : all;
}
/** The step after this one, and after the last of them the report: what was seen is written down there. */
export function stepAfter(s: CheckStep, have: CheckStep[], ch: ChainResult | null = null): CheckStep | "report" | null {
  const all = stepsInOrder(ch, have), i = all.indexOf(s);
  return i < 0 ? null : all[i + 1] ?? (ch ? "report" : null);
}

export function answerOf(ch: ChainResult, step: CheckStep, have: CheckStep[], lang: Lang): Answer | null {
  const t = (k: TKey, p?: Record<string, string | number>) => translate(lang, k, p);
  const after = (s: CheckStep) => stepAfter(s, have, ch);
  if (step === "look") return null;                      // any recording: the server's own line (RunAnswerBar LookLine)
  // a recording with no place has no map: what the run came to stands over its first step
  if (step === "map" || (!have.includes("map") && ch.answer?.front && step === ORDER.find((x) => have.includes(x)))) {
    const a = ch.answer;
    if (!a) return null;
    const head: string[] = [], lead: string[] = [];
    const f = a.front;
    if (f && (f.lines.length || f.none !== undefined)) {     // the same sentences the report opens with, how it ended before them
      const next = after(step);
      const nav = f.lines.length ? "" : [a.said?.head, a.said?.lead].filter(Boolean).join(" ");
      return { head: [f.end, f.lines[0] ?? f.none].filter(Boolean).join(" "), lead: [...f.lines.slice(1), nav, f.note, f.against].filter(Boolean).join(" "),
        short: f.short.replace(/\.$/, ""), next, absent: f.absent || undefined, meanwhile: f.meanwhile || undefined, ...(step === "map" ? {} : { card: f.cards?.[step] }) };
    }
    if (a.end) head.push(t(a.end.closing ? "raEndClosing" : "raEndPassed", { d: metres(a.end.d, lang), t: momentText(Math.round(a.end.t * 10) / 10, lang) }));
    // the navigation: how far, from WHAT, or that nothing was there to compare it with - the server's words (app/run_nav.py),
    // the same the report opens with
    if (a.said) {
      head.push(a.said.head);
      if (a.why) lead.push(a.why);
      lead.push(...[a.said.lead, a.said.against].filter(Boolean));
    }
    const w = a.waypoint;
    const missed = !w ? "" : w.believed !== null ? t("raWpBelieved", { k: w.k, d: metres(w.d, lang), b: metres(w.believed, lang) }) : t("raWpMissed", { k: w.k, d: metres(w.d, lang), t: momentText(Math.round(w.t), lang) });
    if (missed) lead.unshift(missed);
    // INS-L: judged against the site beside the recording - what it came too near to, what it missed, before the rest
    const site = (ch.stages.mission?.elements ?? []).filter((e) => e.status === "error" || e.status === "limit").sort((x, y) => Number(y.status === "error") - Number(x.status === "error"));
    if (site.length) { head.unshift(`${site[0].text.split("; ")[0]}.`); if (site[1]) lead.unshift(`${site[1].text.split("; ")[0]}.`); }
    if (!head.length && lead.length) head.push(lead.shift()!);
    if (!head.length) return null;
    const next = after("map");
    // the short line: the site first, the navigation where it stands out, a waypoint, then the first element off its bounds
    const worst = ORDER.flatMap((s) => (s === "map" || s === "look" ? [] : ch.stages[s]?.elements ?? [])).find((e) => e.status === "error");
    const short = f ? f.short : site[0]?.text.split("; ")[0] || a.said?.short || missed || (worst ? `${iso(worst.label)}: ${worst.text.split("; ")[0]}` : "");
    return { head: head.join(" "), lead: lead.join(" "), short: short.replace(/\.$/, ""), next };
  }
  // a step's own part of the one list of departures (app/departures.py): the first line of a step and of the map agree
  const mine = ch.answer?.front?.stages;
  if (mine) {
    const s = mine[step], n = (ch.stages[step]?.elements ?? []).filter((e) => e.status !== "none" && e.status !== "inactive").length;
    const card = ch.answer?.front?.cards?.[step];
    // a stage opens with its one answer, also where nothing departs
    if (!s) {
      const ok = card?.ok || (n ? t("raAllOk", { n }) : t("raNotJudged"));
      return !ch.stages[step]?.elements.length ? null : { head: ok, lead: card?.foot ?? "", short: ok.replace(/\.$/, ""), next: after(step), card };
    }
    const more = s.rest.length ? t(s.rest.length === 1 ? "raAlsoOne" : "raAlso", { n: s.rest.length, list: s.rest.slice(0, 4).join(", ") + (s.rest.length > 4 ? " …" : "") }) : "";
    return { head: s.head, short: s.short, lead: [more && `${more}.`, card?.foot].filter(Boolean).join(" "), next: after(step), card, ...(s.beside ? { meanwhile: s.beside } : {}) };
  }
  const els = ch.stages[step]?.elements ?? [];
  if (!els.length) return { head: t("raNotJudged"), lead: "", short: "", next: after(step) };
  const by = (st: string) => els.filter((e) => e.status === st);
  const off = [...by("error"), ...by("limit"), ...by("doubt")];
  // a check's reasons are joined by "; ": the first is the headline, the second its reason under it, the rest the report's
  const said = (e: (typeof els)[number]) => { const [first, second] = e.text.split("; "); return { head: `${iso(e.label)}: ${first}`, more: second ?? "" }; };
  const judged = els.filter((e) => e.status !== "none" && e.status !== "inactive");
  if (!off.length) return { head: judged.length ? t("raAllOk", { n: judged.length }) : t("raNotJudged"), lead: "", short: "", next: after(step) };
  const rest = off.slice(1);
  const top = said(off[0]);
  const others = rest.length ? t(rest.length === 1 ? "raAlsoOne" : "raAlso", { n: rest.length, list: joined(rest.slice(0, 4).map((e) => iso(e.label)), ", ") + (rest.length > 4 ? " …" : "") }) : "";
  return { head: top.head, short: top.head, lead: [top.more && `${top.more}.`, others && `${others}.`].filter(Boolean).join(" "), next: after(step) };
}
