/* The ONE list of what stands out in a recording (backend/app/departures.py `listed`): the strip's pill and dots, the rail's
   badge, the Checks panel and the line over the plots all count and mark it. What else was seen - short events the list does not
   call unusual, notes on the data itself - carries a name of its own and is never red. */
import { useEffect, useState } from "react";
import { api, type RunOverview, type RunLine, type Standouts } from "./api";
import { flagEvents, type Cause, type FlagEvent } from "./quality";
import { useApp } from "./store";
import type { Lang } from "./i18n";

const asking = new Map<string, { key: string; of: Promise<RunLine> }>();
/** The recording's line and list, asked once for everyone who shows them; one question at a time per recording (one that is still
 *  being written changes every second). */
export async function lineOf(runId: string, lang: Lang, key: string, still: () => boolean = () => true): Promise<RunLine | null> {
  for (;;) {
    const now = asking.get(runId);
    if (now?.key === key) return now.of;
    if (!now) break;
    await now.of.catch(() => null);
    if (asking.get(runId) === now) asking.delete(runId);
    if (!still()) return null;
  }
  const of = api.runLine(runId, lang);
  asking.set(runId, { key, of });
  of.catch(() => { if (asking.get(runId)?.of === of) asking.delete(runId); });
  return of;
}
/** A chain's check that is on its way (found.ts endToEnd, the line over a stage): its answer has the list - nobody asks a second time. */
const checking = new Map<string, Promise<unknown>>();
export function chainAsked<T>(runId: string, of: Promise<T>): Promise<T> {
  const mine: Promise<unknown> = of.catch(() => null).then(() => { if (checking.get(runId) === mine) checking.delete(runId); });
  checking.set(runId, mine);
  return of;
}
/** The check that is on its way, if one is. */
export const chainOnItsWay = (runId: string) => checking.get(runId);
const soon = (ms: number) => new Promise((r) => { window.setTimeout(r, ms); });

/** What the recording's line and list depend on. */
export function useLineKey(runId: string | null | undefined): string {
  const lang = useApp((s) => s.lang), site = useApp((s) => s.siteModelsKey), data = useApp((s) => s.dataVersion);      // (a unit converted, a file read again)
  const run = useApp((s) => s.runs.find((r) => r.id === runId));
  return [runId, run?.version, lang, run?.names?.reference, site, data, run?.timeOffset].join("|");
}

/** The list of one recording: the chain's answer where its check is open (judged by this person's own settings), else the
 *  recording's own line's. undefined: not known yet; null: it could not be read. */
export function useStandouts(runId: string | null | undefined, off = false): Standouts | null | undefined {
  const lang = useApp((s) => s.lang);
  const version = useApp((s) => s.runs.find((r) => r.id === runId)?.version ?? "");
  const got = useApp((s) => (runId ? s.chainOf[runId] : undefined));
  const mine = got && got.lang === lang && got.version === version ? got.res.answer?.front?.list : undefined;
  const key = useLineKey(runId);
  const [line, setLine] = useState<{ key: string; id: string; list: Standouts | null } | null>(null);
  useEffect(() => {
    if (!runId || off || mine) return;
    let gone = false;
    // a file that just opened may be on its way to the whole check: its answer is waited for
    soon(600).then(() => checking.get(runId)).then(() => soon(50)).then(() => (gone ? null : lineOf(runId, lang, key, () => !gone))).then((l) => { if (!gone && l) setLine({ key, id: runId, list: l.list ?? null }); }).catch(() => { if (!gone) setLine({ key, id: runId, list: null }); });
    return () => { gone = true; };
  }, [runId, lang, key, off, !mine]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (mine) return mine;
  return line && line.id === runId ? line.list : undefined;      // (asked again: what was known stands until the answer is here)
}

/** What else was seen, by its own name: the short events that no item of the list says (several signals at one moment are one). */
export function quietEvents(list: Standouts | null | undefined, flags: RunOverview["flags"] | null | undefined, skip?: Set<number>): FlagEvent[] {
  const said = new Set([...(list?.flags ?? []), ...(skip ?? [])]);
  return flagEvents(flags, said);
}
/** ... and what is said of the data itself (times that go back, missing values), without the holes the list has. `off`: the
 *  file's time shift (a cause has the file's own time). */
export function dataNotes(list: Standouts | null | undefined, causes: Cause[], off = 0): Cause[] {
  return causes.filter((c) => !holeOf(list, c, off));
}
/** The item of the list that says this hole in the data, if one does. */
export function holeOf(list: Standouts | null | undefined, c: Cause, off = 0): Standouts["items"][0] | undefined {
  if (!c.kinds.includes("gaps") || c.at === null) return undefined;
  const at = c.at + off;
  return list?.items.find((q) => (q.kind === "gap" || q.kind === "missing") && q.t0 !== null && at >= q.t0 - 0.5 && at <= (q.t1 ?? q.t0) + 0.5);
}
