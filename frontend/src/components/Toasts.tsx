import { useState } from "react";
import { useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";

/** At most this many messages show at once; older ones still up wait behind "+N". One was too few:
 *  a file's load report and an Undo arrive together, and an Undo out of sight is an Undo lost. */
const SHOWN = 3;

/** The messages, in the notices area (App): the newest SHOWN of them, instead of an endless stack
 *  over the plots. Esc dismisses the newest. */
export default function Toasts() {
  const t = useT();
  const toasts = useApp((s) => s.toasts);
  const dismiss = useApp((s) => s.dismiss);
  const [all, setAll] = useState(false);
  const shown = all || toasts.length <= SHOWN ? toasts : toasts.slice(-SHOWN);
  const hidden = toasts.length - shown.length;
  if (!toasts.length) return null;
  return (
    <div className="toasts" aria-live="polite">
      {shown.map((m, i) => {
        // C6 (student review): only the newest message is shown whole; the older ones still up fold to one line
        // (on its button, the whole of it; "+N" opens them) - three messages no longer cover half a plot. LK-1: an error is never folded -
        // what went wrong and what to do was cut after "Check the p…"
        const older = i < shown.length - 1 && !all && m.kind !== "error" && (m.ms ?? 0) < 30000;       // (one that waits for an answer stays whole too)
        return (
        <div key={m.id} className={`toast ${m.kind}${m.cls ? ` ${m.cls}` : ""}${older ? " older" : ""}`} title={older ? (m.words ? t(m.words.key, m.words.vars) : m.text) : undefined}>
          <span className="toast-text">{m.words ? t(m.words.key, m.words.vars) : m.text}</span>
          {m.action3 && <button className="btn outline sm" onClick={() => { m.action3!.run(); dismiss(m.id); }}>{m.action3.words ? t(m.action3.words.key, m.action3.words.vars) : m.action3.label}</button>}
          {m.action2 && <button className="btn outline sm" onClick={() => { m.action2!.run(); dismiss(m.id); }}>{m.action2.words ? t(m.action2.words.key, m.action2.words.vars) : m.action2.label}</button>}
          {m.action && <button className="btn outline sm" onClick={() => { m.action!.run(); dismiss(m.id); }}>{m.action.words ? t(m.action.words.key, m.action.words.vars) : m.action.label}</button>}
          {i === shown.length - 1 && hidden > 0 && (
            <button className="toast-more" onClick={() => setAll(true)} title={t("moreMessages", { n: hidden })}>+{hidden}</button>
          )}
          <button className="iconbtn" onClick={() => dismiss(m.id)} aria-label={t("dismiss")} title={older ? `${t("dismiss")}: ${m.words ? t(m.words.key, m.words.vars) : m.text}` : t("dismiss")}><Icon.X /></button>
        </div>
        );
      })}
      {all && toasts.length > 1 && <button className="linklike toast-fold" onClick={() => setAll(false)}>{t("newestOnly")}</button>}
    </div>
  );
}
