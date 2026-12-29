/* SAVE-1 B2: every study opened or saved lately (the last 50), found by its name or its folder. FIN-1 B1: two or three of them
   ticked and compared; with `first` (File ▾ Compare with another study…) the open study is one of them and a press on a row ticks it. */
import { useState } from "react";
import type { RecentItem } from "../../api";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { pickPaths } from "../../store";
import { nameIn } from "../../i18n/drawn";
import { MOST_COMPARED, compareStudies, type AskedStudy } from "../../sweeps/compareAsk";
import { notifyError } from "../../sweeps/notify";
import { samePath } from "../../sweeps/state";
import { useEscape } from "../Overlays";
import "./compare.css";

const plain = (name: string) => name.replace(/\.(svstudy\.json|svsweep)$/i, "");
const isStudy = (path: string) => /\.svstudy\.json$/i.test(path);

export default function AllStudies({ items, open, onClose, first = null }: { items: RecentItem[]; open?: (path: string) => void; onClose: () => void; first?: AskedStudy | null }) {
  const t = useT();
  const [find, setFind] = useState("");
  const [ticked, setTicked] = useState<AskedStudy[]>([]);
  useEscape(onClose);
  const q = find.trim().toLowerCase();
  const got = items.filter((x) => (!q || x.path.toLowerCase().includes(q)) && !(first?.path && samePath(first.path, x.path)));
  // (one from a file is not in the list of the last ones: it is shown with what was ticked)
  const more = ticked.filter((x) => !items.some((y) => y.path === x.path));
  const all = [...(first ? [first] : []), ...ticked], full = all.length >= MOST_COMPARED;
  const has = (path: string) => ticked.some((x) => x.path === path);
  const tick = (path: string, name: string) => setTicked((s) => (s.some((x) => x.path === path) ? s.filter((x) => x.path !== path) : full ? s : [...s, { path, name: plain(name) }]));
  const fromFile = async () => {
    const got = await pickPaths({ mode: "open", title: t("stcTitle"), exts: [".svstudy.json"] });
    setTicked((s) => [...s, ...got.filter((p) => !s.some((x) => x.path === p) && !(first && samePath(first.path, p))).map((p) => ({ path: p, name: plain(p.split(/[\\/]/).pop() ?? p) }))].slice(0, MOST_COMPARED - (first ? 1 : 0)));
  };
  const title = t(open ? "svAll" : "stcTitle");
  const row = (path: string, name: string, folder: string) => {
    const on = has(path), can = isStudy(path), why = !can ? t("stcView") : !on && full ? t("stcMost") : "";
    return (
      <div key={path} className="stc-pick" data-on={on ? "1" : undefined}>
        <input type="checkbox" checked={on} disabled={!!why} title={why || undefined} aria-label={t("stcTick", { name: nameIn(plain(name)) })} onChange={() => tick(path, name)} />
        <button className="sv-all-row" title={path} disabled={!open && !!why} onClick={() => (open ? open(path) : tick(path, name))}>
          <b><bdi>{plain(name)}</bdi></b><span className="hint" dir="ltr">{folder}</span>
        </button>
      </div>);
  };
  return (
    <div className="scrim" onMouseDown={onClose}>
      <div className="dialog sv-all" role="dialog" aria-label={title} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{title}</h2><button className="iconbtn" onClick={onClose} aria-label={t("close")}><Icon.X /></button></div>
        {first && <p className="stc-first">{t("stcPickFirst", { name: nameIn(first.name || t("stcTitle")) })}</p>}
        <div className="sv-all-find"><input type="search" autoFocus aria-label={t("svAllFind")} placeholder={t("svAllFind")} value={find} onChange={(e) => setFind(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && got[0]) { if (open) open(got[0].path); else if (isStudy(got[0].path)) tick(got[0].path, got[0].name); } }} /></div>
        <div className="dialog-body">
          {!got.length && !more.length && <p className="empty-note">{t("svAllNone")}</p>}
          {more.map((x) => row(x.path, x.name, x.path.replace(/[\\/][^\\/]*$/, "")))}
          {got.map((x) => row(x.path, x.name, x.folder))}
        </div>
        <div className="dialog-foot">
          <span className="hint">{t(first ? "stcPickOther" : "stcPickHint")}</span>
          <button className="btn ghost stc-file" disabled={full} onClick={() => { void fromFile().catch(notifyError); }}>{t("stcFromFile")}</button>
          <button className="btn primary stc-go" disabled={all.length < 2} onClick={() => { onClose(); compareStudies(all); }}>{t("stcGo")}</button>
        </div>
      </div>
    </div>
  );
}
