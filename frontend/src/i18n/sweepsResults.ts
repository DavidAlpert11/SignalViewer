/* Results, Data, the recordings and the page for the boss as the owner approved them (rules T - T3). The server's own sentences
   are in sweepsConclude.ts (cc_...); the strip's in sweepsStrip.ts (tp...). */
export const en = {
  frMore: "More", frRounds: "{k} rounds",
  // what was checked: one closed line
  rvLooked: "Looked for:", rvSmall: "smallest {c}", rvLarge: "largest {c}", rvAtMost: "at most {v}", rvAtLeast: "at least {v}", rvMoreLimits: "{n} more limits", rvNoGoal: "no goal yet",
  rvAllTried: "all {n} combinations tried", rvTried: "{n} of {of} combinations tried", rvTriedN: "{n} combinations tried", rvRead: "{n} rows read",
  rvBackOf: "{n} of {of} runs came back",
  rvCheckedTip: "What was checked: the values, the limits, and what it is computed on",
  rvYouChose: "You chose", rvEveryOne: "Must hold in every one", rvAssumed: "Assumed", rvLimits: "Limits",
  rvValues: "{lo} to {hi} ({n} values)", rvComputed: "Computed on", rvGoalWhich: "Goal", rvGoalEdit: "Change the goal…",
  // the answer
  rvReading: "Reading…", rvWait: "Finding the best…", rvNoAnswer: "No answer yet", rvMissingAny: "Not all the runs came back", rvIsNow: "{c} is {v}.", rvSplitNow: "Only {c} = {v}.", rvSplitAll: "All together",
  rvOver: "Over the limit if {c} is {v}.",
  rvNone: "No combination meets the limits", rvNone1: "No combination meets the limit",
  rvMissing: "{n} of {of} runs did not come back", rvMissing1: "1 of {of} runs did not come back", rvMissingBest: "The best of those that did: {v} at {set}.", rvMissingNoBest: "Of those that did, none holds.",
  rvNeverNone: "No combination was run at {values} yet: there is no best.", rvNeverBest: "Best of the {completed} checked on all of them.", rvNeverSome: "{completed} of {of} were completed.", rvComplete: "Complete {n} more", rvByScenario: "Each combination was run at one {h} only", rvByScenarioSome: "No combination was run at every {h}",
  rvBestEach: "The smallest {c} at each {h}", rvBestEachMax: "The largest {c} at each {h}", rvHoldOf: "{k} of {n} hold", rvCombos: "{n} combinations", rvByScenarioLead: "A best for each {h}; none over all of them.",
  rvNoGoalHold: "{n} of {of} combinations meet the limits", rvNoGoalLead: "Nothing says which of them is best: set a goal.",
  rvChosen: "Chosen:", rvChosenNoWhy: "no reason was written", rvEdit: "Edit", rvTakeBack: "Take the choice back",
  rvIsBetter: "Show the best now",
  // the buttons
  rvChoose: "Choose one…", rvChooseWhy: "Why, in one sentence", rvChooseThis: "This is the one", rvChooseOpen: "the one that is open", rvChooseLine: "the one on this line",
  rvCloser: "Look closer around ★", rvCloserN: "Look closer around ★ ({n} runs)", rvCloserTip: "The next round, near the best: set on Run, nothing is sent yet",
  rvRecordAgain: "Run it again with a recording", rvAgainBeside: "Run it and those beside it again", rvAgainSent: "{n} combinations sent again",
  rvBetween: "Run between them", rvChangeLimit: "Change the limit", rvRunMissing: "Run the {n} again", rvRunMissing1: "Run it again",
  // More
  rvFurther: "Look further", rvThis: "★", rvShowBest: "Show ★ in Data", rvOpenBest: "Every run of ★", rvRunNear: "Run near it",
  rvWhyOthers: "Why {n} do not hold", rvGoals: "The goals, compared", rvChoices: "The design choices, compared", rvSplit: "Each {c} by itself", rvTradeOff: "The trade-off between the goals",
  rvCharts: "Charts and maps", rvDecide: "Decide, in full", rvTogether: "The systems together", rvJournal: "Journal",
  // the picture
  rvPicture: "The picture of the answer", rvBackToPicture: "Back to the picture",
  rvAxisWorst: "{c}, at worst", rvAxisJudged: "{c}, {judge}", rvLimitLine: "limit", rvLost: "did not come back", rvAlong: "{c} (along a line only {c} changes)", rvStSolid: "solid: {hold} of {all} beside it hold", rvStSingle: "on a single value: 0 of {all} hold", rvStEdge: "at the edge: {hold} of {run} beside it hold", rvStUnknown: "{run} of {all} beside it were run, {hold} hold",
  rvEach: "Each dot is a combination.", rvDense: "Darker: more combinations. A lone one is a dot.",
  rvTitlePlain: "{goal} by {c}", rvTitleTwo: "{a} against {b}", rvTitleTwoNote: "The line joins those that nothing beats.", rvTitleMany: "A line per goal; left is better",
  rvTitleLuck: "Every {c} gives much the same {goal}", rvTitleNone: "None gets under the limit", rvTitleNoneOver: "None gets over the limit", rvTitleLost: "Nothing is known at {c} {list}",
  rvTitleAssume: "{goal} when {c} turns out otherwise", rvTitlePrefer: "{goal} when only {c} changes", rvTitleScenario: "{goal} by {c}, a colour for each {h}",
  rvChosenFor: "{c} (judged with {v})",
  // the list of places
  rvPlaceSolid1: "1 solid place", rvPlaceSolid: "{n} solid places", rvPlaceSingle1: "1 on a single value", rvPlaceSingle: "{n} on a single value", rvPlaceEdge1: "1 at the edge", rvPlaceEdge: "{n} at the edge",
  rvPlaceOther1: "1 good place", rvPlaceOther: "{n} good places", rvPlaceMore1: "1 more place", rvPlaceMore: "{n} more places",
  rvJoinUnknown: "Not known whether they join: combinations between them were not run.", rvArea: "{n} hold around ★",
  rvFirst: "The first {n}", rvClosest: "The closest {n}", rvAll: "All {n}", rvAllTitle: "All {n} combinations",
  rvEveryColumn: "Every column",
  // the lines
  rvIf: "If {c} is {v}, not {now}?", rvIfPlain: "If {c} is {v}?", rvIfOk: "Does {c} matter?", rvIfMore1: "One more assumption: {list}", rvIfMore: "{n} more assumptions: {list}",
  rvGives: "{n} gives {v}", rvGivesOver: "{n} gives {v}, over the limit", rvGivesNothing: "{n} was not run there", rvNothingBeside: ", but nothing beside it holds",
  rvKeep: "Keep {c} at {v}?", rvKeepNone: "Nothing holds then.", rvKeepUnrun: "It was not run.", rvKeepCosts: "{v}: costs {price} more", rvKeepSaves: "{v}: costs nothing", rvKeepIs: "★ has it already",
  rvStillSolid: ", still solid", rvNotSolid: ", but not solid", rvStillUnknown: "",
  rvWhatIf: "What if…?", rvWhatIfTip: "One column at another value: what the best gives then", rvWhatColumn: "Column", rvWhatValue: "is", rvWhatClose: "Close the question",
  // the ticked
  rvTicked: "{n} ticked", rvRunRecorded: "Run {n} with a recording", rvRunThem: "Run them", rvExportRuns: "Export the runs", rvUntick: "Untick",
  rvInWorst: "in the worst {h}", rvInWorstAny: "in the worst case", rvInAll: "in every {h}", rvInAllAny: "in every case", rvWhichScenario: "Which runs of each combination",
  // recordings (T1)
  rdOne: "1 recording", rdMany: "{n} recordings", rdNone: "No recordings yet", rdOpen: "Open", rdOpenN: "Open {n} together", rdCombination: "Combination", rdResult: "Result", rdFile: "File",
  rdSame: "as before", rdWas: "it was {v}: the program does not repeat itself, or it changed", rdGone: "the file is gone", rdNoFile: "no recording in {folder}", rdChooseFile: "Choose the file",
  rdRunning: "{done} of {count} done", rdStop: "Stop", rdStopped: "stopped", rdFailed: "failed: {why}", rdWaiting: "waiting", rdGoing: "running",
  rdSettings: "How it records…", rdFound: "The recordings are in {folder}, named {name}", rdFound1: "Where the others are was not found by this name",
  rdHowTitle: "What makes the program record?", rdHowLead: "Asked once, and kept with the study. It is no column: it changes no result and no count.",
  rdByValue: "A value the program reads", rdByWords: "Words added to the command", rdName: "Name", rdVal: "Value", rdIn: "In the file", rdInTip: "The file the value is written to; empty: sent with the other values",
  rdWhere: "Where is the recording written?", rdOwn: "In the run's own folder", rdElse: "In another folder", rdFolder: "Folder", rdPattern: "File name",
  rdRunNow: "Run {n} with a recording", rdSave: "Keep it", rdCancel: "Cancel", rdMany_ask: "{n} runs with a recording. The files can be large. Run them all?", rdMany_ok: "Run {n}",
  rdNeedsProgram: "This table was opened by itself: only a study that runs your program can record.",
  // why it cannot (recorded.TEXTS)
  rec_no_record: "First say what makes the program record.", rec_not_here: "Runs with a recording run on this PC. This study's runs are sent elsewhere.",
  rec_not_sent: "The command does not send names and values, so {name} would not reach the program. Give the words that make it record.",
  rec_is_input: "{name} is a column of the study already. What makes the program record is not one.", rec_nothing: "No combination was chosen.",
  rec_no_columns: "The combination {values} has no value for {columns}.", rec_many: "{count} runs with a recording: the files can be large.",
  rec_running: "The study's runs are going. Record when they end.", rec_recording: "Runs with a recording are going. Wait for them, or stop them.",
  rec_no_recording: "The study has no recording {id}.", rec_no_file: "There is no file {path}.", rec_none_written: "The program wrote no recording in {folder}.",
  // Data
  dvAbove: "{c} {v} or more meets the limits", dvBelow: "{c} {v} or less meets the limits", dvMostAbove: "Most of those from {c} {v} up meet the limits", dvMostBelow: "Most of those up to {c} {v} meet the limits",
  dvNoSplit: "No single input decides it", dvAllHold: "Every combination meets the limits", dvNoneHold: "No combination meets the limits", dvNoLimit: "{n} combinations, no limit yet", dvNoRuns: "{n} runs",
  dvReasonAbove: "{yes} of {of} from {v} up meet them; below it, {yes2} of {of2}.", dvReasonBelow: "{yes} of {of} up to {v} meet them; above it, {yes2} of {of2}.",
  dvHold: "{n} of {of} meet the limits.", dvDrag: "Drag along an axis to keep a range.", dvPicked: "{n} of {of} picked", dvKeep: "Keep only these", dvExclude: "Exclude", dvGroup: "Save as group…", dvClear: "Clear",
  dvPlot: "The plot", dvPerRun: "One line per run", dvTools: "Columns, colour, zoom…", dvGroups: "Groups…", dvTable: "+ Table…", dvRest: "The rest", dvLines: "Which lines…", dvKept: "Kept: {n} of {of}",
  dvHideTools: "Hide the plot's tools", dvHideGroups: "Hide the groups", dvBest: "★ in Results", dvWhole: "The whole table…",
  // the page for the boss
  bpBy: "[your name]", bpChose: "We choose {set}", bpNotYet: "No recommendation yet", bpNotYetWhy: "Nothing was chosen. The best so far: {set}.", bpNotYetNone: "Nothing meets the limits yet.",
  bpAllowed: "allowed: {list}", bpTrust: "Why it can be trusted", bpChange: "What would change it", bpNext: "What next",
  bpBack: "All {n} runs came back.", bpBackSome: "{n} of {of} runs came back.", bpNothingChanges: "Nothing that was tried changes it.", bpUntested: "No assumption was tried at another value.", bpIf: "If {c} is {v}, {goal} is {then}: over the limit.", bpThen: "Then {set} holds ({v})", bpName: "Your name",
  bpNextRecord: "One run with a recording, to show what happens in it.", bpNextRecorded: "A recording of it is there to watch.", bpNextCloser: "A round near ★: {n} runs.", bpNextChoose: "Choose one, with the reason.", bpNextNone: "Nothing more is planned.",
  bpHow: "How it was done", bpCaption: "Each dot is a combination. Green: within the limits. The line: only {c} changes.", bpCaptionPlain: "Each dot is a combination. Green: within the limits.",
};
