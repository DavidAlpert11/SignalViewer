import { describe, expect, it } from "vitest";
import { swEn } from "../sweeps/i18n";
import * as templates from "./templates";
import * as flightlog from "./flightlog";
import * as investigate from "./investigate";
import * as compare from "./compare";
import * as mapsAnd3d from "./mapsAnd3d";
import * as files from "./files";
import * as live from "./live";
import * as app from "./app";
import * as signals from "./signals";
import * as plots from "./plots";
import * as common from "./common";
import * as welcome from "./welcome";
import * as study from "./study";
import * as sweepsStart from "./sweepsStart";
import * as sweepsHelp from "./sweepsHelp";
import * as sweepsColumns from "./sweepsColumns";
import * as sweepsRun from "./sweepsRun";
import * as sweepsExample from "./sweepsExample";
import * as sweepsFlow from "./sweepsFlow";
import * as sweepsConclude from "./sweepsConclude";
import * as sweepsResults from "./sweepsResults";
import * as commands from "./commands";
import * as commandWords from "./commandWords";

/* LM-1: i18n/index.ts merges the area files by spreading them - a key defined in two areas silently takes the later
   one's text (Instruments' empty state read "- (not made)", the IMU dialog's option). A key lives in ONE area file. */
const AREAS: Record<string, Record<string, string>> = {
  sweeps: swEn, templates: templates.en, flightlog: flightlog.en, investigate: investigate.en, compare: compare.en,
  mapsAnd3d: mapsAnd3d.en, files: files.en, live: live.en, app: app.en, signals: signals.en, plots: plots.en,
  common: common.en, welcome: welcome.en, study: study.en, sweepsStart: sweepsStart.en, sweepsHelp: sweepsHelp.en, sweepsColumns: sweepsColumns.en, sweepsRun: sweepsRun.en, sweepsExample: sweepsExample.en, sweepsFlow: sweepsFlow.en, sweepsConclude: sweepsConclude.en, sweepsResults: sweepsResults.en, commands: commands.en, commandWords: commandWords.en,
};

describe("i18n keys", () => {
  it("each key is defined in one area file only", () => {
    const first = new Map<string, string>();
    const twice: string[] = [];
    for (const [area, dict] of Object.entries(AREAS)) {
      for (const k of Object.keys(dict)) {
        const was = first.get(k);
        if (was) twice.push(`${k}: ${was} + ${area}`);
        else first.set(k, area);
      }
    }
    expect(twice).toEqual([]);
  });
});
