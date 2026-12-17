import { useEffect, useState, type ReactNode } from "react";
import { useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import { searchGuide } from "../guideSearch";
import { GUIDE_PAGES } from "../guidePages";

/* T55: the user guide (docs/GUIDE.md, docs/GUIDE.he.md) inside the app - Help > User guide, F1. UG: the same dialog
   shows the page on managing versions and updates (docs/updates.md, docs/updates.he.md) - Help > Updates and
   versions, About, Settings > Updates. The pages are bundled into the UI by Vite (?raw, a lazy chunk), so every
   package has them offline, in both languages.
   Loaded only when opened. A small Markdown reader for what the pages use: headings, paragraphs, lists (- and 1.),
   tables, fenced code, `code`, **bold**, *italic*, [links] (their words only: the pages they point to are on the docs
   site, not in the app - except a link to a part of the same page, [x](#part), which scrolls there); pictures and the site's HTML lines (anchors, comments) are left out. Built as React elements
   (no HTML from text). */


/** The page as the app shows it: without the docs site's front matter, and without the line that points to the page in
 *  the other language and to where it is in the app ("(Hebrew: … Inside the app: …)") - the app shows the page in its
 *  own language, and the reader is already there. */
export function forTheApp(md: string): string {
  return md.replace(/^---\n[\s\S]*?\n---\n/, "").replace(/ ?\((?:Hebrew|English|באנגלית|בעברית):[\s\S]*?\*\)/, "");
}

/** a heading's anchor as the docs site makes it (MkDocs' toc: lower case, no punctuation, spaces to "-") */
export const guideSlug = (s: string) => s.replace(/[`*]/g, "").toLowerCase().replace(/[^\p{L}\p{N}_\s-]/gu, "").trim().replace(/\s+/g, "-");
const anchorId = (slug: string) => `guide-part-${slug}`;
function goTo(slug: string) {
  document.getElementById(anchorId(slug))?.scrollIntoView({ block: "start", behavior: "smooth" });
}

function inline(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(`[^`]+`|\[[^\]]+\]\([^)\s]+\)|\*\*[^*]+\*\*|\*[^*]+\*)/g;
  let last = 0, m: RegExpExecArray | null, k = 0;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const s = m[0];
    if (s.startsWith("`")) out.push(<code key={k++}>{s.slice(1, -1)}</code>);
    else if (s.startsWith("[")) {
      const words = inline(s.slice(1, s.indexOf("](")));
      const to = s.slice(s.indexOf("](") + 2, -1);
      out.push(to.startsWith("#")
        ? <a key={k++} href={to} className="guide-anchor" onClick={(e) => { e.preventDefault(); goTo(to.slice(1)); }}>{words}</a>
        : <span key={k++}>{words}</span>);
    }
    else if (s.startsWith("**")) out.push(<b key={k++}>{s.slice(2, -2)}</b>);
    else out.push(<i key={k++}>{s.slice(1, -1)}</i>);
    last = m.index + s.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export function renderGuide(md: string): ReactNode[] {
  const lines = md.replace(/\r/g, "").split("\n");
  const out: ReactNode[] = [];
  let i = 0, k = 0;
  let named: string | null = null;      // <a id="x"></a> before a heading (the Hebrew page's anchors)
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { i++; continue; }
    const a = /^<a id="([^"]+)"><\/a>/.exec(l);
    if (a) { named = a[1]; i++; continue; }
    if (/^(!\[|<)/.test(l)) { i++; continue; }               // a picture (not in the app), the site's anchors / comments
    if (l.startsWith("```")) {
      const code: string[] = [];
      for (i++; i < lines.length && !lines[i].startsWith("```"); i++) code.push(lines[i]);
      i++;
      out.push(<pre key={k++} className="guide-pre" dir="ltr">{code.join("\n")}</pre>);
      continue;
    }
    const h = /^(#{1,3})\s+(.*)$/.exec(l);
    if (h) {
      // the site's own anchor after a heading ("### Words { #id }") is its id, not words to show
      const own = /\s*\{\s*#([\w-]+)\s*\}\s*$/.exec(h[2]);
      const words = own ? h[2].slice(0, own.index) : h[2];
      const n = h[1].length, id = anchorId(own?.[1] ?? named ?? guideSlug(words));
      named = null;
      out.push(n === 1 ? <h2 key={k++} id={id}>{inline(words)}</h2> : n === 2 ? <h3 key={k++} id={id}>{inline(words)}</h3> : <h4 key={k++} id={id}>{inline(words)}</h4>);
      i++; continue;
    }
    if (l.startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].startsWith("|")) {
        const cells = lines[i].trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        if (!cells.every((c) => /^:?-+:?$/.test(c))) rows.push(cells);
        i++;
      }
      const [head, ...body] = rows;
      out.push(<table key={k++} className="guide-table"><thead><tr>{head.map((c, j) => <th key={j}>{inline(c)}</th>)}</tr></thead>
        <tbody>{body.map((r, a) => <tr key={a}>{r.map((c, j) => <td key={j}>{inline(c)}</td>)}</tr>)}</tbody></table>);
      continue;
    }
    const item = /^(- |\d+\. )/;
    if (item.test(l)) {
      // a list, - or 1. (UG); an indented line continues the item above, an indented "- " is a sub-item of it
      const ordered = !l.startsWith("- ");
      const items: { text: string; sub: string[] }[] = [];
      while (i < lines.length && (item.test(lines[i]) || (/^ {2,}\S/.test(lines[i]) && items.length))) {
        const x = lines[i], last = items[items.length - 1];
        if (item.test(x)) items.push({ text: x.replace(item, ""), sub: [] });
        else if (/^ {2,}- /.test(x)) last.sub.push(x.trim().slice(2));
        else if (last.sub.length) last.sub[last.sub.length - 1] += " " + x.trim();
        else last.text += " " + x.trim();
        i++;
      }
      const lis = items.map((x, j) => <li key={j}>{inline(x.text)}{x.sub.length > 0 && <ul>{x.sub.map((y, a) => <li key={a}>{inline(y)}</li>)}</ul>}</li>);
      out.push(ordered ? <ol key={k++}>{lis}</ol> : <ul key={k++}>{lis}</ul>);
      continue;
    }
    const para: string[] = [];
    while (i < lines.length && lines[i].trim() && !/^(#|\||- |\d+\. |```|!\[|<)/.test(lines[i])) { para.push(lines[i].trim()); i++; }
    out.push(<p key={k++}>{inline(para.join(" "))}</p>);
  }
  return out;
}

export default function GuideDialog() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const pageId = useApp((s) => s.guidePage) === "updates" ? "updates" : "guide";
  const page = GUIDE_PAGES[pageId];
  // the text of the page and language it was loaded for (another page or language shows nothing until its text comes)
  const [got, setGot] = useState<{ key: string; md: string } | null>(null);
  const key = `${pageId}/${lang}`;
  const md = got?.key === key ? got.md : null;
  const [q, setQ] = useState("");
  const close = () => useApp.setState({ guideOpen: false, guidePage: "guide" });
  useEscape(close, true);
  useEffect(() => {
    let off = false;
    (lang === "he" ? page.he() : page.en())
      // the docs site's front matter (its description) is not for the app
      .then((m) => { if (!off) setGot({ key, md: forTheApp(m.default) }); }).catch(() => { if (!off) setGot({ key, md: "" }); });
    return () => { off = true; };
  }, [lang, page, key]);
  return (
    <div className="scrim" onMouseDown={close}>
      <div className={`dialog guide guide-${pageId}`} role="dialog" aria-label={t(page.title)} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t(page.title)}</h2>
          <input className="guide-search" type="search" autoFocus value={q} placeholder={t("guideSearch")} aria-label={t("guideSearch")}
            onChange={(e) => setQ(e.target.value)} />
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-body guide-body">{md === null ? null : (() => {
          const found = searchGuide(md, q);
          return found.trim() ? renderGuide(found) : <p className="hint guide-none">{t("guideNone")}</p>;
        })()}</div>
      </div>
    </div>
  );
}
