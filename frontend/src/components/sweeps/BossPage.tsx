/* *Page for the boss* (h3), in Results' first line: one click makes the page (sweeps/bossText.ts) and shows it; my conclusion
   is typed beside it and is in the page at once. Saved as a page, PDF or Word, or printed, by the report's own ways. */
import { useEffect, useRef, useState } from "react";
import { useT } from "../../i18n";
import { pickPath, useApp } from "../../store";
import { api } from "../../api";
import { runJob } from "../../files";
import { docBody } from "../../reportDoc";
import { fileBase } from "../../reportReady";
import { notifyError } from "../../sweeps/notify";
import { useSweeps, type Study } from "../../sweeps/state";
import { putInReport } from "../../sweeps/reportPart";
import { bossFacts, bossQuestion, bossText, type BossFacts } from "../../sweeps/bossText";
import { openMenu, useEscape } from "../Overlays";

export default function BossPage({ study, main }: { study: Study; main?: boolean }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  if (!study.answer) return null;
  return <><button className={main ? "btn primary sw-main-act tp-boss" : "btn outline tp-boss"} data-act="boss" title={t("tpBossTip")} onClick={() => setOpen(true)}>{t("tpBoss")}</button>
    {open && <BossDialog study={study} onClose={() => setOpen(false)} />}</>;
}

const PRINT = "<script>window.addEventListener('message',function(e){if(e.data==='sv-print')window.print()})</script>";

function BossDialog({ study, onClose }: { study: Study; onClose: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const [mine, setMine] = useState(study.view.conclusion ?? "");
  const [facts, setFacts] = useState<BossFacts | null>(null);
  const [html, setHtml] = useState("");
  const [busy, setBusy] = useState(true);
  const frame = useRef<HTMLIFrameElement>(null);
  const seq = useRef(0);
  const close = () => { useSweeps.getState().setView({ conclusion: mine.trim() || undefined }); onClose(); };
  useEscape(close);
  // read once: the page is of the answer that was on screen when it was asked for
  useEffect(() => { bossFacts(study).then(setFacts).catch((e) => { notifyError(e); onClose(); }); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  // (a name held in its own order is for a Hebrew line; an English page has no need of the marks)
  const made = facts ? bossText(t, study, facts, mine) : "", text = lang === "en" ? made.replace(/[\u2066-\u2069]/g, "") : made;
  useEffect(() => {
    if (!text) return;
    const my = ++seq.current;
    const h = window.setTimeout(async () => {
      setBusy(true);
      try { const { body } = await docBody("html", "", text, true); const r = await api.reportPreview({ ...body, lang }); if (my === seq.current) setHtml(r.html ?? ""); }
      catch (e) { if (my === seq.current) notifyError(e); }
      finally { if (my === seq.current) setBusy(false); }
    }, html ? 500 : 0);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the text is all it is made of
  }, [text]);
  const save = async (format: "html" | "pdf" | "docx") => {
    const ext = `.${format}`;
    const path = await pickPath({ mode: "save", title: t("tpBoss"), exts: [ext], defaultName: (fileBase(bossQuestion(t, study).replace(/[\u2066-\u2069?]/g, "")) || "sweep") + ext });
    if (!path) return;
    const { body } = await docBody(format, "", text);
    const r = await runJob<{ path: string }>("report", { ...body, lang, path }, t("creatingReport"));
    if (!r) return;
    useSweeps.getState().journal("report", { path: r.path });
    useApp.getState().toast({ kind: "info", text: t("savedTo", { path: r.path }), ms: 12000, ...(format === "html" ? { action: { label: t("replayOpen"), run: () => { void api.openPage(r.path).catch(() => {}); } } } : {}) });
  };
  const saveMenu = (e: React.MouseEvent) => {
    const r = e.currentTarget.getBoundingClientRect(), item = (label: string, f: "html" | "pdf" | "docx") => ({ label, run: () => { void save(f).catch(notifyError); } });
    openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, [item("HTML", "html"), item("PDF", "pdf"), item("Word", "docx")]);
  };
  return (
    <div className="scrim tp-boss-scrim" onMouseDown={close}>
      <div className="dialog tp-boss-page" role="dialog" aria-label={t("tpBoss")} data-busy={busy ? "1" : "0"} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("tpBoss")}</h2>
          <button className="btn ghost sm tp-boss-report" title={t("swReportHint")} onClick={() => { close(); void putInReport(); }}>{t("tpBossReport")}</button>
          <button className="btn outline sm" disabled={!html} onClick={() => frame.current?.contentWindow?.postMessage("sv-print", "*")}>{t("tpBossPrint")}</button>
          <button className="btn primary sm" disabled={!facts} onClick={saveMenu}>{t("tpBossSave")} ▾</button>
          <button className="iconbtn" onClick={close} aria-label={t("close")}>×</button></div>
        <label className="tp-boss-mine"><b>{t("tpBossMine")}</b><textarea rows={2} value={mine} onChange={(e) => setMine(e.target.value)} /><span className="hint">{t("tpBossPh")}</span></label>
        {html ? <iframe ref={frame} className="tp-boss-frame" title={t("tpBoss")} sandbox="allow-scripts allow-modals" srcDoc={html.replace("</body>", `${PRINT}</body>`)} /> : <p className="hint tp-boss-frame">{t("tpBossMaking")}</p>}
      </div>
    </div>
  );
}
