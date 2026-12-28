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
