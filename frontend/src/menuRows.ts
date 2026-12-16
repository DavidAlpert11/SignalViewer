/* FI 14 / DS1: how a menu's items are laid out - its rows, each an item or a named group (a heading and the items
   under it, to the next heading or separator). The same at the top level and in a submenu (a heading at the top
   level used to be drawn as an ordinary item that did nothing). No screen: tested alone (menuRows.test.ts). */
import type { MenuItem } from "./store";

export type MenuRow =
  | { kind: "item"; item: MenuItem; i: number }
  | { kind: "group"; head: MenuItem; i: number; items: { item: MenuItem; i: number }[] };

export function menuRows(items: MenuItem[]): MenuRow[] {
  const out: MenuRow[] = [];
  for (let i = 0; i < items.length;) {
    const it = items[i];
    if (!it.heading) { out.push({ kind: "item", item: it, i }); i++; continue; }
    let j = i + 1;
    while (j < items.length && !items[j].heading && !items[j].sep) j++;
    out.push({ kind: "group", head: it, i, items: items.slice(i + 1, j).map((item, k) => ({ item, i: i + 1 + k })) });
    i = j;
  }
  return out;
}

/** The rows a user can click (headings and separators are not): what a menu's size is counted in. */
export const clickable = (items: MenuItem[]) => items.filter((x) => !x.heading && !x.sep);
