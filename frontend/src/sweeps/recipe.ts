/* How a table was made (its recipe), read. Pure. */
import type { HowRead, TableRecipe } from "./api";

/** The files a table is read from (a merged table: its parts'), in order. */
export const recipeFiles = (r: TableRecipe | Record<string, never>): string[] =>
  "merge" in r ? r.merge.parts.flatMap(recipeFiles) : "path" in r && r.path ? [r.path, ...(r.merged ?? []).map((m) => m.path)] : [];

/** How each file of a table is read, as chosen by hand ({}: as the app finds it). */
export const readsOf = (r: TableRecipe | Record<string, never>): Record<string, HowRead> =>
  "merge" in r ? Object.assign({}, ...r.merge.parts.map(readsOf)) : "path" in r && r.path ? { [r.path]: r.read ?? {} } : {};
