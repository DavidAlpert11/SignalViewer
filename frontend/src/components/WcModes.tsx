/* IV5: What changed's two modes - around the cursors (one run, the span between them) and where two runs parted. The
   head's one *What changed?* opens it (CLAUDE.md: a control in one place); the mode is chosen here, at the top of the
   answer, in either mode. A mode that cannot run stays, greyed, with what to do first. */
import { useT } from "../i18n";
import { useApp } from "../store";
import { openWhatChanged, whatChangedReady } from "../investigation";
import { canPart } from "../parted";
import { openWhereTheyParted } from "../compareRuns";

export default function WcModes({ mode }: { mode: "span" | "parted" }) {
  const t = useT();
  const cursor = useApp((s) => s.cursor);
  const ws = useApp((s) => s.ws);
  const runs = useApp((s) => s.runs);
  const span = whatChangedReady({ cursor, whatChanged: null, ws, runs });
  const partOk = canPart(runs);
  const spanWhy = "why" in span ? t(span.why) : "";
  const go = (m: "span" | "parted") => {
    if (m === mode) return;
    if (m === "span") { if ("span" in span) openWhatChanged(span.span); else useApp.getState().toast({ kind: "info", key: "inv-wc-why", text: spanWhy }); }
    else if (partOk) openWhereTheyParted();
    else useApp.getState().toast({ kind: "info", key: "inv-wc-why", text: t("pvModePartedWhy") });
  };
  return (
    <span className="seg wc-modes" role="radiogroup" aria-label={t("pvModes")}>
      <button role="radio" aria-checked={mode === "span"} className={`wc-mode-span${mode === "span" ? " on" : ""}`}
        aria-disabled={mode !== "span" && !!spanWhy || undefined} title={mode !== "span" ? spanWhy || undefined : undefined}
        onClick={() => go("span")}>{t("pvModeSpan")}</button>
      <button role="radio" aria-checked={mode === "parted"} className={`wc-mode-parted${mode === "parted" ? " on" : ""}`}
        aria-disabled={mode !== "parted" && !partOk || undefined} title={mode !== "parted" && !partOk ? t("pvModePartedWhy") : undefined}
        onClick={() => go("parted")}>{t("pvModeParted")}</button>
    </span>
  );
}
