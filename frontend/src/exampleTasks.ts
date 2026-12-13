/* EX (owner, 2026-12-09: "new, orderly examples by the app's abilities"): the seventeen examples by what they show, for
   Help -> Examples - the groups and their order are the server's (backend/app/routes/fs.py EXAMPLE_SETS). */
import type { ExampleId } from "./api";
import type { TKey } from "./i18n";

export const EXAMPLE_TASKS: { label: TKey; ids: ExampleId[] }[] = [
  { label: "exTaskFirst", ids: ["ardupilot", "bench"] },
  { label: "exTaskModel", ids: ["servoStep", "simVsFlight", "gncEndToEnd", "bridgeInspection", "ballistics"] },
  { label: "exTaskFind", ids: ["investigate", "engineMap"] },
  { label: "exTaskBytes", ids: ["serialLink", "gpsNmea", "canBus"] },
  { label: "exTaskReports", ids: ["reportDemo"] },
  { label: "exTaskManyRuns", ids: ["sweepTable", "sweepAssumptions", "folderOfFlights", "smartSweepDemo", "runEnvelope"] },
];

/** The welcome screen's six cards, one per area of the app: a flight log, a test bench, a model against its flight,
 *  a fault to find, a report, a decision over many runs. Every example is in Help -> Examples (EXAMPLE_TASKS). */
export const FEATURED: ExampleId[] = ["ardupilot", "bench", "simVsFlight", "investigate", "reportDemo", "sweepAssumptions"];
