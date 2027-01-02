import { plainWords } from "./i18n/drawn";
import type { ClockInfo, CounterInfo, TimingShape } from "./msgTiming";
import type { Structure } from "./store/model";
import { translate } from "./i18n";
import type { NoiseVerdict } from "./noise";
import { batcher } from "./dataBatch";
import type { Answers, GapRequest, HeightsRequest, Place } from "./api.gen";
import type { GlanceItem, GlanceStat, MapObject, PinnedSearch } from "./store";

/* ARCH-2: what the routes of the map's objects and of the map answer - made from the server's own types (tools/make_api_types.py) */
export type { Answers, KeepEstimate, KeepProgress, KeptArea, MapName, MyMap, QuatFound } from "./api.gen";

export type StorageKind = "cache" | "uploads" | "tiles" | "memory";
/** memory (P2): not on disk - the results kept in memory to be fast, with its limit and per kind */
export type StorageInfo = Record<StorageKind, { path: string; bytes: number; limit?: number; kinds?: Record<string, { bytes: number; entries: number }> }>;
/** The welcome screen's examples (backend routes/fs.py EXAMPLE_SETS). */
export type ExampleId = "ardupilot" | "bench" | "servoStep" | "simVsFlight" | "gncEndToEnd" | "bridgeInspection" | "ballistics" | "investigate" | "engineMap"
  | "serialLink" | "gpsNmea" | "canBus" | "reportDemo" | "sweepTable" | "sweepAssumptions" | "folderOfFlights" | "smartSweepDemo" | "runEnvelope"
  | "homework" | "gncSplit" | "paramChange" | "navFault";
/** How an example opens: a study file or a table in Sweeps, a folder summed up, recordings with the example's own layout
 *  (its templates, one per language, come with it); none: recordings with their suggested view. */
export type ExampleOpen = "study" | "sweep" | "summary" | "layout" | "files";
/** P1: what an export of a map's objects reports: the rate used (lowered for a long recording) and the
 *  objects left out because they have no position (P2). */
interface FlightExport { path: string; objects: number; size?: number; rate: number; lowered: boolean; leftOut: string[]; /** its place is not known: written from 0, 0, and the file says so */ placeless?: boolean }

/** P3: a message type the firmware wrote with another length than its FMT (written), or unreadable. */
export interface FaultyMessage {
  name: string;
  declared?: number;          // the length its FMT says
  written?: number;           // the length really written (or a type with no FMT: its length)
  names?: number; fields?: number;   // its FMT lists `names` column names for `fields` values
  noFormat?: boolean;         // no usable FMT at all: "#<type number>"
}

export interface SignalTransform { expr?: string; scale?: number; offset?: number; dt?: number;
  unit?: string }                          // the unit shown after a unit conversion (units.ts)
export interface SignalInfo {
  id: string; name: string; discrete?: boolean;
  n?: number; rate?: number;            // T22: samples and mean sample rate (Hz), from the describe
  labels?: Record<string, string>;      // text values: code -> text (states, flight modes)
  transform?: SignalTransform;          // a change made on the signal itself
  unit?: string;                        // RL-H: the unit its name's ending says ("pitch_deg": deg) - the name has none in brackets
  stem?: string;                        // NC2-E: its name without that ending ("pitch")
  // derived signals only
  op?: string; sources?: string[]; params?: Record<string, unknown>; formula?: string; valid?: boolean; samples?: number; finite?: number;   // finite: samples that are numbers (0: all missing)
  quality?: DerivedQuality;             // C3: what was done about missing / infinite values (only when something was)
  version?: string;                     // F34: changes whenever the derived signal's data does
}
/** C3: a derived signal's missing-data report - samples where a missing input was left out ("skip"),
 *  an integral's gaps bridged ("skip") or where it became unknown ("propagate"), infinite values. */
export interface DerivedQuality {
  nan?: string; skipped?: number; bridged?: [number, number][]; missing?: [number, number][]; infinite?: number;
  /** 26.A3 / 26.U6: a filter run on each stretch between gaps, or on an even grid (uneven samples) */
  filter?: { gaps?: number; resampled?: boolean; fs?: number | null; gapTime?: number };
  /** 26.U6: sources read between their samples (another signal's sample times), and how */
  interpolated?: { method: string; sources: number[] };
  /** ANC C3d: an attitude's health - a quaternion off unit length, a matrix off a rotation (largest and where; both
   *  corrected before use), the stretches near gimbal lock of Euler angles made */
  /** an angle that goes through its wrap: made continuous before a derivative or a filter, or only told of (a mean of 359 and 1) */
  angle?: "unwrapped" | "wrapped";
  /** the origin (lat, lon, height) a local position was counted from */
  origin?: [number, number, number];
  attitude?: { quat?: { max: number; at: number }; dcm?: { max: number; at: number }; gimbal?: [number, number][] };
}
/** LINK1: a byte link (serial / UDP / TCP) recorded to `path` (.svraw, its structure beside it), followed live. */
/** MSG3: a structure in the library - NMEA built in, a file of the structures folder, an ICD layout of the readers folder. */
export interface LibraryItem { key: string; name: string; kind?: "binary" | "text"; source: "builtin" | "folder" | "readers" | "lab";
  path?: string; file?: string; messages?: number; error?: string }
/** MSG3: a byte stream of an open file (one direction), its messages at a glance. `key`: its definition's sources. */
export interface StreamRow { key: string; name: string; rid: string; file: string; ids: string[]; params: Record<string, unknown>;
  /** MSG-1: the one count (by the stream's structure once it has one): found = good + bad (checksum) + broken */
  found?: number; good?: number; bad?: number; broken?: number;
  error?: string; count?: number; bytes?: number; header?: string; framing?: string; checksum?: string | null; errors?: number;
  duration?: number; typed?: boolean; text?: boolean; names?: Record<number, string>; types?: { type: number; count: number; rate: number | null }[];
  /** CH7: this direction's anomalies (svcore/channel.py; a definition's two directions read together) */
  anomalies?: { total: number; counts: Partial<Record<AnomalyKind, number>>; capture?: number } }
/** CH1 / CH8: two streams that look like one link's two directions - by their names, or one answers the other */
export interface StreamLink { tx: string; rx: string; why: "names" | "replies" | "clock";
  /** CH9: "clock" - how far RX's clock looks ahead of TX's (s; the fastest reply read as 1 ms) */
  shift?: number }
/** CH2: one direction of a channel (a definition's stream), the type ids its structure describes */
export interface ChannelSide { label: string; sources: string[]; params: Record<string, unknown>; known?: number[] }
/** CH12: the link shows it / the link shows the bytes were fine (the capture's) / nothing reacted */
export type AnomalyCause = "link" | "capture" | "none";
/** MS4: a byte pattern's places in the whole stream (the first few shown) */
export interface MessagesSearch { count: number; every: number | null; regular: number; bytes: number; byMessage: Record<string, number>;
  hits: { t: number; at: number; before: number[]; match: number[]; after: number[]; message: string | null }[] }
export type AnomalyKind = "checksum" | "broken" | "length" | "unknown" | "counter" | "gap" | "unanswered" | "retry" | "late" | "reconnect" | "handshake";
/** CH2: a channel's anomalies in time order (columns), counted per kind and direction, and the patterns found */
export interface ChannelInfo { kinds: AnomalyKind[]; counts: Record<AnomalyKind, number>; byDir: Record<string, Partial<Record<AnomalyKind, number>>>;
  total: number; span: [number, number]; timeout: number;
  events: { t: number[]; kind: AnomalyKind[]; dir: string[]; type: (number | null)[]; detail: string[]; cause: AnomalyCause[]; why: string[] };
  /** CH12: per kind, how many are the link's, likely the capture's (a sniffer's glitch), or had no effect seen */
  causes: Record<AnomalyKind, Record<AnomalyCause, number>>; byCause: Record<AnomalyCause, number>;
  sides: { name: string; count: number; header: string; framing: string; typeOffset: number | null; checksum: string | null;
    types: { type: number; count: number; rate: number | null }[] }[];
  /** CH9: nearly nothing answered in time, yet the echoed ids pair them at a steady delay: two clocks apart */
  clock: { shift: number; pairs: number; of: number; request: number; reply: number } | null;
  pairs: { from: string; to: string; request: number; reply: number; how: "id" | "next"; requests: number; replies: number; mean: number | null; max: number | null }[];
  handshake: { t: number; steps: { dir: string; type: number; t: number }[] }[] }
/** CH10: the same channel in several files (svcore/channel.compare_files) */
export interface ChannelCompare {
  files: { name: string; error?: string; total?: number; counts?: Record<AnomalyKind, number>; byCause?: Record<AnomalyCause, number>;
    span?: [number, number]; events?: { t: number[]; kind: AnomalyKind[]; cause: AnomalyCause[] } }[];
  standsOut: { file: string; kind: AnomalyKind; value: number; others: number }[];
  patterns: { file: string; what: "header" | "checksum" | "framing" | "type" | "notype" | "rate" | "latency"; dir: string;
    type?: number; reply?: number; count?: number; value?: number | string; others?: number | string }[] }
/** MSG4: the guided view of a byte stream (svcore/msginspect.py) - the patterns that recur, the structure (given or
 *  proposed), the first messages byte by byte (binary) or part by part (text) with their fields' values, the counts. */
export interface InspectFrame { t: number; at: number; len?: number; id?: number | string; message: string; status: "ok" | "bad" | "unknown";
  bytes?: number[]; roles?: string[]; fields?: (number | null)[]; values: (number | string | null)[]; text?: string; parts?: string[];
  /** filled in the page: the frame's message's field names, and (text) which field each part is */
  fieldNames?: string[]; fieldAt?: (number | null)[] }
/** TB3: one signal's histogram - its counts on the shared edges, how many samples, below / above the range */
export interface HistSeries { id: string; counts: Float64Array; n: number; below: number; above: number; mean: number | null; std: number | null; median: number | null }
/** TB4: Z on an nx x ny grid (row-major, y from y0 up), NaN outside the points */
export interface ContourGrid { x0: number; x1: number; y0: number; y1: number; nx: number; ny: number; z: Float32Array; zlo: number; zhi: number;
  points: number; cells: number; method: string }
/** CP4: the Confluence settings the page may see */
export interface ConfluenceInfo { url: string; user: string; hasToken: boolean; recent: { url: string; title: string }[] }
export interface InspectPattern { hex: string; bytes: number; count: number; every: number; regular: number; first: number; role?: string;
  /** MSG6: with pauses in the stream - how often right after one / right before one, and what that makes it */
  afterPause?: number; beforePause?: number; time?: "start" | "end" | null }
export interface MessagesInspect { bytes: number; head: number[]; text: boolean; patterns: InspectPattern[]; frames: InspectFrame[];
  /** MSG6: the stream has pauses between messages - they tell a message's start from its end */
  pauses?: boolean;
  structure?: Structure; suggested?: boolean; error?: string;
  summary: { messages: number; bad: number; outside: number; unknown: Record<string, number>; byMessage: Record<string, number>; bytes: number;
    /** MSG-1: the one count shown everywhere - found = good + bad (a bad checksum only) + broken (good holds the unknown types) */
    found?: number; good?: number; broken?: number;
    /** MS-T: per message, what the time between its messages shows */ timing?: Record<string, TimingShape>;
    /** MS6: per message, its marked counter's and clock's numbers */ counters?: Record<string, CounterInfo>; clocks?: Record<string, ClockInfo> } | null }
/** RE3: the LaTeX on this computer (svcore/latex.py) - nothing is fetched */
export interface TexStatus { engines: Record<string, string | null>; tools: Record<string, string | null>; best: string | null;
  snippets: boolean; folder: string | null; hint: string | null }
export interface LinkStatus { running: boolean; conn?: string; path?: string; bytes?: number; chunks?: number; written?: number;
  rate?: number; sinceData?: number | null; peer?: string | null; error?: string | null }
/** Live MAVLink receiver (T12): the link is recorded to `path` (.tlog), which live mode follows. */
export interface MavStatus {
  running: boolean; conn?: string; path?: string; frames?: number; bytes?: number; written?: number; rate?: number;
  request?: boolean; sinceData?: number | null; sinceHeartbeat?: number | null; vehicle?: number[] | null; error?: string | null;
}
export interface RunNames { file: string; pairs: string[][]; notPairs: string[][]; ignore?: string[]; states?: string[]; error?: string;
  /** REV-S3: objects by their signals' names; a found object's class */
  objects?: NamedObject[]; roles?: Record<string, string>; reference?: string }
/** REV-S3: GET / PUT / DELETE /api/runs/{id}/names */
export interface NamesInfo { file: string | null; error: string | null; note: string; pairs: string[][]; notPairs: string[][]; ignore: string[]; states: string[];
  found: { setpoint: string; measured: string; by: "guess" | "names" }[]; canKeep: boolean; own: boolean; wouldWrite: string | null;
  /** REV-S3: objects by their signals' names, a found object's class, a signal's unit (absent from an older server) */
  objects?: NamedObject[]; roles?: Record<string, string>; units?: Record<string, string> }
export interface NamedObject { name: string; cls?: string; lat: string; lon: string; alt?: string; roll?: string; pitch?: string; yaw?: string }
export interface RunInfo {
  id: string;
  version?: string;                      // F34: changes whenever the file's data does (reload, live)
  name: string;
  path: string;
  format: "csv" | "mat" | "bin" | "tlog" | "ulg" | "mcap" | "hdf5" | "parquet" | "derived" | "group";
  /** RG1: a recording joined from several files - its files (run ids) and each one's part */
  group?: { members: string[]; labels: string[] };
  tag?: string;                          // T46: the file's short tag (A, B... or the user's); not for derived
  color?: string;                        // T46: the file's colour
  markHand?: ("tag" | "color")[];        // FX: which of the two the user chose (kept when the recordings are renumbered)
  /** Only for files that carry a flight log's parameters / events (ArduPilot .bin). */
  log?: { params: number; events: number; errors: number; warnings: number };
  /** INS-L3: where local metres start, from the site file beside the recording ([lat, lon, alt], the file's name) */
  siteOrigin?: { at: [number, number, number]; via: string };
  /** WA-14: the kind of vehicle its names suggest - only how the map draws it, never a declared profile */
  vehicle?: string;
  /** INS-L: metres from its centre to its edge, when the site file beside the recording gives the vehicle's size */
  vehicleReach?: number;
  samples: number;
  start: number;
  end: number;
  timeOffset: number;
  importSettings: Record<string, unknown>;
  /** What the Time axis dialog may change, and how it is set now (not for derived signals). */
  timeAxis?: TimeAxisInfo;
  signals: SignalInfo[];
  report?: { skipped?: string[]; skippedColumns?: string[]; droppedRows?: number; badRows?: number; sorted?: boolean; timeUnit?: string; clockStart?: string; dateJoined?: { column: string; order: string }; dateRead?: string; unitsRow?: boolean; lead?: string[]; restarts?: number; segment?: [number, number]; clock?: ClockRead; joinedParts?: [number, number]; unwrapped?: number; notRising?: number; fromCache?: boolean; rememberedSettings?: boolean;
    textColumns?: string[]; tooManyTexts?: string[]; timePairs?: number; sparseColumns?: number; vehicle?: string | null; corruptBytes?: number; damaged?: boolean; droppedMessages?: number; phantomInstances?: string[]; faultyMessages?: FaultyMessage[]; readableShare?: number; badTimestamps?: number; damagedParams?: number; damagedTexts?: number; cutOff?: boolean; matObjects?: string[]; damagedText?: boolean; damagedObjects?: number; noTime?: boolean; params?: number;
    paramValues?: Record<string, number>; logMessages?: { t: number; text: string }[] };
  description?: string;
  /** REV-S3: the recording's names file - pairs the names do not tell, guessed pairs that are not ones */
  names?: RunNames;
  copy?: boolean;                        // opened from a dragged-in copy, not the original file
  fileTime?: number;                     // Q123: when the version shown was saved to the disk (epoch s)
  readAt?: number;                       // Q123: when the app read it (epoch s)
}
/** WCH-1: what changed in its behaviour (svcore/firstchange.py): the level, a state's value, the course of a climb, a regular motion
 *  it left, how much it shakes, whether it moves at all */
export type ChangeKind = "level" | "value" | "slope" | "cycle" | "scatter" | "frozen";
interface ChangeHow { kind?: ChangeKind; /** scatter: times its usual */ times?: number | null; /** frozen: how long */ seconds?: number;
  /** slope: before, after */ slopes?: [number, number]; /** "steps": no noise before, `strength` is no count of it */ of?: "steps" }
/** Investigation step 4: one signal around a moment (svcore/firstchange.py). */
export interface FirstChange extends ChangeHow { id: string; name: string; status: "changed" | "same" | "unsure" | "nodata"; t?: number; rel?: number; up?: boolean;
  base?: [number, number];                // the usual level was read here (the default one fits each signal's data)
  strength?: number; rate?: number; spark?: (number | null)[];
  /** Q131: the usual level and noise (the cluster's plot puts every signal on one axis by them) */
  level?: number; noise?: number; stay?: number;
  /** Q133: a signal that cannot tell anything: left out by default */
  skip?: "constant" | "counter" | "heartbeat";
  /** Q131: how likely a cause, 0..1, and its parts (WEIGHTS on the server) */
  score?: number; parts?: Record<string, number>; inRef?: string[]; isEvent?: boolean; leadsEvent?: number }
/** Q130: changes close in time, the likeliest first. */
/** Why did this signal jump here (backend svcore/jump_here.py): one jump, as it is drawn - its time is only known to be in lo .. hi. */
export interface JumpChange { t: number; lo: number; hi: number; kind: "step" | "ramp" | "spike" | "state"; size: number; before: number; after: number;
  rise: number; why: "sample" | "gap" | "noise"; samples: number }
export type JumpGroup = "before" | "with" | "after" | "cannotTell";
/** One other signal: its change beside the jump, before how many of the signal's n jumps it moved, how often with none after. */
export interface JumpCandidate { id: string; name: string; group: JumpGroup; why: "" | "sample" | "gap" | "noise" | "clock" | "smoothed" | /** no more than two samples of the slower lie between them */ "near"; change: JumpChange;
  rel: number; relLo: number; relHi: number; times: number; together: string[]; /** with it, and first seen in the sample before */ earlier?: boolean; /** the signal asked about, written twice: as it is, turned over or in another scale */ itself?: boolean;
  /** its change beside its own noise (null: it has none); written only when it changes */ scatter: number | null; written: boolean;
  /** what to look at first (svcore/jump_short.py): the line it stands on (0: folded), whether that line is named by it, and by which rule (1: before and more than chance, 2: an event or a command, 3: by size). Where the first sentence is `untold` the lines are the nearest of cannotTell, in no order of time */
  line: number; lead: boolean; tier: 0 | 1 | 2 | 3;
  /** its other changes near the jump */ also: { t: number; rel: number; size: number; group: JumpGroup }[];
  count: { k: number; n: number; without: number; /** of these k: first seen, and by too little to be an order */ close?: number; cover: number; chance: number; every: boolean; more: boolean; steady: boolean; said: "one" | "none" | "both" | "count" | "more" | "every" | "steady";
    /** of a state or a value that is set: with how many of the n jumps it changed, before or with how many */ same?: number; either?: number } }
export interface JumpHere extends Record<JumpGroup, JumpCandidate[]> { about: { id: string; name: string }; stretch: [number, number];
  looked: { from: number; to: number; seconds: number; /** where the signal itself begins */ begins: number; cut: boolean; /** pointed at on its way: it began so long before the stretch */ ago?: number | null; /** and past the end of what is told: the first part of a climb that goes on to there */ goesOn?: boolean } | null;
  jump: (JumpChange & { noise: number; times: number | null; drift: { from: number; by: number } | null; cameBack: { t: number; lo: number; hi: number; level: number } | null }) | null;
  /** why there is no jump to ask about; at: when it moved; nearest: its nearest jump elsewhere */
  none: "none" | "wrap" | "slow" | "few" | "nodata" | "shakes" | null; at?: number; /** it shakes from `at` until then, so many times more than elsewhere */ until?: number; shakes?: number; nearest?: number | null;
  busy: { id: string; name: string; n: number; seconds: number }[]; madeFrom: { id: string; name: string; how: "recipe" | "smoothed" }[]; /** moved in this time, and did not set off in it */ moving?: { id: string; name: string }[]; still: number; noData: string[]; looked_at: number;
  made: { size: number; rest: number | null; inputs: { id: string; name: string; share: number | null; left: number | null; change: JumpChange | null; error: string | null }[] } | null;
  others: { n: number; against: number; steady: boolean; byChance: number; jumps: (JumpChange & { asked: boolean })[] } | null;
  /** the first sentence */ short: { said: JumpSaid; name: string | null; s: number | null; k: number | null; n: number | null; same: number | null; extra: number | null; none: number | null } | null }
/** A piece of a signal, its time told from a jump (svcore/spread.py); null: not measured there. level: the last value before the jump. */
export interface SpreadPiece { t: number[]; y: (number | null)[]; level: number | null }
/** The curves the answer is drawn on: round the jump, and round the other jumps behind it; turn: of an angle that goes round, a full turn. */
export interface SpreadCurves { drawn: number[]; rows: Record<string, { own: SpreadPiece; behind: SpreadPiece[]; turn: number | null }> }
export type JumpSaid = "more" | "moreSeen" | "moreWith" | "moreUntold" | "moreAfter" | "with" | "before" | "withFew" | "beforeFew" | "withMany" | "withManyMore" | "beforeSame" | "beforeSameMore" | "beforeMany" | "withSteady" | "beforeSteady"
  | "chance" | "untold" | "nothing" | "moving" | "alone";
export interface ChangeCluster { t0: number; t1: number; ids: string[]; first: string; best: number }
/** Q134: who leads whom - nodes in time order, an edge when B clearly follows A. */
export interface ChangeChain { nodes: { id: string; t: number; cluster: string | null }[]; edges: { a: string; b: string; lag: number; r: number }[] }
export interface LagResult { status: "ok" | "nooverlap" | "short" | "flat"; lag?: number; r?: number; ambiguous?: boolean; weak?: boolean;
  resolution?: number; curve?: { lags: number[]; r: number[] } }
/** ANC C5: the frequency response A -> B on a log frequency grid (svcore/chain_freq.frequency_response). */
export interface FrfResult { status: "ok" | "short" | "nooverlap"; f?: number[]; gain?: number[]; phase?: number[]; coh?: number[]; fs?: number }
/** Investigation step 7: a run's phases and automatic flags (svcore/overview.py). */
export interface RunOverview { phaseSignal: string | null; phases: { a: number; b: number; label: string; v?: number }[];
  rows?: Record<string, { a: number; b: number; label: string; v?: number }[]>;
  flags: { kind: "stuck" | "saturated" | "gap" | "spike" | "dip"; signal: string; a: number; b: number; value?: number; edge?: "max" | "min";
    /** it lasts to the recording's end; the samples of a pattern that repeats; the event it is part of (several signals at one moment) */ end?: boolean; period?: number; event?: number }[];
  /** NC-3: what it holds that is no fault: a level that changed and stayed, one quantity in two units */
  notes?: { kind: "level" | "units" | "between"; /** a change that took its time: when it was there */ until?: number; /** ... and its beginning is not known to the second */ about?: boolean; /** between: how often it changed */ times?: number; signal: string; other?: string; unitA?: string; unitB?: string; a: number | null; b: number | null; before?: number; after?: number }[];
  start: number; end: number; scanned: number; partial: boolean }
export interface TimeAxisInfo {
  canColumn: boolean; canScale: boolean;
  column: string | null;                 // the time column, as the file names it
  columnUnit: string | null;             // the unit its name says (ms, us...)
  scale: number; ownScale: number; offset: number;
  ownTimes: number;                      // signals with a time column of their own
  candidates?: string[];                 // (check only) signals that can become the time
  sorted: boolean;                       // the rows were sorted by the time when read
  parts?: PartSettings;                  // how its clock's parts are read now ({} = the whole file)
}
/** A clock that starts again (svcore/clock_parts.py). Rows are the FILE's, from 0; `rows: [a, b]` is a up to before b. */
export interface ClockPart { rows: [number, number]; start: number; length: number; n: number; offered: boolean;
  left?: number }                        // samples in it that do not rise: left out
export interface ClockRead {
  rows: number; step: number; restarts: number;
  total: number; inside: number;         // samples with a number; of them, those in a stretch
  back: number;                          // steps backwards in the column
  wrap: number;                          // the counter's size when every new start is a wrap of it, else 0
  more?: number;                         // stretches found beside those told (the longest 1,000 are)
  parts: ClockPart[]; picture: [number, number][];
  column?: string;                       // a `time` variable that was not taken as the time for starting again (MAT)
}
export interface PartSettings {
  part_rows?: [number, number | null][]; segment?: number; part_join?: boolean; part_signal?: string; time_unwrap?: number;
}
export interface ColumnAsTime {
  n: number; missing: number; unit: string | null; min: number | null; max: number | null;
  order: "increasing" | "nondecreasing" | "decreasing" | "mixed" | "empty";
  repeats?: number; backSteps?: number; step?: number | null; gaps?: number; maxGap?: number | null;
}
export interface TimeAxisCheck {
  info: TimeAxisInfo; column?: ColumnAsTime; brokenDerived?: string[]; clock?: ClockRead; rising?: string[];
  timedDerived: string[]; timedEdits: string[];
}
export interface TimeAxisResult {
  run: RunInfo;
  before: { column: string | null; scale: number; ownScale: number; offset: number; parts?: PartSettings };
  times: (number | null)[];
}
export interface Series {
  id: string;
  missing?: boolean;
  n: number;
  total: number;
  decimated: boolean;
  x: Float64Array;
  y: Float64Array;              // P3: rebuilt from float32 differences around a float64 reference
}
export interface Stats { min: number; max: number; mean: number; std: number; rms: number; peak_to_peak: number; samples: number; duration: number; segments?: number;
  /** A3: "time" when the samples are unevenly spaced and mean / RMS / std are weighted by time; gaps: dropouts not weighted */
  weighting?: "time"; gaps?: number;
  /** L8: the largest |value|, its time (s, on the shown axis) and the 95th percentile of |value| */
  abs_max?: number; t_abs_max?: number; p95_abs?: number;
  /** ANA F5: when the min / max happened (the first time each is reached; s, on the shown axis) */
  t_min?: number; t_max?: number }
/** U5: a run's difference from the baseline over time (t, d), the tolerance band as an allowed
 *  difference (lo, hi; absent without a tolerance) and the stretches outside it */
/** 26.U7: a signal's data quality (svcore/quality.py) and a file's summary */
export interface SignalQuality { name: string; n: number; rate: number | null; missing: number; missingPct: number; allMissing: boolean;
  gaps: number; gapTime: number; firstGap: number | null; duplicates: number; backwards: number;
  rateChanges: { t: number; from: number; to: number }[]; frozen?: { a: number; b: number; value: number; end: boolean; period: number }[]; issues: string[] }
export interface RunQuality { signals: SignalQuality[]; count: Record<"missing" | "gaps" | "duplicates" | "backwards" | "rateChanges", number> & { frozen?: number };
  checked: number; withIssues: number; sorted: boolean }
/** 26.U5: a tolerance (signalviewer-cli compare's --tolerances file): abs in the signal's unit, pct of the
 *  baseline's value, pct_range of how much the baseline moves around each moment (CMP-1), time in seconds, outside_pct the share of samples allowed outside; `as` (the run's
 *  name) and keys of later versions are kept as written */
export type Within = "pass" | "fail" | "unknown";
/** CMP-1: what stands beside a comparison: data missing (% of the time), a tolerance under the noise (judged by the noise: this
 *  much), nothing but spikes outside */
export interface CompareSaid { within?: Within | null; missingPct?: number | null; belowNoise?: number | null; brief?: { count: number; t: number; samples: number } | null }
export interface TolEntry { abs?: number; pct?: number; pct_range?: number; time?: number; outside_pct?: number; skip?: boolean; [key: string]: unknown }
export interface TolProposal { name: string; abs: number; by: "runs" | "noise"; n: number }
export interface Tolerances { default: TolEntry; signals: Record<string, TolEntry> }
export interface DiffTrace { t: number[]; d: (number | null)[]; lo?: (number | null)[]; hi?: (number | null)[]; out: [number, number][] }
export interface CompareRow extends CompareSaid { id: string; valid: boolean; matchPct?: number | null; samples?: number; rmsDiff?: number; maxAbsDiff?: number; meanDiff?: number; rmsPct?: number | null; correlation?: number; withinPct?: number; pass?: boolean; outsidePct?: number; trace?: DiffTrace;
  /** CC20: the RMS difference over the baseline's own sample-to-sample noise (none for a noiseless signal) */ }
export interface CompareFileStats { run: string; mean: number | null; std: number | null; min: number | null; max: number | null; rms: number | null }
export interface CompareDiff extends CompareSaid { run: string; noise?: NoiseVerdict | null; rmsDiff: number; /** null: against all zeros there is no percent */ rmsPct: number | null; maxAbsDiff: number; meanDiff: number; stdDiff: number; correlation: number; withinPct?: number | null; pass?: boolean | null; outsidePct?: number | null }
/** RE2: what the report's ready-made parts would find in the open files (backend/app/reportparts.py scan) */
/** N16: one element of the chain (svcore/chain.py): a loop, a sensor, a model datum, a solution, a mixer output */
export interface FlightData {
  t: Float64Array; window: number | null; /** its angles are recorded in radians */ rad: boolean; why: Record<string, "alt" | "attitude" | "wing" | "noise" | "short">;
  rows: { key: string; unit: string; group: "path" | "air" | "load"; from: string | null; /** how a recorded one's unit was known */ unitBy?: "written" | "compared" | "size" | "guess" | null;
    /** FD-2: how far a recorded one lies from what the track gives (the middle of the gap), where that is more than noise */ apart?: number | null; v: Float32Array }[];
}
/** What a map says of its tracks' heights (backend/app/heights_seen.py). */
export type TrackHeights = Answers["POST /api/track_heights"];
export interface Outcomes {
  points: { id: string; k: number; lat: number; lon: number; state: "reached" | "missed" | "open"; pass: number | null; t: number | null; target?: boolean; last?: boolean }[];
  end: { kind: "impact" | "air" | "landed"; t: number; lat: number; lon: number; by: "message" | "sink" | "end"; up?: number; sink?: number; speed?: number; text?: string } | null;
}
export interface ChainElement {
  element: string; label: string; status: "ok" | "limit" | "doubt" | "error" | "inactive" | "none";
  kind?: string; layer?: string; sensor?: string; quantity?: string; ids: string[]; ref?: string[];
  text: string; why: [string, Record<string, unknown>][]; numbers?: Record<string, unknown>;
  spans?: { t0: number; t1: number; status?: string; why?: string; mode?: string }[];
  events?: { what: string; sig: string; t0: number; t1: number; v?: number }[]; value?: number | null;
  /** IN6: a mission element - what op "mission" makes its signal from */
  sources?: { ids: string[]; roles: string[] };
}
/** N16: one file's chain end to end (POST /api/chain) - each stage's elements, the final table, the words */
export interface ChainResult {
  runId: string; file: string;
  stages: Partial<Record<"sixdof" | "model" | "sensors" | "navigation" | "guidance" | "control" | "actuators" | "mixer" | "mission", { status: ChainElement["status"]; elements: ChainElement[] }>>;
  table: { stage: string; element: string; label: string; status: ChainElement["status"]; text: string; record?: string }[];
  plan: { stages: string[]; unplacedLocal?: string[]; modelFile?: string | null; modelError?: string | null; truth: string | null };
  mode: string | null; statusWords: Record<string, string>; stageWords: Record<string, string>; kindWords: Record<string, string>;
  /** IN1: the site file beside the recording (svcore/site.py) - its bodies and points as places of a map */
  site?: { file: string | null; placed?: Record<string, unknown>[]; error: string | null; name: string; places: import("./store/model").Place[] } | null;
  answer?: RunAnswer | null;
}
/** the angle of each moving part of the model, evenly from t0 to t1; several for one node are applied in this order */
export interface MovingParts { t0: number; t1: number; parts: { node: string; axis: "x" | "y" | "z"; deg: number[]; signal: string }[] }
/** `lead`: all of it (the report's); `brief`: without what was looked at, which `looked` says */
/** where the first item of a recording's list is on a map, by its number there (backend/app/departure_marks.py) */
export interface RunMark { /** the place itself, not where the vehicle was */ aim?: boolean; /** it is how the run met its target */ target?: boolean; /** the finding in a sentence, its size with it */ head?: string; n: number; t: number | null; lat: number; lon: number; alt: number | null; color: string; what: string }
/** What a stage of a run came to (backend/app/stage_cards.py): `ok` its answer where nothing departs, a small table that proves it */
export interface StageCard { ok: string; cols: string[]; rows: { cells: string[]; off: boolean; ids: string[]; t: number | null }[]; foot: string }
/** The one list of what stands out in a recording (backend/app/departures.py `listed`); `flags`: the recording's own flags
 *  (RunOverview.flags, by place) one of its items says */
export interface Standouts { n: number; flags: number[]; /** every signal the list speaks of, also beside another */ named?: string[];
  items: { id: string; kind: string; text: string; short: string; t0: number | null; t1: number | null; at: number | null; spans: [number, number][]; signals: string[]; also: string[]; stage: string }[] }
export interface RunLine { meanwhile?: string; mark?: RunMark | null; list?: Standouts; head: string; /** the largest finding alone; "" when nothing was found */ short: string; lead: string; brief: string; n: number; /** what the recording holds that is no fault */ notes?: { text: string; t0: number | null; signal: string }[]; signals: number; looked: string; t0: number | null; t1: number | null; signal: string | null;
  nav?: Compared }
/** what the navigation is compared with (backend/svcore/reference.py): the truth, a receiver, a person's choice, nothing -
 *  what else it could be, and the words (backend/app/run_nav.py) */
export interface Compared { ref: string | null; kind: "truth" | "precise" | "gnss" | "chosen" | "none"; choices: { name: string; cls: string }[];
  said: { head: string; lead: string; against: string; leads: boolean; short: string } | null }
/** WA-6: what a run came to (backend/svcore/chain_answer.py) - the end's and the waypoint's words are runAnswer.ts's */
export interface RunAnswer extends Compared {
  end: { d: number; t: number; closing: boolean; rate: number } | null;
  nav: { name: string; /** what it is compared with, where it is of another vehicle than `ref` */ of?: string; max: number; t: number; usual: number; end: number; seconds: number | null; times: number | null; stands: boolean }[];
  gnss: { name: string; m: number; lag: number } | null;
  /** the solutions against each other (backend/svcore/reference.py `together`) */
  together?: { n: number; names: string[]; max: number; t: number; stands: boolean; odd: string | null; pair: [string, string] } | null;
  waypoint: { k: number; d: number; t: number; believed: number | null } | null;
  /** the mode's changes, the first where it began */
  modes?: { t: number; name: string }[];
  /** WA-12: what came and went with the navigation's largest gap (backend/app/run_gaps.py), in the page's words */
  why?: string | null;
  /** what the heights are read as above (backend/app/heightprofile.py): the sea, the place it began, or on the ground */
  heights?: { ref: "msl" | "home" | "agl" | "ground"; under: number; /** local metres: the altitude of the corner they are counted from */ corner?: number;
    /** "home" for no more than that they begin at zero where the ground is far under the sea */ guess?: boolean; /** each object by itself, by its latitude */ of?: Record<string, "msl" | "home" | "agl" | "ground"> } | null;
  /** the report's first screen, in the server's words (backend/app/departures.py): how it ended, the heaviest departures (three
   *  at most), the first alone, what the navigation was compared with */
  front?: { mark?: RunMark | null; end: string; lines: string[]; more: number; short: string; against: string;
    /** "Nothing stands out." where there is no departure; how the recording ended (in the air, before a waypoint); the stages it has nothing of */
    none?: string; note?: string; meanwhile?: string; absent?: string; list?: Standouts; cards?: Record<string, StageCard>;
    /** each step's own part of the same list; `stage`: the first departure's step */
    stage?: string; stages?: Record<string, { head: string; short: string; rest: string[]; /** the next one of it, whole: it is on the same plots */ beside?: string }> };
}

export interface ReportScan {
  files: { id: string; name: string; span?: [number, number] }[];
  pairs: { setpoint: string; measured: string; file: string }[];
  /** `file`: the recording the object is in ([[navigation]] compares the objects of one recording) */
  objects: { name: string; cls: string; pos: string; file?: string }[];
  reference: string | null;
  /** the recordings of one kind together, by name (backend/app/report_kinds.py): several groups are reported each by itself */
  kinds?: string[][];
  /** the baseline file guessed (its name says ref / baseline / golden..., else the first) */
  base: string | null;
  states: { name: string; file: string }[];
  tracks: number;
  /** MSG1: the byte streams with messages found (a direction split: "rx_byte RX") */
  streams?: { name: string; file: string; count: number }[];
  /** CC15: how many of the files have a checks file beside them ([[requirements]]) */
  checks?: number;
  /** TM4: the vehicle kind the names suggest (svcore/profiles.py guess) - a suggestion, never a choice */
  profile?: string | null;
  /** TM6: the two open files have a tolerances file beside them ([[fidelity]] judges the pair) */
  tolerances?: boolean;
  /** N16: the files with two stages of the guidance-navigation-control chain or more ([[chain]], the ready End to end) */
  chain?: string[];
  /** IN1: one of them has a site file beside it (the mission is judged: [[chain mission]]) */
  site?: boolean;
}
export interface CompareAllRow {
  name: string; runs?: string[]; baseline?: string; error?: string;
  /** C13: the signal of each file in this row (run id -> name), when names differ by their unit */
  sigs?: Record<string, string>;
  meanSpread?: number | null; stdSpread?: number | null; worstRmsDiff?: number | null; worstRmsPct?: number | null;
  /** against the signal's own noise: the verdict that speaks for the row (each file's: `diffs`) */
  noise?: NoiseVerdict | null;
  worstMaxAbs?: number | null; minCorrelation?: number | null; pass?: boolean | null; within?: Within | null;
  matchPct?: number | null; profile?: (number | null)[] | null;
  /** 26.U5: the tolerance it is judged by, its own entry's key (null: every signal's), left out */
  tol?: TolEntry; tolKey?: string | null; skipped?: boolean;
  files?: CompareFileStats[]; diffs?: CompareDiff[];
  /** OR-N6: what was done with the units - converted to the shown name's unit, only one names one, or they differ */
  units?: { how: "converted" | "one" | "different"; a: string | null; b: string | null } | null;
}
export interface JobInfo { id: string; kind: string; label: string; state: "running" | "done" | "error" | "cancelled"; progress: number; phase: string; error: string | null; result: any; elapsed: number }
/** Why a file could not be opened: `code` (+ params) is translated by the UI; `message` is the English fallback. */
export interface LoadErrorInfo { path: string; message: string; code?: string; params?: Record<string, string | number> }
/** Where templates are kept (the user can choose the folder). */
export interface TemplateFolderInfo { folder: string; default: boolean; exists: boolean; defaultFolder: string }
/** T24: the file dialog's side column. */
export interface FsPlaces {
  open: string[];                                         // folders of the open files
  favourites: { path: string; exists: boolean }[];        // pinned, in the user's order
  recent: { path: string; exists: boolean }[];            // folders of recent files / sessions
  standard: { id: "home" | "desktop" | "documents" | "downloads" | "lab"; path: string }[];
  drives: string[];
}

export interface RecentItem { path: string; kind: "file" | "session" | "study"; time: number; name: string; folder: string; exists: boolean }
export interface FsEntry { name: string; path: string; dir: boolean; size?: number | null; mtime?: number }

/* Templates (version 2): a set of tabs whose signals are stored by NAME, each from a file SLOT;
   when a template is opened, every slot is given an open file (or "all files that fit"). A template
   can also include other templates (a collection). One JSON file per template in the templates folder. */
export interface LimitResult { lo: number | null; hi: number | null; samples: number; pass: boolean; violations: number;
  timeOutside: number; first: number | null; worst: number | null; worstT: number | null; spans: [number, number][] }
export interface TplSignal { limits?: { lo?: number | null; hi?: number | null }; name: string; slot?: string; color?: string; width?: number; scale?: number; offset?: number;
  state?: boolean; tOffset?: number; label?: string; /** UR2: on the plot's right axis */ axis?: "right";
  /** its style, chosen by hand */ lineStyle?: import("./store/model").LineStyle }
/** what a map's Tools (and a plain 3D plot's bar) draw on it - kept as they are */
export type TplMapLook = Pick<import("./store/model").Plot, "relief" | "curtain" | "attitudeTrack" | "comesDown" | "partsStill" | "relLines" | "relHidden" | "relFolded" | "errorSurface" | "showProfile" | "showReadout"
  | "showEvents" | "display" | "mapUp" | "xyzEqual" | "xyzFlipZ" | "ownBand" | "clean" | "showNames" | "showRings">;
export interface TplPlot extends TplMapLook { title: string; mode?: string; xSignal?: string | null; xSlot?: string; /** the X signal when it is a made one: its recipe */ xMade?: string; xyAlign?: string; fftWindow?: string; fftMethod?: string;
  fftLog?: boolean; fftFilters?: boolean; specN?: number; caption?: string; ylim?: [number, number] | null; signals: TplSignal[]; objects?: TplObject[];
  /** MT1 / N5: the map's own trail; N11: the attitude view's camera */
  tail?: number; tailGhost?: boolean; attAz?: number; attEl?: number; attRelative?: boolean;
  /** FI 3: the plot's own settings; the order marks' speed signal by name and slot */
  byRecording?: boolean; histBins?: number; histNorm?: "pct"; contourLevels?: number; specFmax?: number | null; xlim?: [number, number] | null;
  /** NC2-A: a cell left empty on purpose: stays when the template opens */
  empty?: boolean;
  legend?: "auto" | "top" | "side" | "off"; legendW?: number; fftOrders?: { name: string; slot?: string; unit: "rpm" | "hz"; blades?: number };
  /** LY4: the plot's span in the grid; `cover`: a cell under another plot's span (kept so the cells stay in place) */
  rowSpan?: number; colSpan?: number; cover?: boolean; refs?: TplRefs;
  /** US-1: the plot's lines of MADE signals (the template's `made` recipes, by name) and where each stood among the
   *  lines - drawn when the recipe could be made again on the files the template is opened on */
  made?: (Omit<TplSignal, "slot"> & { at?: number })[] }
/** NC2-A: a file's signal the template's numbers rest on, as it was when the template was saved: the change made on it in
 *  place (a unit conversion; null - as the file has it) and the file's own unit. `{@<slot>:Name}` in its expression is a
 *  signal of another slot's file. A made signal is never computed from an input in another state without a word. */
export interface TplInput { name: string; slot?: string; unit?: string; transform: SignalTransform | null; read?: boolean }
/** US-1: a made (derived) signal a template's plots show, as a recipe: the operation, its parameters and its inputs by
 *  NAME on a file slot (or another recipe of the template, `made`) - made again on the files the template opens on */
export interface TplMade { name: string; op: string; params?: Record<string, unknown>; unit?: string;
  /** NC2-A: the changes made on it in place after it was made (a unit conversion, a filter) */ transform?: SignalTransform;
  sources: { name: string; slot?: string; made?: boolean }[] }
/** A map object in a template: each of its signals by name (alternatives "a|b" allowed) and file slot. */
export type TplObjectRole = "lat" | "lon" | "alt" | "yaw" | "pitch" | "roll" | "qw" | "qx" | "qy" | "qz";
export interface TplObject { name: string; kind: string; color?: string; roles: Partial<Record<TplObjectRole, { name: string; slot?: string }>>;
  angleUnit?: string; altRef?: string; altGuess?: true; trail?: boolean; size?: number;
  /** N5: the class, the track's look and a motion attitude (a borrowed one names an object: not kept) */
  cls?: "truth" | "navigation" | "receiver" | "other"; track?: "line" | "dash" | "points"; attitudeSource?: "motion"; minSpeed?: number;
  /** UR2: the track coloured by a signal (a mode lane, a speed) - named like a role */
  trackColor?: "state" | "value"; colorSig?: { name: string; slot?: string };
  /** N10: a point aimed at, drawn as points */
  aim?: "target" | "impact" | "waypoint" | "command"; kindSet?: boolean; hidden?: boolean; model?: MapObject["model"];
  /** its velocity (north, east, down) and the two signals drawn as arrows - named like a role */
  vel?: ({ name: string; slot?: string } | null)[]; vecN?: { name: string; slot?: string }; vecE?: { name: string; slot?: string };
  /** the object's key in its plot, and the other object of the plot it is aimed from / borrows its attitude from */
  key?: string; aimFrom?: string; attitudeFrom?: string }
/** Which objects of the plot (their keys) the map compares and follows; its camera; the place it is compared with (its id in the template). */
export interface TplRefs { primary?: string; related?: string[]; follow?: string; camera?: string; place?: string }
export interface TplTab { name: string; rows: number; cols: number; rowSizes?: number[]; colSizes?: number[]; linkX?: boolean;
  linkY?: boolean; runLine?: "hidden" | "shown"; lanes?: { name: string; slot?: string }[]; plots: TplPlot[] }
/** A file the template takes. file / path: the file it was saved from (to find the same file again when opened). */
export interface TplSlot { id: string; name: string; formats?: string[]; file?: string; path?: string;
  /** NC2-A: the file's shift when the template was saved, and its own time (start, end) - the same recording gets it again */ shift?: number; span?: [number, number] }
/** A template tab with real signal ids for the open files (/api/templates/resolve). */
interface ResolvedTab {
  name: string; rows: number; cols: number; rowSizes?: number[] | null; colSizes?: number[] | null; linkX?: boolean; linkY?: boolean | null; runLine?: "hidden" | "shown" | null;
  sharedStates?: string[] | null;
  plots: (TplMapLook & { title: string; mode?: string; xSignal?: string | null; xyAlign?: string; fftWindow?: string; fftMethod?: string; fftLog?: boolean; fftFilters?: boolean;
    specN?: number; caption?: string; ylim?: [number, number] | null; tail?: number; tailGhost?: boolean; attAz?: number; attEl?: number; attRelative?: boolean;
    refs?: TplRefs;
    byRecording?: boolean; histBins?: number; histNorm?: "pct"; contourLevels?: number; specFmax?: number | null; xlim?: [number, number] | null;
    legend?: "auto" | "top" | "side" | "off"; legendW?: number; fftOrders?: { sig: string; unit: "rpm" | "hz"; blades?: number };
    signals: { sig: string; color: string | null; width?: number; scale?: number; offset?: number; state?: boolean | null; tOffset?: number | null;
      label?: string | null; limits?: { lo?: number | null; hi?: number | null }; axis?: "right"; lineStyle?: TplSignal["lineStyle"] }[];
    objects?: { name: string; kind?: string; kindSet?: boolean; color?: string | null; lat: string; lon: string; alt?: string | null; yaw?: string | null; pitch?: string | null;
      roll?: string | null; qw?: string | null; qx?: string | null; qy?: string | null; qz?: string | null; angleUnit?: string; altRef?: string; altGuess?: true;
      trail?: boolean; size?: number; cls?: MapObject["cls"]; track?: MapObject["track"]; attitudeSource?: "motion"; minSpeed?: number;
      trackColor?: MapObject["trackColor"]; colorSig?: string | null; aim?: MapObject["aim"]; hidden?: boolean; model?: MapObject["model"];
      vel?: MapObject["vel"]; vecN?: string; vecE?: string; key?: string; aimFrom?: string; attitudeFrom?: string }[] })[];
}
/** A condition kept in a template (by signal NAME, so it holds in any file that has the names). */
export interface TplCondition { id: string; name: string; color: string; text: string; exit?: string; minDur?: number; mergeGap?: number;
  combine?: { op: "and" | "or"; ids: string[] } }
/** P10: one moment of a Story (svcore/story.py) */
export interface StoryMoment { t: number; kind: string; title: string; text: string; object: string | null; level: string }

export interface Template {
  version: 2; id: string; name: string; description?: string; group?: string;
  slots: TplSlot[]; tabs: TplTab[]; includes?: string[];
  /** U1: the tabs (by name, over the included templates too) opened without asking; absent = all */
  defaultTabs?: string[];
  conditions?: TplCondition[];       // the investigation's conditions: added (by name) when the template opens
  shapes?: Record<string, import("./store/model").KeptShape>;   // the shapes those conditions look for
  /** US-1: the made signals its plots show, as recipes in the order they are made (optional: older templates have none) */
  made?: TplMade[];
  /** NC2-A: what the made signals (and the converted lines) rest on; absent: a template of 1.62 or before - it cannot say */
  inputs?: TplInput[];
  /** FI 15: the session's message streams by signal names, each on a slot - decoded (and their recordings made) when
   *  the template opens on files that have those signals */
  decodings?: (DecodingTemplate & { slot?: string })[];
  /** REV B1: the user's groups of signals, by signal name on a slot - added (joined by name) when the template opens */
  groups?: { name: string; signals: { name: string; slot?: string }[] }[];
  places?: import("./store").Place[];   // P7: the session's places: added (by name and position) when the template opens
  /** D14 (a profile): its run-at-a-glance numbers and its pinned searches - added when the template opens (optional) */
  glance?: GlanceItem[]; searches?: PinnedSearch[]; instruments?: string[];   // + F4
  /** RE2: the written report (Markdown, signals by name - the same text fits the next recording) - set when the
   *  template opens on a session that has no written report yet */
  report?: { v: 1; text: string; assets?: Record<string, import("./store").ReportAsset>; brand?: import("./store").ReportBrand };
  generator?: "quicklook" | "compare" | "objects" | "pairs" | "effort" | "spectrum" | "envelope";   // built-in templates whose tabs are made from the files themselves
  builtin?: boolean; saved?: number; file?: string; broken?: boolean;
}

/** 1.40: a decoding template - which signals carry the bytes (by name), how (TX / RX / a direction column), each
 *  direction's structure and the messages left out; applied to any file with those signal names */
export interface DecodingTemplate {
  kind?: "signalviewer-decoding"; version?: 1; name?: string;
  sources: string[]; carries: "tx" | "rx" | "both" | "pair"; dir?: string | null; txValue?: number | null; rxValue?: number | null;
  header?: string; checksum?: string; stuffing?: string; reply?: number; skip?: Record<string, string[]>; structures: Record<string, import("./store").Structure>;
}
export interface DecodingItem { key: string; name: string; path: string; file: string; template?: DecodingTemplate; error?: string }
export interface DecodingMatch { key: string; name: string; run: string; sources: string[]; dir: string | null; template: DecodingTemplate }

/** P3: a request given up on purpose (a newer one replaced it: the plot moved on) - not an error to show. */
export const isAborted = (e: unknown) => (e as { name?: string } | null)?.name === "AbortError";

/* 1.40 (owner, 2026-11-29: "no requests piling up behind each other"): a request made for a view that moves - a zoom,
   the cursor, the definition being edited - replaces the one of its slot still on its way: the older one is given up
   (the browser drops it; the server drops a queued analysis whose asker left, app/common.heavy) and its caller never
   hears back - the newer answer is the one to show. */
const slots = new Map<string, AbortController>();
let nextSlot: string | null = null;
const NEVER = new Promise<never>(() => {});
/** `run` makes ONE api call; a newer call in the same slot cancels it (then this promise stays pending, quietly). */
export function latest<T>(slot: string, run: () => Promise<T>): Promise<T> {
  nextSlot = slot;
  let p: Promise<T>;
  try { p = run(); } finally { nextSlot = null; }
  return p.catch((e) => (isAborted(e) ? NEVER : Promise.reject(e)));
}

/** RB-1: the server's `detail` as a sentence. A request the server could not read (422) answers a LIST of
 *  {loc, msg}: shown as "[object Object]" - here "state.ws: field required; ...". */
export function detailText(detail: unknown): string | undefined {
  if (detail === undefined || detail === null) return undefined;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => (d && typeof d === "object"
      ? [((d as { loc?: unknown[] }).loc ?? []).filter((x) => x !== "body").join("."), String((d as { msg?: unknown }).msg ?? "")].filter(Boolean).join(": ")
      : String(d))).join("; ");
  }
  return typeof detail === "object" ? JSON.stringify(detail) : String(detail);
}

async function send(url: string, body: unknown, method: string, signal?: AbortSignal): Promise<Response> {
  const slot = nextSlot;
  nextSlot = null;
  let mine: AbortController | null = null;
  if (slot && !signal) {
    slots.get(slot)?.abort();
    mine = new AbortController();
    slots.set(slot, mine);
    signal = mine.signal;
  }
  try { return await sendNow(url, body, method, signal); }
  finally { if (mine && slots.get(slot!) === mine) slots.delete(slot!); }
}

async function sendNow(url: string, body: unknown, method: string, signal?: AbortSignal): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (e) {
    if (isAborted(e)) throw e;
    // no answer at all ("Failed to fetch"): the app's local server is not running any more -
    // say that and what to do, instead of the browser's bare words
    const lang = document.documentElement.lang === "he" ? "he" : "en";
    throw new Error(translate(lang, "serverGone"));
  }
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = detailText((await res.json()).detail) ?? msg; } catch { /* keep status text */ }
    const code = res.headers.get("X-Sweeps-Code"), values = res.headers.get("X-Sweeps-Values");
    throw Object.assign(new Error(msg), code && values ? { code, values: JSON.parse(values) as Record<string, unknown> } : {});      // (said in the page's language: sweeps/farWords.ts)
  }
  return res;
}

/** A placed 3D model as the server returns it: vertices flat x,y,z in local east-north-up metres (scaled, turned by
 *  the heading), indices flat 3 per triangle. */
export interface MeshData {
  name: string; triangles: number; vertices: number[]; indices: number[];
  /** IN6: the triangles grouped by colour (OBJ materials, glTF base colours): `start` / `count` in `indices` */
  parts?: { color: string; start: number; count: number }[];
  bounds: { min: [number, number, number]; max: [number, number, number] };
  base: number; top: number;
}
/** What the object's window says of a person's own file: metres [length along its front, width, height], the parts that can turn */
export interface VehicleModel { size: [number, number, number]; triangles: number; drawn: number; parts: string[]; accent: boolean; centred: boolean }
export function meshQuery(m: import("./store").PlaceModel, lat: number, lon: number, alt?: number): string {
  const q = new URLSearchParams({ path: m.file, lat: String(lat), lon: String(lon), heading: String(m.heading ?? 0), scale: String(m.scale ?? 1), up: m.up ?? (/\.(gltf|glb)$/i.test(m.file) ? "y" : "z") });
  if (alt !== undefined) q.set("alt", String(alt));
  return q.toString();
}

/** RB-1: a file made by a newer Signal Viewer than this one knows (its version, the newest this app reads) */
export interface NewerFile { version: number; reads: number }

/** The card of an operation on signals (backend svcore/operations/card.py; GET /api/operations). */
export type Words = { en: string; he: string };
export interface OperationPlace { order: number; label: Words | null; title: Words | null; find: Words | null; help: Words | null; command: string; fits?: string[]; ask?: { key: string; label: Words } | null; main?: boolean }
export interface OperationOption { key: string; label: Words; kind: string; default: unknown; auto: string | null; unit: string; min: number | null; choices: { value: string; label: Words }[]; hint: Words | null }
export interface OperationCard {
  id: string; label: Words; hint: Words | null; needs: Words | null; takes: "one" | "two" | "many"; order: number; reads: string | null; offered: Record<string, OperationPlace>; rules: string[];
  editable: boolean; formula: boolean; in_place: boolean; change: string | null; components: [number, number] | null; options: OperationOption[];
}
/** An operation as a change on the signal itself (transforms.ts) */
export interface OperationStep { expr?: string; scale?: number; offset?: number; dt?: number; unit?: string }

export async function call<T>(url: string, body?: unknown, method = body === undefined ? "GET" : "POST", signal?: AbortSignal): Promise<T> {
  return (await send(url, body, method, signal)).json() as Promise<T>;
}

/** P3: the binary /api/data answer (backend routes/data.py pack_series): a uint32 header length, the JSON
 *  header, then each series' x (float64) and y - yRef (float32) at the offsets it gives. x is viewed in
 *  place; y is rebuilt in float64 around its reference (float32 alone rounds 1.7e9 to steps of 128). */
function unpackSeries(buf: ArrayBuffer): Series[] {
  const n = new DataView(buf).getUint32(0, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))) as { series: any[] };
  const base = 4 + n;
  return head.series.map((s) => {
    if (s.missing) return { id: s.id, missing: true, n: 0, total: 0, decimated: false, x: new Float64Array(), y: new Float64Array() };
    const x = new Float64Array(buf, base + s.xAt, s.n);
    const rel = new Float32Array(buf, base + s.yAt, s.n);
    const y = new Float64Array(s.n);
    const ref = Number(s.yRef) || 0;
    for (let i = 0; i < s.n; i++) y[i] = ref + rel[i];
    return { id: s.id, n: s.n, total: s.total, decimated: s.decimated, x, y };
  });
}

export function decode<T extends Float64Array | Float32Array>(b64: string, Ctor: { new (buf: ArrayBuffer): T }): T {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Ctor(bytes.buffer);
}

/** T31: the user's own Python operations (backend app/pyops.py). */
export interface PyOp { id: string; name: string; inputs: number; doc: string; params: Record<string, number | string | boolean> }
export interface PyOpsInfo { folder: string; default: boolean; exists: boolean; ops: PyOp[]; errors: { file: string; error: string }[] }

const dataTogether = batcher<Series>(async (signals, x0, x1, points, signal) =>
  unpackSeries(await (await send("/api/data", { signals, x0, x1, points, format: "bin" }, "POST", signal)).arrayBuffer()));

/** The sentences of the server's answers have the marks they are drawn with in them (backend/app/departures.py iso): they come in plain,
 *  the marks kept for the drawing - a hint or a title made of one is saved. By the keys that hold sentences; an id, a name, a path is as it is. */
const SENTENCES = new Set(["beside", "text", "short", "head", "lead", "brief", "looked", "against", "ok", "foot", "cells", "cols", "what", "said", "usual", "more", "hint", "meanwhile", "absent", "near", "note", "came", "title", "size", "line", "lines", "rest", "why"]);
const sentences = <T>(x: T): T => plainWords(x, SENTENCES);

export const api = {
  listRuns: () => call<RunInfo[]>("/api/runs"),
  /** LY4: the recordings in this order (who is A) - their tags and colours follow it */
  putRunOrder: (ids: string[]) => call<{ changed: boolean; runs: RunInfo[] }>("/api/runs/order", { ids }, "PUT"),
  putGroups: (groups: { id: string; name: string; members: string[] }[]) => call<{ changed: string[]; runs: RunInfo[] }>("/api/groups", { groups }, "PUT"),
  groupsSuggest: () => call<{ groups: { ids: string[]; name: string; labels: string[]; why: string[] }[]; flights: string[][] }>("/api/groups/suggest"),
  clientError: (b: { message: string; stack: string; where: string }) => call<{ logged: boolean }>("/api/client-error", b),
  pyops: () => call<PyOpsInfo>("/api/pyops"),
  readers: () => call<{ folder: string; readers: { id: string; name: string; extensions: string[]; file: string }[];
    errors: { file: string; error: string }[] }>("/api/readers"),
  pyopsReload: () => call<PyOpsInfo>("/api/pyops/reload", {}),
  pyopsFolder: (path: string | null) => call<PyOpsInfo>("/api/pyops/folder", { path }),
  pyopsExample: () => call<PyOpsInfo & { example: string }>("/api/pyops/example", {}),
  pyopsReveal: () => call<{ folder: string }>("/api/pyops/reveal", {}),
  pushEvents: (since: number, opens = false) => call<{ seq: number; events: { seq: number; kind?: "open"; paths?: string[]; run?: string; name?: string; plot?: boolean; new?: boolean; age: number }[] }>(`/api/push/events?since=${since}${opens ? "&opens=1" : ""}`),
  pushSaveClient: (path: string) => call<{ path: string }>("/api/push/save-client", { path }),
  diagnostics: () => call<{ text: string; logFile: string; version: string }>("/api/diagnostics"),
  reportProblem: () => call<{ url: string; opened: boolean }>("/api/report-problem", {}),
  openReleases: () => call<{ url: string; opened: boolean }>("/api/open-releases", {}),
  runLog: (id: string) => call<LogInfo>(`/api/runs/${encodeURIComponent(id)}/log`),
  syncSuggest: (ref: string, other: string, refSignal?: string | null, otherSignal?: string | null,
    opts: { feature?: { kind: string; levelPct?: number; occurrence?: number }; maxLag?: number | null } = {}) =>
    call<{ candidates: SyncCandidate[] }>("/api/sync/suggest", { ref, other, refSignal: refSignal ?? null, otherSignal: otherSignal ?? null,
      feature: opts.feature ?? null, maxLag: opts.maxLag ?? null }),
  lineUp: (runs: string[], fresh: string[]) => call<{ moves: { id: string; onto: string; by: number; offset: number; pair: [string, string] }[]; unmatched: string[] }>("/api/sync/line_up", { runs, new: fresh }),
  /** null = nothing to judge in this file (the route answers an empty report, not an error) */
  runHealth: (id: string) => call<HealthReport>(`/api/runs/${encodeURIComponent(id)}/health`).then((r) => (r.findings.length || r.setAside?.length ? r : null)),
  runThresholds: (id: string) => call<ThresholdsInfo>(`/api/runs/${encodeURIComponent(id)}/thresholds`),
  keepThresholds: (id: string, thresholds: Record<string, number>, vehicle?: string) => call<ThresholdsInfo>(`/api/runs/${encodeURIComponent(id)}/thresholds`, { thresholds, vehicle: vehicle ?? null }, "PUT"),
  removeThresholds: (id: string) => call<ThresholdsInfo>(`/api/runs/${encodeURIComponent(id)}/thresholds`, undefined, "DELETE"),
  runNames: (id: string) => call<NamesInfo>(`/api/runs/${encodeURIComponent(id)}/names`),
  keepNames: (id: string, c: { pairs: string[][]; notPairs: string[][]; ignore: string[]; states: string[] }) => call<NamesInfo>(`/api/runs/${encodeURIComponent(id)}/names`, c, "PUT"),
  runHistory: (id: string) => call<RunHistory>(`/api/runs/${encodeURIComponent(id)}/history`),
  markGood: (id: string, good: boolean) => call<RunHistory>(`/api/runs/${encodeURIComponent(id)}/history/good`, { good }, "POST"),
  /** OR-N2: set a finding aside (here: this recording only) or take it back */
  asideFinding: (id: string, f: { code: string; signals: string[]; name?: string | null; here: boolean; remove?: boolean }) =>
    call<NamesInfo>(`/api/runs/${encodeURIComponent(id)}/names/aside`, f, "POST"),
  /** REV-S3: an object kept in the recording's names file (or taken back) */
  quaternions: (id: string) => call<Answers["GET /api/runs/{run_id}/quaternions"]>(`/api/runs/${encodeURIComponent(id)}/quaternions`),
  keepNamedObject: (id: string, object: Partial<NamedObject> & { name: string }, remove = false) =>
    call<NamesInfo>(`/api/runs/${encodeURIComponent(id)}/names/object`, { object, remove }, "POST"),
  /** what this recording's navigation is compared with - kept in its names file; null: the usual choice again */
  /** where a recording in local metres started - [lat, lon, alt], kept in its names file; null: taken back */
  keepOrigin: (id: string, origin: [number, number, number] | null) => call<NamesInfo>(`/api/runs/${encodeURIComponent(id)}/names/origin`, { origin }, "POST"),
  keepReference: (id: string, reference: string | null) => call<NamesInfo>(`/api/runs/${encodeURIComponent(id)}/names/reference`, { reference }, "POST"),
  removeNames: (id: string) => call<NamesInfo>(`/api/runs/${encodeURIComponent(id)}/names`, undefined, "DELETE"),
  besideFiles: (id: string) => call<BesideFiles>(`/api/runs/${encodeURIComponent(id)}/beside`),
  putBeside: (id: string, body: { kind: BesideKind | "like"; path?: string; replace?: boolean; limits?: object[]; places?: object[];
    like?: object; shape?: object; drop?: string; dry?: boolean }) => call<BesidePut>(`/api/runs/${encodeURIComponent(id)}/beside`, body),
  runChecksFile: (id: string, lang?: string) => call<ChecksFile>(`/api/runs/${encodeURIComponent(id)}/checks-file${lang ? `?lang=${lang}` : ""}`),   // FI 13: names per language
  spectrogram: (signal: string, x0: number | null, x1: number | null, nfft: number, width: number, height: number, fmax: number | null) =>
    call<SpecData>("/api/spectrogram", { signal, x0, x1, nfft, width, height, fmax }),
  open: (paths: string[], settings?: Record<string, unknown>) =>
    call<{ opened: RunInfo[]; errors: LoadErrorInfo[] }>("/api/files/open", { paths, settings }),
  suggestFiles: (path: string) => call<{ candidates: { path: string; name: string; mtime: number; similar: boolean }[]; best: string | null }>("/api/files/suggest", { path }),
  fileSignals: (path: string, settings?: unknown) => call<{ signals: string[] }>("/api/files/signals", { path, settings }),
  locate: (files: { name: string; size: number; mtime: number }[]) => call<{ paths: (string | null)[] }>("/api/files/locate", { files }),
  upload: async (files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    const res = await fetch("/api/files/upload", { method: "POST", body: fd });
    if (!res.ok) throw new Error(res.statusText);
    return (await res.json()) as { paths: string[]; skipped?: string[] };
  },
  preview: (path: string, settings?: Record<string, unknown>) => call<any>("/api/files/preview", { path, settings }),
  remove: (id: string) => call<{ ok: boolean }>(`/api/runs/${id}`, undefined, "DELETE"),
  patchRun: (id: string, patch: { name?: string; timeOffset?: number; description?: string; tag?: string; color?: string;
    /** LY4: false - a tag / colour given back (Undo of a close), not chosen: a new order of the recordings still renews it */
    byHand?: boolean }) => call<RunInfo>(`/api/runs/${id}`, patch, "PATCH"),
  replace: (id: string, path: string) => call<RunInfo>(`/api/runs/${id}/replace`, { path }),
  previewDerived: async (op: string, sources: string[], params: Record<string, unknown>, x0: number | null, x1: number | null) => {
    const r = await call<{ n: number; x: string; y: string }>("/api/derived/preview", { op, sources, params, x0, x1 });
    return { x: decode(r.x, Float64Array), y: decode(r.y, Float32Array) };
  },
  /** MSG2: a structure proposed from a byte stream / the stream's messages by a structure, as a new recording */
  messagesSuggest: (sources: string[], params: Record<string, unknown>) =>
    call<{ structure: Structure }>("/api/messages/suggest", { sources, params }),
  messagesParse: (sources: string[], params: Record<string, unknown>, structure: Structure, name: string, id?: string) =>
    call<{ run: string; new: boolean; signals: string[]; runs: RunInfo[]; report: Record<string, unknown> }>("/api/messages/parse", { sources, params, structure, name, id: id ?? null }),
  messagesInspect: (sources: string[], params: Record<string, unknown>, structure: Structure | null, n = 12) =>
    call<MessagesInspect>("/api/messages/inspect", { sources, params, structure, n }),
  /** MS4: where a byte pattern (hex, ?? any byte) sits in the whole stream; every message as a CSV row */
  messagesSearch: (sources: string[], params: Record<string, unknown>, structure: Structure | null, pattern: string) =>
    call<MessagesSearch>("/api/messages/search", { sources, params, structure, pattern, n: 8 }),
  messagesExportFrames: (sources: string[], params: Record<string, unknown>, structure: Structure, path: string) =>
    call<{ path: string; rows: number }>("/api/messages/export-frames", { sources, params, structure, path }),
  /** CH2: a channel's patterns beyond the content and its anomalies (svcore/channel.py) - one direction or two */
  messagesChannel: (sides: ChannelSide[]) => call<ChannelInfo>("/api/messages/channel", { sides }),
  /** CH10: the same channel in several files - each file's anomalies and what differs between them */
  messagesChannelCompare: (files: { name: string; sides: ChannelSide[] }[]) => call<ChannelCompare>("/api/messages/channel-compare", { files }),
  messagesStructure: (path: string) => call<{ structure: Structure }>("/api/messages/structure", { path }),
  /** MS5: a C header, an ICD table (CSV) or a MAVLink XML as a structure - in the current one's frame when it has none */
  messagesImport: (path: string, current: Structure | null) =>
    call<{ structure: Structure; notes: string[]; error?: string }>("/api/messages/import", { path, current }),
  messagesNmea: () => call<{ structure: Structure }>("/api/messages/nmea"),
  // MSG3: the structure library and the open files' byte streams (the Messages panel)
  messagesLibrary: () => call<{ folder: string; items: LibraryItem[] }>("/api/messages/library"),
  messagesLibraryGet: (key: string) => call<{ structure: Structure }>("/api/messages/library/get", { key }),
  /** 1.40: decoding templates - a stream's whole set-up by signal names (<name>.svdecode.json in the library folder) */
  decodings: () => call<{ folder: string; items: DecodingItem[] }>("/api/messages/decodings"),
  decodingSave: (template: DecodingTemplate, name: string, overwrite = false) =>
    call<{ path: string; key: string }>("/api/messages/decodings/save", { template, name, overwrite }),
  decodingMatch: (runs?: string[]) => call<{ matches: DecodingMatch[] }>("/api/messages/decodings/match", { runs: runs ?? null }),
  messagesLibrarySave: (structure: Structure, name?: string, overwrite = false) =>
    call<{ path: string; key: string }>("/api/messages/library/save", { structure, name, overwrite }),
  messagesLibraryReveal: () => call<{ folder: string }>("/api/messages/library/reveal", {}),
  /** MSG5: a direction column's values (2..most), each with its count and its text */
  directionValues: (id: string) => call<{ values: { v: number; n: number; label: string | null }[]; distinct: number; most: number }>("/api/messages/direction-values", { id }),
  messagesStreams: (streams: unknown[], runs?: string[]) => call<{ streams: StreamRow[]; links: StreamLink[] }>("/api/messages/streams", { streams, runs: runs ?? null }),
  reportParts: (runs?: string[], streams?: unknown[]) => call<ReportScan>("/api/report/parts", { runs: runs ?? null, streams: streams ?? null }),
  /** TM0: the ready reports for what was found, each with its text (backend/app/autoreport.py ready_text) */
  reportReady: (scan: ReportScan, lang: string, choice: Record<string, unknown>, notes: boolean) =>
    call<{ reports: { id: string; label: string; hint: string; text: string }[] }>("/api/report/ready", { scan, lang, choice, notes }),
  /** the page (Markdown) - or, for a report written in LaTeX (RE3), the PDF this computer's TeX made (a token) / its error */
  reportPreview: (body: Record<string, unknown>) =>
    call<{ html?: string; tex?: boolean; pdf?: string | null; error?: string | null; line?: number | null }>("/api/report/preview", body),
  reportTexStatus: () => call<TexStatus>("/api/report/tex"),
  reportToLatex: (text: string, lang: string, words: Record<string, string>, title: string) =>
    call<{ text: string }>("/api/report/tolatex", { text, lang, words, title }),
  reportTexOpen: (token: string) => call<{ opened: boolean }>("/api/report/tex/open", { path: token }),
  reload: (id: string) => call<RunInfo>(`/api/runs/${id}/reload`, {}),
  /** Q123: open files saved again since they were read -> when (epoch s). A stat each, nothing read. */
  newerOnDisk: () => call<Record<string, number>>("/api/runs/newer-on-disk"),
  /** Why the app opened in the browser instead of its own window ("" = it did not). */
  windowNote: () => call<{ browserReason: string; mode?: string }>("/api/window_note"),
  /** What the app keeps on disk (CSV cache, copies of dropped files, map tiles) and clearing it. */
  storage: () => call<StorageInfo>("/api/storage"),
  clearStorage: (what: StorageKind[]) => call<StorageInfo & { result: Partial<Record<StorageKind, { freed: number; kept: number }>> }>("/api/storage/clear", { what }),
  poll: () => call<{ changed: string[]; runs: RunInfo[] | null; errors?: Record<string, string>;
    activity?: Record<string, number>; newFiles?: { path: string; name: string; size: number; mtime: number }[]; writing?: string[] }>("/api/stream/poll", {}),
  streamStart: (lookBack = 0) => call<{ ok: boolean }>("/api/stream/start", { lookBack }),
  streamStop: () => call<{ ok: boolean }>("/api/stream/stop", {}),
  mavlinkStart: (body: { conn: string; baud?: number; request?: boolean; rate?: number }) => call<MavStatus>("/api/mavlink/start", body),
  mavlinkStop: () => call<MavStatus>("/api/mavlink/stop", {}),
  linkStart: (body: { conn: string; baud?: number; structure?: Structure | null }) => call<LinkStatus>("/api/link/start", body),
  linkStop: () => call<LinkStatus>("/api/link/stop", {}),
  /** LM-1: open the folder a link's recording is written to */
  linkReveal: (which: "link" | "mavlink") => call<{ folder: string }>("/api/link/reveal", { which }),
  linkStatus: () => call<LinkStatus>("/api/link/status"),
  linkPorts: () => call<{ ports: { device: string; description: string }[]; presets: string[]; folder: string }>("/api/link/ports"),
  mavlinkStatus: () => call<MavStatus>("/api/mavlink/status"),
  mavlinkPorts: () => call<{ ports: { device: string; description: string }[]; presets: string[]; folder: string }>("/api/mavlink/ports"),
  /** P3: binary (no base64), cancellable (a plot that moved on aborts its older requests) */
  /** PF-1: plots that ask in the same moment for the same window share one request (dataBatch.ts) */
  data: (signals: string[], x0: number | null, x1: number | null, points: number, signal?: AbortSignal): Promise<Series[]> =>
    dataTogether(signals, x0, x1, points, signal),
  /** unit (M3): written after the name; "auto" follows it from the sources; "" none; left out: followed only for a
   *  name made by the server */
  operations: () => call<OperationCard[]>("/api/operations"),
  operationStep: (op: string, params: Record<string, unknown>, name = "") =>
    call<{ step: OperationStep | null; op: string; params: Record<string, unknown> }>("/api/operations/step", { op, params, name }),
  createDerived: (op: string, sources: string[], params: Record<string, unknown>, name?: string, unit?: string) =>
    call<{ id: string; name: string; runs: RunInfo[] }>("/api/derived", { op, sources, params, name: name || null, ...(unit !== undefined ? { unit } : {}) }),
  restoreDerived: (items: { op: string; sources: string[]; params?: unknown; name?: string }[], order?: string[]) =>
    call<{ restored: string[]; failed: { name: string; message: string }[]; runs: RunInfo[] }>("/api/derived/restore", { items, ...(order ? { order } : {}) }),
  renameDerived: (old: string, name: string) => call<{ id: string; name: string; runs: RunInfo[] }>("/api/derived/rename", { old, new: name }),
  deleteDerived: (name: string) => call<{ runs: RunInfo[] }>(`/api/derived/${encodeURIComponent(name)}`, undefined, "DELETE"),
  filters: async (signal: string, t0: number | null, t1: number | null, fs: number | null) => {
    const r = await call<{ setup: FilterSetup | null; f?: string; gain?: string; fs?: number }>("/api/filters", { signal, t0, t1, fs, points: 2000 });
    return { setup: r.setup, f: r.f ? decode(r.f, Float64Array) : null, gain: r.gain ? decode(r.gain, Float32Array) : null };
  },
  stepResp: async (pairs: [string, string][], t0: number | null, t1: number | null): Promise<StepSeries[]> => {
    const r = await call<{ series: any[] }>("/api/stepresp", { pairs, t0, t1, length: 0.5 });
    return r.series.map((s) => ({ ...s, t: s.t ? decode(s.t, Float64Array) : undefined, step: s.step ? decode(s.step, Float32Array) : undefined }));
  },
  fft: async (signals: string[], window: string, t0: number | null, t1: number | null, points: number, method: "fft" | "welch" = "fft") => {
    const r = await call<{ series: any[] }>("/api/fft", { signals, window, method, t0, t1, points });
    return r.series.map((s) => (s.missing ? { id: s.id, missing: true, n: 0, peak: NaN, peakAmp: null, x: new Float64Array(), y: new Float32Array() }
      : { ...s, x: decode(s.x, Float64Array), y: decode(s.y, Float32Array) })) as
      { id: string; missing?: boolean; n: number; peak: number; peakAmp: number | null; x: Float64Array; y: Float32Array; grid?: SpectrumGrid }[];
  },
  /** TB3: each signal's samples in the stretch counted on shared bins */
  hist: async (signals: string[], t0: number | null, t1: number | null, bins: number | null) => {
    const r = await call<{ edges: string; nb: number; missing: string[]; series: any[] }>("/api/hist", { signals, t0, t1, bins });
    return { edges: r.nb ? decode(r.edges, Float64Array) : new Float64Array(), missing: r.missing,
      series: r.series.map((s) => ({ ...s, counts: decode(s.counts, Float64Array) })) as HistSeries[] };
  },
  /** TB4: filled contours of Z over X and Y (Recordings: three signals; Sweeps: three columns of the rows on screen) */
  contour: async (x: string, y: string, z: string, t0: number | null, t1: number | null, alignment: string, n = 120) => {
    const r = await call<any>("/api/contour", { x, y, z, t0, t1, alignment, n });
    return { ...r, z: decode(r.z, Float32Array) } as ContourGrid;
  },
  grid: async (x: Float64Array, y: Float64Array, z: Float64Array, n = 120) => {
    const enc = (a: Float64Array) => { let s = ""; const b = new Uint8Array(a.buffer, a.byteOffset, a.byteLength);
      for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000)); return btoa(s); };
    const r = await call<any>("/api/grid", { x: enc(x), y: enc(y), z: enc(z), n });
    return { ...r, z: decode(r.z, Float32Array) } as ContourGrid;
  },
  xy: async (x: string, ys: string[], alignment: string, t0: number | null, t1: number | null) => {
    const r = await call<{ series: any[] }>("/api/xy", { x, ys, alignment, t0, t1, relative: true });
    // t: the time of each point, so the timeline can draw the plot / map up to a time
    // P3: y around its float64 reference (a latitude in float32 is rounded by up to ~0.2 m)
    return r.series.map((s) => (s.missing ? { id: s.id, missing: true, n: 0, x: new Float64Array(), y: new Float64Array(), t: new Float64Array() }
      : { ...s, x: decode(s.x, Float64Array), y: Float64Array.from(decode(s.y, Float32Array), (v) => (Number(s.yRef) || 0) + v),
          t: s.t ? decode(s.t, Float64Array) : new Float64Array() })) as
      { id: string; missing?: boolean; n: number; x: Float64Array; y: Float64Array; t: Float64Array }[];
  },
  /** T17c plain 3D: each track's Y and Z on its X signal's samples. */
  xyz: async (tracks: { x: string; y: string; z: string }[], alignment: string) => {
    const r = await call<{ tracks: any[] }>("/api/xyz", { tracks, alignment });
    return r.tracks.map((s) => (s.missing || s.empty ? { id: s.id as string, missing: !!s.missing, empty: !!s.empty } as const
      : { id: s.id as string, t: decode(s.t, Float64Array), x: decode(s.x, Float32Array), y: decode(s.y, Float32Array), z: decode(s.z, Float32Array) }));
  },
  /** An object on the map: its signals on one time axis (see the server's object_track). */
  objectTrack: async (o: { lat: string; lon: string; alt?: string | null; yaw?: string | null; pitch?: string | null; roll?: string | null;
    qw?: string | null; qx?: string | null; qy?: string | null; qz?: string | null;
    trackColor?: "object" | "state" | "value"; colorSig?: string | null; attitude?: "motion" | null; minSpeed?: number }) => {
    const { trackColor, colorSig, attitude, minSpeed, ...rest } = o;
    const colored = trackColor && trackColor !== "object" && colorSig;
    const r = await call<{ n: number; t: string; lat: string; lon: string; alt?: string; yaw?: string; pitch?: string; roll?: string;
      course: string; ground?: string; groundStep?: number | null; color?: string; units: Record<string, "deg" | "rad">; derived?: "motion"; valid?: number }>("/api/object_track",
      { ...rest, ...(colored ? { color: colorSig, colorStep: trackColor === "state" } : {}),
        ...(attitude === "motion" ? { attitude, ...(minSpeed !== undefined ? { minSpeed } : {}) } : {}) });
    const f = (s?: string) => (s ? decode(s, Float32Array) : null);
    return { n: r.n, t: decode(r.t, Float64Array), lat: decode(r.lat, Float64Array), lon: decode(r.lon, Float64Array),
      alt: f(r.alt), yaw: f(r.yaw), pitch: f(r.pitch), roll: f(r.roll), course: decode(r.course, Float32Array), ground: f(r.ground), groundStep: r.groundStep ?? null, units: r.units,
      color: f(r.color), derived: r.derived ?? null, valid: r.valid ?? null };
  },
  states: (signals: string[], x0: number | null, x1: number | null, bins = 1500) =>
    call<{ states: Record<string, { points: [number, number | null][]; tooMany: boolean; end: number | null }> }>("/api/states", { signals, x0, x1, bins }),
  neighbor: async (signal: string, t: number, steps: number) => {
    const r = await call<{ t: number | null }>("/api/neighbor", { signal, t, steps });
    return r;
  },
  cursor: (signals: string[], t: number) => call<{ values: Record<string, number | null> }>("/api/cursor", { signals, t }),
  /** R1: a page the app saved (a replay) in the user's browser - HTML only */
  revealExport: (path: string) => call<{ folder: string }>("/api/export/reveal", { path }),
  openPage: (path: string) => call<{ opened: boolean }>("/api/export/open", { path }),
  sparks: (signals: string[], points = 40) => call<{ sparks: Record<string, { lo: (number | null)[]; hi: (number | null)[] } | null> }>("/api/sparks", { signals, points }),
  stats: (signals: string[], t0: number | null, t1: number | null, where?: { state: string; values: number[]; offset?: number } | null) =>
    call<{ stats: Record<string, Stats> }>("/api/stats", { signals, t0, t1,
      ...(where ? { state: where.state, stateValues: where.values, stateOffset: where.offset ?? 0 } : {}) }),
  /** M1: overshoot / peak / rise / settling of one signal in a window (the Inspector's Step response) */
  hasStep: (signals: string[]) => call<{ steps: Record<string, boolean> }>("/api/has_step", { signals }),
  stepInfo: (body: { signal: string; t0: number | null; t1: number | null; stepAt?: number | null; command?: string | null; target?: number | null; bandPct?: number }) =>
    call<StepInfo>("/api/stepinfo", body),
  limits: (items: { id: string; lo: number | null; hi: number | null; scale: number; offset: number; tOffset: number }[], t0: number | null, t1: number | null) =>
    call<{ results: Record<string, LimitResult> }>("/api/limits", { items, t0, t1 }),
  envelope: async (signals: { id: string; scale: number; offset: number; tOffset: number }[], t0: number | null, t1: number | null, points: number) => {
    const r = await call<{ n: number; empty?: boolean; pct?: number; t?: string; min?: string; max?: string; lo?: string; hi?: string; median?: string;
      runs?: { id: string; deviation: number; outlier: boolean }[] }>("/api/envelope", { signals, t0, t1, points });
    if (r.empty) return { n: r.n, empty: true as const };
    const f = (k: "min" | "max" | "lo" | "hi" | "median") => decode(r[k]!, Float32Array);
    return { n: r.n, empty: false as const, pct: r.pct, runs: r.runs ?? [], t: decode(r.t!, Float64Array),
      min: f("min"), max: f("max"), lo: f("lo"), hi: f("hi"), median: f("median") };
  },
  segments: (signal: string) => call<{ total: number;
    segments: { t0: number; t1: number; value: number; label: string | null }[];
    byValue: { value: number; label: string | null; duration: number; count: number }[] }>("/api/segments", { signal }),
  examples: () => call<{ id: ExampleId; paths: string[]; open?: ExampleOpen }[]>("/api/examples"),   // open "study": the last path is a .svstudy.json (W14 / W18)
  // the example's files ready to open (the packages write the recordings on first use): the same entry, its paths
  /** MT4: a recording named the way the app finds things by itself, with these finds (Help ▸ Name your signals) */
  namingRecording: (parts: string[], position: "lla" | "xyz" | "ecef") => call<{ paths: string[]; columns: string[] }>("/api/naming/recording", { parts, position }),
  /** "layout": its templates (one per language) come with it - its recordings open with their tabs and report */
  /** SX8: a guided example of Run from the app, written fresh (backend svcore/study_cases.py) */
  sweepCase: (id: string) => call<{ case: string; kind: "study" | "table"; path: string; program: string; source: string; kept?: { path: string; rounds: number } }>(`/api/examples/sweep-case/${encodeURIComponent(id)}`, undefined, "POST"),
  prepareExample: (id: string) => call<{ id: ExampleId; paths: string[]; open?: ExampleOpen; templates?: Template[] }>(`/api/examples/${encodeURIComponent(id)}/prepare`, undefined, "POST"),
  completePath: (text: string, base: string | null, exts?: string[]) =>
    call<{ dir: string | null; items: { name: string; path: string; dir: boolean }[]; common: string }>("/api/fs/complete", { text, base, exts }),
  listDir: (path?: string | null, exts?: string[], look_for?: string) => call<{ path: string; parent: string | null; entries: FsEntry[]; hidden?: number; here?: boolean }>("/api/fs/list", { path, exts, ...(look_for ? { look_for } : {}) }),
  places: () => call<FsPlaces>("/api/fs/places"),
  // §7b: the file dialog as a browser - a new folder, a rename, to the recycle bin (only in the user's own folders)
  makeFolder: (parent: string, name: string) => call<{ path: string }>("/api/fs/mkdir", { parent, name }),
  renamePath: (path: string, name: string) => call<{ path: string }>("/api/fs/rename", { path, name }),
  trashPath: (path: string) => call<{ path: string; trash: string }>("/api/fs/delete", { path }),
  setFavourites: (paths: string[]) => call<{ favourites: { path: string; exists: boolean }[] }>("/api/fs/favourites", { paths }, "PUT"),
  compare: (signals: string[], baseline: string, alignment: string, tolerances: Tolerances,
    windows?: Record<string, [number, number]> | null, trace = 0, traceOf?: [number, number] | null) =>
    call<{ overlap: [number, number]; gridPoints: number; baseline: string; rows: CompareRow[]; tol: TolEntry }>("/api/compare", { signals, baseline, alignment, tolerances, windows: windows ?? null, trace, traceOf: traceOf ?? null }),
  /** CMP-1: the tolerance these good runs teach, for each signal ({run id: its name there}) - to accept */
  proposeTolerances: (runs: string[], names: Record<string, string>[], windows?: Record<string, [number, number]> | null) =>
    call<{ proposed: TolProposal[] }>("/api/compare/propose", { runs, names, windows: windows ?? null }),
  runQuality: (id: string) => call<RunQuality>(`/api/runs/${id}/quality`),
  loadTolerances: (path: string) => call<{ path: string; tolerances: Tolerances }>("/api/compare/tolerances/load", { path }),
  saveTolerances: (path: string, tolerances: Tolerances) => call<{ path: string }>("/api/compare/tolerances/save", { path, tolerances }),
  segmentsAcross: (runs: string[], state: string, value: number, occurrence: number) =>
    call<{ windows: import("./segments").SegWindow[] }>("/api/segments/across", { runs, state, value, occurrence }),
  compareAll: (runs: string[], baselineRun: string, alignment: string, tolerances: Tolerances) =>
    call<{ signals: CompareAllRow[] }>("/api/compare/all", { runs, baselineRun, alignment, tolerances }),
  shift: (base: string, other: string) => call<{ shift: number }>("/api/compare/shift", { base, other }),
  /** N8: a map / 3D view's objects as a Tacview ACMI 2.2 text file */
  exportAcmi: (path: string, title: string, objects: object[], rate = 10, places: object[] = []) =>
    call<FlightExport>("/api/export/acmi", { path, title, objects, rate, places }),
  /** P2: how many samples of each candidate are positions (before it is added) */
  /** N1: the frame of x / y / z positions whose names give none, by their values (ecef / enu / ned, null: unknown) */
  objectFrames: (objects: string[][], site: boolean[]) => call<Answers["POST /api/objects/frames"]>("/api/objects/frames", { objects, site }),
  /** N4: where each measured value does not follow its command */
  poorTracking: (pairs: [string, string][]) => call<{ results: { setpoint: string; measured: string; threshold?: number; delay?: number | null;
    spans: { t0: number; t1: number; peak: number; tPeak: number }[]; error?: string }[] }>("/api/tracking/poor", { pairs }),
  /** N8: the events a file gives by itself (svcore/autoevents.collect) */
  autoEvents: (req: Record<string, unknown>) => call<{
    tracking: { setpoint: string; measured: string; spans: { t0: number; t1: number; peak: number; status: "error" | "inactive"; why?: "mode" | "frozen"; mode?: string }[] }[];
    states: { sig: string; changes: { t: number; from: number; to: number }[] }[];
    commands: { sig: string; steps: { t: number; from: number; to: number }[] }[];
    naverr: { name: string; spans: { t0: number; t1: number; peak: number }[] }[];
    navcheck: { name: string; check: "posvel" | "velimu" | "gyroatt"; unit?: string; spans: { t0: number; t1: number; peak: number }[] }[];
  }>("/api/events/auto", req),
  /** N16: one file's guidance-navigation-control chain, each stage checked (svcore/chain.py); opts: its bounds */
  /** WA-14: the vehicle's moving parts in this recording (backend/svcore/moving.py) */
  moving: (runId: string, kind: string) => call<MovingParts>(`/api/runs/${encodeURIComponent(runId)}/moving?kind=${encodeURIComponent(kind)}`),
  /** WA-8: the one line over any recording (backend/app/run_line.py) */
  runLine: (runId: string, lang: string) => call<RunLine>(`/api/runs/${encodeURIComponent(runId)}/line?lang=${lang}`).then(sentences),
  chain: (runId: string, lang: string, opts?: Record<string, number>, model?: string, profile?: string) =>
    call<ChainResult>("/api/chain", { runId, lang, opts, model, profile }).then(sentences),
  /** N10: how often each position changes (a point aimed at holds between steps) */
  /** IMP-2: where an object would come down from each moment, by its motion up to it (svcore/motion_estimate.py) */
  estimate: (body: { lat: string; lon: string; alt: string; velocity?: string[] | null; yaw?: string | null; qw?: string | null; qx?: string | null; qy?: string | null; qz?: string | null; angleUnit?: "deg" | "rad" | null; kind?: string; points?: number }) =>
    call<Answers["POST /api/objects/estimate"]>("/api/objects/estimate", body),
  objectHeld: (objects: string[][]) => call<Answers["POST /api/objects/held"]>("/api/objects/held", { objects }),
  objectPositions: (objects: { lat: string; lon: string }[]) =>
    call<{ objects: { valid: number; total: number }[] }>("/api/object_positions", { objects }),
  /** P1: Tacview CSV files, one per object, into a folder */
  exportTacviewCsv: (folder: string, title: string, objects: object[], rate = 10) =>
    call<FlightExport & { files: string[] }>("/api/export/tacview_csv", { path: folder, title, objects, rate }),
  /** P7: My places (the app's places.json), import / export, a typed position, the ground at a point */
  /** the placed 3D models marked as part of the site (siteModels.ts): the checks and the report judge against them */
  siteModels: (models: { name: string; file: string; lat: number; lon: number; alt?: number; heading: number; scale: number; up: string; color?: string; clearance?: number }[]) =>
    call<{ models: number }>("/api/site/models", { models }, "PUT"),
  myPlaces: () => call<Answers["GET /api/places"]>("/api/places"),
  putMyPlaces: (places: Place[]) => call<Answers["PUT /api/places"]>("/api/places", { places }, "PUT"),
  /** REV-S2: My conditions - a library in the app's folder, by signal name; a file to give a colleague */
  myConditions: () => call<{ conditions: SavedCondition[]; path: string }>("/api/conditions/mine"),
  putMyConditions: (conditions: SavedCondition[]) => call<{ conditions: SavedCondition[] }>("/api/conditions/mine", { conditions }, "PUT"),
  exportInvestigations: (path: string, templates: import("./investigationKinds").CaseTemplate[]) =>
    call<{ path: string; templates: number }>("/api/investigations/export", { path, templates }),
  importInvestigations: (path: string) => call<{ templates: import("./investigationKinds").CaseTemplate[] }>("/api/investigations/import", { path }),
  /** IV7b: a case frozen into the report - its part built once now: the Markdown and its pictures as assets */
  reportFreeze: (ref: string, runs: string[], lang: string) =>
    call<{ markdown: string; assets: Record<string, import("./store").ReportAsset> }>("/api/report/freeze", { ref, runs, lang }),
  /** IV6: My investigations - cases' settings without their data (investigationKinds.ts), in the app's folder */
  myInvestigations: () => call<{ templates: import("./investigationKinds").CaseTemplate[]; path: string }>("/api/investigations/mine"),
  putMyInvestigations: (templates: import("./investigationKinds").CaseTemplate[]) =>
    call<{ templates: import("./investigationKinds").CaseTemplate[] }>("/api/investigations/mine", { templates }, "PUT"),
  exportConditions: (path: string, conditions: SavedCondition[]) => call<{ path: string; conditions: number }>("/api/conditions/export", { path, conditions }),
  importConditions: (path: string) => call<{ conditions: SavedCondition[] }>("/api/conditions/import", { path }),
  importPlaces: (path: string) => call<Answers["POST /api/places/import"]>("/api/places/import", { path }),
  exportPlaces: (path: string, places: Place[], title = "") => call<Answers["POST /api/places/export"]>("/api/places/export", { path, places, title }),
  parsePlace: (q: string) => call<Answers["GET /api/places/parse"]>(`/api/places/parse?q=${encodeURIComponent(q)}`),
  /** FD-1: the angle of attack, Mach, the load factor... of an object: the recording's own, else worked out (svcore/flightdata.py) */
  flightData: async (o: Record<string, unknown>): Promise<FlightData> => {
    const r = await call<Omit<FlightData, "t" | "rows"> & { t: string; rows: (Omit<FlightData["rows"][number], "v"> & { v: string })[] }>("/api/flightdata", o);
    return { ...r, t: decode(r.t, Float64Array), rows: r.rows.map((x) => ({ ...x, v: decode(x.v, Float32Array) })) };
  },
  /** PT-1: what became of the points an object was sent to, and how its recording ended (svcore/outcomes.py) */
  outcomes: (body: { lat: string; lon: string; alt: string | null; aims: { id: string; role: string; lat: string; lon: string; alt: string | null }[] }) => call<Outcomes>("/api/outcomes", body),
  /** M1: is each track off the ground, the reference's highest point, where two cross seen from above (app/heights_seen.py) */
  trackHeights: (body: HeightsRequest) => call<TrackHeights>("/api/track_heights", body),
  /** M4: the largest gap between the map's solutions and what they are compared with (app/gap_seen.py) */
  trackGaps: (body: GapRequest) => call<Answers["POST /api/track_gaps"]>("/api/track_gaps", body),
  groundAt: (lat: number, lon: number) => call<Answers["GET /api/ground"]>(`/api/ground?lat=${lat}&lon=${lon}`),
  /** P10: Story mode - the moments of a Map (its objects, the pair, places, the timeline's marks) */
  story: (body: { objects: object[]; places: object[]; primary: string | null; secondary: string | null; events: object[]; units: string; lang: string }) =>
    call<{ moments: StoryMoment[] }>("/api/story", body).then(sentences),
  /** A 3D model file (OBJ / STL) as triangles in local east-north-up metres about the origin (routes/places.py) */
  mesh: (m: import("./store").PlaceModel, lat: number, lon: number, alt?: number) =>
    call<MeshData>(`/api/mesh?${meshQuery(m, lat, lon, alt)}`),
  /** a person's own 3D file as a vehicle's model (backend/svcore/vehicle_model.py); `run`: the recording it may be beside */
  vehicleModel: (m: import("./store").PlaceModel, run?: string | null) => call<VehicleModel>(`/api/mesh/vehicle?${meshQuery(m, 0, 0)}${run ? `&run=${encodeURIComponent(run)}` : ""}`),
  vehicleGlb: async (m: import("./store").PlaceModel, run?: string | null) =>
    (await send(`/api/mesh/vehicle.glb?${meshQuery(m, 0, 0)}${run ? `&run=${encodeURIComponent(run)}` : ""}`, undefined, "GET")).arrayBuffer(),
  /** the kind and the 3D file chosen for the maps' objects (siteModels.ts): the automatic report draws the same */
  objectsDrawn: (objects: { run: string; lat: string; kind?: string; model?: import("./store").PlaceModel }[]) =>
    call<{ objects: number }>("/api/objects/drawn", { objects }, "PUT"),
  /** P1: the objects (and places) as one KML file for Google Earth */
  exportKml: (path: string, title: string, objects: object[], rate = 10, places: object[] = []) =>
    call<FlightExport>("/api/export/kml", { path, title, objects, rate, places }),
  /** E1: a part of a recording as a new file (svcore/subset.py); the path's extension is the format. */
  exportRecording: (body: { path: string; signals: { id: string; label: string; unit?: string }[]; t0?: number | null; t1?: number | null;
    where?: string; margin?: number; rate?: number | null; antialias?: boolean; fromZero?: boolean; source?: string }) =>
    call<{ path: string; rows: number }>("/api/export/recording", body),
  exportCsv: (path: string, signals: { id: string; label: string; scale: number; offset: number; tOffset?: number }[], t0: number | null, t1: number | null) =>
    call<{ path: string; rows: number }>("/api/export/csv", { path, signals, t0, t1 }),
  /** CP1: a plot / a tab for a Confluence page - the page saved (every sample), the HTML macro's lines, the static copy */
  clip: (body: Record<string, unknown>) => call<{ path: string; name: string; size: number; macro: string; static: string }>("/api/export/clip", body),
  /** CP4: Send to Confluence - the settings (never the token), a test, the send, the page in the browser */
  confluence: () => call<ConfluenceInfo>("/api/confluence"),
  confluenceSet: (body: { url?: string; user?: string; token?: string }) => call<ConfluenceInfo>("/api/confluence", body),
  confluenceTest: () => call<{ user: string }>("/api/confluence/test", {}),
  confluenceSend: (body: Record<string, unknown>) => call<{ page: string; url: string; added: boolean; updated: boolean; name: string; size: number; link?: boolean }>("/api/export/confluence", body),
  /** TB2: the whole written report to a Confluence page */
  confluenceSendReport: (body: Record<string, unknown>) => call<{ page: string; url: string; added: boolean; updated: boolean; name: string; size: number; link?: boolean }>("/api/export/confluence/report", body),
  /** CP7: the plot drawn again as a PNG at `scale` times the pixels, for the clipboard (Settings: Copied pictures) */
  imageBytes: async (plot: unknown, theme: string, scale: number, lang: string) =>
    (await send("/api/export/image-bytes", { plot, theme, scale, lang }, "POST")).blob(),
  /** CP5: a plot or tab dragged out of the window - what it is, for the link the system fetches at the drop */
  dragRegister: (body: Record<string, unknown>) => call<{ ok: boolean }>("/api/export/drag", body),
  confluenceOutline: (body: { page: string; title: string }) => call<{ page: string; shows: boolean; marker: string | null; headings: { level: number; text: string }[] }>("/api/confluence/outline", body),
  confluenceOpen: () => call<{ opened: boolean; url: string }>("/api/confluence/open", {}),
  /** CP3: the Signal Viewer user macro for Confluence (installed once by an administrator) */
  clipUserMacro: () => call<{ name: string; template: string }>("/api/export/clip/user-macro"),
  report: (body: Record<string, unknown>) => call<{ path: string; size: number }>("/api/report", body),
  /** a plot as PNG (scale 2: for a report, twice the pixels), SVG or an interactive HTML page */
  image: (path: string, format: "png" | "svg" | "html", theme: string, plot: unknown, scale = 1, lang = "en") =>
    call<{ path: string }>("/api/export/image", { path, format, theme, plot, scale, lang }),
  discrete: (sig: string) => call<{ discrete: boolean; detected?: boolean; levels?: number | null; readAs?: "state" | "value" | null }>(`/api/discrete?sig=${encodeURIComponent(sig)}`),
  /** 26.A5: the user's corrections (the workspace's whole map) -> the backend; the runs come back */
  readAs: (names: Record<string, "state" | "value">) => call<{ runs: RunInfo[] }>("/api/read_as", { names }),
  /** 26.A5: what "Automatic" takes an object's angles to be, and why */
  angleUnits: (roles: { yaw?: string | null; pitch?: string | null; roll?: string | null }) =>
    call<{ units: Record<string, { unit: "deg" | "rad"; why: "name" | "beyond" | "within" }> }>("/api/angle_units", roles),
  recent: () => call<{ items: RecentItem[] }>("/api/recent"),
  forgetRecent: (path: string) => call<{ items: RecentItem[] }>("/api/recent/forget", { path }),
  forgetImport: (path: string) => call<{ ok: boolean }>("/api/import/forget", { path }),
  templates: () => call<{ templates: Template[]; builtin: Template[] } & TemplateFolderInfo>("/api/templates"),
  // T11b: matching runs in the backend (svcore/templates.py) - the same code the batch reports use
  templateFits: (templates: Template[]) => call<{ fits: Record<string, number | null> }>("/api/templates/fit", { templates }),
  bindTemplate: (template: Template, all: Template[], prefer?: string | null) =>
    call<{ bind: Record<string, string>; slots: { id: string; names: number; counts: Record<string, number> }[] }>("/api/templates/bind", { template, all, prefer: prefer ?? null }),
  resolveTemplate: (template: Template, all: Template[], bind: Record<string, string>, chosen: number[] | null, extraTabs: TplTab[],
    made: Record<string, string> = {}) =>
    call<{ tabs: ResolvedTab[]; dropped: string[]; missing: string[] }>("/api/templates/resolve", { template, all, bind, chosen, extraTabs, made }),
  setTemplateFolder: (path: string | null) => call<TemplateFolderInfo & { copied: number }>("/api/templates/folder", { path }),
  saveTemplate: (template: Template, replace = true) => call<{ template: Template }>("/api/templates", { template, replace }),
  deleteTemplate: (id: string) => call<{ ok: boolean }>(`/api/templates/${encodeURIComponent(id)}`, undefined, "DELETE"),
  /** REV B1: the report library's own templates and parts to a file a colleague imports */
  exportReportLibrary: (path: string, reports: { name: string; text: string; at: number }[], parts: { name: string; text: string; at: number }[]) =>
    call<{ path: string; reports: number; parts: number }>("/api/report/library/export", { path, reports, parts }),
  importReportLibrary: (path: string) =>
    call<{ reports: { name: string; text: string; at: number }[]; parts: { name: string; text: string; at: number }[] }>("/api/report/library/import", { path }),
  importTemplates: (path: string) => call<{ templates: Template[]; newer?: NewerFile }>("/api/templates/import", { path, ids: [] }),
  exportTemplates: (ids: string[], path: string) => call<{ path: string }>("/api/templates/export", { path, ids }),
  revealTemplates: () => call<{ folder: string }>("/api/templates/reveal", {}),
  setTransforms: (signals: string[], transform: SignalTransform | null) =>
    call<{ previous: Record<string, SignalTransform | null>; runs: RunInfo[] }>("/api/transforms", { signals, transform }),
  setTransformSpecs: (specs: Record<string, SignalTransform | null>) =>
    call<{ previous: Record<string, SignalTransform | null>; runs: RunInfo[] }>("/api/transforms", { specs }),
  startJob: (kind: string, body: unknown, label: string) => call<JobInfo>("/api/jobs", { kind, body, label }),
  /** Where else does the stretch [a, b] of a signal look like this - in every open file (routes/analysis.py) */
  whereElse: (sig: string, a: number, b: number) => call<WhereElseAnswer>("/api/places", { sig, a, b }),
  whereElseUpside: (sig: string, a: number, b: number, shape: import("./store/model").KeptShape) =>
    call<{ counts: LikenessCounts }>("/api/places/upside", { sig, a, b, shape }),
  evalCondition: (text: string, opts: { exit?: string; minDur?: number; mergeGap?: number; runs?: string[]; shapes?: Record<string, import("./store/model").KeptShape> }) =>
    call<{ results: Record<string, import("./store").CondResult> }>("/api/conditions/eval", { text, exit: opts.exit ?? "", minDur: opts.minDur ?? 0, mergeGap: opts.mergeGap ?? 0, runs: opts.runs, shapes: opts.shapes ?? {} }),
  occTable: (runs: Record<string, [number, number][]>, names: string[]) =>
    call<{ rows: { rid: string; a: number; b: number; values: Record<string, { max: number | null; min: number | null; mean: number | null; tMax: number | null }> }[] }>("/api/occurrences/table", { runs, names }),
  occWindows: (items: { sig: string; intervals: [number, number][] }[], align: string, pad: number) =>
    call<{ items: { sig: string; grid: number[]; curves: (number | null)[][]; mean: (number | null)[]; cut: boolean }[] }>("/api/occurrences/windows", { items, align, pad }),
  occDiffer: (runs: Record<string, [number, number][]>, top = 25) =>
    call<{ items: { name: string; effect: number; meanIn: number; meanOut: number; up: boolean; files: string[] }[] }>("/api/occurrences/differ", { runs, top }),
  firstChange: (a: number, b: number, sigs: string[], runs: string[], refs: string[] = [], event: string | null = null, mr: FirstChangeCompare = {}) =>
    call<{ items: FirstChange[]; base: [number, number]; noRoom?: boolean; clusters?: ChangeCluster[]; event?: string | null; chain?: ChangeChain;
      weights?: Record<string, number>; skipped?: Record<string, number>; compared?: ComparedRecording | null }>("/api/firstchange", { a, b, sigs, runs, refs, event, ...mr }),
  /** Why did this signal jump here: about `signal` and no other (`at`: the moment pointed at). */
  jumpHere: (q: { signal: string; a: number; b: number; at?: number | null; sigs: string[]; runs: string[] }) => call<JumpHere>("/api/jumphere", q),
  jumpCurves: (q: { ids: string[]; at: number; others: number[]; a: number; b: number; px: number }) => call<SpreadCurves>("/api/jumphere/curves", q),
  /** The signal most unusual inside [a, b] and a condition like it (id null: none). */
  suggestCondition: (a: number, b: number, sigs: string[]) =>
    call<{ id: string | null; name?: string; text?: string; up?: boolean }>("/api/condition/suggest", { a, b, sigs }),
  lag: (a: string, b: string, t0: number, t1: number) => call<LagResult>("/api/lag", { a, b, t0, t1 }),
  /** IV5: where two runs parted (backend routes/divergence.py - its docstring is the contract). */
  divergence: (req: DivergenceRequest) => call<DivergenceResult>("/api/divergence", req),
  frf: (a: string, b: string, t0: number | null, t1: number | null) => call<FrfResult>("/api/frf", { a, b, t0, t1 }),
  /** M1: per open run, the measures' values and the name pattern's parameters (svcore/summary.py). */
  /** FL1: a folder of recordings before it is summarized - how many, the first, the measures.json kept with it */
  summaryFolder: (path: string) => call<{ folder: string; files: number; first: string | null;
    measures: { name: string; signal: string; op: string; where?: string; t?: number }[] | null; pattern: string | null }>(
    `/api/summary/folder?path=${encodeURIComponent(path)}`),
  runSummary: (measures: { name: string; signal: string; op: string; where?: string; t?: number }[], pattern: string) =>
    call<{ rows: Record<string, { params: Record<string, number | string>; values: Record<string, number | null> }> }>("/api/runs/summary", { measures, pattern }),
  runParams: (runs?: string[]) => call<{ params: Record<string, Record<string, number>> }>("/api/runs/params", { runs }),
  overview: (id: string, rows: string[] = []) =>
    call<RunOverview>(`/api/runs/${encodeURIComponent(id)}/overview${rows.length ? "?" + rows.map((r) => `rows=${encodeURIComponent(r)}`).join("&") : ""}`),
  checkTimeAxis: (id: string, column: string | null, spans?: [number, number | null][]) => call<TimeAxisCheck>(`/api/runs/${id}/time-axis/check`, { column, spans }),
  job: (id: string) => call<JobInfo>(`/api/jobs/${id}`),
  cancelJob: (id: string) => call<{ cancelled: boolean }>(`/api/jobs/${id}/cancel`, {}),
  saveImage: (path: string, dataUrl: string) => call<{ path: string }>("/api/save/image", { path, data: dataUrl }),
  saveText: (path: string, content: string, ext = ".csv", bom = true) => call<{ path: string }>("/api/save/text", { path, content, ext, bom }),
  saveSession: (path: string, state: unknown) => call<{ path: string }>("/api/session/save", { path, state }),
  loadSession: (path: string) => call<{ state: any; converted: boolean; newer?: NewerFile }>("/api/session/load", { path }),
  getAutosave: () => call<{ state: any; damaged?: string }>("/api/autosave"),
  errorSegments: (a: string, b: string, state: string | null, alignment: string, wrap?: 360 | "2pi") => call<{
    total: ErrStat; rows: (ErrStat & { t0: number; t1: number; value: number; label: string | null; occurrence: number })[] }>("/api/error-segments", { a, b, state, alignment, ...(wrap ? { wrap: String(wrap) } : {}) }),
  // TR20: Settings ▸ Reports - the signature's logo (a file in the settings folder) and what the reports carry
  reportBrand: () => call<{ on: boolean; org: string; author: string; footer: string; logo: string | null; user: string }>("/api/report/brand"),
  setReportLogo: (name: string, data: string) => call<{ logo: string }>("/api/report/brand/logo", { name, data }, "PUT"),
  clearReportLogo: () => call<{ logo: null }>("/api/report/brand/logo", undefined, "DELETE"),
  getSettings: () => call<{ settings: Record<string, unknown>; offlineForced?: boolean }>("/api/settings"),
  putSettings: (changes: Record<string, unknown>) => call<{ settings: Record<string, unknown> }>("/api/settings", { changes }, "PUT"),
  /** LM-1: is the map's background an online layer (only then the server fetches finer ground heights) */
  groundOnline: (on: boolean) => call<Answers["PUT /api/terrain/online"]>("/api/terrain/online", { on }, "PUT"),
  putAutosave: (state: unknown) => call<{ ok: boolean }>("/api/autosave", state),
  restore: (runs: unknown[]) => call<{ restored: RunInfo[]; missing: any[] }>("/api/session/restore", { runs }),
  // --- F1 / F2 / F3 (svcore/filestruct.py, windowstats.py, runinfo.py)
  runStructure: (id: string) => call<FileStructure>(`/api/runs/${encodeURIComponent(id)}/structure`),
  windowStats: (signals: string[], t0: number | null, t1: number | null) =>
    call<{ stats: Record<string, WindowStat> }>("/api/stats/window", { signals, t0, t1 }),
  runParameters: (id: string) => call<{ params: RunParam[] }>(`/api/runs/${encodeURIComponent(id)}/parameters`),
  compareParameters: (a: string, b: string) => call<ParamDiff>("/api/runs/parameters/compare", { a, b }),
  /** D14: the run-at-a-glance numbers (a profile's / pinned), by signal NAME over the whole run */
  glance: (id: string, items: GlanceItem[]) =>
    call<{ items: GlanceValue[] }>(`/api/runs/${encodeURIComponent(id)}/glance`, { items: items.map(({ name, stat }) => ({ name, stat })) }),
  /** F4: the live instruments - each name's value in force at t (never interpolated) and the object's attitude */
  instruments: (id: string, t: number, names: string[], object: InstrumentObject | null) =>
    call<{ t: number; items: InstrumentValue[]; object: InstrumentState | null }>(`/api/runs/${encodeURIComponent(id)}/instruments`,
      { t, items: names.map((name) => ({ name })), object }),
  // W3 (UP): updates (docs/dev/contracts_up_mr.md §1; backend app/routes/updates.py)
  updatesState: () => call<UpdatesState>("/api/updates/state"),
  updatesSettings: (s: { mode?: UpdatesMode; folder?: string; asked?: boolean }) => call<UpdatesState>("/api/updates/settings", s),
  updatesCheck: (manual = false) => call<{ offer: UpdateOffer | null; why: { folder: string; online: string } }>("/api/updates/check", { manual }),
  updatesFetch: (version: string) => call<JobInfo>("/api/updates/fetch", { version }),   // then api.job / api.cancelJob
  updatesApply: (version: string) => call<{ ok: boolean; closing: "window" | "server" | "none"; dryRun: boolean; manual?: UpdateManual | null }>("/api/updates/apply", { version }),
  updatesSkip: (version: string) => call<UpdatesState>("/api/updates/skip", { version }),
  updatesDismissMessage: () => call<{ ok: boolean }>("/api/updates/message/dismiss", {}),
  // UPl: Try again (a failed or pending update's kept file), a pending update's Cancel, Open folder
  updatesRetry: (version: string) => call<{ offer: UpdateOffer }>("/api/updates/retry", { version }),
  updatesPendingCancel: () => call<UpdatesState>("/api/updates/pending/cancel", {}),
  updatesReveal: (path: string) => call<{ folder: string }>("/api/updates/reveal", { path }),
  // UG: Help ▸ About - where the app is installed, where each user's settings are, the update's log
  updatesAbout: () => call<{ appDir: string; dataDir: string; updateLog: string }>("/api/updates/about"),
};

/** F1: one column of "The file" (a signal's samples, mean rate, unit, gaps). */
interface FileColumn { name: string; field: string; n: number; rate?: number; gaps?: number; unit?: string; state?: boolean; ownTime?: boolean }
/** F1: a group - a log's message type, an MCAP topic, a MAT / HDF5 struct, a table's column prefix ("" = the rest). */
export interface FileGroup { name: string; kind: "message" | "topic" | "struct" | "prefix" | "columns"; columns: FileColumn[];
  n?: number; rate?: number; gaps?: number; longestGap?: number; t0?: number; t1?: number }
export interface FileStructure { format: string; columns: number; timeVectors: number; groups: FileGroup[];
  timeBase: { column?: string; index?: boolean; clock?: "log" | "index"; start?: number; end?: number } }
/** F2: the visible window's statistics; mean weighted by time on uneven sampling (R48-I1, as the Runs matrix). */
interface WindowStat { n: number; min: number; max: number; mean: number; t0: number; t1: number }
/** F3: one parameter of a run and where it comes from. */
export interface RunParam { name: string; value: number | string; source: "log" | "file" | "side" | "constant" | "name";
  last?: number; changes?: [number, number][]; default?: number }
export interface ParamDiff { differ: { name: string; a: number | string; b: number | string; source: RunParam["source"];
  aLast?: number; bLast?: number; delta?: number }[]; onlyA: RunParam[]; onlyB: RunParam[]; same: number }
/** D14: one at-a-glance number of a run. sig null: the file has no such signal (say so, do not hide it);
 *  value null: no finite sample, or a state. In the signal's own unit; t = where it is reached (shown time). */
export interface GlanceValue { name: string; stat: GlanceStat; sig: string | null; value: number | null; t: number | null; unit: string | null }
/** F4: a tile's reading. sig null: the file has no such signal; value null: no sample at or before t; text: a
 *  state's label; at: the sample's time (shown time), age = t - at (how long since the source sent it); step: the
 *  signal's typical interval there (what "late" means for it); a state's age is how long it has held, not lateness. */
export interface InstrumentValue { name: string; sig: string | null; unit: string | null; value: number | null; text: string | null; at: number | null; age: number | null;
  state: boolean; step: number | null }
/** F4: the signals of the object the map would draw (objectDetect's picks); angleUnit as the object sets it. */
export type InstrumentObject = Partial<Record<"roll" | "pitch" | "yaw" | "qw" | "qx" | "qy" | "qz" | "lat" | "lon" | "alt", string>> & { angleUnit?: "deg" | "rad" };
/** F4: its attitude in degrees, heading 0-360, altitude as stored, ground speed m/s (from positions); age as above. */
export interface InstrumentState { roll: number | null; pitch: number | null; yaw: number | null; alt: number | null; gs: number | null; age: number | null }

export type LogLevel = "info" | "warning" | "error";
export interface LogEvent { t: number; kind: "msg" | "mode" | "event" | "error"; text: string; level: LogLevel }
export interface LogParam { name: string; value: number; first: number; default: number | null; changes: [number, number][] }
export interface LogInfo {
  vehicle: string | null; firmware: string | null; hasDefaults: boolean; timeOffset: number;
  params: LogParam[]; events: LogEvent[];
  /** 1.21: what the log says about the hardware (ArduPilot) - backend svcore/hardware.py */
  hardware?: { sections: { name: string; rows: [string, string][] }[] };
}

export interface HealthFinding {
  code: string; level: "ok" | "warning" | "error"; vals: Record<string, any>; t: number | null;
  spans: [number, number][]; signals: string[];
  /** a warning about what the one list of findings does not call unusual: worth knowing, no more */
  calm?: boolean;
  /** ... and a detail of a finding above: counted there */
  said?: boolean;
  /** RC4: a profile's result ("rule") as the check gave it - to say its sentence in the page's language */
  req?: { status: string; message?: string; violations?: number; first?: number; worst?: number; worstT?: number };
}
/** CC12: the profiles that looked at the file - the flight log's, "any data", the user's (an unreadable one: its error) */
export interface HealthProfile { id: "flightlog" | "any" | "user"; name?: string; error?: string }
/** REV-S2: a condition as kept in My conditions or a conditions file (no id, no colour: by name) */
export interface SavedCondition { name: string; text: string; exit?: string; minDur?: number; mergeGap?: number; shapes?: Record<string, import("./store/model").KeptShape> }
/** x: its size against the marked one */
export interface FoundPlace { rid: string; sig: string; a: number; b: number; r: number; x?: number; self: boolean }
/** Per file, how many places at each hundredth of likeness from the loosest - of all of them, however long the list. */
export type LikenessCounts = Record<string, number[]>;
/** `code`: there is nothing to look for (state, made, flat, short, gaps); else the places, the marked one first (the most
 *  alike of them); `missed`: time of a file that could not be looked at */
export interface WhereElseAnswer { code?: string; shape?: import("./store/model").KeptShape; places?: FoundPlace[]; counts?: LikenessCounts;
  missed?: { rid: string; s: number }[]; skipped?: { rid: string; code: string }[] }
/** OR-N4 / OR-N5 / OR-N3: a recording against the last one of its kind, the rows of its kind, when each finding began */
export interface RunHistory {
  kept: boolean; good?: boolean; goodRuns?: number; goodNeeded?: number;
  previous: { name: string; path: string; mtime: number | null; seen: number | null; exists: boolean } | null;
  changes: { signal: string; delta: number; prev: number; cur: number }[];
  newFindings: string[];
  rows: { name: string; path: string; mtime: number | null; /** how many things stood out (absent: checked before they were counted) */ found?: number | null; errors: number | null; warnings: number | null; good: boolean }[];
  began: { finding: string; since: string; sincePath: string; runs: number }[];
}
/** OR-N2: `setAside` - findings the names file says are not a problem (here: this recording; always: these signals) */
export interface HealthReport { findings: HealthFinding[]; errors: number; warnings: number; profiles?: HealthProfile[];
  setAside?: (HealthFinding & { aside: "here" | "always" })[] }
/** 1.50: the thresholds the automatic checks judge a file by (svcore/thresholds.py): the defaults, the user's Settings
 *  over them, the recording's thresholds file over both */
export interface ThresholdsInfo {
  file: string | null; error: string | null; note: string; unknown: string[]; own: boolean; canKeep: boolean; wouldWrite: string | null;
  changed: Record<string, { value: number; default: number; from: "settings" | "file" }>;
  thresholds: Record<string, number>; defaults: Record<string, number>; fileThresholds: Record<string, number> | null;
  /** REV B3: the kind of vehicle judged by (the file's, else Settings'); the file's own when it names one */
  vehicle?: string; fileVehicle?: string | null;
}
/** RV2: the checks file kept with a recording, run on it (the CLI's verdict); file null = none beside it */
export interface ChecksFileResult { name: string; status: "pass" | "fail" | "error" | "skipped" | "waived"; lo?: number | null; hi?: number | null;
  window?: string; violations?: number; first?: number; worstT?: number; message?: string;
  /** CC11: a requirement of another kind (settle, overshoot, rise, sserror, rate, track, order) - its measured value */
  kind?: string; value?: number | null; limit?: number;
  /** what was measured and what was asked, in a few words of the app's language ("": the file's name for it says it all) */
  said?: string }
/** The files beside a recording that it is judged by (backend/app/beside.py); no `stem`: it has no file of its own */
export type BesideKind = "checks" | "site" | "model";
export type BesideFiles = Record<BesideKind, { file: string | null; error?: string }> & { stem?: string };
export interface BesidePut { file?: string; files?: string[]; exists?: string; saved?: number; kept?: number; left?: number; filled?: number; used?: string[]; places?: import("./store").Place[]; run?: RunInfo }
/** A mark's parts, in the check's own values (backend app/on_the_line.py says what each is) */
export type AnswerPart =
  | { type: "level"; y: number; spans: [number, number][]; text: string }
  | { type: "over"; y: number; side: number; spans: [number, number][] }
  | { type: "corridor"; abs: number; pct: number; tol: number; lo: number; hi: number; a: number; b: number; text: string }
  | { type: "apart"; spans: [number, number][] }
  | { type: "peak"; t: number; y: number; from: number; text: string }
  | { type: "band"; lo: number; hi: number; a: number; b: number; text: string }
  | { type: "span"; a: number; b: number; tick: number; text: string; tickText: string };
/** A checks file's results as they are drawn on their signals, what was not met first: at most two marks each (`checks`: their places in `results`) */
export interface AnswerPage { keys: string[]; checks: number[]; met: boolean; signal: string; ref: string | null; scale: number; offset: number; /** the one it was judged in, where it is not the signal's own */ unit?: string | null; view: [number, number];
  head: string; sub: string; marks: { key: string; kind: string; ok: boolean; parts: AnswerPart[] }[] }
export interface ChecksFile { file: string | null; error?: string; results: ChecksFileResult[]; answers?: AnswerPage[] }
/** T25: the error A − B over some time. */
interface ErrStat { n: number; rms?: number; mean?: number; maxAbs?: number; tMaxAbs?: number }
/** A1: how a spectrum's samples were put on an even time grid (gaps and NaN are bridged in time). */
export interface SpectrumGrid { resampled?: boolean; fs?: number | null; gaps?: number; gapTime?: number; error?: string; bursts?: number }

export interface SpecData {
  nf: number; nt: number; f0: number; f1: number; t0: number; t1: number; img: string;
  dbLo: number; dbHi: number; fs: number; nfft: number; df: number; dt: number;
  sigT0?: number; sigT1?: number;     // F24: the signal's own first / last time
}

/** ArduPilot's gyro filters from the log's parameters (backend svcore/filters.py) */
export interface FilterSetup {
  notches: { name: string; instance: number; mode: string; base: number[]; baseFrom: "log" | "parameter"; harmonics: number[];
    lines: number[]; ratio: number; att: number; composite: number }[];
  lpf: number | null;
}

/** 1.21: a control loop's step response (backend svcore/stepresp.py) */
export interface StepSeries {
  pair: [string, string]; error?: string; rate?: number; t?: Float64Array; step?: Float32Array; windows?: number; fs?: number;
  rise?: number; overshoot?: number; settle?: number | null; final?: number;
}

export interface SyncCandidate {
  method: "boot" | "events" | "signal" | "feature"; delta: number; error?: string; found?: [boolean, boolean]; kind?: string;
  at?: [number, number]; sameNames?: boolean; offset: number; current: number; quality: "high" | "medium" | "low";
  agrees?: boolean; spread?: number; pairs?: number; overlap?: number; reboots?: number; matched?: number; examples?: string[];
  corr?: number; pair?: [string, string]; scale?: number;
  /** NC2-D: two different quantities - alike in shape, valid only if both move together; oneThing: found by unit, reads the same */
  shape?: boolean; oneThing?: boolean;
  /** boot / events: how well a pair of one quantity changes together at this offset, and which pair */
  confirm?: number; confirmPair?: [string, string];
  /** why the candidate was lowered to "low": different vehicle types, or the pair does not move together */
  unconfirmed?: "vehicle" | "signal";
  check?: { pair: [string, string] | null; scale: number; refMode: string | null; otherMode: string | null };
}

/** M1: the step-response numbers (svcore/stepinfo.py); times from the step, values in the signal's units */
export type StepInfo = {
  stepAt: number; stepSource: "given" | "command" | "detected"; command: string | null;
  initial: number; final: number; finalSource: "target" | "end"; step: number;
  overshootPct: number | null; peak: number; peakTime: number; riseTime: number | null; settlingTime: number | null;
  bandPct: number; ssError: number | null; end: number;
};

/** RL-I: the lab folder this machine reads before the user's own (templates and default settings), for Settings */
export interface LabInfo { folder: string | null; exists: boolean; fromEnv: boolean; templates: number; settings: string[]; folders?: string[] }
export const labInfo = () => call<LabInfo>("/api/lab");

// W6 (MR7): What changed? - the recording looked at, and another one compared beside it (its own column)
export type CompareAlign = "start" | "aligned" | "state";

/** IV5: Where did the runs part - the request and the answer of /api/divergence (routes/divergence.py's docstring).
 *  Times are run B's as shown unless named otherwise; `by`, `regime` and `thresholdFrom` are open words (a new rule
 *  may add one): the screen names them through i18n with a fallback. */
export type PartedAlign = "start" | "aligned" | "state" | "auto" | "shift";
export type PartedRange = "whole" | "span" | "event";
export interface DivergenceRequest {
  runsA: string[]; runsB: string[]; align?: PartedAlign; state?: string | null; stateAt?: number | null; alignSignal?: string | null;
  /** IV10: align "shift" - A's time = B's time + shiftBy (s) */
  shiftBy?: number | null;
  range?: PartedRange; t0?: number | null; t1?: number | null; event?: number | null; signals?: string[];
  k?: number; floor?: number; persist?: number; cols?: number; spark?: number;
  /** IV9: the run that is fine - the account says what the other one did that it never did */
  reference?: "A" | "B";
}
export interface PartedAt { t?: number; d: number; ratio: number; threshold?: number }
export interface PartedSignal {
  name: string; idA: string; idB: string; t?: number; tA?: number; up?: boolean; tUncertainty?: number;
  by?: string; regime?: string; thresholdFrom?: string; stay?: number; threshold?: number; noise?: number; range?: number;
  rate?: number; group?: number; /** WCH-1: known only to a window wide enough to hold others that are in order */ vague?: boolean; follows?: { name: string; lag: number | null; r: number } | null;
  peak?: PartedAt; atEnd?: PartedAt; atEvent?: PartedAt | null; heat?: (number | null)[];
  sparkA?: { t: number[]; y: (number | null)[] }; sparkB?: { t: number[]; y: (number | null)[] };
  /** IV9: the threshold crossed at the parting; a consequence of the singular angles; after the cascade; a signal the
   *  server made (the angle between the runs' attitudes: no ids, `of` its components) */
  thresholdAt?: number; artefact?: string; afterCascade?: boolean; drift?: "walk"; unrelated?: boolean;
  /** the runs were copies of each other until t; beyond the threshold for 1 - 2 samples (no parting) */
  copy?: boolean; fromStart?: boolean;
  /** how far out, in times the noise it was found against ("digits": noise-free, times its last written digit); the
   *  samples in common when too few to know the noise; a slow noise not told from a slow difference */
  times?: number | null; timesOf?: "noise" | "digits"; few?: number; wanders?: boolean; onlyNoise?: boolean;
  short?: { count: number; t: number; samples: number }; pseudo?: string; of?: string[];
}
/** IV9: one line of the story of a divergence (backend svcore/divergence_story.py; `kind` is an open word - a kind
 *  added later is said by its name). The fields each kind carries are in that module's docstring. */
export interface PartedEvent { t: number; kind: string; signals: string[]; brief?: boolean; run?: "A" | "B"; tUncertainty?: number;
  [field: string]: unknown }
/** Which signal parted first - one answer (backend svcore/parted_answer.py), and its sentence: the one the report and the
 *  command line print too. Those that cannot be ordered are named together. */
export interface PartedAnswer { kind: "first" | "shift" | "already" | "none"; text: { en: string; he: string }; signals?: string[]; t0?: number; t1?: number }
export interface DivergenceResult {
  answer: PartedAnswer;
  runsA: string[]; runsB: string[]; align: PartedAlign; shift: number; alignSignal?: string; state?: { name: string; value: number; text?: string };
  range: { kind: PartedRange; t0: number; t1: number; event: number | null; eventA: number | null };
  cols: number; settings: { k: number; floor: number; persist: number };
  ranked: PartedSignal[]; already: PartedSignal[]; same: PartedSignal[];
  skipped: { name: string; skip: string; a?: number | string | null; b?: number | string | null }[];
  nodata: string[]; groups: { t0: number; t1: number; names: string[]; vague?: boolean }[];
  heatScale: { log: boolean; lo: number; hi: number; cap: number };
  chain: { nodes: string[]; edges: { a: string; b: string; lag: number | null; r: number }[] } | null;
  onlyA: string[]; onlyB: string[];
  /** U3: the pairs whose names differ only by a unit written in the name or a separator - `name` read as `a` in A, `b`
   *  in B (absent when none, or on an older server) */
  pairedAs?: { name: string; a: string; b: string }[];
  /** names that match but whose units differ - not compared (also in onlyA / onlyB); absent when none */
  unitsDiffer?: { a: string; b: string }[];
  /** M2: constants that differ as any two recordings' dates do (a date, a GPS week) - not inputs; absent when none */
  stampsDiffer?: { name: string; a: unknown; b: unknown }[];
  /** finding 22: the two share few signal names (under half of the smaller side's, the Join question's test) */
  fewShared?: { common: number; a: number; b: number };
  /** the constants that differ between the runs, every common name's (whatever `signals` asked) - absent on an older
   *  server: read `skipped` (constantDiffers) instead (parted.ts inputsOf) */
  inputs?: { name: string; a: unknown; b: unknown }[];
  /** IV9: the reference run, where to look first, the story (every line in time order, each brief or not), and how
   *  many partings after the cascade have no line of their own */
  reference?: "A" | "B";
  lookFirst?: { parted?: PartedEvent | null; event?: PartedEvent | null; shift?: PartedEvent };
  story?: PartedEvent[];
  storyLeft?: number;
  /** IV10: the runs differ by a shift in time - found by itself, never applied (the backend's `timeShift`:
   *  routes/divergence.py); absent when nothing parted or no shift explains partings */
  timeShift?: TimeShift;
}
export interface TimeShift {
  /** the lining up (s, as `shift`) - asked again with align "shift", shiftBy this */
  shift: number;
  /** s: how much later B is than A as lined up now */
  later: number; uncertainty: number; signals: string[];
  explains: "all" | "some" | "none"; partedWith: number; partedWithout: number; cameTogether?: string[];
  first?: { name: string; t: number; tUncertainty?: number }; checked?: number;
  groups?: { later: number; uncertainty: number; signals: string[]; shifted: boolean }[];
  drift?: { start: number; end: number; t0: number; t1: number; rate: number; signals: string[] };
}
export interface FirstChangeCompare { recording?: string[]; compare?: string[]; align?: CompareAlign; state?: string | null }
export interface ComparedChange extends ChangeHow { id?: string; status: "changed" | "same" | "unsure" | "nodata" | "missing"; t?: number; rel?: number; up?: boolean;
  strength?: number; stay?: number; skip?: string }
export interface ComparedRecording { runs: string[]; align: CompareAlign; shift: number | null; why?: "nostate" | "nostart";
  state?: { name: string; value: number | null; text: string | null }; items: Record<string, ComparedChange> }
// W3 (UP): updates (docs/dev/contracts_up_mr.md §1)
export type InstallKind = "windows-x64-installer" | "windows-x64-portable" | "linux-x64-portable" | "macos-arm64-portable"
  | "windows-x64-onefile" | "pip" | "source" | "unknown";
export type UpdatesMode = "folder" | "folder+online" | "off";
export interface UpdateOffer { version: string; source: "folder" | "online"; file: string; size: number | null;
  required: boolean; notes: string | null; pipCommand: string | null; skipped: boolean;
  /** UPp / UPl: the app's folder is not writable for this user - the installer then asks Windows for an administrator's
   *  approval at Update now, a portable copy fetches the file for a manual install (the notice says which beforehand);
   *  `adminPath` (kept for older pages) is the folder's copy or the release page */
  needsAdmin?: boolean; adminPath?: string | null;
  /** SEC2: the offer's latest.json carries a valid release signature (only such offers exist in a copy with a key) */
  signed?: boolean }
/** UPl: apply for a copy the app cannot replace itself - the fetched local file the notice names (Copy, Open folder) */
export interface UpdateManual { path: string; folder: string }
export interface UpdateMessage { ok: boolean; version: string; from: string; kind: InstallKind; message: string; log: string | null; at: number;
  /** UPl: the folder was in use - the update waits for the next start (calm, not a failure) */
  pending?: boolean;
  /** UPl: a file to run by hand (the Setup, after Windows' approval was declined) */
  path?: string | null;
  /** UPl: a failed update whose package is still kept - the notice offers Try again */
  canRetry?: boolean }
/** UPl: an update that waits for its folder to be free (installed at the next start; `waiting` false after maxTries) */
export interface UpdatePending { version: string; tries: number; maxTries: number; waiting: boolean; error: string; at: number | null }
export interface UpdatesState { kind: InstallKind; version: string; settings: { mode: UpdatesMode; folder: string };
  asked: boolean; suggestedFolder: string | null; onlineAllowed: boolean; onlineReason: "" | "offlineForced" | "offlineOnly";
  noUpdates: boolean; noUpdatesReason: "" | "env" | "source" | "unknown"; offer: UpdateOffer | null; skipped: string | null;
  message: UpdateMessage | null;
  /** manager's addition (2026-12-16): the last real scan (epoch s), and why the folder gave nothing - shown in Settings only */
  lastCheck?: number | null; nextCheck?: number | null; failures?: number; failuresWeekly?: number; folderProblem?: "missing" | "unreachable" | "empty" | "unusable" | "mismatch" | "unsigned" | "badsig" | "incomplete" | string | null;
  /** SEC2: "required" - this copy carries a release key and installs only signed releases; "none" - checksum only */
  signature?: "required" | "none";
  /** UPp: an update's helper started this version moments ago and its message comes in a few seconds */
  updating?: boolean;
  pending?: UpdatePending | null }
