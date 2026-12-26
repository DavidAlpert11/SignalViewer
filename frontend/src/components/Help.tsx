import { useState } from "react";
import { useApp } from "../store";
import { useEscape } from "./Overlays";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { copyErrorDetails } from "../errorReport";
import { keyRows, MOUSE_ROWS } from "../shortcutRows";
import { shownKeys } from "../keymap";

export default function Help() {
  const t = useT();
  const open = useApp((s) => s.helpOpen);
  const [q, setQ] = useState("");
  useEscape(() => useApp.setState({ helpOpen: false }), open);
  if (!open) return null;
  const close = () => { useApp.setState({ helpOpen: false }); setQ(""); };
  const copyDetails = () => copyErrorDetails(t, useApp.getState().toast);
  // DS1: a filter over the keys and what they do ("cursor", "Ctrl", "zoom")
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const keep = (...parts: string[]) => { const s = parts.join(" ").toLowerCase(); return words.every((w) => s.includes(w)); };
  const keys = keyRows(!!(window as { pywebview?: unknown }).pywebview).map(([k, l]) => [shownKeys(k), l] as const).filter(([k, l]) => keep(k, t(l)));
  const mouse = MOUSE_ROWS.filter(([a, b]) => keep(t(a), t(b)));
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog help" role="dialog" aria-label={t("shortcuts")} onMouseDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => { if (e.key === "Escape") close(); }}>
        <div className="dialog-head"><h2>{t("shortcuts")}</h2>
          <label className="filter dialog-filter"><Icon.Search />
            <input className="help-filter" type="search" autoFocus value={q} placeholder={t("keysFilter")} aria-label={t("keysFilter")}
              onChange={(e) => setQ(e.target.value)} /></label>
          <button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-body help-body">
          <table className="keys"><tbody>
            {keys.map(([k, l]) => <tr key={k + l}><td><span className="kbd">{k}</span></td><td>{t(l)}</td></tr>)}
          </tbody></table>
          <table className="keys"><tbody>
            {mouse.map(([a, b]) => <tr key={a}><td className="mouse">{t(a)}</td><td>{t(b)}</td></tr>)}
          </tbody></table>
        </div>
        <div className="help-foot">
          <span>{t("errorDetailsHint")}</span>
          <button className="btn help-keys" onClick={() => { close(); useApp.setState({ settingsOpen: true, settingsSection: "keys" }); }}>{t("setKeysOpen")}</button>
          <button className="btn" onClick={copyDetails}>{t("copyErrorDetails")}</button>
        </div>
      </div>
    </div>
  );
}
