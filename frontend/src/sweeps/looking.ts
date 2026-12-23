/* Rule L4: what the plot shows - what is counted (nothing said here), everything, one round or one table. Looking only: no
   number changes, nothing is saved, no Undo step. By the area's tableId. */
import { useEffect, useRef, useState } from "react";
import { create } from "zustand";
import { decodeCol } from "./decode";
import type { Col, Density } from "./model";
import { drawOf, wireQuestion, type Study } from "./state";
import { stripApi, type Show } from "./stripApi";

export const useLooking = create<{ at: Record<string, Show | undefined> }>(() => ({ at: {} }));
export const lookAt = (tableId: string, show?: Show): void => useLooking.setState((s) => ({ at: { ...s.at, [tableId]: show } }));

/** The runs to draw while the plot shows other than what is counted (null: it does not, or they are on their way). `cols` as
 *  All runs' own, with `#counted` (1: in the calculation) and `#set` (-1: not in the answer). */
export interface ShownDrawing { cols: Map<string, Col>; n: number; total: number; counted: number; sampled: boolean; density: Density | null; kept?: number }
export function useShown(study: Study): { show: Show | undefined; drawn: ShownDrawing | null; error: string } {
  const show = useLooking((s) => s.at[study.tableId]);
  const draw = drawOf(study);
  const key = show && study.answer ? JSON.stringify([study.tableId, study.rows, show, wireQuestion(study), draw.key]) : "";
  const [got, setGot] = useState<{ key: string; of: string; drawn: ShownDrawing | null; error: string }>({ key: "", of: "", drawn: null, error: "" });
  const seq = useRef(0);
  const of = JSON.stringify([study.tableId, show]);
  useEffect(() => {
    if (!key || !show) return;
    const my = ++seq.current;
    const h = window.setTimeout(() => {
      const { key: _k, ...rest } = draw;
      void _k;
      stripApi.shown(study.tableId, wireQuestion(study), show, { runs: true, ...rest }).then((r) => {
        if (my !== seq.current) return;
        setGot({ key, of, error: "", drawn: { cols: new Map(r.runs.columns.map((c) => [c.name, decodeCol(c, "run")] as [string, Col])), n: r.runs.n, total: r.rows, counted: r.counted,
          sampled: r.runs.sampled, density: r.runs.density ?? null, kept: r.runs.kept } });
      }).catch((e) => { if (my === seq.current) setGot({ key, of, drawn: null, error: (e as Error).message }); });
    }, 120);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds what is asked
  }, [key]);
  // the last picture stays while the brush asks again; another round's never does
  return { show, drawn: show && got.of === of ? got.drawn : null, error: show && got.of === of ? got.error : "" };
}
