/* Which tables *How the file is read* can be asked of (components/sweeps/FileRead.tsx). */
import { recipeFiles } from "./recipe";
import type { Study } from "./state";

/** Can the file's rows be chosen: it is a file with rows (never a study's own collected results, which the app writes). */
export const canChoose = (study: Study): boolean => !study.studyTable && recipeFiles(study.tables[study.use]?.recipe ?? {}).some((f) => /\.(csv|tsv|txt|xlsx?)$/i.test(f));
