import { useApp } from "./store";

export interface Tick { label: string; note?: string; okLabel: string }
/** DRV-1: confirmAsk (components/Overlays.tsx) with one box under it, not ticked: `label`, what more it takes (`note`), and the button's words
 *  while it is ticked. Null: cancelled; else whether it was ticked. */
export function confirmTick(title: string, text: string, okLabel: string, tick: Tick): Promise<boolean | null> {
  return new Promise((resolve) => useApp.setState({
    promptDialog: { title, label: text, value: "", confirmOnly: true, danger: true, okLabel, tick, resolve: (v: string | null) => resolve(v === null ? null : v === "1") } as never,
  }));
}
