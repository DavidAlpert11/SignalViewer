import { isValidElement, type ReactElement, type ReactNode } from "react";
import { describe, expect, it } from "vitest";
import { renderGuide } from "./GuideDialog";
import { forTheApp } from "../guideText";
import { GUIDE_PAGES } from "../guidePages";
import { translate } from "../i18n";

/* UG: the docs pages the app shows offline (Help ▸ User guide, Help ▸ Updates and versions) are bundled into the UI by
   Vite (GUIDE_PAGES: docs/*.md?raw, a lazy chunk) - so every package that carries frontend/dist carries them, in both
   languages. Each page is there, and reads well in the app's small renderer: its lists, tables and code come out as
   such, and nothing of the site's own (pictures, anchors, comments, front matter) shows as text. */

const kids = (n: ReactNode): ReactNode[] => (isValidElement(n) ? [(n as ReactElement<{ children?: ReactNode }>).props.children] : [n]).flat(9);
const text = (n: ReactNode): string => (typeof n === "string" || typeof n === "number" ? String(n)
  : Array.isArray(n) ? n.map(text).join("") : isValidElement(n) ? kids(n).map(text).join("") : "");
const types = (ns: ReactNode[]) => ns.map((n) => (isValidElement(n) ? String(n.type) : "text"));

async function page(id: keyof typeof GUIDE_PAGES, lang: "en" | "he") {
  const m = await GUIDE_PAGES[id][lang]();
  return m.default.replace(/^---\n[\s\S]*?\n---\n/, "");
}

describe("UG: the pages inside the app", () => {
  it("fenced code is one block, kept as typed", () => {
    const out = renderGuide("Before.\n\n```\npip install signalviewer\n  signalviewer\n```\n\nAfter.");
    expect(types(out)).toEqual(["p", "pre", "p"]);
    expect(text(out[1])).toBe("pip install signalviewer\n  signalviewer");
  });
  it("a picture indented under a list item is left out, not shown as its words", () => {
    const out = renderGuide("- One.\n\n  ![A picture's words](images/x.png)\n\n- Two.\n\n  ![Alone](images/y.png)\n\nAfter.");
    const all = out.map(text).join("\n");
    expect(all).not.toMatch(/!|picture|Alone/);
    expect(all).toContain("One.");
    expect(all).toContain("After.");
  });
  for (const id of Object.keys(GUIDE_PAGES) as (keyof typeof GUIDE_PAGES)[])
    for (const lang of ["en", "he"] as const)
      it(`${id} (${lang}) is bundled, titled in both languages, and reads as headings, lists and tables`, async () => {
        const md = await page(id, lang);
        expect(md.length).toBeGreaterThan(2000);
        expect(translate(lang, GUIDE_PAGES[id].title)).toBeTruthy();
        const out = renderGuide(md);
        const ts = types(out);
        expect(ts.filter((t) => t === "h3").length).toBeGreaterThan(5);
        expect(ts).toContain("table");
        const all = out.map(text).join("\n");
        expect(all).not.toMatch(/<!--|<a id=|!\[|description:/);
      });

  it("the updates page: numbered steps are lists, the sections in order", async () => {
    const out = renderGuide(await page("updates", "en"));
    const ts = types(out);
    expect(ts).toContain("ol");
    const h = out.filter((n) => isValidElement(n) && n.type === "h3").map(text);
    const want = ["In one minute", "Which file for which computer", "Setting up once", "At every release",
      "Online, folder only, offline", "Turning it off - and on again", "Security in plain words", "When something goes wrong",
      "Questions trainees ask"];
    expect(h).toEqual(want);
    // a step's sub-list stays inside its step
    const steps = out.find((n) => isValidElement(n) && n.type === "ol" && text(n).includes("See that the release is out"));
    expect(text(steps)).toContain("SignalViewer-Setup-X.Y.Z.exe");
  });
  // the walk (WB): a link to a part of the same page scrolls there - so every such link has its heading
  for (const id of Object.keys(GUIDE_PAGES) as (keyof typeof GUIDE_PAGES)[])
    for (const lang of ["en", "he"] as const)
      it(`${id} (${lang}): every link to a part of the page finds its heading`, async () => {
        const md = await page(id, lang);
        const ids = new Set<string>();
        const walk = (n: ReactNode) => {
          if (Array.isArray(n)) { n.forEach(walk); return; }
          if (!isValidElement(n)) return;
          const pr = n.props as { id?: string; children?: ReactNode };
          if (pr.id) ids.add(pr.id);
          walk(pr.children);
        };
        renderGuide(md).forEach(walk);
        const links = [...md.matchAll(/\]\(#([^)\s]+)\)/g)].map((m) => m[1]);
        for (const l of links) expect(ids.has(`guide-part-${l}`), `${id}/${lang}: #${l}`).toBe(true);
        expect(md.includes("{ #") ? renderGuide(md).map(text).join("\n") : "").not.toMatch(/\{ #/);   // the site's anchors are not words
      });
  // WB2: inside the app the page is in the app's language and the reader is in the app - no line pointing elsewhere
  for (const lang of ["en", "he"] as const)
    it(`updates (${lang}): the other-language line is not shown in the app`, async () => {
      const m = await GUIDE_PAGES.updates[lang]();
      const out = forTheApp(m.default);
      expect(out).not.toMatch(/Hebrew:|באנגלית:|Inside the app|בתוך האפליקציה/);
      expect(out).toContain(lang === "en" ? "everything you need is here." : "כל מה שצריך נמצא כאן.");
    });
});
