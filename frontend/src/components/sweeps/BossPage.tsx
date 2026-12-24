/* *Page for the boss* (h3, T): one click makes the page (sweeps/bossParts.ts) and shows it as it will be sent; my name and what
   I add are typed beside it and are in the page at once. Saved as a page, PDF or Word, or printed. */
import { useEffect, useMemo, useRef, useState } from "react";
import { useT } from "../../i18n";
import { getPref, setPref } from "../../prefs";
import { pickPath, useApp } from "../../store";
import { api } from "../../api";
import { runJob } from "../../files";
import { docBody } from "../../reportDoc";
import { fileBase } from "../../reportReady";
import { sweepApi } from "../../sweeps/api";
import { setScreen } from "../../sweeps/screen";
import { useConclusion } from "../../sweeps/conclusion";
import { notifyError } from "../../sweeps/notify";
import { useSweeps, type Study } from "../../sweeps/state";
import { putInReport } from "../../sweeps/reportPart";
import { pageKey, bossFacts, bossHtml, bossMarkdown, bossParts, pngOf, type BossFacts } from "../../sweeps/bossParts";
import { studyFileName, useStudyPanel } from "../../sweeps/studyStore";
import { openMenu, useEscape } from "../Overlays";

const PRINT = "<script>window.addEventListener('message',function(e){if(e.data==='sv-print'){window.print()}})</script>";
const NAME_KEY = "sv3.bossName", HOW_KEY = "sv3.bossHow", W = 788, H = 300;

export default function BossPage({ study, onClose }: { study: Study; onClose: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const file = useStudyPanel((x) => (x.open && !x.demo && study.studyTable ? x.study : null));
  const { c, busy, error } = useConclusion(study);
  const [mine, setMine] = useState(study.view.conclusion ?? ""), [name, setName] = useState(() => getPref(NAME_KEY) ?? "");
  const [how, setHow] = useState(() => getPref(HOW_KEY) === "1");
  const [facts, setFacts] = useState<BossFacts | null>(null);
  const frame = useRef<HTMLIFrameElement>(null);
  const close = () => { const x = mine.trim() || undefined; if (x !== study.view.conclusion) useSweeps.getState().setView({ conclusion: x }); setPref(NAME_KEY, name.trim()); onClose(); };
  useEscape(close);
  // read once: the page is of the answer that was on screen when it was asked for
  useEffect(() => { bossFacts(study).then(setFacts).catch((e) => { notifyError(e); onClose(); }); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const ready = !!facts && (!!c || (!busy && !!error) || !study.question.goal);
  const parts = useMemo(() => (ready && facts ? bossParts(t, lang, study, c, facts, { name, mine, file, how, path: file ? studyFileName() : undefined }) : null), [ready, facts, t, lang, study, c, name, mine, file, how]);
  const made = useMemo(() => (parts ? bossHtml(parts, lang, t("bpHow")) : ""), [parts, lang, t]);
  // the page on screen is drawn again when the typing rests, not at every key
  const [html, setHtml] = useState("");
  useEffect(() => { const h = window.setTimeout(() => setHtml(made), html ? 350 : 0); return () => window.clearTimeout(h); }, [made]);   // eslint-disable-line react-hooks/exhaustive-deps
  const save = async (format: "html" | "pdf" | "docx") => {
    if (!parts) return;
    const ext = `.${format}`;
    const path = await pickPath({ mode: "save", title: t("tpBoss"), exts: [ext], defaultName: (fileBase(parts.title.replace(/[\u2066-\u2069?]/g, "")) || "sweep") + ext });
    if (!path) return;
    let r: { path: string } | null;
    if (format === "html") r = await sweepApi.saveText(path, made);
    else {
      const png = parts.svg ? await pngOf(parts.svg({ w: W, h: H }), W, H) : "";
      const { body } = await docBody(format, "", bossMarkdown(parts, png, t("bpHow")));
      r = await runJob<{ path: string }>("report", { ...body, lang, path }, t("creatingReport"));
    }
    if (!r) return;
    const at = r.path;
    setScreen(study.tableId, { page: { time: new Date().toLocaleTimeString(lang === "he" ? "he-IL" : "en-GB", { hour: "2-digit", minute: "2-digit" }), ...pageKey(study, c) } });
    useSweeps.getState().journal("report", { path: at });
    useApp.getState().toast({ kind: "info", text: t("savedTo", { path: at }), ms: 12000, ...(format === "html" ? { action: { label: t("replayOpen"), run: () => { void api.openPage(at).catch(() => {}); } } } : {}) });
  };
  const saveMenu = (e: React.MouseEvent) => {
    const r = e.currentTarget.getBoundingClientRect(), item = (label: string, f: "html" | "pdf" | "docx") => ({ label, run: () => { void save(f).catch(notifyError); } });
    openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, [item("HTML", "html"), item("PDF", "pdf"), item("Word", "docx")]);
  };
  return (
    <div className="scrim tp-boss-scrim" onMouseDown={close}>
      <div className="dialog tp-boss-page" role="dialog" aria-label={t("tpBoss")} data-busy={html && html === made ? "0" : "1"} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("tpBoss")}</h2>
          <button className="btn ghost sm tp-boss-report" title={t("swReportHint")} onClick={() => { close(); void putInReport(); }}>{t("tpBossReport")}</button>
          <button className="btn outline sm" disabled={!html} onClick={() => frame.current?.contentWindow?.postMessage("sv-print", "*")}>{t("tpBossPrint")}</button>
          <button className="btn primary sm" disabled={!html} onClick={saveMenu}>{t("tpBossSave")} ▾</button>
          <button className="iconbtn" onClick={close} aria-label={t("close")}>×</button></div>
        <div className="tp-boss-mine"><label><span>{t("bpName")}</span><input className="input" value={name} onChange={(e) => setName(e.target.value)} /></label>
          <label className="wide"><span>{t("tpBossMine")}</span><textarea rows={1} value={mine} title={t("tpBossPh")} onChange={(e) => setMine(e.target.value)} /></label>
          <label className="tp-boss-how"><input type="checkbox" checked={how} onChange={(e) => { setHow(e.target.checked); setPref(HOW_KEY, e.target.checked ? "1" : ""); }} /> <span>{t("bpHowAsk")}</span></label></div>
        {html ? <iframe ref={frame} className="tp-boss-frame" title={t("tpBoss")} sandbox="allow-scripts allow-modals" srcDoc={html.replace("</body>", `${PRINT}</body>`)} /> : <p className="hint tp-boss-frame">{t("tpBossMaking")}</p>}
      </div>
    </div>
  );
}
