/* LY4 (audit, 2026-12-16): the order of the recordings - who is A. Dragging a file's row (or its menu's Move up / Move
   down) puts the recordings in a new order; their tags and colours follow it (MR1's fixed order: the first is always the
   same colour; a tag or colour chosen by hand stays - backend store.set_order). The order lives in the workspace
   (ws.recordingOrder: Undo, sessions) and the backend is told whenever it changes, as the joined recordings are. */
import { api } from "./api";
import { colorLines, useApp } from "./store";
import { listRecordings } from "./recordings";

let started = false;
let sent: string | null = null;

/** Tell the backend the workspace's order now (and take the runs it answers). */
async function pushOrder(order: string[]) {
  const key = JSON.stringify(order);
  if (key === sent) return;
  sent = key;
  try {
    const r = await api.putRunOrder(order);
    if (sent === key && r.changed) useApp.setState({ runs: r.runs, dataVersion: useApp.getState().dataVersion + 1 });
  } catch { sent = null; }
}

/** Keep the backend's order equal to the workspace's (Undo, Redo, a session opened); the first call starts it. */
export function watchOrder() {
  if (started) return;
  started = true;
  let last = useApp.getState().ws.recordingOrder;
  useApp.subscribe((s) => { const o = s.ws.recordingOrder; if (o !== last) { last = o; if (o) void pushOrder(o); } });
}

/** The recordings' order with `recId` moved to place `to` (0 = first, A). */
export function movedOrder(order: string[], recId: string, to: number): string[] {
  const rest = order.filter((x) => x !== recId);
  if (rest.length === order.length) return order;
  rest.splice(Math.max(0, Math.min(rest.length, to)), 0, recId);
  return rest;
}

/** Recording `recId` to place `to`: the backend renews the tags and colours, the plots recolour by the rule - one Undo. */
export async function moveRecording(recId: string, to: number) {
  const st = useApp.getState();
  const order = listRecordings(st.runs).map((r) => r.id);
  const next = movedOrder(order, recId, to);
  if (next.join() === order.join()) return;
  // the order as it is now goes into the workspace first (no step of its own), so Undo comes back to it
  // (the backend has that order already: not sent again, or that request could arrive after the next one's)
  sent = JSON.stringify(order);
  if ((st.ws.recordingOrder ?? []).join() !== order.join()) useApp.setState({ ws: { ...st.ws, recordingOrder: order } });
  sent = JSON.stringify(next);
  let runs;
  try { runs = (await api.putRunOrder(next)).runs; } catch (e) { sent = null; useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); return; }
  useApp.setState({ runs, dataVersion: useApp.getState().dataVersion + 1 });
  useApp.getState().commit((ws) => {
    ws.recordingOrder = next;
    for (const t of ws.tabs) for (const p of t.plots) colorLines(p, runs, ws);
    return ws;
  });
}
