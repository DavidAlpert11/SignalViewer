/* The answer's columns, from base64 Float32 to typed arrays. */
import type { Col } from "./model";

export interface WireCol {
  name: string; type: "num" | "cat"; data: string; labels?: string[];
  group?: Col["group"]; agg?: string; judge?: Col["judge"]; label?: string; part?: Col["part"]; condition?: number; constant?: boolean; flat?: boolean;
  domain?: Col["domain"];
}

function f32(b64: string): Float32Array {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Float32Array(bytes.buffer);
}

export function decodeCol(w: WireCol, group: Col["group"] = "run"): Col {
  return { name: w.name, kind: w.type, values: f32(w.data), labels: w.labels, group: w.group ?? group,
    agg: w.agg, judge: w.judge, label: w.label, part: w.part, condition: w.condition, constant: w.constant, flat: w.flat,
    ...(w.domain ? { domain: w.domain } : {}) };
}

/** W3: in ready tables where no combination ran in every scenario, "holds" on every screen is: where it was measured
 *  (the server's `#held`) - the lines, the points, the table and the counts are then one. */
export function whereMeasured(sets: Col[], part: boolean): Col[] {
  const held = part ? sets.find((c) => c.name === "#held") : undefined;
  return sets.flatMap((c) => (c.name === "#held" ? [] : held && c.name === "#holds" ? [{ ...c, values: held.values }]
    : held && c.name === "#complete" ? [{ ...c, values: new Float32Array(c.values.length).fill(1) }] : [c]));
}
