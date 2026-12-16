/* DS1: the user guide's search (Help ▸ User guide, F1) - no screen, tested alone (guideSearch.test.ts) */
/** DS1: the guide's parts that hold every word searched for - a part is a heading and what follows it, to the next
 *  heading; a part found keeps the headings above it, so it is read in its place */
export function searchGuide(md: string, q: string): string {
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return md;
  const parts: { level: number; text: string }[] = [];
  for (const line of md.split("\n")) {
    const h = /^(#{1,3})\s/.exec(line);
    if (h || !parts.length) parts.push({ level: h ? h[1].length : 0, text: line });
    else parts[parts.length - 1].text += `\n${line}`;
  }
  const out: string[] = [];
  const above: { level: number; text: string }[] = [];
  for (const p of parts) {
    while (above.length && above[above.length - 1].level >= p.level && p.level > 0) above.pop();
    const low = p.text.toLowerCase();
    if (words.every((w) => low.includes(w))) {
      for (const a of above) if (!out.includes(a.text.split("\n")[0])) out.push(a.text.split("\n")[0]);
      out.push(p.text);
    }
    if (p.level > 0) above.push(p);
  }
  return out.join("\n\n");
}
