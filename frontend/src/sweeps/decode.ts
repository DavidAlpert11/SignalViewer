/* The answer's columns, from base64 Float32 to typed arrays. */
import type { Col } from "./model";

export interface WireCol {
  name: string; type: "num" | "cat"; data: string; labels?: string[];
  group?: Col["group"]; agg?: string; judge?: Col["judge"]; label?: string; part?: Col["part"]; condition?: number; column?: string; constant?: boolean; flat?: boolean;
  domain?: Col["domain"]; at?: Col["at"]; bounds?: Col["bounds"];
}

function f32(b64: string): Float32Array {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Float32Array(bytes.buffer);
}

export function decodeCol(w: WireCol, group: Col["group"] = "run"): Col {
  return { name: w.name, kind: w.type, values: f32(w.data), labels: w.labels, group: w.group ?? group,
    agg: w.agg, judge: w.judge, label: w.label, part: w.part, condition: w.condition, ...(w.column ? { column: w.column } : {}), constant: w.constant, flat: w.flat,
    ...(w.domain ? { domain: w.domain } : {}), ...(w.at ? { at: w.at } : {}), ...(w.bounds ? { bounds: w.bounds } : {}) };
}

/** W3, C4: in ready tables "holds" is where it was measured, and so is "complete": the server ranks and judges such a combination,
 *  so no screen calls it one with a run missing. */
export function whereMeasured(sets: Col[], where: boolean): Col[] {
  const ran = where ? sets.find((c) => c.name === "#judged") ?? sets.find((c) => c.name === "#covered") : undefined;
  return !ran ? sets : sets.map((c) => (c.name === "#complete" ? { ...c, values: Float32Array.from(ran.values, (v) => (v > 0 ? 1 : 0)) } : c));
}
