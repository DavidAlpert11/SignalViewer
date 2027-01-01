/* RE1 (owner, 2026-11-18): the report as a document - written like Markdown, with the session's plots, tabs and
   values in it, a live preview beside it, and the same page / PDF / Word out of it. It replaces the Report side
   panel (one way to make a report): an old session's report opens as the document its form made (reportDoc.ts).
   The top row's Report (TR5: beside the areas, for all of them) and Ctrl+K show it in place of the plots; the same
   button goes back. */
import { joined, marked, undrawn } from "../i18n/drawn";
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { activeTab, pickPath, rangeKey, useApp, type ReportMeta } from "../store";
import { keyOf } from "../keys";
import { translate, useT } from "../i18n";
import { api, type TexStatus } from "../api";
import { runJob } from "../files";
import { replayFileName } from "../replay";
import { Icon } from "../icons";
import { confirmAsk, openMenu } from "./Overlays";
import { clearReport } from "../clearing";
import { refFor, wordAt } from "../formulaRefs";
import { fuzzySort } from "../fuzzy";
import { duplicateLines, indentLines, moveLines, newHistory, pastedFromPowerPoint, record, redo, toggleComment, undo, type History, type Snap } from "../editText";
import { sendReportToConfluence } from "../clip";
import { DOC_STATS, PARTS, SPECIALS, defaultDocText, docBody, docOf, docText, isLatexDoc, metaOf, plotRef, aboutOf, madeAs, reportRuns, reportSaver, sweepForReport, tabRef } from "../reportDoc";
import ReportParts from "./ReportParts";
import { MAX_ALL, MAX_ONE, assetBytes, assetId, htmlToMarkdown, pictureAsset, tsvToMarkdown } from "../reportPaste";
import { exportLibrary, fileBase, importLibrary, putReady, saveMineAsk, wasOpen, writeReady } from "../reportReady";
import DemoGuide from "./DemoGuide";
import { chooseView, editingKept, enterScreen, firstView, readReport, type ReportView as View } from "../reportLook";

type Format = "html" | "pdf" | "docx" | "tex" | "texpdf" | "deck" | "pptx" | "md";

/** RE3: the callouts' words in the report's language (the LaTeX conversion writes them as the page does) */
const calloutWords = (lang: "en" | "he") => ({ calloutNOTE: translate(lang, "rdNote"), calloutTIP: translate(lang, "rdTip"),
  calloutWARNING: translate(lang, "rdWarning"), calloutIMPORTANT: translate(lang, "rdImportant"), calloutFINDING: translate(lang, "rdFinding") });

/** RE3: a Markdown report (or a piece of one) as LaTeX - its [[...]] / {{...}} kept as written (masked while the
 *  server converts it: app/reportlatex.py to_latex). `body`: only what goes between \begin{document} and \end. */
export async function markdownToLatex(md: string, lang: "en" | "he", title: string, body = false): Promise<string> {
  const refs: string[] = [];
  const masked = md.replace(/\[\[[^\]\n]+\]\]|\{\{[\s\S]+?\}\}/g, (w) => { refs.push(w); return `\u27e6${refs.length - 1}\u27e7`; });
  const r = await api.reportToLatex(masked, lang, calloutWords(lang), title);
  let out = r.text.replace(/\u27e6(\d+)\u27e7/g, (_w, k: string) => refs[+k] ?? "");
  if (body) out = out.slice(out.indexOf("\\begin{document}") + "\\begin{document}".length, out.lastIndexOf("\\end{document}")).trim();
  return out;
}
const FUNCS = [...DOC_STATS, "at", "stretches", "holds"];

/** Commit the text (one undo step per pause in typing, or when the editor is left). */
function commitText(text: string) {
  const st = useApp.getState();
  if (docText(st.ws, st.lang) === text && st.ws.report?.doc) return;
  st.commit((w) => { w.report = { ...metaOf(w, st.lang), doc: docOf(w, text) }; return w; });
}

/** Put text at the editor's caret (the library, the value form, a toolbar button) - or at the end. */
function insertAt(el: HTMLTextAreaElement | null, text: string, setText: (s: string) => void, wrap?: [string, string]) {
  if (!el) return;
  const a = el.selectionStart ?? el.value.length, b = el.selectionEnd ?? a;
  const sel = el.value.slice(a, b);
  const piece = wrap ? wrap[0] + (sel || text) + wrap[1] : text;
  const v = el.value.slice(0, a) + piece + el.value.slice(b);
  setText(v);
  requestAnimationFrame(() => {
    el.focus();
    const at = wrap && !sel ? a + wrap[0].length : a + piece.length;
    el.setSelectionRange(at, wrap && !sel ? at + text.length : at);
  });
}

/** A block (a plot, a heading) goes on a line of its own, with an empty line around it. */
function asBlock(el: HTMLTextAreaElement | null, block: string) {
  if (!el) return block;
  const before = el.value.slice(0, el.selectionStart ?? 0);
  const after = el.value.slice(el.selectionEnd ?? 0);
  return (before && !before.endsWith("\n\n") ? (before.endsWith("\n") ? "\n" : "\n\n") : "") + block + (after.startsWith("\n\n") ? "" : after.startsWith("\n") ? "\n" : "\n\n");
}

/* added to the preview's page: where it is scrolled to, and an outside address of the report - the app opens it (openOutside),
   the frame itself never goes anywhere; a place in the report is the page's own (viewer.js) */
const SCROLL_JS = "<script>(function(){var out=function(e){var a=e.target.closest&&e.target.closest('a[href]'),h=a&&a.getAttribute('href');"
  + "if(!a||h.charAt(0)==='#')return;e.preventDefault();parent.postMessage({svOpen:h},'*')};addEventListener('click',out);addEventListener('auxclick',function(e){if(e.button===1)out(e)});"
  + "addEventListener('scroll',function(){parent.postMessage({svDocScroll:scrollY},'*')});"
  + "addEventListener('message',function(e){if(e.data&&typeof e.data.svDocScrollTo==='number')scrollTo(0,e.data.svDocScrollTo)})})();</script>";

/** An address in a report, pressed in its preview: the user's own browser, a tab of its own - only a web page or a mail. */
const openOutside = (url: unknown) => { if (typeof url === "string" && /^(https?:\/\/|mailto:)\S/i.test(url)) window.open(url, "_blank", "noopener"); };

const failed = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) });

export default function ReportScreen() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const ws = useApp((s) => s.ws);
  const runs = useApp((s) => s.runs);
  const meta: ReportMeta = metaOf(ws, lang);
  const stored = docText(ws, lang);
  const [text, setTextRaw] = useState(stored);
  // RE4: the editor's own undo - a step per pause in typing or per piece put in, with the caret (editText.ts)
  const hist = useRef<History>(newHistory());
  const textRef = useRef(text);
  textRef.current = text;
  const selRef = useRef({ a: 0, b: 0 });
  const setText = (v: string, kind: "type" | "delete" | "put" = "put") => {
    if (v === textRef.current) return;
    const el = ed.current;
    const s = kind === "put" && el ? { a: el.selectionStart ?? 0, b: el.selectionEnd ?? 0 } : selRef.current;
    hist.current = record(hist.current, { text: textRef.current, ...s }, kind);
    textRef.current = v;
    setTextRaw(v);
  };
  /** a state of the text and its selection, put in the editor (undo, redo, the line keys) */
  const show = (s: Snap, fromHistory = false) => {
    if (!fromHistory) setText(s.text); else { textRef.current = s.text; setTextRaw(s.text); }
    typing.current = true;
    selRef.current = { a: s.a, b: s.b };
    requestAnimationFrame(() => { const el = ed.current; if (el) { el.focus(); el.setSelectionRange(s.a, s.b); } });
  };
  // LEAP: read or written (reportLook.ts) - decided as the screen opens: the first letter typed does not turn it
  const [first] = useState(() => firstView(editingKept(), !!ws.report?.doc?.text.trim()));
  const view = useApp((s) => s.reportView) ?? first;
  useLayoutEffect(() => enterScreen(!!ws.report?.doc?.text.trim(), useApp.getState().reportWriting), []); // eslint-disable-line react-hooks/exhaustive-deps
  // N16c (owner, 2026-12-09: "in the report's screen, control the panels' sizes"): the library's width and the text's
  // share beside the preview, dragged on the lines between them (arrows on a focused line, a double click: as at first);
  // kept on this computer, not in the session (how the screen is laid out, not the report)
  const bodyRef = useRef<HTMLDivElement>(null);
  const [cols, setCols] = useState<{ lib: number; ed: number }>(() => {
    try { const v = JSON.parse(localStorage.getItem("sv.rdCols") || "null"); if (v && Number.isFinite(v.lib) && Number.isFinite(v.ed)) return v; } catch { /* first time */ }
    return { lib: 260, ed: 0.5 };
  });
  useEffect(() => { try { localStorage.setItem("sv.rdCols", JSON.stringify(cols)); } catch { /* storage off */ } }, [cols]);
  const clampCols = (c: { lib: number; ed: number }) => ({ lib: Math.round(Math.min(560, Math.max(150, c.lib))), ed: Math.min(0.85, Math.max(0.15, c.ed)) });
  const splitter = (which: "lib" | "ed") => (
    <div className={`rd-split rd-split-${which}`} role="separator" aria-orientation="vertical" tabIndex={0}
      aria-label={t(which === "lib" ? "rdSplitLib" : "rdSplitEd")} title={t("rdSplitHint")}
      aria-valuenow={which === "lib" ? cols.lib : Math.round(cols.ed * 100)}
      onDoubleClick={() => setCols((c) => (which === "lib" ? { ...c, lib: 260 } : { ...c, ed: 0.5 }))}
      onKeyDown={(e) => {
        const rtl = getComputedStyle(e.currentTarget).direction === "rtl";
        const d = (e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0) * (rtl ? -1 : 1);
        if (!d) return;
        e.preventDefault();
        setCols((c) => clampCols(which === "lib" ? { ...c, lib: c.lib + 16 * d } : { ...c, ed: c.ed + 0.04 * d }));
      }}
      onPointerDown={(e) => {
        const body = bodyRef.current;
        if (!body || e.button !== 0) return;
        e.preventDefault();
        const rtl = getComputedStyle(body).direction === "rtl";
        body.classList.add("rd-dragging");
        const move = (ev: PointerEvent) => {
          const r = body.getBoundingClientRect();
          const x = rtl ? r.right - ev.clientX : ev.clientX - r.left;
          setCols((c) => clampCols(which === "lib" ? { ...c, lib: x - 3 } : { ...c, ed: (x - c.lib - 9) / Math.max(1, r.width - c.lib - 12) }));
        };
        const up = () => { body.classList.remove("rd-dragging"); window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
        window.addEventListener("pointermove", move);
        window.addEventListener("pointerup", up);
      }} />
  );
  const [dir, setDir] = useState<"rtl" | "ltr">(meta.lang === "he" ? "rtl" : "ltr");
  const [html, setHtml] = useState<string | null>(null);
  const [pdf, setPdf] = useState<string | null>(null);           // RE3: a LaTeX report's preview PDF (its token)
  const [texErr, setTexErr] = useState<{ msg: string; line: number | null } | null>(null);
  const [tex, setTex] = useState<TexStatus | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const [updating, setUpdating] = useState(false);
  const [caret, setCaret] = useState(0);
  const [help, setHelp] = useState(false);
  const ed = useRef<HTMLTextAreaElement>(null);
  const frame = useRef<HTMLIFrameElement>(null);
  const scrollY = useRef(0);
  const typing = useRef(false);
  const writing = useApp((s) => s.reportWriting);
  const latex = isLatexDoc(text);
  useEffect(() => { api.reportTexStatus().then(setTex).catch(() => {}); }, []);

  // the stored text changed from outside (undo, Add to report, a session opened): follow it
  useEffect(() => { if (!typing.current) setText(stored); }, [stored]);
  // one commit per pause in typing
  useEffect(() => {
    if (text === stored) return;
    const id = setTimeout(() => { typing.current = false; commitText(text); }, 900);
    return () => clearTimeout(id);
  }, [text, stored]);

  // the live preview: the page the .html file will be, a moment after the text (or the data) changes
  const version = useApp((s) => s.runs.map((r) => r.version ?? r.id).join(","));
  useEffect(() => {
    if (view === "write") return;
    let gone = false;
    const id = setTimeout(async () => {
      setUpdating(true);
      try {
        const { body, prepared } = await docBody("html", "", text);
        const r = await api.reportPreview(body);
        if (gone) return;
        setProblems(prepared.problems);
        if (r.tex) {                                // RE3: typeset by this computer's LaTeX - the last good PDF stays
          if (r.pdf) setPdf(r.pdf);
          setTexErr(r.error ? { msg: r.error, line: r.line ?? null } : null);
        } else {
          setPdf(null); setTexErr(null);
          setHtml(r.html ?? "");
          useApp.setState({ reportPreviewHtml: r.html ?? "" });
        }
      } catch (e) {
        if (!gone) setProblems([String((e as Error).message)]);
      } finally { if (!gone) { setUpdating(false); if (useApp.getState().ws.report?.doc?.text === text) useApp.setState({ reportWriting: false }); } }
    }, isLatexDoc(text) ? 1500 : 500);
    return () => { gone = true; clearTimeout(id); };
  }, [text, view, meta.lang, meta.theme, version, ws.tabs, ws.notes, ws.conditions]);
  useEffect(() => {
    const on = (e: MessageEvent) => { if (e.source !== frame.current?.contentWindow) return;
      if (typeof e.data?.svDocScroll === "number") scrollY.current = e.data.svDocScroll;
      openOutside(e.data?.svOpen);
    };
    window.addEventListener("message", on);
    return () => window.removeEventListener("message", on);
  }, []);

  const setMeta = (patch: Partial<ReportMeta>) => useApp.getState().commit((w) => { w.report = { ...metaOf(w, lang), ...patch }; return w; });
  const edit = (v: string) => {
    typing.current = true;
    if (useApp.getState().reportView !== view) chooseView(view);          // whoever writes finds the editor as left
    const d = v.length - textRef.current.length;
    setText(v, d === 1 ? "type" : d === -1 ? "delete" : "put");          // a paste, a cut, a selection replaced: a step of its own
  };
  const put = (s: string, wrap?: [string, string]) => { typing.current = true; insertAt(ed.current, s, setText, wrap); };
  const block = (s: string) => put(asBlock(ed.current, s));
  const linePrefix = (p: string) => {
    const el = ed.current; if (!el) return;
    const a = el.value.lastIndexOf("\n", (el.selectionStart ?? 0) - 1) + 1;
    el.setSelectionRange(a, a);
    put(p);
  };

  // RE2: a ready report takes the place of the one that is there (one Undo): two reports one over the other are nobody's
  const followed = () => { typing.current = false; };        // the text comes from outside now: the editor shows what is stored
  const ready = (doc: string, id?: string) => {
    if (latex) {                                     // RE3: a ready report into a LaTeX report - as LaTeX
      void markdownToLatex(doc, meta.lang, "", true).then((x) => block(x)).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) }));
      return;
    }
    const untouched = !ws.report?.doc || text.trim() === defaultDocText({ ...ws, report: { ...meta, doc: undefined } }, lang).trim() || !text.trim();
    if (!untouched) commitText(text);                // what was typed a moment ago is what Undo brings back
    followed();
    setText(doc);
    putReady(doc, meta.lang, id, undefined, !untouched);
  };
  // R48-C8: opened from Sweeps with a table or study open, on the report nobody wrote yet - the Sweeps report is the
  // first thing offered, one click (ready(): one Undo); a report already written is never replaced
  const reportFrom = useApp((s) => s.reportFrom);
  const [startGone, setStartGone] = useState(false);
  const sweepNames = reportFrom === "sweeps" ? sweepForReport()?.names() ?? [] : [];
  const untouchedNow = !latex && (!ws.report?.doc || !text.trim() || text.trim() === defaultDocText({ ...ws, report: { ...meta, doc: undefined } }, lang).trim());
  const offerSweeps = !startGone && sweepNames.length > 0 && untouchedNow;
  // a ready report's card goes as it is pressed: the keyboard goes to the views (Preview), not to the page's body
  const views = useRef<HTMLDivElement>(null);
  const toViews = () => views.current?.querySelector<HTMLButtonElement>("button:last-child")?.focus({ preventScroll: true });
  const startSweeps = () => { toViews(); readReport(); return writeReady("sweeps", undefined, false).catch(failed); };
  // RP-1 (owner, 2026-12-22): a report nobody wrote yet offers the automatic report itself - the most useful click was
  // a grey row of the library. One card, as Sweeps' above; *Start empty* leaves a blank page (Undo brings the default back)
  const real = runs.filter((r) => r.format !== "derived");
  const fresh = !latex && (!ws.report?.doc || text.trim() === defaultDocText({ ...ws, report: { ...meta, doc: undefined } }, lang).trim());
  const offerAuto = !startGone && !offerSweeps && fresh && real.length > 0;
  // WA-4: the report stays about the recordings it was written about; the others open now are said, and taken in by a press
  const mine = reportRuns(ws, runs);
  const names = (xs: string[]) => joined(xs.slice(0, 4).map((x) => marked`\u2068${x}\u2069`), ", ") + (xs.length > 4 ? " …" : "");
  const takeIn = () => {
    commitText(text);
    const as = madeAs(useApp.getState().ws);
    if (as) { followed(); void writeReady(as, real).catch(failed); return; }      // still the app's own: written again for all of them - its title too
    useApp.getState().commit((w) => { if (w.report?.doc) w.report.doc.about = aboutOf(useApp.getState().runs); return w; });
  };
  // which of the open recordings: all, or one - a person with two files open wants a report of one of them (a report not written yet: `pick`)
  const [pick, setPick] = useState("");
  const about = fresh ? real.filter((r) => !pick || r.id === pick) : mine.runs;
  const which = about.length === real.length ? "" : about.length === 1 ? about[0].id : "some";
  const autoName = about.length === 1 ? about[0].name : t("rdStartAutoFiles", { n: about.length });
  const startAuto = () => { toViews(); readReport(); return writeReady("auto", about.length ? about : real, false).catch(failed); };
  const choose = (id: string) => {
    const of = real.filter((r) => !id || r.id === id);
    if (fresh) { setPick(id); return; }
    commitText(text);
    const as = madeAs(useApp.getState().ws);
    if (as) { followed(); void writeReady(as, of).catch(failed); return; }      // still the app's own: written again for them
    useApp.getState().commit((w) => { if (w.report?.doc) w.report.doc.about = aboutOf(of); return w; });
  };
  // one of its recordings was closed: a report nobody wrote in is written again without it - its name, and what compared it, stood there in red
  const names_ = mine.missing.join("|"), restoring = useApp((s) => s.restoring);
  useEffect(() => {
    const st = useApp.getState(), as = madeAs(st.ws);
    if (names_ && !restoring && as && text === st.ws.report?.doc?.text && names_.split("|").every((n) => wasOpen.has(n))) void writeReady(as, reportRuns(st.ws, st.runs).runs, true).catch(failed);
    for (const r of st.runs) wasOpen.add(r.name);
  }, [names_, restoring, version]); // eslint-disable-line react-hooks/exhaustive-deps
  const again = () => { commitText(text); const as = madeAs(useApp.getState().ws); if (as) void writeReady(as, mine.runs).catch(failed); };
  const toWrite = () => { if (view === "show") chooseView("both"); };    // a blank page, another source: there to be written
  const startEmpty = () => { toWrite(); ready(""); setStartGone(true); };   // an untouched report is replaced - by a blank page
  // RE2: a picture kept in the session (downscaled), written ![name](asset:<id>) where the cursor is
  const addPictures = async (files: File[]) => {
    const st = useApp.getState();
    for (const f of files.filter((x) => x.type.startsWith("image/"))) {
      try {
        const a = await pictureAsset(f, f.name || "picture");
        if (assetBytes(a) > MAX_ONE) { st.toast({ kind: "error", text: t("rpPictureBig", { name: a.name, mb: (assetBytes(a) / 1048576).toFixed(1) }) }); continue; }
        const all = useApp.getState().ws.report?.assets ?? {};
        const total = Object.values(all).reduce((n, x) => n + assetBytes(x), 0) + assetBytes(a);
        if (total > MAX_ALL) { st.toast({ kind: "error", text: t("rpPicturesFull", { mb: (MAX_ALL / 1048576).toFixed(0) }) }); return; }
        const id = await assetId(a.data);
        commitText(ed.current?.value ?? text);
        useApp.getState().commit((w) => { const m = metaOf(w, lang); w.report = { ...m, assets: { ...(m.assets ?? {}), [id]: a } }; return w; });
        block(isLatexDoc(ed.current?.value ?? text) ? `\\includegraphics[width=\\linewidth]{asset:${id}}` : `![${a.name.replace(/[[\]()]/g, " ")}](asset:${id})`);
      } catch (e) {
        st.toast({ kind: "error", text: t("rpPictureBad", { name: f.name, msg: String((e as Error).message) }) });
      }
    }
  };
  const plainPaste = useRef(false);
  const onPaste = (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
    if (plainPaste.current) { plainPaste.current = false; return; }      // Ctrl+Shift+V: as plain text
    const files = Array.from(e.clipboardData.files ?? []).filter((f) => f.type.startsWith("image/"));
    const html = undrawn(e.clipboardData.getData("text/html")), plain = undrawn(e.clipboardData.getData("text/plain"));
    if (files.length && !plain.trim()) { e.preventDefault(); void addPictures(files); return; }
    // 1.40: a slide or a shape from PowerPoint comes with its picture and its words - the picture is what was meant
    if (files.length && pastedFromPowerPoint(html)) { e.preventDefault(); void addPictures(files); return; }
    const tsv = tsvToMarkdown(plain);
    const md = html ? htmlToMarkdown(html) : null;
    // a spreadsheet's cells: its tab-separated text has the exact numbers (its HTML has its formatting)
    const piece = tsv && (!md || /<table/i.test(html)) ? tsv : md?.text;
    if (!piece) return;
    e.preventDefault();
    if (md?.merged && piece === md.text) useApp.getState().toast({ kind: "info", text: t("rpPasteMerged") });
    put(asBlock(ed.current, piece));
    // 1.40: Word's text with a picture in it - the words where the cursor is, the picture after them
    if (files.length && /<img\b/i.test(html)) void addPictures(files);
  };
  const pictureInput = useRef<HTMLInputElement>(null);

  const make = async (format: Format, deck: "short" | "lecture" = "short") => {
    commitText(text);
    const ext = { html: ".html", pdf: ".pdf", docx: ".docx", tex: ".zip", texpdf: ".pdf", deck: ".html", pptx: ".pptx", md: ".md" }[format];
    const st = useApp.getState();
    const first = st.runs.find((r) => r.format !== "derived");
    // the file is named after the report's title; an untouched default report keeps the replay page's name (RV8)
    const title = st.ws.report?.doc ? (latex ? /\\title\{([^}]*)\}/.exec(text)?.[1]?.trim() : /^#\s+(.+)$/m.exec(text)?.[1]?.trim()) || meta.title : meta.title;
    const base = fileBase(title);
    const name = base ? base + ext : format === "html" ? replayFileName(activeTab(st.ws).name, first?.name) : (format === "tex" ? "report-latex" : "report") + ext;
    const { body, prepared } = await docBody(format, "");
    if (prepared.problems.length && !await confirmAsk(t("rdProblems", { n: prepared.problems.length }),
      translate(lang, "rdProblemsAsk", { n: prepared.problems.length, list: prepared.problems.slice(0, 8).join("\n") }), t("rdMakeAnyway"))) return;
    // RP 8: a deck keeps its reading in the name (the report and its decks sit side by side)
    const path = await pickPath({ mode: "save", title: t("saveReport"), exts: [ext], defaultName: format === "deck" || format === "pptx" ? name.replace(/(\.\w+)$/, ` - ${t(deck === "lecture" ? "rdDeckLectureHtml" : "rdDeckShortHtml").split(" ")[0]}$1`) : name });
    if (!path) return;
    setBusy(format);
    try {
      const r = await runJob<{ path: string }>("report", { ...body, path, ...(format === "deck" || format === "pptx" ? { deck } : {}) }, translate(lang, "creatingReport"));
      // COH-5: a report with the Sweeps answer in it is a step of that study's journal
      if (r && prepared.items.some((it) => it.kind === "part" && it.part === "sweep")) sweepForReport()?.made(r.path);
      if (r) st.toast({ kind: "info", text: translate(lang, "savedTo", { path: r.path }), ms: 12000,
        // a page or a PDF opens in the browser; another program's file is shown where it lies
        action: /\.(html|pdf)$/i.test(r.path) ? { label: translate(lang, "replayOpen"), run: () => { api.openPage(r.path).catch((e: Error) => st.toast({ kind: "error", text: e.message })); } }
          : { label: translate(lang, "lkShowFolder"), run: () => { api.revealExport(r.path).catch((e: Error) => st.toast({ kind: "error", text: e.message })); } } });
    } catch (e) {
      st.toast({ kind: "error", text: String((e as Error).message) });
    } finally { setBusy(null); }
  };
  // RP (1.58): Ctrl+K's "Save the report as PDF / Word / HTML" runs this screen's own save (reportDoc.reportSaver)
  useEffect(() => { reportSaver.make = (f) => { void make(latex && f === "pdf" ? "texpdf" : f); }; return () => { reportSaver.make = undefined; }; });
  // TB2: the whole report to a Confluence page (the page its .html file is, every plot live)
  const toConfluence = async () => {
    commitText(text);
    const { body, prepared } = await docBody("html", "");
    if (prepared.problems.length && !await confirmAsk(t("rdProblems", { n: prepared.problems.length }),
      translate(lang, "rdProblemsAsk", { n: prepared.problems.length, list: prepared.problems.slice(0, 8).join("\n") }), t("rdMakeAnyway"))) return;
    await sendReportToConfluence(body, /^#\s+(.+)$/m.exec(text)?.[1]?.trim() || meta.title);
  };
  const reset = async () => {
    if (!await confirmAsk(t("rdReset"), t("rdResetAsk"), t("rdResetOk"), true)) return;
    const fresh = defaultDocText({ ...ws, report: { ...meta, doc: undefined } }, lang);
    typing.current = false;
    setText(fresh);
    commitText(fresh);
  };

  // RE3: written in Markdown or in LaTeX - the text says which (its first line \documentclass); switching converts
  const setFormat = async (f: "md" | "tex") => {
    if ((f === "tex") === latex) return;
    toWrite();
    if (f === "tex") {
      try {
        const out = await markdownToLatex(text, meta.lang, /^#\s+(.+)$/m.exec(text)?.[1]?.trim() || meta.title);
        typing.current = false; setText(out); commitText(out);
        useApp.getState().toast({ kind: "info", text: t("rdToTexDone"), ms: 9000 });
      } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
      return;
    }
    if (!await confirmAsk(t("rdToMd"), t("rdToMdAsk"), t("rdToMdOk"), true)) return;
    const fresh = defaultDocText({ ...ws, report: { ...meta, doc: undefined } }, lang);
    typing.current = false; setText(fresh); commitText(fresh);
  };
  const goLine = (n: number) => {
    const el = ed.current; if (!el) return;
    const lines = el.value.split("\n");
    const a = lines.slice(0, n - 1).join("\n").length + (n > 1 ? 1 : 0);
    el.focus(); el.setSelectionRange(a, a + (lines[n - 1]?.length ?? 0));
    el.scrollTop = Math.max(0, (n - 5) * 18);
  };

  // suggestions at the caret: inside [[ ]] the tabs and plots, inside {{ }} the statistics, signals and variables
  const suggestions = useMemo(() => {
    const before = text.slice(0, caret);
    const ref = before.lastIndexOf("[["), refEnd = before.lastIndexOf("]]");
    if (ref >= 0 && ref > refEnd && !before.slice(ref).includes("\n")) {
      const typed = before.slice(ref + 2);
      // TR8: `sweep <name>` for each table open in Sweeps (once the area has loaded)
      const sweeps = (sweepForReport()?.names() ?? []).filter((n) => n && !/[[\]|]/.test(n)).map((n) => `sweep ${n}`);
      const all = [...SPECIALS, ...PARTS, ...sweeps, ...ws.tabs.flatMap((tb) => [tabRef(ws, tb), ...tb.plots.map((_p, i) => plotRef(ws, tb, i))])];
      return { start: ref + 2, close: !text.slice(caret).startsWith("]]"), list: (typed ? fuzzySort(all, (x) => x, typed) : all).slice(0, 8) };
    }
    const val = before.lastIndexOf("{{"), valEnd = before.lastIndexOf("}}");
    if (val >= 0 && val > valEnd) {
      const { start, word } = wordAt(text, caret);
      if (!word) return null;
      const vars = [...text.matchAll(/\{\{\s*([A-Za-z_][\w]*)\s*=(?!=)/g)].map((m) => m[1]);
      const sigs = runs.flatMap((r) => r.signals.map((s) => refFor(runs, s.id)));
      const all = [...FUNCS.map((f) => f + "("), ...vars, ...sigs];
      return { start, close: false, list: fuzzySort(all, (x) => x, word).slice(0, 8) };
    }
    return null;
  }, [text, caret, ws, runs]);
  const accept = (s: string) => {
    if (!suggestions) return;
    const el = ed.current; if (!el) return;
    el.setSelectionRange(suggestions.start, caret);
    put(s + (suggestions.close ? "]]" : ""));
  };

  const onKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    const el = e.currentTarget, a = el.selectionStart ?? 0, b = el.selectionEnd ?? a;
    selRef.current = { a, b };
    const mod = e.ctrlKey || e.metaKey, k = keyOf(e);          // KB-1: the chords by the key, whatever the layout types (Hebrew text is written here)
    const cur = { text: el.value, a, b };
    if (mod && !e.altKey && (k === "z" || k === "y")) {                // RE4: the editor's undo, not the browser's letter by letter
      e.preventDefault();
      const r = k === "z" && !e.shiftKey ? undo(hist.current, cur) : redo(hist.current, cur);
      if (r) { hist.current = r[0]; show(r[1], true); }
      return;
    }
    if (mod && !e.shiftKey && !e.altKey && (k === "/" || e.code === "Slash")) { e.preventDefault(); show(toggleComment(el.value, a, b, latex)); return; }
    if (mod && e.shiftKey && !e.altKey && k === "d") { e.preventDefault(); show(duplicateLines(el.value, a, b)); return; }
    if (e.altKey && !mod && (e.key === "ArrowUp" || e.key === "ArrowDown")) {
      e.preventDefault();
      const r = moveLines(el.value, a, b, e.key === "ArrowDown");
      if (r) show(r);
      return;
    }
    if (e.key === "Tab" && !mod && !e.altKey && (e.shiftKey || (a !== b && el.value.slice(a, b).includes("\n")))) {
      e.preventDefault(); show(indentLines(el.value, a, b, e.shiftKey)); return;
    }
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && k === "v") plainPaste.current = true;
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && (k === "b" || k === "i")) {
      e.preventDefault(); put("", latex ? (k === "b" ? ["\\textbf{", "}"] : ["\\emph{", "}"]) : k === "b" ? ["**", "**"] : ["*", "*"]);
    } else if (e.key === "Tab" && suggestions?.list.length && !e.shiftKey) {
      e.preventDefault(); accept(suggestions.list[0]);
    }
  };
  const onDrop = (e: React.DragEvent<HTMLTextAreaElement>) => {
    const pics = Array.from(e.dataTransfer.files ?? []).filter((f) => f.type.startsWith("image/"));
    if (pics.length) { e.preventDefault(); e.stopPropagation(); void addPictures(pics); return; }
    const s = e.dataTransfer.getData("application/x-sv-report");
    if (!s) return;
    e.preventDefault();
    const el = ed.current; if (!el) return;
    el.focus();
    // where the drop is: the browser places the caret there on dragover in a textarea
    put(asBlock(el, s));
  };

  const lib = (label: string, insert: string, title?: string, isBlock = true) => (
    <button key={insert} className="rd-lib-item" title={title ?? insert} draggable
      onDragStart={(e) => { e.dataTransfer.setData("application/x-sv-report", insert); e.dataTransfer.setData("text/plain", insert); }}
      onClick={() => (isBlock ? block(insert) : put(insert))}>{label}</button>
  );
  const T = (label: string, title: string, run: (e?: React.MouseEvent) => void, cls = ""): Tool => ({ label, title, run, cls });

  return (
    <div className="rd" role="region" aria-label={t("report")}>
      <div className="rd-head page-head">
        <h2 className="rd-title page-title"><Icon.Report aria-hidden="true" />{t("report")}</h2>
        <div className="seg" role="group" ref={views}>
          {(["write", "both", "show"] as View[]).map((v) => (
            <button key={v} className={view === v ? "on" : ""} aria-pressed={view === v} onClick={() => chooseView(v)}>{t(v === "write" ? "rdWrite" : v === "both" ? "rdBoth" : "rdShow")}</button>
          ))}
        </div>
        <span className="spacer" />
        <span className="rd-status" role="status">
          {updating ? t("rdUpdating") : problems.length ? <span className="rd-problems" title={problems.join("\n")}>⚠ {t("rdProblems", { n: problems.length })}</span> : null}
        </span>
        {/* RP-1 (owner, 2026-12-22): the report's language beside the export (it is what the file will be written in, not
            a setting of the screen); ONE save control - the page (Markdown) or the PDF (LaTeX) as its main half, every
            other format under its ▾ (no format twice; "PDF (LaTeX)" only for a LaTeX report) */}
        {real.length > 1 && !latex && (
          <label className="rd-which" title={t("rdWhichHint")}><span className="hint">{t("rdWhich")}</span>
            <select value={which} aria-label={t("rdWhich")} onChange={(e) => choose(e.target.value)}>
              <option value="">{t("rdWhichAll", { n: real.length })}</option>
              {which === "some" && <option value="some">{t("rdWhichSome", { n: about.length })}</option>}
              {real.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select></label>
        )}
        <select className="rd-lang" title={t("rdReportLangHint")} aria-label={t("reportLang")} value={meta.lang}
          onChange={(e) => setMeta({ lang: e.target.value as "en" | "he" })}>
          <option value="en">English</option><option value="he">עברית</option>
        </select>
        <span className="rd-saveas" role="group" aria-label={t("rdSaveAs")}>
          {!latex ? <button className="btn primary replay-make" disabled={!!busy} onClick={() => make("html")}>{busy === "html" ? t("loading") : t("rdSaveHtml")}</button>
            : <button className="btn primary rd-texpdf" disabled={!!busy || !tex?.best} title={tex?.best === "tectonic" ? t("rdTexPdfBuiltin") : tex?.best ? t("rdTexPdfHint", { e: tex.best }) : tex?.hint ?? ""}
              onClick={() => make("texpdf")}>{busy === "texpdf" ? t("loading") : t("rdTexPdf")}</button>}
          <button className="btn outline rd-export" disabled={!!busy} aria-haspopup="menu" title={t("rdSaveAsHint")}
            onClick={(e) => openMenu(e, [
              ...(!latex ? [
                { label: "PDF", run: () => make("pdf") },
                { label: "Word", run: () => make("docx") },
                { label: t("rdDeck"), run: () => {}, items: [
                  { label: t("rdDeckShortHtml"), run: () => make("deck", "short") },
                  { label: t("rdDeckLectureHtml"), run: () => make("deck", "lecture") },
                  { label: t("rdDeckShortPptx"), run: () => make("pptx", "short") },
                  { label: t("rdDeckLecturePptx"), run: () => make("pptx", "lecture") }] },
                { label: t("rdSaveMd"), run: () => make("md") },
                { label: "", sep: true, run: () => {} },
                { label: t("rdSendConfluence"), run: () => { void toConfluence(); } },
                { label: "", sep: true, run: () => {} },
              ] : []),
              { label: t("rdTexZip"), title: t("rdTexZipHint"), run: () => make("tex") },
            ])}>{busy && busy !== "html" && busy !== "texpdf" ? t("loading") : latex ? t("rdExport") : t("rdExportFormats")} <Icon.Chevron width={12} height={12} /></button>
        </span>
        <button className="iconbtn rd-options" title={t("rdOptionsCog")} aria-label={t("rdOptionsCog")} aria-haspopup="menu"
          onClick={(e) => openMenu(e, [
            { label: t("rdSource"), run: () => {}, items: [
              { label: "Markdown", checked: !latex, run: () => { void setFormat("md"); } },
              { label: "LaTeX", checked: latex, run: () => { void setFormat("tex"); } }] },
            { label: t("theme"), run: () => {}, items: [
              { label: t("light"), checked: meta.theme === "light", run: () => setMeta({ theme: "light" }) },
              { label: t("dark"), checked: meta.theme === "dark", run: () => setMeta({ theme: "dark" }) }] },
            // my templates: kept from this report, sent to a colleague, taken from one (they were three buttons among the ready reports)
            { label: t("rdMyLibrary"), heading: true, run: () => {} },
            { label: t("rpSaveMine"), run: () => { commitText(text); void saveMineAsk(text); } },
            { label: t("rpLibExport"), title: t("rpLibExportHint"), run: () => { void exportLibrary(); } },
            { label: t("rpLibImport"), title: t("rpLibImportHint"), run: () => { void importLibrary(); } },
            { label: "", sep: true, run: () => {} },
            { label: t("rdEmpty"), run: () => { toWrite(); commitText(text); typing.current = false; void clearReport(); } },
            { label: t("rdReset"), run: () => { void reset(); } },
          ])}><Icon.Settings /></button>
      </div>
      <DemoGuide />
      {!runs.some((r) => r.format !== "derived") && !sweepNames.length && (
        <p className="rd-start card info rd-nodata" role="status">{t("rdNoData")}</p>
      )}
      {offerSweeps && (
        <div className="rd-start card info" role="region" aria-label={t("rdStartSweepsGo")}>
          <span>{t("rdStartSweeps", { name: sweepNames.join(", ") })}</span>
          <button className="btn primary rd-start-sweeps" onClick={() => { void startSweeps(); }}>{t("rdStartSweepsGo")}</button>
          <button className="btn ghost rd-start-no" onClick={() => setStartGone(true)}>{t("rdStartNo")}</button>
        </div>
      )}
      {offerAuto && (
        <div className="rd-start rd-start-auto card info" role="region" aria-label={t("rdStartAutoGo", { name: autoName })}>
          <span>{t("rdStartAuto", { name: autoName })}</span>
          <button className="btn primary rd-start-auto-go" onClick={() => { void startAuto(); }}>{t("rdStartAutoGo", { name: autoName })}</button>
          <button className="btn ghost rd-start-empty" onClick={startEmpty}>{t("rdStartEmpty")}</button>
        </div>
      )}
      {(mine.others.length > 0 || mine.missing.length > 0) && (
        <p className="rd-about hint" role="status">
          {t("rdAbout", { list: names(mine.runs.map((r) => r.name)) })}
          {mine.missing.length > 0 && <> {t("rdAboutMissing", { list: names(mine.missing) })}{madeAs(ws) && <>{" "}<button className="linklike rd-about-again" onClick={again}>{t("rdAboutAgain")}</button></>}</>}
          {mine.others.length > 0 && <> {t(mine.others.length === 1 ? "rdAboutOther" : "rdAboutOthers", { n: mine.others.length, list: names(mine.others.map((r) => r.name)) })}{" "}
            <button className="linklike rd-about-add" onClick={takeIn}>{t("rdAboutAdd")}</button></>}
        </p>
      )}
      <div className={`rd-body rd-${view}`} ref={bodyRef} style={view === "show" ? undefined : { "--rd-cols": view === "write"
        ? `${cols.lib}px 6px minmax(0, 1fr)` : `${cols.lib}px 6px minmax(0, ${cols.ed}fr) 6px minmax(0, ${1 - cols.ed}fr)` } as CSSProperties}>
        {view !== "show" && (
          <aside className="rd-lib" aria-label={t("rdLibrary")}>
            <p className="hint">{t("rdLibHint")}</p>
            {/* RP-1: the user's own things (the session's tabs and plots, a value) come before the ready-made parts - a
                hand-written report uses them first, and they were under some forty entries */}
            <ReportParts block={block} ready={ready}
              selected={() => { const el = ed.current; return el ? el.value.slice(el.selectionStart ?? 0, el.selectionEnd ?? 0) : ""; }}
              own_={<>
                <h3 className="eyebrow">{t("rdLibPlots")}</h3>
                {ws.tabs.map((tb, ti) => (
                  <div key={tb.id} className="rd-lib-tab">
                    {lib(tb.name || `${t("tab")} ${ti + 1}`, `[[${tabRef(ws, tb)}]]`)}
                    {tb.plots.map((p, pi) => p.signals.length || p.objects?.length
                      ? lib(p.title || t("plotTitle", { n: pi + 1 }), `[[${plotRef(ws, tb, pi)}]]`) : null)}
                  </div>
                ))}
                <ValueForm put={(s) => put(s)} />
              </>} />
            {(ws.conditions ?? []).length > 0 && <>
              <h3 className="eyebrow">{t("rdLibConds")}</h3>
              <div className="rd-lib-tab">{(ws.conditions ?? []).map((c) => lib(c.name, `{{ holds("${c.name}") }}`, undefined, false))}</div>
            </>}
          </aside>
        )}
        {view !== "show" && splitter("lib")}
        {view !== "show" && (
          <section className="rd-editor">
            {/* UR12: one row - the tools that do not fit go into its ⋯ (Ctrl+Z / Ctrl+Y undo in the text; the top row's
                ↶ ↷ undo the work - no second pair here) */}
            {/* UR21: the text's own marks (heading, bold, italic, lists, a link) as buttons; everything put into the text
                (a table, math, a LaTeX block, a callout, a page break, a picture, a comment) in one Insert ▾ menu, in
                words - the glyphs (! ↧ </> ∑ TeX) had to be guessed from their tooltips */}
            <ToolRow label={t("rdLibrary")} more={t("rdMoreTools")} main={[
              T(t("rdInsert"), t("rdInsert"), (e) => { if (e) openMenu(e, (latex ? [
                [t("rdTable"), () => block("\\begin{tabular}{ll}\n\\toprule\n a & b \\\\\n\\midrule\n 1 & 2 \\\\\n\\bottomrule\n\\end{tabular}")],
                [t("rdMath"), () => put("x", ["$", "$"])],
                [t("rdEquation"), () => block("\\begin{align}\n  y &= x\n\\end{align}")],
                [t("rdPageBreak"), () => block("\\newpage")],
              ] as [string, () => void][] : [
                [t("rdTable"), () => block("| | |\n|---|---|\n| | |")],
                [t("rdMath"), () => put("x", ["$", "$"])],
                [t("rdInsTex"), () => block("```latex\n\\begin{align}\n  y &= x\n\\end{align}\n```")],
                [t("rdCallout"), () => block("> [!NOTE]\n> ")],
                [t("rdPageBreak"), () => block("\\newpage")],
                [t("rpToc"), () => block("[[toc]]")],
              ] as [string, () => void][]).concat([
                [t("rpPicture"), () => pictureInput.current?.click()],
                [t("rdComment"), () => { const el = ed.current; if (el) show(toggleComment(el.value, el.selectionStart ?? 0, el.selectionEnd ?? 0, latex)); }],
              ]).map(([label, run]) => ({ label, run }))); }, "rd-insert caret"),
              ...(latex ? [
                T("H", t("rdHeading"), () => put(t("rdHeading"), ["\\section{", "}"])),
                T("B", t("rdBold"), () => put("", ["\\textbf{", "}"]), "rd-b"),
                T("I", t("rdItalic"), () => put("", ["\\emph{", "}"]), "rd-i"),
                T("•", t("rdBullets"), () => block("\\begin{itemize}\n  \\item \n\\end{itemize}")),
                T("1.", t("rdNumbers"), () => block("\\begin{enumerate}\n  \\item \n\\end{enumerate}")),
                T("🔗", t("rdLink"), () => put("text", ["\\href{https://}{", "}"])),
              ] : [
                T("H", t("rdHeading"), () => linePrefix("## ")),
                T("B", t("rdBold"), () => put("", ["**", "**"]), "rd-b"),
                T("I", t("rdItalic"), () => put("", ["*", "*"]), "rd-i"),
                T("•", t("rdBullets"), () => linePrefix("- ")),
                T("1.", t("rdNumbers"), () => linePrefix("1. ")),
                T("🔗", t("rdLink"), () => put("text", ["[", "](https://)"])),
              ]),
            ]} end={[
              T(dir === "rtl" ? "RTL" : "LTR", t("rdDirection"), () => setDir(dir === "rtl" ? "ltr" : "rtl"), "rd-dir"),
              T("?", t("rdHelp"), () => setHelp(!help), help ? "on" : ""),
            ]} />
            <input ref={pictureInput} type="file" accept="image/png,image/jpeg,image/gif,image/webp" multiple hidden
              onChange={(e) => { void addPictures(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
            {help && <pre className="rd-help" dir="auto">{latex ? t("rdHelpTextTex") : `${t("rdHelpText")}\n${t("rdHelpMore")}`}</pre>}
            {suggestions && suggestions.list.length > 0 && (
              <div className="rd-suggest" role="listbox">
                {suggestions.list.map((s, i) => (
                  <button key={s} role="option" aria-selected={i === 0} className={i === 0 ? "on" : ""} onMouseDown={(e) => e.preventDefault()} onClick={() => accept(s)}>{s}</button>
                ))}
                <span className="hint">{t("rdSuggest", { s: suggestions.list[0] })}</span>
              </div>
            )}
            <textarea ref={ed} className="rd-text" dir={dir} spellCheck={false} value={text} placeholder={t("rdPlaceholder")}
              aria-label={t("report")}
              onChange={(e) => { edit(e.target.value); setCaret(e.target.selectionStart ?? 0); }}
              onSelect={(e) => { const el = e.target as HTMLTextAreaElement; setCaret(el.selectionStart ?? 0); selRef.current = { a: el.selectionStart ?? 0, b: el.selectionEnd ?? 0 }; }}
              onKeyDown={onKey} onDrop={onDrop} onPaste={onPaste}
              onBlur={() => { typing.current = false; commitText(text); }} />
          </section>
        )}
        {view === "both" && splitter("ed")}
        {view !== "write" && latex && (
          <section className="rd-preview rd-preview-tex">
            {!tex?.best && tex && <p className="rd-tex-none hint">{tex.hint}</p>}
            {texErr && !(tex && !tex.best) && <p className="rd-tex-err" role="alert">⚠ {texErr.line ? <button className="linklike" onClick={() => goLine(texErr.line!)}>{texErr.msg}</button> : texErr.msg}</p>}
            {pdf ? <>
              <iframe key={pdf} title={t("reportPreview")} className="rd-frame rd-pdf-frame" src={`/api/report/tex/pdf/${pdf}#navpanes=0&view=FitH`} />
              <button className="linklike rd-tex-open" onClick={() => { api.reportTexOpen(pdf).catch(() => {}); }}>{t("rdTexOpen")}</button>
            </> : tex?.best && !texErr ? <p className="empty-state">{t("rdTexWorking")}</p> : null}
          </section>
        )}
        {view !== "write" && !latex && (
          <section className="rd-preview">
            {updating && !writing && html && <p className="rd-old" role="status">{t("rdOld")}</p>}
            {writing ? <p className="empty-state rd-writing" role="status">{t("rdWriting", { name: autoName })}</p> : html ? <iframe ref={frame} title={t("reportPreview")} sandbox="allow-scripts" className="rd-frame"
              srcDoc={html.replace("</body>", SCROLL_JS + "</body>")}
              onLoad={() => frame.current?.contentWindow?.postMessage({ svDocScrollTo: scrollY.current }, "*")} />
              : <p className="empty-state">{t("rdUpdating")}</p>}
          </section>
        )}
      </div>
    </div>
  );
}

/** The value form: a signal, a statistic, where (all / between the cursors / what a plot shows - frozen to
 *  numbers: a report must not move with the cursors) and a condition -> {{ max(Roll, 10, 60, when="Auto") }}. */
function ValueForm({ put }: { put: (s: string) => void }) {
  const t = useT();
  const runs = useApp((s) => s.runs);
  const conds = useApp((s) => s.ws.conditions) ?? [];
  // student review N5: start from the signal in hand (the one selected, else the first on the plots) - not an empty box
  const [sig, setSig] = useState(() => {
    const st = useApp.getState();
    const id = st.selected?.sig ?? st.ws.tabs.flatMap((tb) => tb.plots).flatMap((p) => p.signals)[0]?.sig;
    return id && st.runs.some((r) => r.signals.some((x) => x.id === id)) ? refFor(st.runs, id) : "";
  });
  const [stat, setStat] = useState<string>("max");
  const [where, setWhere] = useState<"all" | "cursors" | "shown">("all");
  const [when, setWhen] = useState("");
  const names = useMemo(() => {
    const all = runs.flatMap((r) => r.signals.map((s) => refFor(runs, s.id)));
    return (sig ? fuzzySort(all, (x) => x, sig) : all).slice(0, 200);
  }, [runs, sig]);
  const go = () => {
    const st = useApp.getState();
    if (!sig.trim()) { st.toast({ kind: "error", text: t("rdValueNoSignal") }); return; }
    // a typo is said here, not as a red field in the document later (N5)
    if (!st.runs.some((r) => r.signals.some((x) => refFor(st.runs, x.id) === sig.trim()))) {
      st.toast({ kind: "error", text: t("rdValueUnknown", { name: sig.trim() }) }); return;
    }
    let win = "";
    if (where === "cursors") {
      const c = st.cursor;
      if (!(c.on && c.dual && c.t1 !== null && c.t2 !== null)) { st.toast({ kind: "error", text: t("rdValueNoCursors") }); return; }
      win = `, ${+Math.min(c.t1, c.t2).toFixed(3)}, ${+Math.max(c.t1, c.t2).toFixed(3)}`;
    } else if (where === "shown") {
      const tab = activeTab(st.ws), p = tab?.plots[tab.active ?? 0];
      const r = p ? st.ranges[rangeKey(tab, p)] : null;
      if (r) win = `, ${+r[0].toFixed(3)}, ${+r[1].toFixed(3)}`;
    }
    put(`{{ ${stat}(${sig.trim()}${win}${when ? `, when="${when}"` : ""}) }}`);
  };
  return (
    <div className="rd-value">
      <h3 className="eyebrow">{t("rdValue")}</h3>
      <label className="afield"><span>{t("rdValueSignal")}</span>
        <input list="rd-sigs" value={sig} onChange={(e) => setSig(e.target.value)} onFocus={(e) => e.target.select()} placeholder={t("rdValuePick")}
          className="rd-value-sig" aria-label={t("rdValueSignal")} /></label>
      <datalist id="rd-sigs">{names.map((n) => <option key={n} value={n} />)}</datalist>
      <div className="arow">
        <label className="afield"><span>{t("rdValueStat")}</span>
          <select value={stat} onChange={(e) => setStat(e.target.value)} className="rd-value-stat">{DOC_STATS.map((s) => <option key={s} value={s}>{s}</option>)}</select></label>
        <label className="afield"><span>{t("rdValueWindow")}</span>
          <select value={where} onChange={(e) => setWhere(e.target.value as typeof where)}>
            <option value="all">{t("rdWinAll")}</option><option value="cursors">{t("rdWinCursors")}</option><option value="shown">{t("rdWinShown")}</option></select></label>
      </div>
      {conds.length > 0 && (
        <label className="afield"><span>{t("rdValueWhen")}</span>
          <select value={when} onChange={(e) => setWhen(e.target.value)}><option value="">{t("rdValueAlways")}</option>
            {conds.map((c) => <option key={c.id} value={c.name}>{c.name}</option>)}</select></label>
      )}
      <button className="btn outline rd-value-insert" onClick={go}>{t("rdValueInsert")}</button>
    </div>
  );
}

type Tool = { label: string; title: string; run: (e?: React.MouseEvent) => void; cls: string };

/** UR12: the editor's tools on one row; those past its width go into a ⋯ menu (they wrapped - "?" alone on a row at
 *  1411 px). Each tool's width is measured once drawn, so the row is cut again on every resize without a flash. */
function ToolRow({ label, more, main, end }: { label: string; more: string; main: Tool[]; end: Tool[] }) {
  const row = useRef<HTMLDivElement>(null);
  const widths = useRef<number[]>([]);
  const count = main.length;
  const [fit, setFit] = useState(count);
  useLayoutEffect(() => {
    const el = row.current;
    if (!el) return;
    const calc = () => {
      el.querySelectorAll<HTMLElement>(".rd-tool-main").forEach((b, k) => { widths.current[k] = b.offsetWidth + 2; });
      const endW = [...el.querySelectorAll<HTMLElement>(".rd-tool-end")].reduce((a, b) => a + b.offsetWidth + 2, 0);
      const room = el.clientWidth - 16 - endW - 34;                     // padding, the end group, the ⋯ itself
      let used = 0, n = 0;
      while (n < count && used + (widths.current[n] ?? 30) <= room) used += widths.current[n++] ?? 30;
      let all = used;
      for (let k = n; k < count; k++) all += widths.current[k] ?? 30;
      setFit(all <= room + 34 ? count : n);
    };
    calc();
    const ro = new ResizeObserver(calc);
    ro.observe(el);
    return () => ro.disconnect();
  }, [count]);
  const btn = (x: Tool, cls: string) => (
    <button key={x.title} className={`iconbtn rd-tool ${cls} ${x.cls}`} title={x.title} aria-label={x.title} onMouseDown={(e) => e.preventDefault()} onClick={(e) => x.run(e)}>{x.label}</button>
  );
  const rest = main.slice(fit);
  return (
    <div className="rd-toolbar" role="toolbar" aria-label={label} ref={row}>
      {main.slice(0, fit).map((x) => btn(x, "rd-tool-main"))}
      {rest.length > 0 && <button className="iconbtn rd-tool rd-tool-more" aria-haspopup="menu" title={more} aria-label={more}
        onMouseDown={(e) => e.preventDefault()}
        onClick={(e) => openMenu(e, rest.map((x) => ({ label: `${x.label}  ${x.title}`, run: x.run })))}><Icon.More /></button>}
      <span className="spacer" />
      {end.map((x) => btn(x, "rd-tool-end"))}
    </div>
  );
}
