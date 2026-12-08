import { useState } from "react";
import { useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import { CAP_GROUPS, CAPABILITIES, canOpen, capGroupKey, capKey, openCapability, showCapability } from "../capabilities";

/* What can it do? (owner, 2026-12-08: "many abilities, not clear how a user gets to know them all"): every ability by
   the job it does - one line of what it is, where it lives in the app (the words of the place itself), *Show me* (its
   ready example, with its guided line) and *Open* (the place itself). A search over its words. From
   the welcome screen's card, Help and Ctrl+K. */
export default function CapabilitiesDialog() {
  const t = useT();
  const close = () => useApp.setState({ capsOpen: false });
  useEscape(close, true);
  const hasFiles = useApp((s) => s.runs.some((r) => r.format !== "derived"));
  const [q, setQ] = useState(() => { const o = useApp.getState().capsOpen; return typeof o === "string" ? o : ""; });
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const shown = CAPABILITIES.filter((c) => {
    if (!words.length) return true;
    const text = [t(capKey(c)), t(capKey(c, "_d")), t(capKey(c, "_w")), t(capGroupKey(c.group)), c.id].join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog caps" role="dialog" aria-modal="true" aria-label={t("capTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("capTitle")}</h2>
          <input className="caps-search" type="search" autoFocus value={q} placeholder={t("capSearch")} aria-label={t("capSearch")}
            onChange={(e) => setQ(e.target.value)} />
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-body caps-body">
          <p className="caps-intro">{t("capIntro")}</p>
          {!shown.length && <p className="hint caps-none">{t("capNone")}</p>}
          {CAP_GROUPS.map((g) => {
            const xs = shown.filter((c) => c.group === g);
            if (!xs.length) return null;
            return (
              <section key={g} className={`caps-group caps-g-${g}`}>
                <h3 className="eyebrow">{t(capGroupKey(g))}</h3>
                <div className="caps-grid">
                  {xs.map((c) => (
                    <article key={c.id} className="cap-card" data-cap={c.id}>
                      <h4>{t(capKey(c))}</h4>
                      <p className="cap-desc">{t(capKey(c, "_d"))}</p>
                      <p className="cap-where"><span className="cap-where-label">{t("capWhere")}</span> {t(capKey(c, "_w"))}</p>
                      {(c.example || c.open) && (
                        <div className="cap-acts">
                          {c.example && <button className="btn sm primary cap-show" onClick={() => void showCapability(c)}>{t("capShowMe")}</button>}
                          {c.open && <button className="btn sm outline cap-open" disabled={!canOpen(c, hasFiles)}
                            title={canOpen(c, hasFiles) ? undefined : t("capNeedsFile")} onClick={() => openCapability(c)}>{t("capOpen")}</button>}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </section>
            );
          })}
        </div>
      </div>
    </div>
  );
}
