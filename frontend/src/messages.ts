import { api, type DecodingMatch, type DecodingTemplate, type ChannelSide, type InspectFrame, type MessagesInspect, type SignalInfo } from "./api";
import { findDerived } from "./peers";
import { ltr, translate } from "./i18n";
import { actions, useApp } from "./store";
import type { MessageStream, StructMessage, Structure } from "./store/model";
import type { ByteRole } from "./components/ByteView";
import { freeGroup } from "./frames";
import { appendToDoc } from "./reportDoc";
import { timingWords, type TimingShape } from "./msgTiming";
import { confirmAsk, prompt } from "./components/Overlays";

/* MSG1: *Decode as messages…* - a signal of bytes (or byte columns, one message per row) defined as a stream of
   messages (owner, 2026-11-19): it carries only TX, only RX, or both - with a direction column beside it that says
   whose each byte is. The definition is kept in the session (ws.messageStreams, one Undo) and the report's
   [[messages]] uses it. The messages themselves (svcore/bytestream.py finds the header, the length, the type and
   the checksum, unless given) become derived signals of the op "messages" - type, length, interval, checksum good -
   and a tab with one plot per quantity, the bytes first, one line per direction. */

/** One message per row, its bytes in columns: byte_0 … byte_N, b[0] …, data0 … (AddStream, found.ts). */
export const BYTE_COL = /^(byte|b|data|d)[_[]?\d+\]?$/i;
const DIR_NAME = /^(.*[._ ])?(dir|direction|rxtx|tx_rx|rx_tx|txrx|port|channel|src|source)$/i;
const WHATS = [["type", "msgType"], ["length", "msgLen"], ["interval", "msgInterval"], ["ok", "msgOk"]] as const;
const bare = (id: string) => id.slice(id.indexOf("/") + 1);
const safe = (s: string) => s.replace(/[^\w-]+/g, "_").replace(/^_+|_+$/g, "") || "bytes";
const uid = () => `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

/** A direction column beside a byte signal - MSG5: any other column of the file (its values are asked for when it is
 *  chosen: 2..32 of them); named like one first, then text values (2..4), then the rest. */
export function directionCandidates(sigId: string): SignalInfo[] {
  const rid = sigId.slice(0, sigId.indexOf("/"));
  const run = useApp.getState().runs.find((r) => r.id === rid);
  const few = (s: SignalInfo) => !!s.labels && Object.keys(s.labels).length >= 2 && Object.keys(s.labels).length <= 4;
  const list = (run?.signals ?? []).filter((s) => s.id !== sigId);
  const named = list.filter((s) => DIR_NAME.test(s.name)), texts = list.filter((s) => !DIR_NAME.test(s.name) && few(s));
  return [...named, ...texts, ...list.filter((s) => !named.includes(s) && !texts.includes(s))];
}

/** MSG5: TX and RX picked from a direction column's values - a text like TX / RX (out / in...) first, else its first
 *  two values. */
export function guessDirections(values: { v: number; label: string | null }[]): { tx: number | null; rx: number | null } {
  if (values.length < 2) return { tx: null, rx: null };
  const tx = values.find((x) => x.label && /tx|out|send|up/i.test(x.label)) ?? values[0];
  const rx = values.find((x) => x !== tx && x.label && /rx|in|recv|receive|down/i.test(x.label)) ?? values.find((x) => x !== tx)!;
  return { tx: tx.v, rx: rx.v };
}

/** The definition to start from: the one kept for these signals, else a guess (a direction column -> both; a name
 *  with rx -> RX; else TX). */
export function streamFor(ids: string[]): MessageStream {
  const kept = (useApp.getState().ws.messageStreams ?? []).find((m) => m.sources.join(",") === ids.join(","));
  if (kept) return kept;
  const dir = ids.length === 1 ? directionCandidates(ids[0]).find((s) => DIR_NAME.test(s.name) && !!s.labels && Object.keys(s.labels).length >= 2 && Object.keys(s.labels).length <= 4) : undefined;
  const tx = dir?.labels ? Object.entries(dir.labels).find(([, v]) => /tx|out|send|up/i.test(v))?.[0] ?? Object.keys(dir.labels)[0] : null;
  // MSG-1: a column of two values - the other one is RX, said as it is ("RX (1)"), not as "Every other value" (that
  // wording stays for a column of 3-4 values, and for sessions saved that way)
  const others = dir?.labels ? Object.keys(dir.labels).filter((k) => k !== tx) : [];
  const rx = others.length === 1 ? Number(others[0]) : undefined;
  const rxName = (id: string) => /(^|[^a-z])rx|recv|receive|down/i.test(bare(id));
  // two signals, one named like TX and one like RX: the two directions of one link (TX first)
  if (ids.length === 2 && rxName(ids[0]) !== rxName(ids[1]))
    return { id: uid(), sources: rxName(ids[0]) ? [ids[1], ids[0]] : ids, carries: "pair" };
  return { id: uid(), sources: ids, carries: dir ? "both" : rxName(ids[0]) ? "rx" : "tx",
    dir: dir?.id ?? null, txValue: tx === null ? null : Number(tx), ...(rx !== undefined ? { rxValue: rx } : {}) };
}

/** MSG-1: is step 1's answer certain - so the step folds to one line and step 2 starts at the top? A definition kept
 *  in the session (the user confirmed it); two signals as TX and RX; a direction column whose two texts say TX and
 *  RX; one signal whose name says its direction. Else (a plain "byte" guessed as TX) the step stays open. */
export function stepOneCertain(def: MessageStream, kept: boolean): boolean {
  if (kept || def.carries === "pair") return true;
  if (def.carries === "both") {
    const labels = useApp.getState().runs.flatMap((r) => r.signals).find((s) => s.id === def.dir)?.labels ?? {};
    return def.txValue != null && def.rxValue != null && /tx|out|send|up/i.test(labels[String(def.txValue)] ?? "")
      && /rx|in|recv|receive|down/i.test(labels[String(def.rxValue)] ?? "");
  }
  return def.sources.length === 1 && /(^|[^a-z])(tx|rx)([^a-z]|$)|send|recv|receive|uplink|downlink/i.test(bare(def.sources[0]).replace(/_/g, " "));
}

/* CH1 (owner, 2026-11-26: "separate TX and RX - an option to define that they are one general channel of request and
   reply"); CH8 (2026-11-27: "a signal as TX and another, even from another file, as RX"): the Messages list offers
   two streams as one channel (the server: by their names, or because one answers the other - in one file or two);
   one click keeps the pair in the session. */
/** CH1: TX and RX kept as one channel of requests and replies (one Undo step), its header / checksum as found. */
export function keepChannel(tx: string, rx: string): MessageStream {
  return keepChannels([[tx, rx]])[0];
}

/** CH13: the same link in several files made one channel in each - one Undo step for all. */
export function keepChannels(pairs: [string, string][]): MessageStream[] {
  const st = useApp.getState();
  const have = st.ws.messageStreams ?? [];
  const defs = pairs.map(([tx, rx]) => have.find((m) => m.sources.join(",") === `${tx},${rx}`) ?? { id: uid(), sources: [tx, rx], carries: "pair" as const });
  const fresh = defs.filter((d) => !have.includes(d));
  if (fresh.length) {
    const used = new Set(fresh.flatMap((d) => d.sources));
    st.commit((ws) => { ws.messageStreams = [...(ws.messageStreams ?? []).filter((m) => m.sources.length > 1 || !used.has(m.sources[0])), ...fresh]; return ws; });
  }
  return defs;
}

/** The streams of a definition: (label, sources, params) - both ways: one per direction value. */
export function streamsOf(def: MessageStream): { label: string; sources: string[]; params: Record<string, unknown> }[] {
  const prm: Record<string, unknown> = {};
  if (def.header) prm.header = def.header;
  if (def.checksum) prm.checksum = def.checksum;
  if (def.stuffing) prm.stuffing = def.stuffing;
  if (def.reply) prm.reply = def.reply;
  if (def.carries === "pair") return def.sources.slice(0, 2).map((s, i) => ({ label: i ? "RX" : "TX", sources: [s], params: prm }));
  if (def.carries !== "both" || !def.dir) return [{ label: def.carries.toUpperCase(), sources: def.sources, params: prm }];
  // MSG5: the user's two values - TX and RX (the column's other values left out)
  if (def.txValue != null && def.rxValue != null)
    return [["TX", def.txValue], ["RX", def.rxValue]].map(([label, c]) => ({ label: label as string, sources: [def.sources[0], def.dir!], params: { ...prm, dir: c } }));
  const run = useApp.getState().runs.find((r) => r.id === def.dir!.slice(0, def.dir!.indexOf("/")));
  const labels = run?.signals.find((s) => s.id === def.dir)?.labels ?? {};
  const codes = Object.keys(labels).map(Number).sort((a, b) => a - b);
  const tx = def.txValue ?? codes[0] ?? 0;
  return [tx, ...codes.filter((c) => c !== tx)].map((c, i) => ({
    label: i === 0 ? "TX" : codes.length > 2 ? `RX ${labels[String(c)] ?? c}` : "RX", sources: [def.sources[0], def.dir!], params: { ...prm, dir: c } }));
}

/** CH2: a definition's directions as the channel route takes them (TX first; at most two), with the type ids each
 *  direction's structure describes (then a type it does not describe is the unknown one). */
export function channelSides(def: MessageStream): ChannelSide[] {
  return streamsOf(def).slice(0, 2).map((s) => {
    // a structure says which types are known only once a recording was made from it: one merely proposed (kept with
    // *Plot the messages* too) lists every type seen, the stray ones as well
    const st = def.made?.some((m) => m.label === s.label) ? def.structures?.[s.label] : undefined;
    const ids = st?.kind === "binary" ? st.messages.map((m) => Number(m.id)).filter((x) => Number.isFinite(x)) : [];
    return { label: s.label, sources: s.sources, params: s.params, ...(ids.length ? { known: ids } : {}) };
  });
}

/** Keep the definition (one Undo step), make the message signals and plot them in a new tab. */
export async function decodeAsMessages(def: MessageStream) {
  acted(def);
  const st = useApp.getState();
  const tr = (k: string, v: Record<string, string | number> = {}) => translate(st.lang, k as never, v);
  const ids = def.sources;
  const name = ids.length === 1 ? bare(ids[0]) : `${bare(ids[0])}…${bare(ids[ids.length - 1])}`;
  st.commit((ws) => {
    const key = ids.join(",");
    ws.messageStreams = [...(ws.messageStreams ?? []).filter((m) => m.sources.join(",") !== key), def];
    return ws;
  });
  const per: Record<string, string[]> = Object.fromEntries(WHATS.map(([w]) => [w, []]));
  const made: string[] = [];
  try {
    for (const s of streamsOf(def)) {
      const runs = useApp.getState().runs;
      const have = WHATS.map(([w]) => findDerived(runs, "messages", { what: w, ...s.params }, s.sources, ["group"]));
      if (have.every(Boolean)) { WHATS.forEach(([w], i) => per[w].push(have[i]!)); continue; }
      const g = freeGroup(`${safe(name)}_${safe(s.label)}.msg`, runs, WHATS.map(([w]) => w));
      for (const [w] of WHATS) {
        const r = await api.createDerived("messages", s.sources, { what: w, ...s.params, group: g }, `${g}.${w}`);
        useApp.setState({ runs: r.runs });
        made.push(r.id);
        per[w].push(r.id);
      }
    }
  } catch (e) {
    for (const id of made) await api.deleteDerived(id.slice("derived/".length)).catch(() => {});
    if (made.length) useApp.setState({ runs: await api.listRuns() });
    st.toast({ kind: "error", text: tr("msgNone", { name: ltr(name, st.lang), msg: String((e as Error).message) }) });
    return false;
  }
  // both directions: each answered request's reply latency over time (svcore exchange) - if anything answers
  const lat: string[] = [];
  const two = streamsOf(def);
  if (two.length >= 2) {
    const prm = def.carries === "pair" ? { what: "latency", link: true } : { what: "latency", dir: two[0].params.dir, rxdir: two[1].params.dir };
    const src = def.carries === "pair" ? def.sources.slice(0, 2) : [def.sources[0], def.dir!];
    const have = findDerived(useApp.getState().runs, "messages", prm, src, ["group"]);
    if (have) lat.push(have);
    else {
      try {
        const g = freeGroup(`${safe(name)}.link`, useApp.getState().runs, ["latency"]);
        const r = await api.createDerived("messages", src, { ...prm, group: g }, `${g}.latency`);
        useApp.setState({ runs: r.runs });
        lat.push(r.id);
      } catch { /* nothing answers anything: streaming both ways - the other plots stand */ }
    }
  }
  // CH3: the channel's anomalies so far - a step at each one, so they line up with the data on the timeline
  const anom: string[] = [];
  {
    const prm = two.length < 2 ? { what: "anomalies", ...two[0].params } : def.carries === "pair" ? { what: "anomalies", link: true }
      : { what: "anomalies", dir: two[0].params.dir, rxdir: two[1].params.dir };
    const src = two.length < 2 ? two[0].sources : def.carries === "pair" ? def.sources.slice(0, 2) : [def.sources[0], def.dir!];
    const have = findDerived(useApp.getState().runs, "messages", prm, src, ["group"]);
    if (have) anom.push(have);
    else {
      try {
        const g = freeGroup(`${safe(name)}.channel`, useApp.getState().runs, ["anomalies"]);
        const r = await api.createDerived("messages", src, { ...prm, group: g }, `${g}.anomalies`);
        useApp.setState({ runs: r.runs });
        anom.push(r.id);
      } catch { /* the other plots stand */ }
    }
  }
  actions.plotsInNewTab([
    { title: tr("msgBytes"), ids: ids.slice(0, 4) },
    ...WHATS.map(([w, k]) => ({ title: tr(k), ids: per[w] })),
    ...(lat.length ? [{ title: tr("msgLatency"), ids: lat }] : []),
    ...(anom.length ? [{ title: tr("msgAnomalies"), ids: anom }] : []),
  ], tr("msgTab", { name }));
  return true;
}

/* ---- MSG2: a structure -> a recording --------------------------------------------------------- */

/** The recording's name for one direction of a definition. */
export function recordingName(def: MessageStream, label: string): string {
  const ids = def.sources;
  const base = ids.length === 1 ? bare(ids[0]) : `${bare(ids[0])}…${bare(ids[ids.length - 1])}`;
  const one = streamsOf(def).length > 1 ? (def.carries === "pair" ? bare(streamsOf(def).find((s) => s.label === label)?.sources[0] ?? "") : `${base} ${label}`) : base;
  return `${one} - messages`;
}

/** Make (or make again) the recording of one direction from its structure; keep the definition (one Undo step)
 *  and plot each message's fields in a new tab. Returns the new recording's id, or null (a message said why). */
export async function makeRecording(def: MessageStream, label: string, opts: { plot?: boolean; id?: string } = {}): Promise<string | null> {
  const st = useApp.getState();
  const tr = (k: string, v: Record<string, string | number> = {}) => translate(st.lang, k as never, v);
  const s = streamsOf(def).find((x) => x.label === label) ?? streamsOf(def)[0];
  const structure = def.structures?.[label];
  if (!s || !structure) return null;
  const name = recordingName(def, label);
  let r: Awaited<ReturnType<typeof api.messagesParse>>;
  try {
    const skip = def.skip?.[label]?.filter((n) => structure.messages.some((m) => m.name === n));
    r = await api.messagesParse(s.sources, skip?.length ? { ...s.params, skip } : s.params, structure, name, opts.id);
  } catch (e) {
    st.toast({ kind: "error", text: tr("msgNone", { name: ltr(name, st.lang), msg: String((e as Error).message) }) });
    return null;
  }
  useApp.setState({ runs: r.runs, dataVersion: useApp.getState().dataVersion + 1 });
  if (opts.id) return r.run;                       // a session reopened: its plots are there already
  const made = [...(def.made ?? []).filter((m) => m.label !== label), { label, run: r.run, name }];
  useApp.getState().commit((ws) => {
    const key = def.sources.join(",");
    ws.messageStreams = [...(ws.messageStreams ?? []).filter((m) => m.sources.join(",") !== key), { ...def, made }];
    return ws;
  });
  const rep = r.report as { bad?: number; unknown?: Record<string, number>; messages?: Record<string, number> };
  const n = Object.values(rep.messages ?? {}).reduce((a, b) => a + b, 0);
  useApp.getState().toast({ kind: "info", text: tr("msgMade", { name: ltr(name, st.lang), n, k: r.signals.length, bad: rep.bad ?? 0,
    unknown: Object.values(rep.unknown ?? {}).reduce((a, b) => a + b, 0) }) });
  if (opts.plot !== false) {
    // a plot per message (its first fields), so the decoded values are seen at once
    const by = new Map<string, string[]>();
    let seq: string | undefined;
    for (const id of r.signals) {
      if (bare(id) === "message") { seq = id; continue; }
      if (isTiming(id)) continue;                  // MT1: the timing has its own tab (plotTiming)
      const msg = bare(id).split(".")[0];
      by.set(msg, [...(by.get(msg) ?? []), id]);
    }
    // MSG7: the messages in order as a lane on every plot (which message passed when)
    actions.plotTabs([{ name: tr("msgRecTab", { name }), lanes: seq ? [seq] : undefined,
      plots: [...by.entries()].filter(([, ids]) => ids.length).slice(0, 12).map(([msg, ids]) => ({ title: msg, ids: ids.slice(0, 6) })) }]);
  }
  return r.run;
}

/* MSG-1 (owner's review, 2026-12-22): *Make the recording* makes every direction of the stream in one click (it made
   only the one the TX | RX switch showed, with no word about the other) - a direction not looked at yet gets the
   structure the app proposes for it. The panel keeps the stream open at step 4 when the page shrinks beside the new
   tab (`justMade`). */
let lastMade: { key: string; at: number } | null = null;
/** Did one of this stream's step-4 actions (Make, Plot, Message timing) open a tab a moment ago? (the panel: keep the
 *  stream open at step 4 when the page shrinks beside it) */
export const justMade = (key: string) => !!lastMade && lastMade.key === key && Date.now() - lastMade.at < 15000;
const acted = (def: MessageStream) => { lastMade = { key: def.sources.join(","), at: Date.now() }; };

/** The recording of each direction of a definition, one after the other: label -> the recording's id, or null (a
 *  message said why). */
export async function makeRecordings(def: MessageStream): Promise<Record<string, string | null>> {
  const key = def.sources.join(",");
  const out: Record<string, string | null> = {};
  let cur = def;
  acted(def);
  for (const s of streamsOf(def)) {
    if (!cur.structures?.[s.label]) {
      try { cur = { ...cur, structures: { ...(cur.structures ?? {}), [s.label]: (await api.messagesSuggest(s.sources, s.params)).structure } }; }
      catch (e) {
        const st = useApp.getState();
        st.toast({ kind: "error", text: translate(st.lang, "msgNone", { name: recordingName(def, s.label), msg: String((e as Error).message) }) });
        out[s.label] = null;
        continue;
      }
    }
    out[s.label] = await makeRecording(cur, s.label);
    // the next direction starts from what this one kept (its `made`)
    const kept = (useApp.getState().ws.messageStreams ?? []).find((m) => m.sources.join(",") === key);
    if (out[s.label] && kept) cur = { ...cur, made: kept.made };
    acted(def);
  }
  return out;
}

/** MSG7: one message's values in a tab of their own - a plot per field (the recording made first when it is not yet),
 *  with the lane of every message in order under them. */
export async function plotMessage(def: MessageStream, label: string, msg: string): Promise<boolean> {
  acted(def);
  const st = useApp.getState();
  const tr = (k: string, v: Record<string, string | number> = {}) => translate(st.lang, k as never, v);
  const made = def.made?.find((m) => m.label === label);
  let runId = made && st.runs.some((r) => r.id === made.run) ? made.run : null;
  if (!runId) runId = await makeRecording(def, label, { plot: false });
  if (!runId) return false;
  const run = useApp.getState().runs.find((r) => r.id === runId);
  const ids = (run?.signals ?? []).filter((s) => s.name.startsWith(msg + ".") && !isTiming(s.id)).map((s) => s.id);
  const seq = run?.signals.find((s) => s.name === "message")?.id;
  if (!ids.length) {
    useApp.getState().toast({ kind: "info", text: tr("msgPlotNone", { msg }) });
    return false;
  }
  actions.plotTabs([{ name: `${msg} · ${recordingName(def, label)}`, lanes: seq ? [seq] : undefined, cols: ids.length > 3 ? 2 : 1,
    plots: ids.slice(0, 12).map((id) => ({ title: bare(id).slice(msg.length + 1), ids: [id] })) }]);
  return true;
}

/** MT1: a recording's timing signals (svcore/protocol.py _timing): "<msg>.timing.duration [s]"... */
const isTiming = (id: string) => /\.timing\.(duration|interval|gap_before|bytes|lost|delay)( \[|$)/.test(bare(id));

/** MT1 (owner, 2026-12-02: "how long each whole message took - shown as a histogram and more"): the messages' timing
 *  in a tab of its own - per message type, the histogram of how long each message took (first byte to last) and of the
 *  interval since the previous one of its type (its rate and jitter); the recording made first when it is not yet.
 *  The silence before each message and its length are in the recording too (Data list), for any other plot. */
export async function plotTiming(def: MessageStream, label: string, shapes?: Record<string, TimingShape>): Promise<boolean> {
  acted(def);
  const st = useApp.getState();
  const tr = (k: string, v: Record<string, string | number> = {}) => translate(st.lang, k as never, v);
  const made = def.made?.find((m) => m.label === label);
  let runId = made && st.runs.some((r) => r.id === made.run) ? made.run : null;
  if (!runId) runId = await makeRecording(def, label, { plot: false });
  if (!runId) return false;
  const run = useApp.getState().runs.find((r) => r.id === runId);
  const sig = (msg: string, k: string) => run?.signals.find((s) => s.name.startsWith(`${msg}.timing.${k}`))?.id;
  const msgs = [...new Set((run?.signals ?? []).filter((s) => isTiming(s.id)).map((s) => s.name.split(".timing.")[0]))];
  if (!msgs.length) {
    useApp.getState().toast({ kind: "info", text: tr("msgTimingNone") });
    return false;
  }
  const plots = msgs.slice(0, 6).flatMap((msg) => [
    { title: `${msg} · ${tr("msgTimingDuration")}`, ids: [sig(msg, "duration")!], mode: "hist" as const },
    // MS-T: what the intervals show, on the histogram itself
    { title: `${msg} · ${tr("msgTimingInterval")}${shapes?.[msg] ? ` - ${timingWords(shapes[msg], tr)}` : ""}`, ids: [sig(msg, "interval")!], mode: "hist" as const,
      extra: shapes?.[msg] ? { caption: `${msg}: ${timingWords(shapes[msg], tr)}` } : undefined },
    // MS6: a marked device clock - how much later than the quickest each message came; a counter - where some were missing
    { title: `${msg} · ${tr("msgTimingDelay")}`, ids: [sig(msg, "delay")!], mode: "hist" as const },
    { title: `${msg} · ${tr("msgTimingLost")}`, ids: [sig(msg, "lost")!] },
  ]).filter((p) => p.ids[0]);
  actions.plotTabs([{ name: tr("msgTimingTab", { name: recordingName(def, label) }), cols: 2, plots }]);
  if (msgs.length > 6) useApp.getState().toast({ kind: "info", text: tr("msgTimingMore", { n: msgs.length - 6 }) });
  return true;
}

/** A session reopened: its recordings made from messages are made again, with the ids its plots refer to. */
export async function remakeRecordings(streams: MessageStream[] | undefined): Promise<string[]> {
  // 1.40: all at once - each is decoded in an analysis worker of its own (svcore/offload.py), not one after another
  const jobs = (streams ?? []).flatMap((def) => (def.made ?? []).map((m) => makeRecording(def, m.label, { plot: false, id: m.run })));
  return (await Promise.all(jobs)).filter((id): id is string => !!id);
}

/* ---- MSG3: the Messages panel's other actions --------------------------------------------------- */

/** "Add to the report": the definition kept (one Undo step with it) and a [[messages <this stream>]] at the end. */
/** A byte stream's definition taken out of the session (one Undo): the stream goes back to what the app finds by
 *  itself. A recording made from it stays open now; it is not made again when the session opens. */
export function forgetStream(ids: string[]) {
  const st = useApp.getState();
  const key = ids.join(",");
  if (!(st.ws.messageStreams ?? []).some((m) => m.sources.join(",") === key)) return;
  st.commit((ws) => { ws.messageStreams = (ws.messageStreams ?? []).filter((m) => m.sources.join(",") !== key); return ws; });
}

export function addStreamToReport(def: MessageStream) {
  const st = useApp.getState();
  const ids = def.sources;
  const name = def.carries === "pair" ? ids.slice(0, 2).map(bare).join(", ") : ids.length === 1 ? bare(ids[0]) : `${bare(ids[0])}…${bare(ids[ids.length - 1])}`;
  const ref = `[[messages ${name}]]`;
  st.commit((ws) => {
    const key = ids.join(",");
    const old = (ws.messageStreams ?? []).find((m) => m.sources.join(",") === key);
    ws.messageStreams = [...(ws.messageStreams ?? []).filter((m) => m.sources.join(",") !== key), { ...def, made: def.made ?? old?.made }];
    return appendToDoc(ws, st.lang, ref);
  });
  st.toast({ kind: "info", text: translate(st.lang, "rdAdded", { ref }), action: { label: translate(st.lang, "report"), run: () => actions.openReport() } });
}

/** A structure into the library's folder (asks before replacing one of the same name). */
export async function saveToLibrary(structure: Structure): Promise<boolean> {
  const st = useApp.getState();
  const name = (await prompt(translate(st.lang, "msgpSaveLib"), translate(st.lang, "msgpSaveAsk"), structure.name || "messages"))?.trim();
  if (!name) return false;
  try {
    let r;
    structure = { ...structure, name };
    try { r = await api.messagesLibrarySave(structure, name); } catch (e) {
      if (!/already in the library/.test(String((e as Error).message))) throw e;
      if (!await confirmAsk(translate(st.lang, "msgpSaveLib"), translate(st.lang, "msgpReplace", { name }))) return false;
      r = await api.messagesLibrarySave(structure, name, true);
    }
    st.toast({ kind: "info", text: translate(st.lang, "msgpSaved", { path: r.path }), ms: 10000 });
    return true;
  } catch (e) {
    st.toast({ kind: "error", text: String((e as Error).message) });
    return false;
  }
}

/** The message types of a log / recording (MAVLink .tlog, DataFlash .bin, .ulg, a link's or a stream's recording):
 *  its signals grouped by the name before the first dot - each type's fields, count and rate. */
const LOG_FORMATS = new Set(["tlog", "bin", "ulg", "mcap"]);
export function isMessageLog(r: { format?: string; path?: string; importSettings?: Record<string, unknown> }) {
  return LOG_FORMATS.has(r.format ?? "") || r.importSettings?.format === "svraw" || (r.path ?? "").startsWith("python:messages/");
}

const BYTEISH = /(^|[._ ])(byte|bytes|raw|rx|tx|data|uart|serial|b)([._ \d[\]]|$)/i;
/** *Add a stream*: every signal that can carry bytes (not a state with labels), byte-like names first. MSG-1: never a
 *  field of a recording made from messages or of a decoded log - "MSG_01.b4" of "byte TX - messages" was offered as
 *  the signal that carries the bytes (a link's raw recording, .svraw, does carry them). */
export function streamCandidates(files: { name: string; format?: string; path?: string; importSettings?: Record<string, unknown>; signals: SignalInfo[] }[]) {
  return files.filter((r) => !isMessageLog(r) || r.importSettings?.format === "svraw")
    .flatMap((r) => r.signals.filter((x) => !x.labels && !x.discrete).map((x) => ({ id: x.id, label: x.name, group: r.name, byte: BYTEISH.test(x.name) })))
    .sort((a, b) => Number(b.byte) - Number(a.byte));
}

export function messageTypes(signals: SignalInfo[]): { type: string; ids: string[]; count: number; rate: number | null }[] {
  const by = new Map<string, { type: string; ids: string[]; count: number; rate: number | null }>();
  for (const s of signals) {
    const dot = s.name.indexOf(".");
    if (dot <= 0) continue;
    const type = s.name.slice(0, dot);
    const g = by.get(type) ?? { type, ids: [], count: 0, rate: null };
    g.ids.push(s.id);
    g.count = Math.max(g.count, s.n ?? 0);
    if (s.rate !== undefined) g.rate = Math.max(g.rate ?? 0, s.rate);
    by.set(type, g);
  }
  return [...by.values()].sort((a, b) => b.count - a.count || a.type.localeCompare(b.type));
}

/* ---- MSG4: a click on a byte says what it is ------------------------------------------------------ */

const hx = (v: number) => v.toString(16).toUpperCase().padStart(2, "0");
const SIZE: Record<string, number> = { u8: 1, i8: 1, u16: 2, i16: 2, u24: 3, i24: 3, u32: 4, i32: 4, u64: 8, i64: 8, f32: 4, f64: 8 };
/** How many bytes a binary field takes (MSG8: an ascii field says it). */
export const fieldSize = (f: { type?: string; size?: number }) => f.type === "ascii" ? Math.max(1, f.size ?? 1) : SIZE[f.type ?? "u8"] ?? 1;

/** The structure after the user said what a byte (or a text part) of one shown message is: the header ends here, the
 *  length / type byte, the footer starts here, a field of a type starts here, or not a field. Pure - the panel's
 *  step 2 and the tests. A frame of a type the structure has no message for gets one. */
export function applyRole(s: Structure, frame: InspectFrame, role: ByteRole): Structure {
  const st: Structure = JSON.parse(JSON.stringify(s));
  const b = frame.bytes ?? [];
  const msgOf = (): StructMessage => {
    const byName = st.messages.find((m) => frame.message && m.name === frame.message);
    if (byName) return byName;
    const id = st.kind === "text" ? String(frame.id ?? "MSG") : st.type ? Number(frame.id ?? 0) : 0;
    const same = st.messages.find((m) => String(m.id) === String(id));
    if (same) return same;
    const m: StructMessage = { id, name: st.kind === "text" ? String(id) : `MSG_${hx(Number(id))}`, fields: [] };
    st.messages.push(m);
    return m;
  };
  switch (role.kind) {
    case "header": st.header = b.slice(0, role.upto + 1).map(hx).join(""); break;
    case "length": st.length = { offset: role.at, add: (frame.len ?? b.length) - b[role.at] }; st.size = null; break;
    case "footer": st.footer = b.slice(role.from).map(hx).join(""); break;
    case "type": {
      const id = b[role.at];
      const had = !!st.type;
      st.type = { offset: role.at };
      if (!had && st.messages.length === 1) st.messages[0].id = id;          // one message until now: it is this type
      else if (!st.messages.some((m) => Number(m.id) === id)) st.messages.push({ id, name: `MSG_${hx(id)}`, fields: [] });
      if (!had && st.messages.length === 1 && st.size) { st.messages[0].size = st.size; }
      break;
    }
    case "field": {
      const m = msgOf();
      const n = role.type === "ascii" ? Math.max(1, role.size ?? 1) : SIZE[role.type] ?? 1;
      m.fields = m.fields.filter((f) => { const a = f.offset ?? 0, z = a + fieldSize(f); return z <= role.at || a >= role.at + n; });
      m.fields.push(role.type === "ascii" ? { name: `text_${role.at}`, offset: role.at, type: "ascii", size: n }
        : { name: `value_${role.at}`, offset: role.at, type: role.type, ...(n > 1 ? { endian: role.endian } : {}) });
      m.fields.sort((x, y) => (x.offset ?? 0) - (y.offset ?? 0));
      break;
    }
    case "nofield": {
      const m = msgOf();
      m.fields = m.fields.filter((f) => { const a = f.offset ?? 0, z = a + fieldSize(f); return !(role.at >= a && role.at < z); });
      break;
    }
    case "text": {
      const m = msgOf();
      const old = m.fields.find((f) => f.index === role.index);
      m.fields = m.fields.filter((f) => f.index !== role.index);
      m.fields.push({ name: old?.name ?? `f${role.index}`, index: role.index, type: role.type });
      m.fields.sort((x, y) => (x.index ?? 0) - (y.index ?? 0));
      break;
    }
    case "notype": {                                 // MSG9: one kind of message - this frame's, with its fields and length
      const m = msgOf();
      const L = frame.len ?? b.length;
      st.type = null;
      st.messages = [{ ...m, id: 0, name: m.name.startsWith("MSG_") ? "MSG" : m.name, size: undefined }];
      if (!st.length) st.size = L;
      break;
    }
    case "start": break;                                                   // the editor re-proposes with this header
  }
  return st;
}

/** The shown frames with their message's field names (and, for text, which field each part is). */
export function withFieldNames(info: MessagesInspect): MessagesInspect {
  const st = info.structure;
  if (!st) return info;
  return { ...info, frames: info.frames.map((f) => {
    const m = st.messages.find((x) => x.name === f.message);
    const names = (m?.fields ?? []).map((x) => x.name);
    const at = f.parts ? f.parts.map((_p, i) => { const k = (m?.fields ?? []).findIndex((x) => x.index === i); return k < 0 ? null : k; }) : undefined;
    return { ...f, fieldNames: names, ...(at ? { fieldAt: at } : {}) };
  }) };
}

/* ---- 1.40: decoding templates (owner, 2026-11-29: "a template for decoding messages and for their structure") ---- */

const nameOf = (id: string) => id.slice(id.indexOf("/") + 1);

/** Can this stream be kept as a decoding template? Its structures made, its signals in one file. */
export function canTemplate(def: MessageStream | undefined): def is MessageStream {
  if (!def || !Object.keys(def.structures ?? {}).length) return false;
  const files = new Set([...def.sources, ...(def.dir ? [def.dir] : [])].map((id) => id.slice(0, id.indexOf("/"))));
  return files.size === 1;
}

/** A stream's set-up by signal names - a decoding template's content (also carried by a layout template, FI 15). */
export function decodingOf(def: MessageStream, name?: string): DecodingTemplate {
  return { ...(name ? { name } : {}), sources: def.sources.map(nameOf), carries: def.carries,
    dir: def.dir ? nameOf(def.dir) : null, txValue: def.txValue ?? null, rxValue: def.rxValue ?? null,
    ...(def.header ? { header: def.header } : {}), ...(def.checksum ? { checksum: def.checksum } : {}),
    ...(def.stuffing ? { stuffing: def.stuffing } : {}), ...(def.reply ? { reply: def.reply } : {}), ...(def.skip ? { skip: def.skip } : {}), structures: def.structures ?? {} };
}

/** FI 15: a layout template's message streams decoded on the file bound to each one's slot (its signals there, the
 *  stream not defined yet) - the recordings made as with a decoding template. */
export async function applyTemplateDecodings(decs: (DecodingTemplate & { slot?: string })[], bind: Record<string, string>) {
  const st = useApp.getState();
  for (const d of decs) {
    const rid = bind[d.slot ?? "main"] ?? Object.values(bind)[0];
    const run = st.runs.find((r) => r.id === rid);
    const names = new Set(run?.signals.map((x) => x.name) ?? []);
    if (!run || ![...d.sources, ...(d.dir ? [d.dir] : [])].every((n) => names.has(n))) continue;
    const sources = d.sources.map((n) => `${rid}/${n}`);
    if ((useApp.getState().ws.messageStreams ?? []).some((x) => x.sources.join(",") === sources.join(","))) continue;
    const { slot: _s, ...template } = d;
    await applyDecoding({ key: "", name: d.name ?? "", run: rid, sources, dir: d.dir ? `${rid}/${d.dir}` : null, template });
  }
}

/** The stream's set-up as a template (signals by name), saved in the library folder (asks before replacing one). */
export async function saveDecodingTemplate(def: MessageStream) {
  const st = useApp.getState();
  const tr = (k: string, v: Record<string, string | number> = {}) => translate(st.lang, k as never, v);
  const name = await prompt(tr("dtSaveTitle"), tr("dtSaveLabel"), def.sources.map(nameOf).join(" + "));
  if (!name?.trim()) return;
  const tpl = decodingOf(def, name.trim());
  try {
    let r;
    try { r = await api.decodingSave(tpl, name.trim()); }
    catch (e) {
      if (!/already in the library/.test(String((e as Error).message))) throw e;
      if (!await confirmAsk(tr("dtSaveTitle"), tr("dtReplaceAsk", { name: name.trim() }), tr("dtReplace"))) return;
      r = await api.decodingSave(tpl, name.trim(), true);
    }
    st.toast({ kind: "info", text: tr("dtSaved", { name: name.trim(), path: r.path }) });
    window.dispatchEvent(new Event("sv-decodings"));
  } catch (e) { st.toast({ kind: "error", text: String((e as Error).message) }); }
}

/** A file decoded by a template: the stream defined (one Undo step) and a recording made for each direction. */
export async function applyDecoding(m: DecodingMatch): Promise<string[]> {
  const d = m.template;
  const def: MessageStream = { id: uid(), sources: m.sources, carries: d.carries, dir: m.dir, txValue: d.txValue ?? null,
    rxValue: d.rxValue ?? null, ...(d.header ? { header: d.header } : {}), ...(d.checksum ? { checksum: d.checksum } : {}),
    ...(d.stuffing ? { stuffing: d.stuffing } : {}), ...(d.reply ? { reply: d.reply } : {}),
    ...(d.skip ? { skip: d.skip } : {}), structures: d.structures };
  const key = def.sources.join(",");
  useApp.getState().commit((ws) => {
    ws.messageStreams = [...(ws.messageStreams ?? []).filter((x) => x.sources.join(",") !== key), def];
    return ws;
  });
  const made: string[] = [];
  for (const label of Object.keys(d.structures)) {
    const cur = (useApp.getState().ws.messageStreams ?? []).find((x) => x.sources.join(",") === key) ?? def;
    const id = await makeRecording(cur, label);
    if (id) made.push(id);
  }
  return made;
}

/** The key of a decoding template's offer shown as a notice (the Messages panel takes them down when it opens: its
 *  list shows the same offers). */
export const DT_OFFER = "dt-offer:";

/** After files open: a file a decoding template fits is said once, with Decode in the toast. */
export async function offerDecodings(runIds: string[]) {
  if (!runIds.length) return;
  let ms: DecodingMatch[] = [];
  try { ms = (await api.decodingMatch(runIds)).matches; } catch { return; }
  const st = useApp.getState();
  // MSG-1: the Messages panel shows the same offer as a card in its list - no notice on top of the bytes as well
  if (st.panel === "messages") return;
  const defined = new Set((st.ws.messageStreams ?? []).map((x) => x.sources.join(",")));
  for (const m of ms.filter((x) => !defined.has(x.sources.join(","))).slice(0, 3)) {
    const file = st.runs.find((r) => r.id === m.run)?.name ?? "";
    st.toast({ kind: "info", ms: 20000, key: `${DT_OFFER}${m.key}|${m.run}`, text: translate(st.lang, "dtOffer" as never, { file: ltr(file, st.lang), name: ltr(m.name, st.lang) }),
      action: { label: translate(st.lang, "dtDecode" as never), run: () => { void applyDecoding(m); } } });
  }
}
