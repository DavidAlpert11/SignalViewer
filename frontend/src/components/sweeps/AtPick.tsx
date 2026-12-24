/* Ready tables whose combinations were each measured in one scenario (C4): the list and the picture kept to one of them. */
import { useMemo } from "react";
import { useT } from "../../i18n";
import { labelOf } from "../../sweeps/scales";
import { setScreen, useScreen } from "../../sweeps/screen";
import type { Study } from "../../sweeps/state";

export const atColumn = (s: Study) => (s.answer?.counts.where ? s.answer.sets.find((c) => c.name.startsWith("#at:")) : undefined);

export default function AtPick({ study }: { study: Study }) {
  const t = useT(), { at = null } = useScreen(study.tableId), c = atColumn(study);
  const values = useMemo(() => (c ? [...new Set(c.values)].filter(Number.isFinite).sort((a, b) => a - b).map((v) => labelOf(c, v)) : []), [c]);
  if (!c || values.length < 2) return null;
  const h = c.column ?? c.name.slice(4);
  return <label className="sw-at"><bdi dir="ltr">{h}</bdi> <select data-act="at" aria-label={h} value={at ?? ""} onChange={(e) => setScreen(study.tableId, { at: e.target.value || null })}>
    <option value="">{t("rvAtAll")}</option>{values.map((v) => <option key={v} value={v}>{v}</option>)}</select></label>;
}
