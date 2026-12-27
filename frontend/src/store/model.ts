/* ----------------------------------------------------------------------------
   Workspace = everything the user arranges (tabs, plots, signal styling).
   Every change goes through `commit`, which records it for Undo / Redo.
   Signals are referenced by stable ids "<runId>/<name>", never by index.
---------------------------------------------------------------------------- */

export interface PlotSignal { sig: string; color: string; width: number; scale: number; offset: number; label?: string; state?: boolean; tOffset?: number;
  /** T47: on the plot's second value axis (right); absent = the left axis */
  axis?: "right";
  /** T13: pass / fail limits on the plotted value (null / absent = no limit on that side) */
  limits?: { lo?: number | null; hi?: number | null };
  /** U4: dashed (true) or solid (false) by hand; absent = automatic (a setpoint beside its measured
   *  value is dashed and faded - desired.ts) */
  dash?: boolean;
  /** N3: the line's style by hand - wins over `dash`, which wins over automatic (desired.ts) */
  lineStyle?: LineStyle;
  /** MR1: the colour was chosen (by hand, or by a feature that gives it a meaning) - the colour rule keeps it.
   *  Absent in old sessions: W4 treats a colour that no automatic palette gives as chosen. */
  colorSet?: boolean;
  /** MR2: the style the colour rule gave (several recordings in one plot); `lineStyle` / `dash` by hand win */
  autoStyle?: LineStyle }  // state: drawn as state markers only (no line)
export type LineStyle = "solid" | "dash" | "dot" | "dashdot" | "longdash";
export const LINE_STYLES: LineStyle[] = ["solid", "dash", "dot", "dashdot", "longdash"];
export type PlotMode = "time" | "xy" | "fft" | "geo" | "spec" | "3d" | "env" | "xyz" | "video" | "occ" | "step" | "hist" | "contour" | "att";   // N11 att: the objects' attitudes in one place   // TB3 hist: a histogram of each signal; TB4 contour: filled contours of the first three (X, Y, Z)   // step: 1.21 step response (PID Review)   // occ: a condition's stretches together (investigation step 3)   // env: Monte-Carlo envelope (T14); xyz: plain 3D (T17c); video: T15
export interface Plot {
  id: string; title: string; signals: PlotSignal[];
  /** LY4 (owner, 2026-12-16): the plot spans this many rows / columns from its own cell (its cell is the top-left one;
   *  the cells it covers hold empty plots, not drawn). Optional, default 1 - older sessions and templates have none.
   *  A span shows only while every cell it covers is empty (store/selectors.ts gridCells): never hides a plot. */
  rowSpan?: number; colSpan?: number;
  mode?: PlotMode;                 // default "time"
  /** occ: whose stretches (a condition id), lined up at their start / end / peak, with this share of
   *  the longest one shown before and after */
  occ?: { cond: string; align: "start" | "end" | "peak"; pad: number };
  xSignal?: string | null;         // X-Y: signal on the horizontal axis (geo: longitude; the plot's signals are latitudes)
  xyAlign?: "linear" | "nearest";
  fftWindow?: "hanning" | "hamming" | "blackman" | "none";
  fftLog?: boolean;
  fftFilters?: boolean;            // 1.21: ArduPilot's gyro filters on the spectrum (notch lines, after-filter estimate)
  /** ANC C5: this spectrum plot shows the frequency response from signal `a` to the plot's signal (one part of it),
   *  over [t0, t1] (absent: the time they share), on a log frequency axis */
  frf?: { a: string; part: "gain" | "phase" | "coh"; t0?: number | null; t1?: number | null };
  fftMethod?: "fft" | "welch";            // welch: averaged power spectral density (T16); absent = fft
  /** T16b: marks at 1x / 2x / 3x the mean rotation rate of this signal (and the blade-pass
   *  frequency with blades) over the spectrum's window; absent = no marks. */
  fftOrders?: { sig: string; unit: "rpm" | "hz"; blades?: number };
  histBins?: number;               // TB3: the histogram's bins (absent: chosen from the data)
  histNorm?: "pct";                // TB3: bars in % of each signal's samples (absent: counts)
  contourLevels?: number;          // TB4: the filled contours' bands (absent: 10)
  specN?: number;                  // spectrogram window (samples)
  specFmax?: number | null;        // spectrogram: highest frequency shown (null: all)
  caption?: string;                // shown under the plot in reports
  excludeFromReport?: boolean;
  xlim?: [number, number] | null;  // manual axis limits (V-07)
  ylim?: [number, number] | null;
  objects?: MapObject[];           // map: things that move (an aircraft, a ship...) - drawn at the timeline's time
  followObject?: string | null;    // map / 3D: keep this object in the middle (3D: the camera centred on it - it orbits and zooms towards it)
  primaryObject?: string | null;   // 3D: the object whose data the box shows and the relations start from (default: the first)
  alone?: boolean;                 // the compared object taken off (*None*), where one would be chosen by itself
  relView?: "list";                // the relation box as its list of numbers (absent: the two objects side by side)
  relatedObjects?: string[];       // 3D: up to two more objects - a line to each, with distance, in the box: their distance, height difference, bearing
  /** N6: how the 3D camera follows the followed object - on it (absent: it orbits and zooms towards it,
   *  as before), "chase" (behind and above it, along its heading) or "lookat" (from it towards the
   *  first related object) */
  camera?: "chase" | "lookat" | "top" | "free" | "cockpit";   // P4: "top" = From above, "free" = General (absent on a 2D-era map: "top"); P9: "cockpit"
  /** N6: *Track up* - the heading of the object the camera is on (else the reference's) points up; absent: as turned by hand */
  mapUp?: "track";
  /** MT1 (owner, 2026-12-08): the objects' trail on this map / 3D view, always ending where each object is at the
   *  time - absent: as the timeline's Playback (as before); 0: the whole way up to the time; N > 0: the last N s */
  tail?: number;
  /** MT1: with a trail of its own (`tail` set), the rest of the track drawn faint behind it (absent: not drawn) */
  tailGhost?: boolean;
  /** N11 (the attitude view): the camera's azimuth / elevation (degrees; absent: a 3/4 view from behind) and whether the
   *  reference's heading is turned to 0 (only the differences of heading shown) */
  attAz?: number; attEl?: number; attRelative?: boolean;
  /** N7: lines on the map between objects, with the range - the primary and the secondary (absent), the
   *  primary to every object, or none */
  relLines?: "all" | "off";
  /** N7: the relation box on the map folded (absent: open) */
  relFolded?: boolean;
  relHidden?: boolean;             // 1.26: the relation box hidden (its Relation button in the map's / 3D view's bar brings it back)
  showProfile?: boolean;           // F5: the height profile under the map (the primary object's height and the ground)
  flightData?: boolean;            // 3D: the data box opened on the flight's numbers (FD-1; absent: closed)
  showReadout?: boolean;           // 3D: the box with the primary object's current values (default shown)
  ownTime?: number | null;         // 3D: a time of its own (not the timeline's) - null / absent: the shared time
  /** T15 video mode: a local video file played with the timeline. data time = video time + offset (s). */
  video?: { path: string; offset: number };
  showEvents?: boolean | "dots";            // 3D: a log's events, or any recording's changes of mode, as marks on the tracks (absent: a log's and a run's check's shown; true: any recording's modes too)
  /** U3: the tab's lanes drawn in this plot too, although the tab shows them once above its plots
   *  (absent / false: not here - the band above has them) */
  ownBand?: boolean;
  xyzEqual?: boolean;              // XYZ (plain 3D, T17c): the same scale on all three axes (default true - right for positions)
  xyzFlipZ?: boolean;              // XYZ: Z drawn pointing down (NED "down", depth)
  /** the lines in their recordings' colours, a style by name, also when no signal is there from two of them */
  byRecording?: boolean;
  /** where the signal names (and their values) are: auto (above while they fit in two rows, else a
   *  column beside the plot), above, beside, hidden. Absent = auto. */
  legend?: "auto" | "top" | "side" | "off";
  legendW?: number;                // the side column's width, px (absent: 240)
  /** P7: the relation box compares the reference with this place (a place id) instead of an object;
   *  absent = the compared object, as before */
  relPlace?: string;
  /** P9: the flight display of the object the camera is on - shown (true) / hidden (false); absent = by the
   *  camera (shown in Chase and Cockpit) */
  display?: boolean;
  /** WA-7: the track of the map's reference read in space - a curtain from it down to the ground, the vehicle's attitude
   *  drawn along it, and the names of the modes where they changed (a run's check; absent: not drawn) */
  /** "grid": the place is not known - drawn on a plain ground in metres, on no map (components/mapGrid.ts) */
  ground?: "grid";
  relief?: boolean;
  /** the map's Tools: a curtain from the reference's track to the ground (absent: on only seen from the side), and its recorded
   *  attitude along the way as outlines (absent: off) */
  curtain?: boolean; attitudeTrack?: boolean;
  /** the vehicles' surfaces, rotors and wheels stand still (absent: turned by the recording, where its names say so) */
  partsStill?: boolean;
  /** the map's Tools: the objects' names (absent: as Settings) and the ring around the chosen object (absent: drawn); `clean`: a
   *  picture for others - no names, rings, events, distances or boxes over the map */
  showNames?: boolean; showRings?: false; clean?: true;
  /** what the plot's title means and what was found, said when the title is pointed at (a check's plots) */
  hint?: string;
  /** P9: the error surface between the pair when they are one vehicle - false hides it; absent = shown */
  errorSurface?: boolean;
}
export type ObjectKind = "aircraft" | "missile" | "ship" | "uav" | "drone" | "vehicle" | "target";
/** Something that moves on the map: where it is (and how it points) comes from signals - which may
 *  be in different files - read at the timeline's time. */
export interface MapObject {
  id: string; name: string; kind: ObjectKind; color: string;
  lat: string; lon: string;                    // signal ids
  alt?: string | null; yaw?: string | null; pitch?: string | null; roll?: string | null;
  qw?: string | null; qx?: string | null; qy?: string | null; qz?: string | null;   // or the attitude as a quaternion (w, x, y, z)
  angleUnit?: "auto" | "deg" | "rad";
  altRef?: "msl" | "home" | "agl";
  vecN?: string | null; vecE?: string | null;   // F6: two signals (north, east) drawn as arrows along the track             // the altitude signal: above sea level (default), above the take-off point, above the ground
  size?: number;                               // icon size, px (default 26)
  trail?: boolean;                             // draw its track (default true)
  /** the track's colour (owner, 2026-11-03): the object's own (default), by a state signal (the
   *  flight mode: a colour per value, with a key) or by a value (altitude, speed: a colour scale) */
  trackColor?: "object" | "state" | "value";
  colorSig?: string | null;                    // the signal of "state" / "value"
  /** N5: the kind of source it was found as (truth / navigation / receiver / other) - sets its default
   *  look and, in N7, the default primary / secondary; absent = unknown (objects made before) */
  cls?: "truth" | "navigation" | "receiver" | "other";
  /** N5: how its track is drawn - a line (default), dashed (a navigation solution) or points (a receiver) */
  track?: "line" | "dash" | "points";
  /** N5 (owner's decision 3): where its attitude comes from - its own signals (default: absent = as
   *  before), its motion (course over ground, flight-path angle, roll unknown), or another object's */
  attitudeSource?: "own" | "motion" | { object: string };
  /** N5: below this ground speed (m/s) a heading from motion holds its last value (default 1) */
  minSpeed?: number;
  /** N7: its velocity north / east / down (m/s), found by its names - compared between objects */
  vel?: [string, string, string | null] | null;
  /** N10 (owner, 2026-12-08): not a track but a point aimed at - target, impact, waypoint, command: drawn as the points
   *  it held (faint, numbered) and the one in force at the time (its mark, its name, a line from `aimFrom` or the
   *  primary with the distance); absent = an object as before */
  aim?: "target" | "impact" | "waypoint" | "command";
  /** its kind was chosen by a person: an "aircraft" too (absent: "aircraft" is nobody's choice, the names may say another) */
  kindSet?: boolean;
  /** a person's own 3D file drawn instead of the kind's model (backend/svcore/vehicle_model.py): `heading` is the turn that
   *  brings the file's front to the north, as a placed model's; the file gone, the kind is drawn */
  model?: Pick<PlaceModel, "file" | "heading" | "scale" | "up">;
  /** N10: the object a point is aimed from (its line and distance); absent = the map's primary */
  aimFrom?: string;
  /** P6 (1.26): hidden on the map - not drawn, not in Fit, its chip greyed and struck through; absent = shown */
  hidden?: boolean;
}
export interface Tab {
  id: string; name: string; rows: number; cols: number; plots: Plot[]; active: number; linkX: boolean;
  linkY?: boolean;                 // shared value axis across the tab's time plots
  sharedStates?: string[];         // state signals drawn as a lane at the bottom of EVERY time plot of the tab
  rowSizes?: number[]; colSizes?: number[];   // relative sizes (drag the gaps between plots)
  /** review 2026-11-25: a tab with a role - "similarity": the one Compare's row clicks show their signal in (optional) */
  kind?: "similarity";
  /** WA-6: the step of a run's check this tab shows (found.ts endToEnd): its answer stands over the plots */
  check?: CheckStep;
  /** the line over the tab (RunAnswerBar): taken off or asked for here, whatever Settings says; absent = as Settings says */
  runLine?: "hidden" | "shown";
  /** GEN 8: a step of a run's check opens with the plots that prove its answer: only the first `fold` are drawn until the others are
   *  asked for (one press; the plots are all in the tab). Absent: every plot */
  fold?: number;
}
/** "look": any recording as it opened - the line over it is what stands out in it (WA-8); the others: a run's check */
export type CheckStep = "look" | "map" | "navigation" | "sensors" | "guidance" | "control" | "actuators" | "mixer" | "sixdof";
export interface ReportMeta { title: string; intro: string; summary: string; lang: "en" | "he"; theme: "light" | "dark"; scope: "tab" | "all"; investigation?: boolean;
  /** 26.U4: Compare's verdict (made by "Report…" in Compare) and whether the report includes it (default yes) */
  verdict?: ReportVerdict; includeVerdict?: boolean;
  /** RE1: the report as the user wrote it (Markdown with [[plots]] and {{values}}, reportDoc.ts); absent = the
   *  document made from the fields above, as the Report panel made it before 1.31 */
  doc?: ReportDoc;
  /** RE2: pictures pasted or dropped into the report, kept in the session (downscaled), written ![name](asset:<id>) */
  assets?: Record<string, ReportAsset>;
  /** TR20: this report's own signature (a team's template carries it): over the user's from Settings ▸ Reports */
  brand?: ReportBrand }
/** about (WA-4): the recordings the report was written about, by path and name - its parts read these and no other file
 *  that is opened later. Absent (a report from before): every open recording.
 *  own: the heading the app wrote for a sweep, not the user - it follows what is counted there; typed over, it is the user's (absent)
 *  made: the ready report this text is, while nobody has written in it (`key`: of the text) - it can be written again for other
 *  recordings, or when one of its own is closed */
export interface ReportDoc { v: 1; text: string; about?: { path: string; name: string }[]; own?: string; made?: { id: string; key: string } }
/** TR20: a report's signature - the organisation, the author, a footer line, a logo (a data URL) */
export interface ReportBrand { org?: string; author?: string; footer?: string; logo?: string }
/** MSG1 (owner, 2026-11-19): a signal (or byte columns) defined as a stream of messages - which way it goes: only
 *  TX, only RX, or both with a direction column that says whose each byte is (txValue: the column's code for TX).
 *  Saved with the session; *Decode as messages…* writes it, the report's [[messages]] uses it (else it guesses). */
/*  carries "pair": two signals, the first TX and the second RX (tx_byte / rx_byte). */
/** RG3: one recording made of several open files (`members`: their run ids, in order). */
export interface RecordingGroup { id: string; name: string; members: string[] }

export interface MessageStream { id: string; sources: string[]; carries: "tx" | "rx" | "both" | "pair";
  dir?: string | null; txValue?: number | null; header?: string; checksum?: string;
  /** MS2: the link's byte stuffing - "" / absent: found by itself, "none", "slip", "hdlc", "cobs" */
  stuffing?: string;
  /** REV B1: how long a request waits for its reply (s) - absent: 0.5 */
  reply?: number;
  /** MSG5 (owner, 2026-11-22): the direction column's value for RX - any column with several values; the bytes with
   *  its other values are left out. Absent (older sessions): every value but TX's is RX. */
  rxValue?: number | null;
  /** MSG7: per direction, the messages left out of the recording (their values not made; still in its `message`) */
  skip?: Record<string, string[]>;
  /** MSG2: the messages' structure for each direction ("TX", "RX"; one direction: its label) */
  structures?: Record<string, Structure>;
  /** MSG2: the recordings made from it (re-made when the session opens): direction, recording id and name */
  made?: { label: string; run: string; name: string }[] }
/** A binary structure's checksum: a name (sum8, crc16arc...) or "crc" by its parameters (MS1); over bytes from..to
 *  (to: where the covered bytes end, counted from the frame's start - absent: up to the checksum). */
export interface StructChecksum { scheme: string; from: number; to?: number | null; width?: 8 | 16 | 32; poly?: string; init?: string;
  refin?: boolean; refout?: boolean; xorout?: string; order?: "big" | "little" }
/** MSG2: a message structure (svcore/protocol.py) - binary (header, length, type, checksum, fields by offset) or
 *  text (NMEA-like sentences, fields by index) */
export interface StructField { name: string; type?: string; offset?: number; index?: number; endian?: "le" | "be";
  /** MSG8: an ascii field's length in bytes; a conversion formula on the raw value x (instead of scale and add) */
  size?: number; formula?: string;
  scale?: number; add?: number; unit?: string; bits?: [number, number]; hemi?: number; labels?: Record<string, string>;
  /** MS6: the message's sequence counter (wrap-aware: the messages missing) or the device's own clock (`tick` s a count) */
  role?: "counter" | "time"; tick?: number;
  /** MS3: an array - how many times (a number, or the field that says it) and how many bytes apart */
  count?: number | string; stride?: number }
export interface StructMessage { id: number | string; name: string; size?: number | null; fields: StructField[];
  /** MS3: one id with several layouts - this one when the mode byte at `offset` holds `value` */
  when?: { offset: number; value: number; size?: number } }
export interface Structure { kind: "binary" | "text"; name?: string; header?: string;
  /** MS3: `size` 1-4 bytes (length) / 1-2 (type), `endian` le / be */
  length?: { offset: number; add: number; size?: number; endian?: "le" | "be" } | null;
  type?: { offset: number; size?: number; endian?: "le" | "be" } | null; size?: number | null; checksum?: StructChecksum | string | null;
  /** MS2: a stuffed link (slip / hdlc / cobs) - its delimiters frame the messages; the header is then optional */
  stuffing?: string | null;
  start?: string; sep?: string; messages: StructMessage[];
  /** binary: fixed end bytes in hex ("0D0A") - without a length / size a message ends at it; text: a sentence's end */
  footer?: string | null; end?: string | null }
export interface ReportAsset { name: string; mime: string; data: string; w: number; h: number }
/** 26.U4: pass / fail per signal and file against a baseline, as a report section */
export interface ReportVerdict { id: string; title: string; summary: string[]; head: string[]; rows: string[][] }
/** A note at a moment of the recording ("vibration starts here"): shown on every time plot, saved
 *  with the session, listed in the report. */
/** A note at a moment, or over a time range (T23: t2 = its end). */
export interface Note { id: string; t: number; t2?: number; text: string;
  /** Investigation step 6: a note that is a finding (absent = a plain mark), and the view it was
   *  found in (tab, zoom, cursors) - a click brings that view back. */
  status?: FindingStatus; view?: SavedView }
export type FindingStatus = "open" | "explained" | "fault" | "rejected";
/** What was on screen: the active tab, its plots' zoom windows and the cursors. */
export interface SavedView { tab: string; ranges: Record<string, [number, number]>; t1: number | null; t2: number | null }
/** One step of the investigation, recorded as it happens (Investigate panel; the report's "analysis steps"). */
/** kind: what the step was (the list groups by it); older sessions have none */
export type StepKind = "condition" | "changed" | "lag" | "differ" | "overlay" | "finding" | "error";
export interface JournalStep { id: string; at: number; text: string; view?: SavedView; include: boolean; kind?: StepKind;
  /** IV6: the case the step's answer belongs to (a click on the line opens it); older sessions have none */
  caseId?: string }
/** IV6: an investigation case - one question asked of the data (What changed around a span, where two runs parted...),
 *  kept with its settings, a snapshot of its answer and the user's own words; opened again, it runs again on the data as
 *  it is now. Its kind (investigationKinds.ts) knows its settings, its call, its view and its report part. */
export type CaseStatus = "open" | "explained" | "unknown";
/** a file the case read: its run id (as the session keeps it) and its name (to say which one is not open) */
export interface CaseFile { id: string; name: string }
/** the first signals of an answer and their times (s, on the analysis's clock), with how uncertain each time is */
export interface CaseTop { name: string; t: number; u?: number }
export interface CaseEvent { kind: string; t: number; signals: string[]; u?: number }
export interface CaseSnapshot { at: number; top: CaseTop[];
  /** how many signals changed / parted in all */
  n: number;
  /** the signals the answer looked at when its scope named them (the plots' signals; absent: every signal) */
  signals?: string[];
  /** IV7b: the answer's account in order, when its kind tells one (a divergence's brief story): each line's kind, time
   *  and signals */
  events?: CaseEvent[];
  /** the kind's own summary of the answer, kept as it was (DivergenceSummary...) */
  detail?: unknown }
export interface Case { id: string;
  /** a kind of investigationKinds.ts ("whatChanged", "divergence"); a kind this version does not know is kept as it is */
  kind: string;
  name: string; at: number;
  /** the kind's settings, stored as they are (fields a newer version adds are kept) */
  settings: Record<string, unknown>;
  files: CaseFile[];
  snapshot?: CaseSnapshot;
  notes?: string; conclusion?: string;
  /** absent: open */
  status?: CaseStatus;
  /** IV7b: the notes go into the report with the case (absent: not - they are working notes; the conclusion goes) */
  notesInReport?: boolean }
/** U1: the rest of a template's tabs - its id, the files its slots were given, the tab names left. */
export interface MoreTabs { tpl: string; name: string; builtin?: boolean; bind: Record<string, string>; tabs: string[];
  /** MR8: the recordings the template was opened on (whichRecordings.ts) - the rest opens on them too. Absent: `bind` alone. */
  on?: { recordings: string[]; layout: "tabs" | "together" } }
export interface Workspace { tabs: Tab[]; activeTab: string; report?: ReportMeta; notes?: Note[];
  /** RG3: recordings joined from several files (one simulation written as one file per part) - the backend makes each
   *  a recording of its own whose signals are its files' (recGroups.ts). Optional: older sessions have none. */
  recordingGroups?: RecordingGroup[];
  /** IV4: the recordings Link plots / Link operations act on (ids: a file's, or a joined recording's). Absent: every
   *  open file (sessions before it). A file opened later is outside an explicit set until it is ticked (linkSet.ts). */
  linkSet?: string[];
  /** IV4: Join offers answered "runs of one system" - each the files' ids (as the session keeps them), sorted, joined by
   *  "|" - not offered again. Absent: nothing answered (sessions before it). */
  notJoined?: string[];
  /** LY4: the recordings in the order the user put them (ids; who is A, B...) - the backend's tags and colours follow it
   *  (recOrder.ts). Optional: absent, the order the files were opened in. */
  recordingOrder?: string[];
  /** MR1: the colour of each signal NAME (key: sameSignalKey) for plots of one recording. Absent: built from the plots as they are. */
  nameColors?: Record<string, string>;
  messageStreams?: MessageStream[];
  /** State lanes on every time plot of every tab (signal ids), beside each tab's own sharedStates. */
  globalStates?: string[];
  /** "Always as a state", by signal NAME (every open file): true = a lane wherever it is added,
   *  false = a line even when it has texts; absent = automatic (signals with texts are lanes). */
  stateNames?: Record<string, boolean>;
  /** Investigation step 2: named conditions (where an expression holds), in the session. */
  conditions?: Condition[];
  /** ANC C3a: how a group of signals is an attitude when the names do not say (a quaternion's order and scalar, a
   *  matrix's row / column order, the direction), by the group's names (vectorSets.ts defKey) - asked once. Optional. */
  attDefs?: Record<string, AttDef>;
  /** M1: the Runs matrix's measures (one number per run: a signal and what to take of it) and the pattern that
   *  reads parameters from the file names (kp_{kp}_wind_{wind}); saved with the session, the summary is not. */
  measures?: Measure[];
  namePattern?: string;
  /** The rows of the overview strip, in order (absent: the run's phase signal alone). */
  overviewRows?: StripRow[];
  /** Groups of signals the user made and named in the signal list (owner, 2026-11-03); "/" in a
   *  name nests it ("Nav/IMU" is inside "Nav"). Signals of any open file and made signals. */
  sigGroups?: SigGroupDef[];
  /** U1: tabs of a template that were not opened with it, offered by "+N more from <template>"
   *  beside the tab bar's + (optional: older sessions have none). */
  moreTabs?: MoreTabs[];
  /** 26.A5: how a numeric signal is read between samples, by signal NAME (every file), as the user
   *  corrected it - "state" (held) or "value" (interpolated); absent = detected (readAs.ts). */
  readAs?: Record<string, "state" | "value">;
  /** P7: places of this session (travel with it and with a template); absent = none */
  places?: Place[];
  /** D14: the run-at-a-glance numbers (a profile's or pinned by the user) and the signal list's pinned
   *  searches - by signal NAME, so they hold in the next file; travel with a template. Absent = none. */
  glance?: GlanceItem[];
  searches?: PinnedSearch[];
  /** F4: the live instruments' tiles - signal NAMES ("a|b" alternatives), shown as the value in force at the
   *  time; travel with a template. Absent = the profile's at-a-glance names. */
  instruments?: string[];
  /** IV6: the investigation's cases (investigationKinds.ts, cases.ts). Absent: none (sessions before it). */
  cases?: Case[];
}
/** D14: a number of the whole run - a signal by name ("a|b" alternatives) and a statistic; `label` is the
 *  profile's ("@key" translated) - absent: "<stat> <name>". `mean` is the plain mean of the samples. */
export type GlanceStat = "min" | "max" | "mean" | "first" | "final" | "range";
export interface GlanceItem { name: string; stat: GlanceStat; label?: string }
/** D14: a search kept as a chip over the signal list (the text typed in its search box). */
export interface PinnedSearch { q: string; label?: string }
/** P7 (1.26): a named point, line or area on every Map (the airfield, the range, the ground station), or a
 *  saved camera view. In the session (`Workspace.places`) or in My places (the app's places.json). */
export type PlaceKind = "point" | "line" | "area" | "view";
export type PlaceIcon = "pin" | "airfield" | "target" | "antenna" | "flag" | "home" | "camera";
export const PLACE_ICONS: PlaceIcon[] = ["pin", "airfield", "target", "antenna", "flag", "home", "camera"];
/** A 3D mesh model (OBJ / STL file on this machine) standing at a point place: the place's lat / lon / alt are the
 *  file's point (0, 0, 0). heading: degrees clockwise seen from above (0); scale: file units to metres (1); up: the file's up axis ("z"). */
export interface PlaceModel { file: string; heading?: number; scale?: number; up?: "z" | "y";
  /** a structure to keep away from: every recording's distance from it is judged, as a site file's model (siteModels.ts) */
  site?: boolean;
  /** the distance to keep from it, metres (none: 3) */
  clearance?: number }
export interface Place {
  id: string; name: string; kind: PlaceKind;
  lat: number; lon: number;          // a point's position; a line's / area's first point; a view's camera
  alt?: number;                      // metres above sea level (a point: the ground there when made; a view: the camera's)
  top?: number;                      // an area only: metres above sea level of its top - a BODY (a building, a bridge deck); `alt` is then its base (none: from the ground up)
  icon?: PlaceIcon; color?: string; note?: string;
  points?: [number, number][];       // line / area: [lat, lon] each
  view?: { heading: number; pitch: number; range: number };   // a saved view: degrees, degrees (down < 0), metres
  hidden?: boolean;                  // not drawn (its eye in the Places panel)
  model?: PlaceModel;                // a point only: a 3D model standing at the point (see PlaceModel)
}
/** ANC C3a: a group of signals defined as a quaternion or a rotation matrix. `order`: the names (no recording) in the
 *  order written; qlast: the quaternion's scalar is the last; rev: given reference -> body (a passive quaternion, a
 *  matrix column by column or of the transpose). */
export interface AttDef { kind: "quat" | "dcm"; order: string[]; qlast?: boolean; rev?: boolean }
export interface SigGroupDef { name: string; sigs: string[] }
/** A row of the overview strip: a state signal by NAME (every file), or a named condition. */
export type StripRow = { kind: "state"; name: string } | { kind: "cond"; id: string };
/** A named condition: the stretches of each open file where `text` holds (svcore/conditions.py), or
 *  two or more conditions combined. Kept in the session; results are not (computed again). */
export interface Condition {
  id: string; name: string; color: string; visible: boolean;
  text: string;                    // {Speed} > 12 and Mode == "AUTO"
  exit?: string;                   // hysteresis: a stretch lasts until this holds
  minDur?: number;                 // s: shorter stretches are left out
  mergeGap?: number;               // s: closer stretches are joined
  combine?: { op: "and" | "or"; ids: string[] };   // instead of text: these conditions together
}

/* MR1 (2026-12-16): THE palette - the colour of a signal name (one recording in a plot) and of a recording (A, B, C...
   in this fixed order, backend/app/store.py FILE_COLORS is the same list). Blue, vermilion, green, purple, sky blue,
   amber, then deeper magenta, green, red and violet: checked with the dataviz validator on the light (#ffffff) and the
   dark (#0b1016) plot - lightness band, chroma, colour-blind separation of neighbours (worst 8.1), normal vision
   (worst 17.7), 3:1 against both backgrounds (no light yellow on white). tools/palette_picture.py draws it. */
export const TRACE_COLORS = [
  "#1F6FC5", "#D55E00", "#00936B", "#8E5CD9", "#3C9BD4", "#C98600", "#A03582", "#1C7142", "#BA2604", "#791AF9",
];
/* The palettes before MR1 (26.U2's Okabe & Ito line colours, T46's file colours): an old session's line in one of
   these was coloured automatically, so the colour rule may still recolour it; any other colour was chosen by hand. */
export const LEGACY_TRACE_COLORS = [
  "#0072B2", "#009E73", "#CC79A7", "#D55E00", "#56B4E9", "#E69F00", "#F0E442", "#7F7F7F",
  "#004C7A", "#A86F00", "#00694C", "#9A4200", "#2A86C0", "#9A4F7E",
  "#B0A500", "#4D4D4D", "#3399CC", "#FFB733", "#33CC99", "#FF7A33",
];
export const LEGACY_FILE_COLORS = ["#3D8BFD", "#E5677A", "#2FBF9F", "#9B7BFF", "#7CC35A", "#F07B3F", "#4FC3E8", "#D08CE8", "#B8A33A", "#FF8FB1"];

/** A deep copy (the workspace is plain data). */
export const clone = <T,>(v: T): T => structuredClone(v);

export const MAX_PLOTS = 9;
let idCounter = 0;
export const uid = (p: string) => `${p}${Date.now().toString(36)}${(idCounter++).toString(36)}`;

export const newPlot = (): Plot => ({ id: uid("p"), title: "", signals: [] });
export const newTab = (_n: number): Tab => ({ id: uid("t"), name: "", rows: 1, cols: 1, plots: [newPlot()], active: 0, linkX: true });

export function initialWorkspace(): Workspace {
  const t = newTab(1);
  return { tabs: [t], activeTab: t.id };
}

/** M1: one number per run (svcore/summary.py): `op` of `signal` (by name, in every file), only where `where` holds. */
export type MeasureOp = "max" | "min" | "mean" | "rms" | "std" | "range" | "first" | "final" | "at" | "argmax" | "argmin" | "overshoot" | "settle";
export const MEASURE_OPS: MeasureOp[] = ["max", "min", "mean", "rms", "std", "range", "first", "final", "at", "argmax", "argmin", "overshoot", "settle"];
export interface Measure { id: string; name: string; signal: string; op: MeasureOp; where?: string; t?: number;
  /** 1.40: the user's own Python operation ("file.py:function" in the operations folder) - its number, or `op` of the
   *  signal it returns; `signals` for an operation of several inputs; `params` its parameters (measures.json) */
  python?: string; signals?: string[]; params?: Record<string, number | string | boolean> }
