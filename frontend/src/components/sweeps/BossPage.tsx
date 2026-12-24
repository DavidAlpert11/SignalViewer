/* *Page for the boss* (h3, T, J16): one click shows the page as it will be sent - the server's own (svcore/sweep/boss_page.py), the one
   that is saved, printed, and written by the command line; my name and what I add are typed beside it and are in it at once. */
import { useCallback, useEffect, useRef, useState } from "react";
import { useT } from "../../i18n";
import { getPref, setPref } from "../../prefs";
import { pickPath, useApp } from "../../store";
import { api } from "../../api";
import { fileBase } from "../../reportReady";
import { sweepApi } from "../../sweeps/api";
import { bossAsk, FRAME, pageKey } from "../../sweeps/bossPage";
import { setScreen } from "../../sweeps/screen";
import { ownWords, setOwnWords, useConclusion } from "../../sweeps/conclusion";
import { notifyError } from "../../sweeps/notify";
import { useSweeps, type Study } from "../../sweeps/state";
import { putInReport } from "../../sweeps/reportPart";
import { openMenu, useEscape } from "../Overlays";

const NAME_KEY = "sv3.bossName", HOW_KEY = "sv3.bossHow";
interface Made { n: number; html: string; file: string; height: number }

export default function BossPage({ study, onClose }: { study: Study; onClose: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const { c } = useConclusion(study);
  const [mine, setMine] = useState(() => ownWords(study)), [name, setName] = useState(() => getPref(NAME_KEY) ?? "");
  const [how, setHow] = useState(() => getPref(HOW_KEY) === "1");
  // the page on screen, and the next one while it is drawn under it: the first gives its place only to a whole one - no blink
  const [pages, setPages] = useState<Made[]>([]), [drawn, setDrawn] = useState(""), [saving, setSaving] = useState(false);
  const asked = useRef(0), frames = useRef(new Map<number, HTMLIFrameElement>());
  const close = () => { setOwnWords(study, mine.trim()); setPref(NAME_KEY, name.trim()); onClose(); };
  useEscape(close);
  // the page is of the answer that was on screen when it was asked for
  const [of] = useState(study);
  const ask = useCallback(() => bossAsk(of, lang, { name, mine, how }), [of, lang, name, mine, how]);
  const key = JSON.stringify([lang, name.trim(), mine.trim(), how]);
  const shown = useRef(onClose);
  useEffect(() => { shown.current = onClose; }, [onClose]);
  useEffect(() => {                                           // asked again when the typing rests, not at every key
    const n = ++asked.current;
    const h = window.setTimeout(() => {
      sweepApi.boss(ask()).then((r) => { if (n === asked.current) { setPages((x) => [...x.filter((y) => y.height > 0).slice(-1), { n, html: r.html.replace("</body>", `${FRAME}</body>`), file: r.file, height: 0 }]); setDrawn(key); } })
        .catch((e) => { if (n !== asked.current) return; notifyError(e); if (n === 1) shown.current(); });
    }, n === 1 ? 0 : 350);
    return () => window.clearTimeout(h);
  }, [ask, key]);
  useEffect(() => {
    const on = (e: MessageEvent) => {
      const height = (e.data as { svBoss?: unknown } | null)?.svBoss, from = [...frames.current].find(([, f]) => f.contentWindow === e.source)?.[0];
      if (typeof height !== "number" || !(height > 0) || from === undefined) return;
      setPages((x) => x.filter((y) => y.n >= from).map((y) => (y.n === from ? { ...y, height } : y)));
    };
    window.addEventListener("message", on);
    return () => window.removeEventListener("message", on);
  }, []);
  const front = [...pages].reverse().find((x) => x.height > 0), last = pages.at(-1), ready = !!front && front === last && drawn === key;
  const save = async (format: "html" | "pdf" | "docx") => {
    const ext = `.${format}`;
    const path = await pickPath({ mode: "save", title: t("tpBoss"), exts: [ext], defaultName: (fileBase((last?.file ?? "").replaceAll("?", "")) || "sweep") + ext });
    if (!path) return;
    setSaving(true);
    try {
      const at = (await sweepApi.bossSave(ask(), path)).path;
      setScreen(study.tableId, { page: { time: new Date().toLocaleTimeString(lang === "he" ? "he-IL" : "en-GB", { hour: "2-digit", minute: "2-digit" }), ...pageKey(study, c) } });
      useSweeps.getState().journal("report", { path: at });
      useApp.getState().toast({ kind: "info", text: t("savedTo", { path: at }), ms: 12000, ...(format === "html" ? { action: { label: t("replayOpen"), run: () => { void api.openPage(at).catch(() => {}); } } } : {}) });
    } finally { setSaving(false); }
  };
  const saveMenu = (e: React.MouseEvent) => {
    const r = e.currentTarget.getBoundingClientRect(), item = (label: string, f: "html" | "pdf" | "docx") => ({ label, run: () => { void save(f).catch(notifyError); } });
    openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, [item("HTML", "html"), item("PDF", "pdf"), item("Word", "docx")]);
  };
  return (
    <div className="scrim tp-boss-scrim" onMouseDown={close}>
      <div className="dialog tp-boss-page" role="dialog" aria-label={t("tpBoss")} data-busy={ready ? "0" : "1"} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("tpBoss")}</h2>
          <button className="btn ghost sm tp-boss-report" title={t("swReportHint")} onClick={() => { close(); void putInReport(); }}>{t("tpBossReport")}</button>
          <button className="btn outline sm" disabled={!ready} onClick={() => front && frames.current.get(front.n)?.contentWindow?.postMessage("sv-print", "*")}>{t("tpBossPrint")}</button>
          <button className="btn primary sm" disabled={!front || saving} onClick={saveMenu}>{saving ? t("creatingReport") : `${t("tpBossSave")} ▾`}</button>
          <button className="iconbtn" onClick={close} aria-label={t("close")}>×</button></div>
        <div className="tp-boss-mine"><label><span>{t("bpName")}</span><input className="input" value={name} onChange={(e) => setName(e.target.value)} /></label>
          <label className="wide"><span>{t("tpBossMine")}</span><textarea rows={1} value={mine} title={t("tpBossPh")} onChange={(e) => setMine(e.target.value)} /></label>
          <label className="tp-boss-how"><input type="checkbox" checked={how} onChange={(e) => { setHow(e.target.checked); setPref(HOW_KEY, e.target.checked ? "1" : ""); }} /> <span>{t("bpHowAsk")}</span></label></div>
        <div className="tp-boss-room">
          {!front && <p className="hint">{t("tpBossMaking")}</p>}
          {pages.map((x) => <iframe key={x.n} ref={(f) => { if (f) frames.current.set(x.n, f); else frames.current.delete(x.n); }} className={x === front ? "tp-boss-frame" : "tp-boss-next"} title={t("tpBoss")} aria-hidden={x !== front}
            sandbox="allow-scripts allow-modals" srcDoc={x.html} style={x.height ? { height: x.height } : undefined} />)}</div>
      </div>
    </div>
  );
}
