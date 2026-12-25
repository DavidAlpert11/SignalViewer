import type { Study, StudyRound } from "./studyTypes";

/** The last round that was written (*Only write the files*) and never sent - as the server has it (svcore/launcher.written): the one
 *  *Run the written files* runs, never another (L1). */
export const writtenRound = (s: Study | null | undefined): StudyRound | undefined => [...(s?.history ?? [])].reverse().find(onlyWritten);
export const onlyWritten = (r: StudyRound): boolean => r.proposals.length > 0 && !r.sent && r.proposals.every((x) => x.state === "pending");
