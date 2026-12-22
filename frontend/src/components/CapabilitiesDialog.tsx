import { useState } from "react";
import { useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { useEscape } from "./Overlays";
import { CAP_GROUPS, CAPABILITIES, canOpen, capGroupKey, capKey, openCapability, showCapability } from "../capabilities";
import { HOW_TOS, howKey } from "../howTo";
import { WHATS_NEW } from "../whatsNew";
import { runCommand } from "../commands";

/** UAT: a button's name in a sentence ("*Do it* goes straight there") - in italics, not between raw stars */
const starred = (s: string) => s.split(/\*([^*]+)\*/).map((part, i) => (i % 2 ? <em key={i}>{part}</em> : part));

/* What can it do? (owner, 2026-12-08: "many abilities, not clear how a user gets to know them all"): every ability by
   the job it does - one line of what it is, where it lives in the app (the words of the place itself), *Show me* (its
   ready example, with its guided line) and *Open* (the place itself). A search over its words. From
   the welcome screen's card, Help and Ctrl+K.
   DS1: two more tabs - How do I…? (howTo.ts: a task, its steps, *Do it* runs its command) and What's new (whatsNew.ts,
   each version's lines, *Try it*). The search is the open tab's. */
type Tab = "abilities" | "how" | "new";

export default function CapabilitiesDialog() {
  const t = useT();
  const close = () => useApp.setState({ capsOpen: false, capsTab: "abilities" });
  useEscape(close, true);
  const tab = useApp((s) => s.capsTab);
  const version = useApp((s) => s.upgVersion);
  const hasFiles = useApp((s) => s.runs.some((r) => r.format !== "derived"));
  const [q, setQ] = useState(() => { const o = useApp.getState().capsOpen; return typeof o === "string" ? o : ""; });
  const setTab = (x: Tab) => { useApp.setState({ capsTab: x }); setQ(""); };
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const has = (...parts: string[]) => { const text = parts.join(" ").toLowerCase(); return words.every((w) => text.includes(w)); };
  const shown = CAPABILITIES.filter((c) => !words.length || has(t(capKey(c)), t(capKey(c, "_d")), t(capKey(c, "_w")), t(capGroupKey(c.group)), c.id));
  const hows = HOW_TOS.filter((h) => !words.length || has(t(howKey(h)), t(howKey(h, true))));
  const doIt = (cmd: string) => { close(); runCommand(cmd); };
  const TABS: [Tab, Parameters<typeof t>[0]][] = [["abilities", "capTabAbilities"], ["how", "capTabHow"], ["new", "capTabNew"]];
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog caps" role="dialog" aria-modal="true" aria-label={t("capTitle")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("capTitle")}</h2>
          {tab !== "new" && <label className="filter dialog-filter"><Icon.Search />
            <input className="caps-search" type="search" autoFocus value={q} placeholder={t(tab === "how" ? "howSearch" : "capSearch")}
              aria-label={t(tab === "how" ? "howSearch" : "capSearch")} onChange={(e) => setQ(e.target.value)} /></label>}
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="caps-tabs" role="tablist">
          {TABS.map(([id, key]) => <button key={id} role="tab" aria-selected={tab === id} className={`caps-tab caps-tab-${id}${tab === id ? " on" : ""}`}
            onClick={() => setTab(id)}>{t(key)}</button>)}
        </div>
        {tab === "abilities" && <div className="dialog-body caps-body" role="tabpanel">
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
        </div>}
        {tab === "how" && <div className="dialog-body caps-body how-body" role="tabpanel">
          <p className="caps-intro">{starred(t("howIntro"))}</p>
          {!hows.length && <p className="hint caps-none">{t("howNone")}</p>}
          <div className="how-list">
            {hows.map((h) => (
              <article key={h.id} className="how-item" data-how={h.id}>
                <h4>{t(howKey(h))}</h4>
                <p className="how-steps">{t(howKey(h, true))}</p>
                {h.cmd && <button className="btn sm outline how-do" data-cmd={h.cmd} onClick={() => doIt(h.cmd!)}>{t("howDoIt")}</button>}
              </article>
            ))}
          </div>
        </div>}
        {tab === "new" && <div className="dialog-body caps-body new-body" role="tabpanel">
          <p className="caps-intro">{starred(t("newIntro"))}</p>
          {WHATS_NEW.map((w) => (
            <section key={w.version} className={`new-version${w.version === version ? " current" : ""}`} data-version={w.version}>
              <h3 className="eyebrow"><bdi dir="ltr">{t("newVersion", { v: w.version })}</bdi></h3>
              <ul className="new-items">
                {w.items.map((it) => (
                  <li key={it.key} className="new-item"><span>{t(it.key)}</span>
                    {it.cmd && <button className="linklike new-try" data-cmd={it.cmd} onClick={() => doIt(it.cmd!)}>{t("newTryIt")}</button>}</li>
                ))}
              </ul>
            </section>
          ))}
        </div>}
      </div>
    </div>
  );
}
