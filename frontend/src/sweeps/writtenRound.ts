import type { TFn } from "../i18n";
import type { Study, StudyRound } from "./studyTypes";

/** The last round that was written (*Only write the files*) and never sent - as the server has it (svcore/launcher.written): the one
 *  *Run the written files* runs, never another (L1). */
export const writtenRound = (s: Study | null | undefined): StudyRound | undefined => [...(s?.history ?? [])].reverse().find(onlyWritten);
/** Why no next round can be made, for a person: with nothing back and a round written, that this is the one to run. */
export const noNext = (t: TFn, s: Study | null | undefined, error: string | undefined): string => {
  const w = /^No results yet/.test(error ?? "") ? writtenRound(s) : undefined;
  return w ? t("rwRunFirst", { k: w.round }) : error ?? "";
};
export const onlyWritten = (r: StudyRound): boolean => r.proposals.length > 0 && !r.sent && r.proposals.every((x) => x.state === "pending");
