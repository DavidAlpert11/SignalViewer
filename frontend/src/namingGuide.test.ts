/* N2: the guide is written from the finders' own tables - docs/naming.md and naming.he.md carry it between their markers,
   so the docs site cannot drift from the app. SV_WRITE_NAMING=1 writes it into them. */
import { describe, expect, it } from "vitest";
import { loadLang } from "./i18n";
import { namingGuide } from "./namingGuide";
import EN from "../../docs/naming.md?raw";
import HE from "../../docs/naming.he.md?raw";

const env = (globalThis as unknown as { process?: { env: Record<string, string | undefined> } }).process?.env ?? {};
const M0 = "<!-- names-guide: written by the app (frontend/src/namingGuide.ts, SV_WRITE_NAMING=1 npx vitest run src/namingGuide.test.ts) - do not edit by hand -->";
const M1 = "<!-- /names-guide -->";
const inside = (doc: string) => doc.slice(doc.indexOf(M0) + M0.length + 1, doc.indexOf(M1));

describe("N2: the naming guide", () => {
  for (const [lang, doc, file] of [["en", EN, "naming.md"], ["he", HE, "naming.he.md"]] as const) {
    it(`docs/${file} carries the app's guide`, async () => {
      await loadLang(lang);
      const g = namingGuide(lang);
      if (env.SV_WRITE_NAMING) {
        const fs = await import(/* @vite-ignore */ ["node", "fs"].join(":")) as { writeFileSync: (p: URL, d: string) => void };
        fs.writeFileSync(new URL(`../../docs/${file}`, import.meta.url), doc.slice(0, doc.indexOf(M0) + M0.length + 1) + g + doc.slice(doc.indexOf(M1)));
        return;
      }
      expect(inside(doc)).toBe(g);
    });
  }
  it("names every role word of the tables", async () => {
    const g = namingGuide("en");
    for (const w of ["latitude", "lng", "hgt", "phi", "psi", "q[0]", "posx", "origin", "XKF1", "6dof", "ekf", "ublox", "cmd", "commanded"]) expect(g).toContain(`\`${w}\``);
  });
});
