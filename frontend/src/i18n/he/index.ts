/* UR23: every area's Hebrew, merged as en is (i18n/index.ts) - one chunk, fetched only for Hebrew */
import { swHe } from "./sweeps";
import { he as templates } from "./templates";
import { he as flightlog } from "./flightlog";
import { he as investigate } from "./investigate";
import { he as compare } from "./compare";
import { he as mapsAnd3d } from "./mapsAnd3d";
import { he as files } from "./files";
import { he as live } from "./live";
import { he as report } from "./report";
import { he as app } from "./app";
import { he as signals } from "./signals";
import { he as plots } from "./plots";
import { he as common } from "./common";
import { he as welcome } from "./welcome";
import { he as study } from "./study";
import { he as sweepsStart } from "./sweepsStart";
import { he as sweepsHelp } from "./sweepsHelp";
import { he as sweepsColumns } from "./sweepsColumns";
import { he as sweepsRun } from "./sweepsRun";
import { he as sweepsStrip } from "./sweepsStrip";
import { he as sweepsExample } from "./sweepsExample";
import { he as sweepsFlow } from "./sweepsFlow";
import { he as sweepsConclude } from "./sweepsConclude";
import { he as sweepsResults } from "./sweepsResults";
import { he as commands } from "./commands";
import type { Dict } from "..";

export const he: Dict = { ...swHe, ...templates, ...flightlog, ...investigate, ...compare, ...mapsAnd3d, ...files, ...live, ...report, ...app, ...signals, ...plots, ...common, ...welcome, ...study, ...sweepsStart, ...sweepsHelp, ...sweepsColumns, ...sweepsRun, ...sweepsExample, ...sweepsFlow, ...sweepsConclude, ...sweepsResults, ...sweepsStrip, ...commands } as Dict;   // + commandWords' (FINB: loaded with i18n loadWords)
