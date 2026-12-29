/* SAVE-1 B2: every study opened or saved lately (the last 50), found by its name or its folder. */
import { useState } from "react";
import type { RecentItem } from "../../api";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { useEscape } from "../Overlays";

export default function AllStudies({ items, open, onClose }: { items: RecentItem[]; open: (path: string) => void; onClose: () => void }) {
  const t = useT();
  const [find, setFind] = useState("");
  useEscape(onClose);
  const q = find.trim().toLowerCase();
  const got = items.filter((x) => !q || x.path.toLowerCase().includes(q));
  return (
    <div className="scrim" onMouseDown={onClose}>
      <div className="dialog sv-all" role="dialog" aria-label={t("svAll")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("svAll")}</h2><button className="iconbtn" onClick={onClose} aria-label={t("close")}><Icon.X /></button></div>
        <div className="sv-all-find"><input type="search" autoFocus aria-label={t("svAllFind")} placeholder={t("svAllFind")} value={find} onChange={(e) => setFind(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && got[0]) open(got[0].path); }} /></div>
        <div className="dialog-body">
          {!got.length && <p className="empty-note">{t("svAllNone")}</p>}
          {got.map((x) => (
            <button key={x.path} className="sv-all-row" title={x.path} onClick={() => open(x.path)}>
              <b><bdi>{x.name.replace(/\.(svstudy\.json|svsweep)$/i, "")}</bdi></b><span className="hint" dir="ltr">{x.folder}</span>
            </button>))}
        </div>
      </div>
    </div>
  );
}
