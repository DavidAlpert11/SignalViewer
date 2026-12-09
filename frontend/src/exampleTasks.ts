/* CC16: the examples by task, for Help -> Examples (generic first, the flight logs last). */
import type { ExampleId } from "./api";
import type { TKey } from "./i18n";

/** CC16: Help -> Examples by what the user wants to do (a task each, the flight logs last). */
export const EXAMPLE_TASKS: { label: TKey; ids: ExampleId[] }[] = [
  { label: "exTaskVerify", ids: ["servoStep", "processPlant", "bench"] },
  { label: "exTaskSimVsTest", ids: ["cruiseSimVsTest", "simVsFlight", "bridgeInspection", "ballistics"] },
  { label: "exTaskManyRuns", ids: ["monteCarlo", "sweepTable", "sweepAcross", "sweepAssumptions", "commonGains", "smartSweepDemo", "folderOfFlights"] },
  { label: "exTaskLook", ids: ["automations", "gncEndToEnd", "car", "engineMap", "investigate", "reportDemo"] },
  { label: "exTaskReports", ids: ["reportFullTemplate", "reportSweepsTemplate", "reportCombinedTemplate"] },     // RT1
  { label: "exTaskBytes", ids: ["serialLink", "linkStructure", "channel", "gpsNmea"] },
  { label: "exTaskFlight", ids: ["ardupilot", "flight", "twoFlights"] },
];
