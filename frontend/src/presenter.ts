/* RL-I (lecturer, section 4): the presenter view - one switch for a projector (1024x768 at the back of a class):
   the text larger than the largest text size, and the plots' lines thicker. Nothing in the work changes (the lines'
   own widths stay as saved; the thickness is how they are drawn), so it is a setting, not an Undo step.
   Settings ▸ Look and Ctrl+K. */
import { useApp } from "./store";

/** the text, over the text size chosen (125 % becomes about 170 %) */
export const PRESENTER_TEXT = 1.35;
/** the lines of time plots, times their own width (the dense-line fast path is off then: thin lines vanish on a projector) */
export const PRESENTER_LINE = 2;

type ScaleState = { uiScale: number; presenter: boolean };
/** the scale text and plot labels are drawn at: the text size, times the presenter's when it is on */
export const shownScale = (s: ScaleState): number => s.uiScale * (s.presenter ? PRESENTER_TEXT : 1);

export function togglePresenter(on = !useApp.getState().presenter): void {
  useApp.setState({ presenter: on });
}
