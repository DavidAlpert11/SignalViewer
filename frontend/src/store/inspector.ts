import { useApp } from "./state";
import { setPref } from "../prefs";
import { INSPECTOR_KEY, inspectorPref } from "./inspectorPref";

/* Inspector: starts closed, opens by itself when there is something to show (a selected
   signal, the cursor). Once the user opens / closes it with its button, that choice is kept
   and the automatic opening stops. */
export function setInspectorByUser(open: boolean) {
  setPref(INSPECTOR_KEY, open ? "open" : "closed");
  useApp.setState({ inspectorOpen: open });
}
/** Open the Inspector for the cursor values - unless the user has closed it on purpose. */
export function revealInspector() {
  if (!useApp.getState().inspectorOpen && inspectorPref() !== "closed") useApp.setState({ inspectorOpen: true });
}
