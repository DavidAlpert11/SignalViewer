/* FIN-1 B1: *Compare studies* asked for - from *All my studies*, File ▾ and Ctrl+K. A file of its own that needs nothing: the
   command registry, the menu and the dialog (components/sweeps/CompareStudies.tsx) all read it. */
import { create } from "zustand";

/** A study to compare; `open`: the one in hand, as it is now. */
export interface AskedStudy { path: string; name: string; open?: boolean }
export const MOST_COMPARED = 3;

/** picking: the list of studies is open to tick them (first: the open study, always in it); of: the comparison on screen */
export const useCompareAsk = create<{ picking: boolean; first: AskedStudy | null; of: AskedStudy[] }>(() => ({ picking: false, first: null, of: [] }));
export const pickStudies = (first: AskedStudy | null) => useCompareAsk.setState({ picking: true, first });
export const compareStudies = (of: AskedStudy[]) => useCompareAsk.setState({ picking: false, of });
export const closeCompare = () => useCompareAsk.setState({ picking: false, first: null, of: [] });
