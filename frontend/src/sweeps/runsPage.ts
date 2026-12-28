/* SWP-1: whether the Sweeps area shows the Runs page. A file of its own: what leaves the page (a step, a study opened) and
   what leads to it (the status line, Ctrl+K, the rail) both need it, and it needs nothing. Only what a person does leaves the
   page: a step the app itself goes to (a round came in, a table was read) does not. */
import { create } from "zustand";

export const useRunsPage = create<{ on: boolean }>(() => ({ on: false }));
export const showRunsPage = (on: boolean) => { if (useRunsPage.getState().on !== on) useRunsPage.setState({ on }); };
