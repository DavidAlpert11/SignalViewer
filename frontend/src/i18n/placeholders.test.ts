// B3 (lecturer's review): translate() replaced only the first "{k}" - 41 strings with a placeholder used twice
// showed the raw "{folder}" the second time. Every key, both languages: no placeholder is left after filling.
import { expect, test } from "vitest";
import { dictionaries, loadLang, translate, type TKey } from "./index";

test("every placeholder of every key is filled, also when used twice", async () => {
  await loadLang("he");
  let repeated = 0;
  for (const lang of ["en", "he"] as const) {
    const dict = dictionaries[lang]!;
    for (const key of Object.keys(dict) as TKey[]) {
      const names = [...String(dict[key]).matchAll(/\{(\w+)\}/g)].map((m) => m[1]);
      if (!names.length) continue;
      if (new Set(names).size < names.length) repeated++;
      const vars = Object.fromEntries(names.map((n) => [n, 7]));
      const out = translate(lang, key, vars);
      for (const n of names) expect(out, `${lang}:${key}`).not.toContain(`{${n}}`);
    }
  }
  expect(repeated).toBeGreaterThan(0);
});

test("a value with $& is put in as it is", () => {
  expect(translate("en", "savedTo", { path: "a$&b" })).toBe("Saved: a$&b");
});
