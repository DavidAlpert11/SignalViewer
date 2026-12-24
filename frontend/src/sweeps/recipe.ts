/* How a table was made (its recipe), read. Pure. */
import type { TableRecipe } from "./api";

/** The files a table is read from (a merged table: its parts'), in order. */
export const recipeFiles = (r: TableRecipe | Record<string, never>): string[] =>
  "merge" in r ? r.merge.parts.flatMap(recipeFiles) : "path" in r && r.path ? [r.path, ...(r.merged ?? []).map((m) => m.path)] : [];
