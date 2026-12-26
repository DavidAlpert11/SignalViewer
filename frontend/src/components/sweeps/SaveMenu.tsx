/* H2 (owner, 2026-12-23: "what can be saved?"): one *Save ▾* at the end of the area's bar - the study, a template, files
   for others, each saying what is in it, and when the study was last saved. Its last line, *From a template…*: the one place
   a set-up is taken into the study in hand (SetupDialog; for a table opened alone, its templates). */
import { marked } from "../../i18n/drawn";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { onStudy } from "../../sweeps/keptStudies";
import { useApp } from "../../store";
import { useT, type TFn } from "../../i18n";
import { saveStudy } from "../../sweeps/fileMenu";
import { saveTemplate } from "../../sweeps/setups";
import { useSweeps } from "../../sweeps/state";
import { loadTemplateFile, saveTemplateFile } from "../../sweeps/templateFile";
import { isUnsaved, studyFileName, studyNeedsFile } from "../../sweeps/studyStore";

/** "Saved at 12:40 in my_study.svstudy.json - changed since". */
function savedLine(t: TFn, lang: string): string {
  const st = useSweeps.getState(), c = st.common, table = st.studies[st.active];
  if (!onStudy(st) || !studyNeedsFile(c)) {
    return table?.savedAs ? t("ssSavedAs", { name: marked`\u2068${table.savedAs}\u2069` }) : t(onStudy(st) ? "ssSavedNot" : "ssSavedKept");
  }
  if (!c.path) return t("ssSavedNot");
  const name = marked`\u2068${studyFileName(c)}\u2069`;
  const said = c.savedAt ? t(c.savedItself ? "ssSavedItself" : "ssSavedAt", { name, time: new Date(c.savedAt).toLocaleTimeString(lang === "he" ? "he-IL" : "en-GB", { hour: "2-digit", minute: "2-digit" }) }) : t("ssSavedAs", { name });
  return isUnsaved(c) ? `${said}, ${t("ssSavedSince")}` : said;
}

export default function SaveMenu() {
  const t = useT();
  const [at, setAt] = useState<DOMRect | null>(null);
  const table = useSweeps((s) => !!s.studies[s.active]), common = useSweeps((s) => s.common);
  const on = useSweeps(onStudy);
  if ((!table && !common.open) || common.demo) return null;
  return (
    <span className="sa-tools">
      <button className="btn outline sm sa-open" aria-haspopup="menu" aria-expanded={!!at} title={t("ssSaveTip")} onMouseDown={(e) => e.stopPropagation()}
        onClick={(e) => setAt(at ? null : e.currentTarget.getBoundingClientRect())}>{t("ssSave")} ▾</button>
      {at && <SaveBox at={at} table={table} whole={on} onClose={() => setAt(null)} />}
    </span>
  );
}

function SaveBox({ at, table, whole, onClose }: { at: DOMRect; table: boolean; whole: boolean; onClose: () => void }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.querySelector<HTMLElement>("button")?.focus();
    const off = (e: Event) => { if (!box.current?.contains(e.target as Node)) onClose(); };
    const keys = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.stopPropagation(); onClose(); return; }
      if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
      e.preventDefault(); e.stopPropagation();
      const rows = [...box.current!.querySelectorAll<HTMLElement>("button:not(:disabled)")], i = rows.indexOf(document.activeElement as HTMLElement);
      rows[(i + (e.key === "ArrowDown" ? 1 : -1) + rows.length) % rows.length]?.focus();
    };
    window.addEventListener("mousedown", off); window.addEventListener("keydown", keys, true);
    return () => { window.removeEventListener("mousedown", off); window.removeEventListener("keydown", keys, true); };
  }, [onClose]);
  const w = 340, start = lang === "he" ? at.left : at.right - w;
  const row = (id: string, title: string, what: string, run: () => void, off = false, extra?: string) => (
    <button role="menuitem" className="sa-row" data-save={id} disabled={off} onClick={() => { onClose(); run(); }}>
      <b>{title}</b><span className="hint">{what}</span>{extra && <span className="hint sa-when">{extra}</span>}</button>
  );
  // (in the page's body: the bar scrolls sideways and would clip it)
  return createPortal(
    <div className="popover sa-box" ref={box} role="menu" aria-label={t("ssSave")} style={{ top: at.bottom + 4, left: Math.max(8, Math.min(start, window.innerWidth - w - 8)), width: w }}>
      {row("study", t("ssSaveStudy"), t("ssSaveStudyWhat"), () => { void saveStudy(t); }, false, savedLine(t, lang))}
      {row("template", t("ssSaveTpl"), t(whole ? "ssSaveTplWhat" : "ssSaveTplTableWhat"), () => { void saveTemplate(t); })}
      {row("export", t("ssSaveExport"), t(table ? "ssSaveExportWhat" : "ssSaveExportNone"), () => useSweeps.setState({ exportOpen: true }))}
      <div className="menu-sep" />
      {table && !whole && row("tplfile", t("ssTplFile"), t("ssTplFileWhat"), () => { void saveTemplateFile(t, useSweeps.getState().studies[useSweeps.getState().active]); })}
      {table && !whole && row("tplload", t("ssTplLoad"), t("ssTplLoadWhat"), () => { void loadTemplateFile(t); })}
      {row("from", t("ssSetup"), t("ssSetupTip"), () => useSweeps.setState({ templatesOpen: true }))}
    </div>, document.body);
}
