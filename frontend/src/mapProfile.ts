/** TM4 / AF2: the platform the map's objects declare - read by the report's library (the ready report's [[profile]]) and
 *  by *End to end* (the chain's bounds for that kind, backend/svcore/profiles.py chain_limits). */
import type { Tab } from "./store";

/** The kind most objects were set to, when it is not the default "aircraft" (a new object is an aircraft until someone
 *  says otherwise: that is no choice; [[profile aircraft]] says it). */
export function mapProfile(kinds: string[]): string | undefined {
  const n = new Map<string, number>();
  for (const k of kinds) if (k && k !== "aircraft") n.set(k, (n.get(k) ?? 0) + 1);
  return [...n.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0]?.[0];
}

/** The kinds of the objects shown on the workspace's maps */
export function mapKinds(tabs: Tab[]): string[] {
  return tabs.flatMap((tb) => tb.plots.flatMap((p) => (p.objects ?? []).filter((o) => !o.hidden).map((o) => o.kind)));
}
