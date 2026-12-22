import { Fragment, useEffect, useRef, useState } from "react";
import { api, type LibraryItem, type LinkStatus, type MavStatus } from "../api";
import { copyText } from "../errorReport";
import { fmtNum, useT } from "../i18n";
import { linkListen, linkStop } from "../link";
import { mavlinkConnect, mavlinkDisconnect } from "../mavlink";
import { getPref, setPref } from "../prefs";
import { pickPath, useApp } from "../store";
import type { Structure } from "../store/model";

/* LM-1: the live links in one place - File ▾ → Live links and settings… (and the pills beside Live). One form connects
   any link: what the messages are (bytes, a structure of the library, MAVLink, a structure file) and the connection;
   a running link shows what arrives, the file it records to (Show in folder / Copy the path) and its Stop. The options
   of following files are folded below. Before: two sections with two Connection boxes under "Live mode settings". */

/** A number with its unit, kept left to right inside a Hebrew line ("19 kB", not "kB 19"). */
export const ltr = (v: string) => `\u2066${v}\u2069`;

/** A translated line whose `ltr(...)` values are drawn as `<bdi dir="ltr">`. */
export function Bidi({ text }: { text: string }) {
  const parts = text.split(/\u2066([^\u2069]*)\u2069/);
  return <>{parts.map((p, i) => (i % 2 ? <bdi key={i} dir="ltr">{p}</bdi> : <Fragment key={i}>{p}</Fragment>))}</>;
}

export function fmtBytes(n: number, lang: "en" | "he"): string {
  if (n < 1000) return `${Math.round(n)} B`;
  if (n < 1e6) return `${fmtNum(n / 1000, lang, 3)} kB`;
  return `${fmtNum(n / 1e6, lang, 3)} MB`;
}

const fileName = (p: string) => p.split(/[\\/]/).pop() ?? p;
/** no data yet, or none in the last seconds */
export const linkQuiet = (s: { sinceData?: number | null }) => s.sinceData == null || s.sinceData > 3;

/** The pills beside Live: one per running link (MAVLink, a byte link) - what arrives now; a click opens the links. */
export function LinkPills({ onOpen }: { onOpen: () => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const mav = useApp((s) => s.mavlink);
  const link = useApp((s) => s.rawlink);
  return <>
    {mav?.running && (
      <button className={`btn mav-pill${linkQuiet(mav) ? " quiet" : ""}`} onClick={onOpen}
        title={linkQuiet(mav) ? t("mavNoData", { conn: mav.conn ?? "" }) : t("mavReceiving", { conn: mav.conn ?? "" })}>
        <span className="live-dot on" /><bdi dir="ltr">MAVLink{linkQuiet(mav) ? "" : ` ${fmtNum(mav.rate ?? 0, lang, 3)}/s`}</bdi>
      </button>
    )}
    {link?.running && (
      <button className={`btn mav-pill link-pill${linkQuiet(link) ? " quiet" : ""}`} onClick={onOpen}
        title={linkQuiet(link) ? t("lkPillQuiet", { conn: link.conn ?? "" }) : t("lkPillOn", { conn: link.conn ?? "" })}>
        <span className="live-dot on" />{t("lkPill")}{linkQuiet(link) ? "" : <>&nbsp;<bdi dir="ltr">{fmtBytes(link.rate ?? 0, lang)}/s</bdi></>}
      </button>
    )}
  </>;
}

/** Where a link's recording goes: the file's name (the whole path one hover away), Show in folder, Copy the path. */
function Recording({ path, which }: { path?: string; which: "link" | "mavlink" }) {
  const t = useT();
  if (!path) return null;
  const toast = useApp.getState().toast;
  return (
    <p className="hint link-rec">
      <span className="link-rec-name" title={path}>{t("lkRecTo")} <bdi dir="ltr">{fileName(path)}</bdi></span>
      <button className="btn sm ghost link-show" title={path}
        onClick={() => { api.linkReveal(which).catch((e) => toast({ kind: "error", text: String((e as Error).message) })); }}>{t("lkShowFolder")}</button>
      <button className="btn sm ghost link-copy" title={path}
        onClick={async () => { const ok = await copyText(path); toast({ kind: ok ? "info" : "error", text: t(ok ? "lkCopied" : "copyTextFailed"), ms: 2500 }); }}>{t("lkCopyPath")}</button>
    </p>
  );
}

function Running({ mav, link }: { mav: MavStatus | null; link: LinkStatus | null }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  return <>
    {link?.running && (
      <div className="link-card link-running" data-kind="link">
        <p className="mav-status"><span className={`live-dot on${linkQuiet(link) ? " quiet" : ""}`} /><bdi dir="ltr">{link.conn}{link.peer ? ` ← ${link.peer}` : ""}</bdi></p>
        <p className="hint link-stats">{link.sinceData == null ? t("lkWaiting")
          : <Bidi text={t("lkGot", { size: ltr(fmtBytes(link.bytes ?? 0, lang)), rate: ltr(`${fmtBytes(link.rate ?? 0, lang)}/s`) })} />}
          {link.error ? ` · ${link.error}` : ""}</p>
        <Recording path={link.path} which="link" />
        <button className="btn outline link-stop" onClick={() => linkStop()}>{t("linkStopBtn")}</button>
      </div>
    )}
    {mav?.running && (
      <div className="link-card link-running" data-kind="mavlink">
        <p className="mav-status"><span className={`live-dot on${linkQuiet(mav) ? " quiet" : ""}`} /><bdi dir="ltr">MAVLink · {mav.conn}</bdi></p>
        <p className="hint link-stats">{mav.sinceData == null ? t("mavWaiting")
          : <Bidi text={t("lkMavGot", { n: ltr(fmtNum(mav.frames ?? 0, lang, 6)), size: ltr(fmtBytes(mav.bytes ?? 0, lang)) })} />}
          {mav.error ? ` · ${mav.error}` : ""}</p>
        <Recording path={mav.path} which="mavlink" />
        <button className="btn outline mav-stop" onClick={() => mavlinkDisconnect()}>{t("mavDisconnect")}</button>
      </div>
    )}
  </>;
}

type Ports = { ports: { device: string; description: string }[]; presets: string[] };

/** One form for every link: the messages first (what is listened for), then the connection. */
function ConnectForm({ mavOn, linkOn }: { mavOn: boolean; linkOn: boolean }) {
  const t = useT();
  const keptRaw = useApp((s) => s.ws.messageStreams);
  const kept = keptRaw ?? [];
  // the saved connections are the two the app always kept (a MAVLink one and a byte link's): both still read
  const [connRaw, setConnRaw] = useState(() => getPref("sv3.linkConn") || "udp:127.0.0.1:5600");
  const [connMav, setConnMav] = useState(() => getPref("sv3.mavConn") || "udpin:127.0.0.1:14550");
  const [baudRaw, setBaudRaw] = useState(115200);
  const [baudMav, setBaudMav] = useState(57600);
  const [request, setRequest] = useState(false);
  const [busy, setBusy] = useState(false);
  const [raw, setRaw] = useState<Ports>({ ports: [], presets: [] });
  const [mavP, setMavP] = useState<Ports>({ ports: [], presets: [] });
  const [how, setHow] = useState<string>(linkOn ? "mav" : "none");     // none | lib:<key> | mav | file | kept:<i>:<label>
  const [file, setFile] = useState<{ path: string; structure: Structure } | null>(null);
  const [lib, setLib] = useState<LibraryItem[]>([]);                    // MSG3: the structure library (NMEA built in among them)
  useEffect(() => { api.linkPorts().then(setRaw).catch(() => {}); api.mavlinkPorts().then(setMavP).catch(() => {}); }, []);
  useEffect(() => { api.messagesLibrary().then((r) => setLib(r.items.filter((i) => !i.error))).catch(() => {}); }, []);
  // a kind whose link runs already cannot be started twice: the other kind is the one offered
  useEffect(() => { if (linkOn && how !== "mav") setHow("mav"); else if (mavOn && how === "mav") setHow("none"); }, [linkOn, mavOn, how]);
  const mav = how === "mav";
  const conn = mav ? connMav : connRaw;
  const setConn = mav ? setConnMav : setConnRaw;
  const serial = !(mav ? /^(udp|udpin|udpout|udpbcast|tcp|tcpin):/i : /^(udp|udpin|tcp|tcpin):/i).test(conn.trim());
  const keptOpts = kept.flatMap((m, i) => Object.entries(m.structures ?? {}).map(([lab, s]) => ({ key: `kept:${i}:${lab}`, label: `${s.name || lab} (${lab})`, s })));
  const choose = async (v: string) => {
    if (v === "file") {
      const p = await pickPath({ mode: "open", title: t("msgStructFile"), exts: [".json"] });
      if (!p) return;
      try { setFile({ path: p, structure: (await api.messagesStructure(p)).structure }); } catch (e) {
        useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); return;
      }
    }
    setHow(v);
  };
  const connect = async () => {
    setBusy(true);
    try {
      if (mav) {
        setPref("sv3.mavConn", conn.trim());
        await mavlinkConnect(conn.trim(), { baud: baudMav, request });
        return;
      }
      setPref("sv3.linkConn", conn.trim());
      let structure: Structure | null | undefined = null;
      try {
        structure = how.startsWith("lib:") ? (await api.messagesLibraryGet(how.slice(4))).structure : how === "file" ? file?.structure
          : keptOpts.find((o) => o.key === how)?.s ?? null;
      } catch (e) {
        useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
        return;
      }
      await linkListen(conn.trim(), { baud: baudRaw, structure });
    } finally { setBusy(false); }
  };
  const P = mav ? mavP : raw;
  return (
    <div className="mav-section link-section link-form" data-kind={mav ? "mavlink" : "link"}>
      <h3>{t(mavOn || linkOn ? "lkConnectMore" : "lkConnect")}</h3>
      <label>{t("linkStructure")}
        <select className="link-structure" value={how} onChange={(e) => void choose(e.target.value)}>
          <option value="none" disabled={linkOn}>{t("linkNone")}</option>
          {lib.map((i) => <option key={i.key} value={`lib:${i.key}`} disabled={linkOn}>{i.name}</option>)}
          <option value="mav" disabled={mavOn}>{t("lkMavlink")}</option>
          <option value="file" disabled={linkOn}>{file ? fileName(file.path) : t("linkFile")}</option>
          {keptOpts.map((o) => <option key={o.key} value={o.key} disabled={linkOn}>{o.label}</option>)}
        </select></label>
      <label>{t("mavConn")}
        <input list="link-conns" className="link-conn" value={conn} onChange={(e) => setConn(e.target.value)} spellCheck={false} dir="ltr" aria-label={t("mavConn")} />
        <datalist id="link-conns">
          {P.presets.map((p) => <option key={p} value={p} />)}
          {P.ports.map((p) => <option key={p.device} value={p.device}>{p.description}</option>)}
        </datalist></label>
      <p className="hint">{t(mav ? "mavConnHint" : "linkConnHint")}</p>
      {serial && <label>{t("mavBaud")}
        <select className="link-baud" value={mav ? baudMav : baudRaw} onChange={(e) => (mav ? setBaudMav : setBaudRaw)(Number(e.target.value))}>
          {(mav ? [57600, 115200, 230400, 460800, 921600] : [4800, 9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600]).map((b) => <option key={b} value={b}>{b}</option>)}
        </select></label>}
      {mav && <>
        <label className="acheck"><input type="checkbox" checked={request} onChange={(e) => setRequest(e.target.checked)} />{t("mavRequest")}</label>
        <p className="hint">{t("mavRequestHint")}</p>
      </>}
      <button className="btn primary link-listen" disabled={busy || !conn.trim()} onClick={connect}>{t(mav ? "mavConnect" : "linkListen")}</button>
    </div>
  );
}

export default function LiveLinks({ onClose }: { onClose: () => void }) {
  const anchor = (document.querySelector(".live-btn") ?? document.querySelector(".file-menu-btn"))?.getBoundingClientRect() ?? null;
  const t = useT();
  const box = useRef<HTMLDivElement>(null);
  const autoStop = useApp((s) => s.liveAutoStop);
  const newFiles = useApp((s) => s.liveNewFiles);
  const mav = useApp((s) => s.mavlink);
  const link = useApp((s) => s.rawlink);
  const mavOn = !!mav?.running, linkOn = !!link?.running;
  useEffect(() => {
    const off = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) onClose(); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };   // also when no control inside has focus
    window.addEventListener("mousedown", off);
    window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("mousedown", off); window.removeEventListener("keydown", esc); };
  }, [onClose]);
  const rtl = document.documentElement.dir === "rtl";
  // taller than the window: scroll inside, so "Listen" stays reachable
  const style: React.CSSProperties = anchor ? { position: "fixed", top: anchor.bottom + 6,
    maxHeight: `calc(100vh - ${anchor.bottom + 6 + 12}px)`, overflowY: "auto",
    ...(rtl ? { left: anchor.left } : { right: window.innerWidth - anchor.right }) } : {};
  return (
    <div className="popover live-pop" ref={box} style={style} role="dialog" aria-label={t("liveSettings")}>
      <h3>{t("liveSettings")}</h3>
      <Running mav={mav} link={link} />
      {!(mavOn && linkOn) && <ConnectForm mavOn={mavOn} linkOn={linkOn} />}
      {/* the choices made once about following files: folded ("Follow" itself acts on the plots - the StageBar's) */}
      <details className="live-files">
        <summary>{t("lkFiles")}</summary>
        <p className="hint">{t("liveExplain")}</p>
        <label>{t("liveAutoStop")}
          <select value={autoStop ?? ""} onChange={(e) => useApp.setState({ liveAutoStop: e.target.value ? Number(e.target.value) : null })}>
            {[10, 30, 60, 300, 900].map((v) => <option key={v} value={v}>{v < 60 ? `${v} ${t("seconds")}` : `${v / 60} ${t("minutes")}`}</option>)}
            <option value="">{t("never")}</option>
          </select></label>
        <p className="hint">{t("lkAutoStopLinks")}</p>
        <label>{t("liveNewFiles")}
          <select value={newFiles} onChange={(e) => useApp.setState({ liveNewFiles: e.target.value as "ask" | "auto" | "ignore" })}>
            <option value="ask">{t("newFilesAsk")}</option>
            <option value="auto">{t("newFilesAuto")}</option>
            <option value="ignore">{t("newFilesIgnore")}</option>
          </select></label>
      </details>
    </div>
  );
}
