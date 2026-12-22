/* MR9: the Inspector's ƒ section - the selected line(s)' change (its steps) or how a made signal is made, with the same
   actions as the legend's and the file list's right-click (fxActions.ts: one set, three entry points). */
import { useApp } from "../store";
import { useT } from "../i18n";
import { fxGroups } from "../fxActions";
import { gridNote } from "../quickOps";
import { openMenu } from "./Overlays";

export default function FxSection() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);          // re-drawn when a change or a made signal changes
  const sigKey = useApp((s) => (s.multi.length > 1 ? s.multi.map((m) => m.sig) : s.selected ? [s.selected.sig] : []).join("|"));
  const ids = sigKey ? Array.from(new Set(sigKey.split("|"))) : [];
  const groups = ids.length ? fxGroups(ids) : [];
  if (!groups.length) return null;
  return (
    <div className="section fx-section">
      <h3><span className="eyebrow">{t("mrfSection")}</span></h3>
      {groups.map((g) => (
        <div key={g.kind} className={`fx-group fx-${g.kind}`}>
          <p className="fx-title">{g.title}</p>
          {g.lines.length > 0 && <div className="fx-steps" dir="ltr">{g.lines.map((l, i) => <div key={i}>{l}</div>)}</div>}
          {g.kind === "made" && g.ids.length === 1 && gridNote(g.ids[0], runs, lang) && <p className="hint">{gridNote(g.ids[0], runs, lang)}</p>}
          <div className="arow wrap">
            {g.actions.map((a) => (
              <button key={a.id} className={`btn outline fx-act-${a.id}${a.danger ? " danger" : ""}${a.items ? " caret" : ""}`} disabled={a.disabled}
                onClick={a.items ? (e) => openMenu(e, a.items!) : a.run}>{a.label}</button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
