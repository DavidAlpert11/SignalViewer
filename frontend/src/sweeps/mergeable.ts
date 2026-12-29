import type { Study, StudyTable } from "./state";

/** What can be merged: this tab's tables, and - by their files - those open in other tabs (not a study's own rounds). */
export function mergeable(studies: Study[], active: number): { table: StudyTable; path?: string }[] {
  const study = studies[active];
  if (!study || study.recordings) return [];
  const here = study.tables.filter((x) => !x.merged || study.picked.includes(x.id)).map((table) => ({ table }));
  const fileOf = (x: StudyTable) => ("path" in x.recipe ? x.recipe.path : "");
  const has = new Set(study.tables.map(fileOf).filter(Boolean));
  const there = studies.flatMap((s, i) => (i === active || s.studyTable || s.recordings ? []
    : s.tables.filter((x) => !x.merged && fileOf(x) && !has.has(fileOf(x))).map((table) => ({ table, path: fileOf(table) }))));
  return [...here, ...there];
}

/** The merged table there is already that these tables, put together this way, would only make again (FIN-1 A1):
 *  the card says it instead of making "a + b (2)". Another way, other keys or another source column is another table. */
export function madeAlready(study: Study, parts: { table: StudyTable; path?: string }[], spec: { how: "concat" | "join"; keys: string[]; source: string; dedupe: boolean }): StudyTable | undefined {
  const of = (r: unknown): string => {
    const x = r as { path?: string; merge?: { parts: unknown[] } };
    return x.merge ? x.merge.parts.map(of).sort().join("\n") : x.path ?? "";
  };
  const want = parts.map((x) => of(x.table.recipe));
  if (want.length < 2 || want.some((w) => !w)) return undefined;
  const same = (m: typeof spec) => m.how === spec.how && m.source === spec.source && m.dedupe === spec.dedupe
    && (spec.how !== "join" || [...m.keys].sort().join("\n") === [...spec.keys].sort().join("\n"));
  return study.tables.find((x) => "merge" in x.recipe && x.recipe.merge && same(x.recipe.merge)
    && x.recipe.merge.parts.map(of).sort().join("\n") === [...want].sort().join("\n"));
}
