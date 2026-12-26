import { marked } from "../i18n/drawn";
import { useApp } from "../store";
import { useT } from "../i18n";

/** T1.5: recordings opened from a combination in Sweeps - a line above the plots says what opened, with the way back.
 *  It goes with its files, or with ×. */
export default function FromStudy() {
  const t = useT();
  const from = useApp((s) => s.fromStudy);
  const there = useApp((s) => !!s.fromStudy && s.fromStudy.runs.some((id) => s.runs.some((r) => r.id === id)));
  if (!from || !there) return null;
  const close = () => useApp.setState({ fromStudy: null });
  const study = from.study ? marked`\u2068${from.study}\u2069` : t("rdTheStudy");
  return (
    <div className="demo-guide from-study" role="status" data-testid="from-study">
      <span className="demo-text">{from.name ? t("rdFromOne", { what: marked`\u2066${from.name}\u2069`, study }) : t("rdFromMany", { n: from.runs.length, study })}</span>
      <button className="btn outline sm" data-act="back-to-study" onClick={() => { close(); useApp.setState({ area: "sweeps" }); }}>{t("rdBackToStudy")}</button>
      <button className="iconbtn sm" aria-label={t("close")} title={t("close")} onClick={close}>×</button>
    </div>
  );
}
