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

/** A submenu's items with no submenu of their own (one level is the menu's limit, DS2): a nested list becomes a named
 *  group - its title as a heading, its items under it (each keeps its command, else its list's). */
export function flatSub(items: MenuItem[]): MenuItem[] {
  return items.flatMap((x) => (x.items ? [{ label: x.label, run: () => {}, heading: true }, ...x.items.map((y) => ({ ...y, cmd: y.cmd ?? x.cmd })),
    { label: "", run: () => {}, sep: true }] : [x]));
}

/** Rows that fit: the first `room` clickable rows stay, the rest go into one named submenu (`more`) at the end, its
 *  nested lists made named groups. A row marked `main` stays, whatever its place. Headings and separators stay with the rows they belong to. */
export function fitRows(items: MenuItem[], room: number, more: MenuItem): MenuItem[] {
  if (clickable(items).length <= room) return items;
  const keep: MenuItem[] = [], rest: MenuItem[] = [];
  let n = 0;
  let left = items.filter((x) => x.main).length;                 // the places kept for those still to come
  for (const it of items) {
    if (it.main) { keep.push(it); n++; left--; } else if (n < room - 1 - left) { keep.push(it); if (!it.heading && !it.sep) n++; } else rest.push(it);
  }
  while (keep.length && keep[keep.length - 1].heading) rest.unshift(keep.pop()!);
  while (rest.length && rest[0].sep) rest.shift();
  while (rest.length && (rest[rest.length - 1].sep || rest[rest.length - 1].heading)) rest.pop();
  return [...keep, { ...more, items: flatSub(rest) }];
}

/** One row of a command's second list (Legend ▸ Above / Beside...), shown in place in Ctrl+K */
export interface SubCmd { id: string; label: string; run: () => void; off?: string }

/** A menu's items as a command's second list (a nested list's items under it; a disabled one greyed with its reason). */
export const menuSub = (id: string, items: MenuItem[] | undefined): SubCmd[] => flatSub(items ?? []).filter((x) => !x.sep && !x.heading && !x.items)
  .map((x, i) => ({ id: `${id}-${i}`, label: x.label, run: x.run, off: x.disabled ? x.why ?? "" : undefined }));
