/* Rule C2, beside the star: what the sets next to the best give and how far it is from its limits. */
import { useEffect, useState } from "react";
import { useT } from "../../i18n";
import { stripApi, type Sure } from "../../sweeps/stripApi";
import { sureLines } from "../../sweeps/sureText";
import { setText, valueText } from "../../sweeps/stripText";
import { wireQuestion, type Study } from "../../sweeps/state";

export default function HowSure({ study }: { study: Study }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [s, setS] = useState<Sure | null>(null);
  const at = study.answer?.sets;
  useEffect(() => {
    if (!at) return;
    let live = true;
    stripApi.sure(study.tableId, wireQuestion(study)).then((r) => { if (live) setS(r); }).catch(() => { if (live) setS(null); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per answer
  }, [at]);
  const lines = sureLines(t, s);
  if (!lines.length || !s) return null;
  return (
    <div className="tp-sure"><b>{t("tpSure")}</b> <span>{lines.join(" ")}</span>
      {!!s.beside?.length && <details onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}><summary>{t("tpSureTable")}</summary>
        {open && <table className="sw-table"><tbody>{s.beside.map((x, i) => <tr key={i}><td><bdi dir="ltr">{setText(x.values)}</bdi></td><td className="num">{valueText(x.goal)}</td><td className={x.holds ? "" : "sw-dim"}>{t(x.holds ? "tpSureHolds" : "tpSureFails")}</td></tr>)}</tbody></table>}</details>}
    </div>
  );
}
