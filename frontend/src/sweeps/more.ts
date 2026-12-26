/* *More* of the four steps: its lines in groups, at most 12 in all (T2.11, held by tests/e2e/test_sweeps_results.py). What is rarely
   needed, or is a second way to something on the screen, is one press further: *All tools…*, its last line. */
import type { TFn } from "../i18n";
import type { MenuItem } from "../store";

export interface MoreGroup { title?: string; items: (MenuItem | false | null | undefined)[] }
/** The groups as one menu; an empty group has no title. */
export function moreItems(groups: MoreGroup[]): MenuItem[] {
  return groups.flatMap((g) => {
    const items = g.items.filter((x): x is MenuItem => !!x);
    return items.length ? [...(g.title ? [{ label: g.title, heading: true, run: () => {} }] : []), ...items] : [];
  });
}
/** *All tools…*, the last line of a menu: the rest, a plain list by the same names; none - no line. */
export const allTools = (t: TFn, items: MenuItem[]): MenuItem[] => (items.length ? [{ label: "", sep: true, run: () => {} }, { label: t("frAllTools"), cmd: "sw-all-tools", run: () => {}, items }] : []);
