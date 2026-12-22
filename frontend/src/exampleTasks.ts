/* EX (owner, 2026-12-09: "new, orderly examples by the app's abilities"): the seventeen examples by what they show, for
   Help -> Examples - the groups and their order are the server's (backend/app/routes/fs.py EXAMPLE_SETS). */
import type { ExampleId } from "./api";
import type { TKey } from "./i18n";

export const EXAMPLE_TASKS: { label: TKey; ids: ExampleId[] }[] = [
  { label: "exTaskFirst", ids: ["ardupilot", "bench"] },
  { label: "exTaskModel", ids: ["servoStep", "homework", "simVsFlight", "gncEndToEnd", "gncSplit", "bridgeInspection", "ballistics"] },
  { label: "exTaskFind", ids: ["investigate", "engineMap", "paramChange", "navFault"] },
  { label: "exTaskBytes", ids: ["serialLink", "gpsNmea", "canBus"] },
  { label: "exTaskReports", ids: ["reportDemo"] },
  { label: "exTaskManyRuns", ids: ["sweepTable", "sweepAssumptions", "folderOfFlights", "smartSweepDemo", "runEnvelope"] },
];

/** The welcome screen's six cards, one per area of the app: a test bench (FD-1: the generic one first), a flight log, a model against its flight,
 *  a fault to find, a report, a decision over many runs. Every example is in Help -> Examples (EXAMPLE_TASKS). */
export const FEATURED: ExampleId[] = ["bench", "ardupilot", "simVsFlight", "investigate", "reportDemo", "sweepAssumptions"];

/** SX11 (owner, 2026-12-13: examples in front): the welcome gallery's areas - an example can sit in more than one
 *  (a flight log whose line ends in its report). tsc keeps every example in at least the record. */
export type ExampleArea = "flight" | "signals" | "messages" | "sweeps" | "reports";
export const EXAMPLE_AREAS_ORDER: ExampleArea[] = ["signals", "flight", "messages", "sweeps", "reports"];
export const EXAMPLE_AREAS = {
  ardupilot: ["flight", "reports"], bench: ["signals"], servoStep: ["signals"], simVsFlight: ["flight"],
  gncEndToEnd: ["flight", "signals"], bridgeInspection: ["signals", "reports"], ballistics: ["signals", "reports"],
  investigate: ["flight"], engineMap: ["signals"], serialLink: ["messages", "reports"], gpsNmea: ["messages"],
  canBus: ["messages"], reportDemo: ["reports"], sweepTable: ["sweeps"], sweepAssumptions: ["sweeps"],
  folderOfFlights: ["sweeps", "flight"], smartSweepDemo: ["sweeps"], runEnvelope: ["sweeps"],
  homework: ["signals", "reports"], gncSplit: ["signals", "reports"], paramChange: ["signals"], navFault: ["signals", "flight"],
} as const satisfies Record<ExampleId, readonly ExampleArea[]>;

/** The gallery's cards for a filter: "featured" the six, "all" every example (the six first, then Help's order). */
export function galleryIds(filter: ExampleArea | "featured" | "all", have: ExampleId[]): ExampleId[] {
  const order = [...FEATURED, ...EXAMPLE_TASKS.flatMap((g) => g.ids).filter((id) => !FEATURED.includes(id))];
  const ids = filter === "featured" ? FEATURED : filter === "all" ? order
    : order.filter((id) => (EXAMPLE_AREAS[id] as readonly ExampleArea[]).includes(filter));
  return ids.filter((id) => have.includes(id));
}
