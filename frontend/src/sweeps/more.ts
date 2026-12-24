/* *More* of the four steps: its lines in groups, at most 12 in all (T2.11, held by tests/e2e/test_sweeps_results.py). */
import type { MenuItem } from "../store";

export interface MoreGroup { title?: string; items: (MenuItem | false | null | undefined)[] }
/** The groups as one menu; an empty group has no title. */
export function moreItems(groups: MoreGroup[]): MenuItem[] {
  return groups.flatMap((g) => {
    const items = g.items.filter((x): x is MenuItem => !!x);
    return items.length ? [...(g.title ? [{ label: g.title, heading: true, run: () => {} }] : []), ...items] : [];
  });
}
