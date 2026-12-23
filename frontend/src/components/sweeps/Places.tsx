/* Four places of Data and Results that the strip's parts fill (rules L, H4-H6): each is used once. */
import type { Study } from "../../sweeps/state";
import Boss from "./BossPage";
import Best from "./ExportBest";
import Show from "./PlotShow";
import Strip from "./Strip";

/** STRIP (L, M, N, O) - above the plot in Data and on top of Results: what is computed. */
export const ComputedStrip = ({ study, place }: { study: Study; place: "data" | "results" }) => <Strip study={study} place={place} />;
/** SHOW (L4) - in the plot's bar in Data: which rounds or tables are looked at; it changes no number. */
export const PlotShow = ({ study }: { study: Study }) => <Show study={study} />;
/** EXPORT THE BEST (H6) - beside the star in Results, and the ranking as its table shows it. */
export const ExportBest = ({ study }: { study: Study }) => <Best study={study} />;
/** PAGE FOR THE BOSS (F, h3) - beside the star in Results; `main`: the step's one black button (a ready table's). */
export const BossPage = ({ study, main }: { study: Study; main?: boolean }) => <Boss study={study} main={main} />;
