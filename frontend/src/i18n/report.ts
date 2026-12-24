/* The Report screen's own words (RP-1, 2026-12-22: the first-use card, the library's merged categories, one Save as,
   the options' help) - English here, Hebrew in i18n/he/report.ts (`he: typeof en`, so tsc enforces both). The older
   report words (rd… / rp…) are in live.ts; a key the server says too is listed in tools/report_words.py. */
export const en = {
  // the first-use card: an untouched document offers the automatic report itself
  rdStartAuto: "Nothing is written yet. The automatic report looks at {name} and writes what it finds - the verdict, what stands out, then each part that has something to say. You edit it like any text.",
  rdAbout: "This report is about {list}.",
  rdAboutMissing: "Not open now: {list}.",
  rdAboutOther: "Also open, not in the report: {list}.", rdAboutOthers: "{n} more recordings are open, not in the report: {list}.",
  rdAboutAdd: "Take all the open recordings in",
  rdStartAutoGo: "Make the automatic report of {name}",
  rdStartAutoFiles: "the {n} open files",
  rdStartEmpty: "Start empty",
  // one export button
  rdSaveAs: "Save as…",
  rdSaveAsHint: "The report as a file: an HTML page (every plot live, opens anywhere), PDF, Word, a presentation, Markdown; or sent to a Confluence page",
  rdSaveMd: "Markdown (.md, the plots as pictures beside it)",
  rdReportLangHint: "The language the report is written in (its parts, headings and numbers) - not the app's",
  rdSource: "Source",
  rdOptionsCog: "The report's options: Markdown or LaTeX source, its theme, my templates; empty it or start again",
  rdMyLibrary: "My templates",
  // the library
  rpNotHere: "Not in these files: {list}.",
  rpNotHereHint: "A category appears when the open files have something for it",
  rpCatVerify: "Opening and verification",
  rpCatSession: "From this session",
  rpPartNotes: "The notes", rpPartNotesHint: "The notes written on the plots, in time order",
  rpPartFindings: "The marked findings", rpPartFindingsHint: "What was marked as a finding while investigating",
  rpPartInvestigation: "The investigation", rpPartInvestigationHint: "The investigation's steps: the conditions, the notes by status, the journal",
  rpPartProcess: "What was done (the data and the steps)", rpPartProcessHint: "The files, what was done to them, the conclusion",
  rpPartVerdict: "The verdict written in the session", rpPartVerdictHint: "The verdict set in Compare / Checks, with its reason",
  rpJudgeAs: "Judge as", rpJudgeNone: "not chosen", rpJudgeGuess: "not chosen - looks like: {k}",
  rpJudgeHint: "The kind of vehicle whose limits judge the recording (roll, climb rate, load factor…). Not chosen: a suggested kind's limits run as observations only. The ready reports are written with the choice.",
  rpProfilePart: "The profile and its limits",
  rdHelpMore: "Options and parts that are typed, not listed in the library:\n[[tracking | table]] the table only · [[tracking | tol 2, outside 1%]] a tolerance · [[navigation | position]] / velocity / attitude / table · [[differences | table]] · [[parted A B | table]] · [[runs max SIGNAL]] the runs ranked by one number · [[changed FILE | from 2, to 8]] · [[regression earlier.results.json]] what changed since an earlier report\n[[chain strip]] the stages in one line · [[chain method]] · [[chain response]] · [[chain imu]] · [[chain identify]] · [[chain fidelity]] (they come with the ready report *Flight end to end*)\n[[health | table]] several runs in one table · [[moments | flags]] only what the recording flags · [[verdicts | observations]] · [[quality | quiet]] nothing when every recording is usable\n[[answer]] and [[summary]] are older openers - [[bottomline]] says both.",
};
