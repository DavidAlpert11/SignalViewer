import { useEffect, useMemo, useRef, useState } from "react";
import { actions, useApp } from "../store";
import { fmtNum, ltr, useT } from "../i18n";
import { api, type AnomalyKind, type DecodingItem, type DecodingMatch, type LibraryItem, type StreamLink, type StreamRow, latest } from "../api";
import { DT_OFFER, applyDecoding, canTemplate, forgetStream, isMessageLog, justMade, keepChannels, messageTypes, saveDecodingTemplate } from "../messages";
import { countWords } from "../msgTiming";
import { Icon } from "../icons";
import { confirmAsk, openMenu } from "./Overlays";
import StreamEditor from "./StreamEditor";
import AddStream, { streamTitle } from "./AddStream";
import PanelFrame, { usePlace } from "../shell/PanelFrame";

/* MSG3 (owner, 2026-11-20: "organise all the message data - MAVLink, NMEA, general messages - in one central
   place"): the Messages panel. What is running now (a link, MAVLink - started and stopped in File ▾ → Live mode settings…), the byte
   streams of the open files (found by themselves or defined; each opens into its definition, its structure and the
   actions: plot the messages, make the recording, add to the report), the message types of the open logs (MAVLink
   .tlog, DataFlash .bin, .ulg, a link's recording: fields, count, rate) and the structure library. A signal's
   right-click *Decode as messages…* opens the panel on it (msgFocus). */
const bare = (id: string) => id.slice(id.indexOf("/") + 1);
/** a direction's label from its name: "tx_byte RX" -> "RX" (nothing for a stream that has only one) */
const dirLabel = (r: StreamRow) => { const b = bare(r.ids[0]); const rest = r.name.startsWith(b) ? r.name.slice(b.length).trim() : ""; return rest.startsWith("…") ? "" : rest; };
const hex = (v: number) => "0x" + v.toString(16).toUpperCase().padStart(2, "0");

export default function MessagesPanel() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const defs = useApp((s) => s.ws.messageStreams);
  const focus = useApp((s) => s.msgFocus);
  const link = useApp((s) => s.rawlink);
  const mav = useApp((s) => s.mavlink);
  const [rows, setRows] = useState<StreamRow[] | null>(null);
  const [links, setLinks] = useState<StreamLink[]>([]);
  const [lib, setLib] = useState<{ folder: string; items: LibraryItem[] } | null>(null);
  const [open, setOpen] = useState<string[]>([]);
  // streams added by hand (Add a stream, a signal's right-click) - listed though the app did not find them itself
  const [added, setAdded] = useState<string[]>([]);
  const [carries, setCarries] = useState<Record<string, "pair">>({});      // a pair said so in the form
  const [adding, setAdding] = useState<boolean | null>(null);             // the form; null: open while nothing is listed
  const [gen, setGen] = useState<Record<string, number>>({});         // a stream's editor started again (Start over)
  const body = useRef<HTMLDivElement>(null);
  const place = usePlace();
  const files = runs.filter((r) => r.format !== "derived");
  const scan = files.filter((r) => !isMessageLog(r) || r.importSettings?.format === "svraw");     // logs are decoded already
  const seen = scan.map((r) => `${r.id}:${r.version ?? ""}`).join("|") + JSON.stringify(defs ?? []);
  useEffect(() => {
    let live = true;
    if (!scan.length) { setRows([]); return; }
    setRows((r) => r ?? null);
    latest("msg-streams", () => api.messagesStreams(defs ?? [], scan.map((r) => r.id))).then((r) => { if (live) { setRows(r.streams); setLinks(r.links ?? []); } }).catch(() => { if (live) setRows([]); });
    return () => { live = false; };
  }, [seen]);                                  // eslint-disable-line react-hooks/exhaustive-deps
  const [decs, setDecs] = useState<DecodingItem[]>([]);
  const loadLib = () => { api.messagesLibrary().then(setLib).catch(() => {}); api.decodings().then((r) => setDecs(r.items)).catch(() => {}); };
  // 1.40: the decoding templates that fit an open file - offered like a channel, one click decodes the file
  const [fits, setFits] = useState<DecodingMatch[]>([]);
  const runIds = files.map((r) => r.id).join(",");
  useEffect(() => {
    let live = true;
    const ask = () => { api.decodingMatch(files.map((r) => r.id)).then((r) => { if (live) setFits(r.matches); }).catch(() => { if (live) setFits([]); }); };
    ask();
    const both = () => { ask(); loadLib(); };
    window.addEventListener("sv-decodings", both);
    return () => { live = false; window.removeEventListener("sv-decodings", both); };
  }, [runIds]);                                // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(loadLib, []);
  // MSG-1: the offers are cards in this panel's list - the same offers said as notices (made when the files opened)
  // would lie on top of the bytes: taken down while the panel is open
  const noticed = useApp((s) => s.toasts.some((x) => x.key?.startsWith(DT_OFFER)));
  useEffect(() => { if (noticed) useApp.setState((s) => ({ toasts: s.toasts.filter((x) => !x.key?.startsWith(DT_OFFER)) })); }, [noticed]);
  // a signal's right-click: its editor open, at the top of the view
  useEffect(() => {
    if (!focus) return;
    const key = focus.ids.join(",");
    if (focus.carries) setCarries((c) => ({ ...c, [key]: focus.carries! }));
    setAdding(false);
    setOpen((o) => [key, ...o.filter((k) => k !== key)]);
    setAdded((a) => (a.includes(key) ? a : [key, ...a]));
    useApp.setState({ msgFocus: null });
    window.setTimeout(() => body.current?.querySelector(`[data-key="${CSS.escape(key)}"]`)?.scrollIntoView({ block: "start" }), 50);
  }, [focus]);

  const groups = useMemo(() => {
    const by = new Map<string, StreamRow[]>();
    for (const r of rows ?? []) by.set(r.key, [...(by.get(r.key) ?? []), r]);
    for (const k of [...added, ...(defs ?? []).map((d) => d.sources.join(","))]) if (!by.has(k)) by.set(k, []);   // not found by itself
    // 1.40: only the streams of the files still open (a stream added by hand stayed listed after its file was closed)
    const isOpen = new Set(runs.map((r) => r.id));
    return [...by.entries()].filter(([k]) => k.split(",").every((id) => isOpen.has(id.slice(0, id.indexOf("/")))));
  }, [rows, added, defs, runs]);
  const logs = files.filter(isMessageLog).map((r) => ({ run: r, types: messageTypes(r.signals) })).filter((x) => x.types.length);
  const toggle = (k: string) => setOpen((o) => (o.includes(k) ? o.filter((x) => x !== k) : [...o, k]));
  const defined = new Set((defs ?? []).map((d) => d.sources.join(",")));
  const found = new Set((rows ?? []).map((r) => r.key));
  const toast = (text: string, undo: boolean) => useApp.getState().toast({ kind: "info", text, ...(undo ? { undoesWs: true, action: { label: t("undo"), run: () => useApp.getState().undo() } } : {}) });

  const listed = new Set(groups.flatMap(([k]) => k.split(",")));
  // CH1 / CH8: two streams that look like one link (names, or replies) - one channel in one click (kept at once)
  const held = new Set((defs ?? []).flatMap((d) => d.sources));            // kept: no longer offered (before the list reloads)
  const fileName = (id: string) => runs.find((r) => r.id === id.slice(0, id.indexOf("/")))?.name ?? "";
  const oneChannel = (ls: StreamLink[]) => {
    keepChannels(ls.map((l) => [l.tx, l.rx]));
    setAdded((a) => a.filter((k) => !ls.some((l) => k === l.tx || k === l.rx)));
    useApp.setState({ msgFocus: { ids: [ls[0].tx, ls[0].rx], carries: "pair" } });
    toast(t(ls.length > 1 ? "chMadeMany" : "chMade", { tx: bare(ls[0].tx), rx: bare(ls[0].rx), n: ls.length }), true);
  };
  // CH13: the same pair of names, one file each, offered once ("in 2 files") - one click makes the channel in each
  const offers = (() => {
    const by = new Map<string, StreamLink[]>();
    // UR10: a pair already listed as one stream (TX + RX, kept or being worked on) is no longer offered
    const paired = new Set(groups.map(([k]) => k));
    for (const l of links.filter((x) => !held.has(x.tx) && !held.has(x.rx) && !paired.has(`${x.tx},${x.rx}`))) {
      const one = l.why !== "clock" && l.tx.slice(0, l.tx.indexOf("/")) === l.rx.slice(0, l.rx.indexOf("/"));
      const k = one ? `${bare(l.tx)}|${bare(l.rx)}` : `${l.tx}|${l.rx}`;
      by.set(k, [...(by.get(k) ?? []), l]);
    }
    return [...by.values()];
  })();
  const nm = (id: string) => ltr(bare(id), lang);          // a signal's name inside a Hebrew sentence
  const formOpen = adding ?? (rows !== null && !groups.length);
  const streamMenu = (e: React.MouseEvent, key: string, ids: string[], title: string) => {
    const isDef = defined.has(key), isFound = found.has(key);
    const made = (defs ?? []).find((d) => d.sources.join(",") === key)?.made ?? [];
    const restart = () => { setGen((g) => ({ ...g, [key]: (g[key] ?? 0) + 1 })); };
    const kept = (defs ?? []).find((d) => d.sources.join(",") === key);
    openMenu(e, [
      { label: t(open.includes(key) ? "msgpFold" : "msgpOpen"), run: () => toggle(key) },
      { label: `${t("dtSaveMenu")}…`, disabled: !canTemplate(kept), run: () => { if (canTemplate(kept)) void saveDecodingTemplate(kept); } },
      { label: t("msgpStartOver"), disabled: !open.includes(key) && !isDef, run: async () => {
        if (isDef && !await confirmAsk(t("msgpStartOver"), t("msgpStartOverAsk", { name: title }) + (made.length ? " " + t("msgpMadeStays") : ""), t("msgpStartOver"), true)) return;
        forgetStream(ids); restart(); setOpen((o) => (o.includes(key) ? o : [...o, key]));
        if (isDef) toast(t("msgpStartedOver", { name: title }), true);
      } },
      { label: "", run: () => {}, sep: true },
      isFound
        ? { label: t("msgpForget"), danger: true, disabled: !isDef, run: async () => {
            if (!await confirmAsk(t("msgpForget"), t("msgpForgetAsk", { name: title }) + (made.length ? " " + t("msgpMadeStays") : ""), t("msgpForget"), true)) return;
            forgetStream(ids); restart(); setOpen((o) => o.filter((k) => k !== key));
            toast(t("msgpForgot", { name: title }), true);
          } }
        : { label: t("msgpRemove"), danger: true, run: async () => {
            if (isDef && !await confirmAsk(t("msgpRemove"), t("msgpRemoveAsk", { name: title }) + (made.length ? " " + t("msgpMadeStays") : ""), t("msgpRemove"), true)) return;
            forgetStream(ids); restart(); setOpen((o) => o.filter((k) => k !== key)); setAdded((a) => a.filter((k) => k !== key));
            toast(t("msgpRemoved", { name: title }), isDef);
          } },
    ]);
  };

  const page = place === "stage";
  // on the page one stream is worked on at a time (the main column); beside the plots each opens in place.
  // UR10 / R48-G2: nothing chosen yet - the first stream is open at once, never a page asking to choose one; a stream the
  // user chose (open[0]) is never overridden
  const current = page ? groups.find(([k]) => k === open[0]) ?? (!open.length ? groups[0] : undefined) : undefined;
  // MSG-1: the page shrinks beside the plots because the stream's own step 4 opened a tab (Make, Plot, Message timing):
  // the stream stays open, at step 4 - instead of every stream folded
  const worked = useRef<string | null>(null);
  const curKey = current?.[0] ?? null;
  useEffect(() => { if (page) worked.current = curKey; }, [page, curKey]);
  useEffect(() => {
    const key = worked.current;
    if (page || !key || !justMade(key)) return;      // only after one of its own step-4 actions opened the tab
    setOpen((o) => (o.includes(key) ? o : [key, ...o]));
    // the steps above fill in a moment later (the stream is read again) and would push step 4 away: followed until
    // they settle, or the user scrolls
    let ro: ResizeObserver | null = null;
    const stop = () => { ro?.disconnect(); ro = null; };
    const id = window.setTimeout(() => {
      const el = body.current?.querySelector(`[data-key="${CSS.escape(key)}"]`);
      if (!el) return;
      const go = () => (el.querySelector(".msg-step-4") ?? el).scrollIntoView({ block: "start" });
      go();
      ro = new ResizeObserver(go);
      ro.observe(el);
    }, 150);
    const end = window.setTimeout(stop, 6000);
    window.addEventListener("wheel", stop, { once: true, passive: true });
    window.addEventListener("pointerdown", stop, { once: true });
    return () => { window.clearTimeout(id); window.clearTimeout(end); stop(); window.removeEventListener("wheel", stop); window.removeEventListener("pointerdown", stop); };
  }, [page]);                                  // eslint-disable-line react-hooks/exhaustive-deps
  const pick = (k: string) => { setAdding(false); setOpen(page ? [k] : open.includes(k) ? open.filter((x) => x !== k) : [...open, k]); };
  // keyed by the stream too (1.40, owner 2026-11-29): on the page one editor is shown at a time - with the same key
  // for every stream, choosing another stream (the same name in a second file) kept the first one's definition
  // and results under the new title
  const editor = (key: string, ids: string[]) => <StreamEditor key={`${key}#${gen[key] ?? 0}`} ids={ids} carries={carries[key]} library={lib?.items ?? []} onLibrary={loadLib} />;
  const dirLines = (rs: StreamRow[]) => rs.map((r) => (
    <div key={r.name} className="msgp-dir">
      {r.error ? <span className="hint">⚠ {r.error}</span> : <>
        <span className="msgp-dir-line">{dirLabel(r) && <><b dir="ltr">{dirLabel(r)}</b>{" "}</>}
          <span className="msgp-count">{countWords({ found: r.found ?? r.count ?? 0, good: r.good ?? (r.count ?? 0) - (r.errors ?? 0), bad: r.bad ?? r.errors ?? 0, broken: r.broken ?? 0 },
            (k, v) => t(k as never, v), (n) => fmtNum(n, lang, 6))}</span> · <bdi dir="ltr">{r.header}</bdi>
          {r.checksum ? <> · <bdi dir="ltr">{r.checksum}</bdi></> : null}
          {" · "}{t("msgpTypes", { n: r.types?.length ?? 0 })}
          {r.anomalies && (r.anomalies.total
            ? <span className="msgp-anom" title={Object.entries(r.anomalies.counts).map(([k, n]) => `${t(`chK_${k as AnomalyKind}` as never)}: ${n}`).join("\n")}>
                {" · "}⚠ {t("chAnomalies", { n: fmtNum(r.anomalies.total, lang, 6) })}
                {r.anomalies.capture ? <span className="ch-chip-cap"> ({t("chChipCapture", { n: r.anomalies.capture })})</span> : null}</span>
            : <span className="msgp-anom ok">{" · "}✓ {t("chNoAnomalies")}</span>)}</span>
        {r.typed && <span className="msgp-types" dir="ltr">{(r.types ?? []).slice(0, 8).map((x) => (
          <span key={x.type} className="chip-s" title={`${x.count}`}>{r.text ? r.names?.[x.type] ?? x.type : hex(x.type)} {x.rate ? `${fmtNum(x.rate, lang, 3)} Hz` : `×${x.count}`}</span>))}</span>}
      </>}
    </div>
  ));
  const fileOf = (ids: string[], rs: StreamRow[]) => {
    const names = [...new Set(ids.map((id) => runs.find((r) => r.id === id.slice(0, id.indexOf("/")))?.name).filter(Boolean))];
    return names.length > 1 ? names.join(" + ") : rs[0]?.file ?? names[0];       // CH8: TX and RX from two files
  };

  const running = (link?.running || mav?.running) && (
    <section className="card info msgp-running">
      <h3 className="card-title">{t("msgpRunning")}</h3>
      {link?.running && <p className="card-meta msgp-link"><span className="live-dot on" /> <bdi dir="ltr">{link.conn}{link.peer ? ` ← ${link.peer}` : ""}</bdi>{" · "}
        {link.sinceData == null ? t("mavWaiting") : t("linkStats", { kb: Math.round((link.bytes ?? 0) / 1024), rate: Math.round(link.rate ?? 0) })}
        {link.error ? ` · ${link.error}` : ""}</p>}
      {mav?.running && <p className="card-meta msgp-mav"><span className="live-dot on" /> MAVLink <bdi dir="ltr">{mav.conn}</bdi>{" · "}
        {mav.sinceData == null ? t("mavWaiting") : t("msgpMavStats", { n: mav.frames ?? 0, kb: Math.round((mav.bytes ?? 0) / 1024) })}</p>}
      <p className="card-meta">{t("msgpRunningHint")}</p>
    </section>
  );
  const addForm = <AddStream files={files} listed={listed} open={formOpen && files.length > 0} onOpen={setAdding}
    onAdd={(ids, c) => { if (c === "pair") keepChannels([[ids[0], ids[1]]]); useApp.setState({ msgFocus: { ids, ...(c ? { carries: c } : {}) } }); }} />;

  const streams = (
    <section className="msgp-sec msgp-streams">
      <div className="msgp-sec-head">
        <h3 className="alist-head">{t("msgpStreams")}</h3>
        <button className="btn outline sm msgp-add" onClick={() => setAdding(page && !current ? true : !formOpen)} aria-expanded={formOpen} disabled={!files.length}><Icon.Plus /> {t("msgpAdd")}</button>
      </div>
      {!page && <p className="hint">{t("msgpStreamsHint")}</p>}
      {rows === null && !groups.length && <p className="hint">{t("msgpLooking")}</p>}
      {rows !== null && !groups.length && <p className="hint msgp-none">{t("msgpNoStreams")}</p>}
      {!page && addForm}
      {(() => {
        const cards = <>
      {fits.filter((m) => !defined.has(m.sources.join(","))).map((m) => (
          <div key={`${m.key}|${m.run}`} className="card info ch-offer dt-offer" data-template={m.name} data-run={m.run}>
            <span>{t("dtOffer", { file: ltr(fileName(m.sources[0]), lang), name: ltr(m.name, lang) })}</span>
            <button className="btn primary sm dt-decode" onClick={() => { void applyDecoding(m); }}>{t("dtDecode")}</button>
          </div>))}
        {offers.map((ls) => { const l = ls[0]; return (
          <div key={l.tx} className="card info ch-offer" data-tx={l.tx} data-rx={l.rx} data-files={ls.length}>
            <span>{ls.length > 1 ? t("chOfferMany", { tx: nm(l.tx), rx: nm(l.rx), n: ls.length, files: ltr(ls.map((x) => fileName(x.tx)).join(", "), lang) })
              : files.length > 1 && l.why !== "clock" && l.tx.slice(0, l.tx.indexOf("/")) === l.rx.slice(0, l.rx.indexOf("/")) ? <><bdi dir="ltr">{fileName(l.tx)}</bdi>: </> : ""}
              {ls.length > 1 ? null : l.why === "clock" ? t("chOfferClock", { tx: nm(l.tx), rx: nm(l.rx), a: ltr(fileName(l.tx), lang), b: ltr(fileName(l.rx), lang), s: (l.shift ?? 0).toFixed(3) })
              : l.tx.slice(0, l.tx.indexOf("/")) === l.rx.slice(0, l.rx.indexOf("/"))
              ? t(l.why === "replies" ? "chOfferReplies" : "chOffer", { tx: nm(l.tx), rx: nm(l.rx) })
              : t("chOfferFiles", { tx: nm(l.tx), rx: nm(l.rx), a: ltr(fileName(l.tx), lang), b: ltr(fileName(l.rx), lang) })}</span>
            <button className="btn primary sm ch-make" onClick={() => oneChannel(ls)}>{t(ls.length > 1 ? "chMakeMany" : "chMake")}</button>
          </div>); })}
        </>;
        // MSG-1: once a stream is defined the suggestions fold to one line - three cards pushed the streams off the screen
        const n = fits.filter((m) => !defined.has(m.sources.join(","))).length + offers.length;
        return n >= 2 && defs?.length ? <details className="msgp-offers"><summary>{t("msgpOffers", { n })}</summary>{cards}</details> : cards;
      })()}
      {groups.map(([key, rs]) => {
        const ids = key.split(",");
        const on = page ? current?.[0] === key && !formOpen : open.includes(key);
        const title = streamTitle(ids);
        return (
          <div key={key} className={`msgp-stream${on ? (page ? " chosen" : " open") : ""}`} data-key={key}>
            <div className="msgp-stream-top">
              <button className="msgp-stream-head" aria-expanded={on} aria-current={page && on ? "true" : undefined} onClick={() => pick(key)}>
                <Icon.Chevron className="msgp-chev" />
                <span className="msgp-name"><bdi dir="ltr">{title}</bdi>{defined.has(key) && <span className="tag">{t("msgpDefined")}</span>}
                  {!found.has(key) && <span className="tag">{t("msgpByHand")}</span>}</span>
                <span className="msgp-file">{fileOf(ids, rs)}</span>
              </button>
              <button className="iconbtn msgp-stream-more" aria-label={t("msgpStreamActions", { name: title })} title={t("msgpStreamActions", { name: title })}
                onClick={(e) => streamMenu(e, key, ids, title)}><Icon.More /></button>
            </div>
            {dirLines(rs)}
            {!page && on && editor(key, ids)}
          </div>
        );
      })}
    </section>
  );

  const logList = logs.length > 0 && (
    <section className="msgp-sec msgp-logs">
      <h3 className="alist-head">{t("msgpLogs")}</h3>
      <p className="hint">{t("msgpLogsHint")}</p>
      {logs.map(({ run, types }) => (
        <details key={run.id} className="msgp-log" open={logs.length === 1}>
          <summary><span className="msgp-name">{run.name}</span> <span className="msgp-file">{t("msgpTypes", { n: types.length })}</span></summary>
          <table className="msgp-table">
            <thead><tr><th>{t("msgpType")}</th><th>{t("msgpFields")}</th><th>{t("msgpCount")}</th><th>{t("msgpRate")}</th></tr></thead>
            <tbody>{types.map((x) => (
              <tr key={x.type} tabIndex={0} title={x.ids.map(bare).join("\n")}
                onClick={() => actions.plotsInNewTab([{ title: x.type, ids: x.ids.slice(0, 6) }], x.type)}
                onKeyDown={(e) => { if (e.key === "Enter") actions.plotsInNewTab([{ title: x.type, ids: x.ids.slice(0, 6) }], x.type); }}>
                <td dir="ltr">{x.type}</td><td>{x.ids.length}</td><td>{fmtNum(x.count, lang, 6)}</td><td>{x.rate ? fmtNum(x.rate, lang, 3) : "—"}</td>
              </tr>))}</tbody>
          </table>
        </details>
      ))}
    </section>
  );

  const library = (
    <section className="msgp-sec msgp-lib">
      <h3 className="alist-head">{t("msgpLib")}</h3>
      <p className="hint">{t("msgpLibHint")}</p>
      <ul className="msgp-lib-list">
        {(lib?.items ?? []).map((i) => (
          <li key={i.key} title={i.path ?? ""}>
            <span className="msgp-name" dir="ltr">{i.name}</span>
            <span className="tag">{t(i.source === "builtin" ? "msgpBuiltin" : i.source === "readers" ? "msgpIcd" : i.source === "lab" ? "msgpLab" : "msgpYours")}</span>
            {i.error ? <span className="msgp-bad">⚠ {i.error}</span> : <span className="msgp-file">{t("msgpLibMsgs", { n: i.messages ?? 0 })}</span>}
          </li>
        ))}
      </ul>
      {decs.length > 0 && <>
        <h4 className="alist-head dt-head">{t("dtLib")}</h4>
        <ul className="msgp-lib-list dt-list">
          {decs.map((d) => (
            <li key={d.key} title={d.path}>
              <span className="msgp-name" dir="ltr">{d.name}</span>
              {d.error ? <span className="msgp-bad">⚠ {d.error}</span>
                : <span className="msgp-file" dir="ltr">{(d.template?.sources ?? []).join(" + ")}</span>}
            </li>))}
        </ul></>}
      {lib && <p className="hint msgp-folder"><bdi dir="ltr">{lib.folder}</bdi>{" "}
        <button className="linklike" onClick={() => api.messagesLibraryReveal().catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }))}>{t("msgpOpenFolder")}</button></p>}
    </section>
  );

  // the page: what there is in the index (streams, the library), the thing worked on in the main column - the form
  // that adds a stream, or the stream chosen (the first, until the user picks another); the logs' messages sit in the index
  const main = page ? <div className="msgp-body" ref={body}>
    {running}
    {!files.length && rows !== null ? <div className="card info msgp-nofile"><p>{t("msgpNoFile")}</p></div>        /* R48-H3: what the index's text points to */
      : formOpen ? addForm : current ? <div className="msgp-stream open msgp-current" data-key={current[0]}>
        {/* which file's stream is worked on, in the title itself (two files often have the same stream names) */}
        <div className="msgp-current-head"><h3><bdi dir="ltr">{streamTitle(current[0].split(","))}</bdi>
          <span className="msgp-current-file"> · {fileOf(current[0].split(","), current[1])}</span></h3></div>
        {editor(current[0], current[0].split(","))}
      </div>
      : null}
  </div> : null;
  const index = page ? <>{streams}{logList}{library}</> : <div ref={body} className="msgp-side">{running}{streams}{logList}{library}</div>;
  return <PanelFrame id="messages" title={t("msgPanel")} className="messages" bodyClass="msgp-body" main={main} index={index} />;
}
