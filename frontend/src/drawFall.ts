/* The predicted fall asked for (Tools, Ctrl+K): worked out and drawn beside the track; the code of it comes when it is pressed. */
import { translate } from "./i18n";
import { useApp, type MapObject } from "./store";

export async function drawFall(plotId: string, x: { o: MapObject; from: number | null; bc: number }): Promise<void> {
  try { await (await import("./fallToGround")).fallOf(plotId, x.o, x.from, x.bc); }
  catch (e) { useApp.getState().toast({ kind: "error", text: `${translate(useApp.getState().lang, "cmd_map-fall" as never)}: ${(e as Error).message}` }); }
}
