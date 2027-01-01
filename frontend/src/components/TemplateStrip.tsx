import { openAnswer } from "../answer";
import { countRender } from "../perf";
import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { api, type Template } from "../api";
import { activeTab, tabHasContent, useApp } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { fits as templateFits, tx } from "../templates";
import { openTemplates } from "../templateMenu";
import { openSuggested, openTemplateNow, openView } from "../smartStart";
import { askNow } from "../held";
import { focusWhereNext } from "../focusNext";
import { findIn, markFound, runFind, type FindId } from "../found";

/** Every template and how much of it the open files have (null until worked out, after the panel is drawn). One
 *  matching for both places the chips show (W3): the empty plot, then the file panel. */
function useFits(): { all: Template[]; fitOf: Map<string, number> | null } {
  const runs = useApp((s) => s.runs);
  const laterRuns = useDeferredValue(runs);
  const libOpen = useApp((s) => s.templatesOpen);
  const [all, setAll] = useState<Template[]>([]);
  // re-read the templates when the library closes (one may have been saved or deleted)
  useEffect(() => { if (!libOpen) api.templates().then((r) => setAll([...r.builtin, ...r.templates])).catch(() => {}); }, [libOpen]);
  const data = runs.filter((r) => r.format !== "derived");
  const [fitOf, setFitOf] = useState<Map<string, number> | null>(null);
  const runsKey = laterRuns.map((r) => `${r.id}:${r.signals.length}`).join("|");
  useEffect(() => {
    if (!all.length || !data.length) { setFitOf(null); return; }
    let off = false;
    templateFits(all, laterRuns).then((m) => { if (!off) setFitOf(m); }).catch(() => {});
    return () => { off = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [all, runsKey]);
  return { all, fitOf };
}

/** The few templates that fit the open files best - the file panel's strip. */
function useTemplatePicks(): Template[] {
  const { all, fitOf } = useFits();
  const several = useApp((s) => s.runs.filter((r) => r.format !== "derived").length > 1);
  return useMemo(() => {
    const f = (x: Template) => fitOf?.get(x.id) ?? 0;
    // real fits first (own templates and the built-in views); the automatic ones fill the rest
    const fitting = all.filter((x) => !x.generator && !x.broken && f(x) > 0.15).sort((a, b) => f(b) - f(a));
    // the automatic ones: the position on the map when a file has one (first: it is the more telling),
    // the quick look, and comparing when several files are open
    // (CC15: a file with commanded / measured pairs - a simulation, a control loop - is offered them side by side)
    const auto = [...all.filter((x) => (x.generator === "objects" || x.generator === "pairs") && f(x) > 0),
      ...all.filter((x) => x.generator === "quicklook" || (x.generator === "compare" && several))];
    return [...fitting, ...auto].slice(0, 3);
  }, [all, fitOf, several]);
}

/** The find of *Found in this file* that a view here already is: not offered twice (FoundBar reads it). */
const SAME_AS: Record<string, FindId> = { pairs: "pairs", objects: "objects" };

/** The chips: T48 one click opens the template when nothing has to be chosen (else the library);
 *  right-click: the library with its details. */
function TemplateChips({ picks, suggested, strong }: { picks: Template[]; suggested?: string | null; strong?: string | null }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [opening, setOpening] = useState<string | null>(null);   // the chip pressed says so itself until something opens
  // the start's suggestion opens as the card's "Open it" did: its default tabs, no question (U1)
  const open = async (x: Template) => {
    if (opening) return;                                          // (not disabled: that would take the keyboard's focus away)
    setOpening(x.id);
    try {
      const card = useApp.getState().startCard;
      if (x.id === suggested && card?.template?.id === x.id) { await openSuggested(card); return; }
      if (!(await openTemplateNow(x.id))) openTemplates(x.id);
    } finally { setOpening(null); }
  };
  return (
    <>
      {picks.map((x) => (
        <button key={x.id} className={`chipbtn${x.id === suggested ? " tpl-suggested" : ""}${x.id === strong ? " strong" : ""}`} onClick={() => { if (!opening) askNow(); void open(x); }}
          aria-disabled={opening === x.id || undefined} aria-busy={opening === x.id}
          onContextMenu={(e) => { e.preventDefault(); openTemplates(x.id); }}
          title={`${tx(x.description, lang) || tx(x.name, lang)}\n\n${t("tplChipHint")}`}>
          {x.generator === "compare" && strong !== undefined ? t("emptyCompare") : tx(x.name, lang)}
        </button>
      ))}
    </>
  );
}

/** W3: what the empty plot offers for the open files, one sentence and one row (owner, 2026-12-31: a file opens here,
 *  light): a run's map and full check, the views that fit (two), a quick look, the automatic report; several files are
 *  compared first. All of it from names, nothing worked out before a press. The file panel's strip takes over once
 *  something is plotted. */
export function EmptyPlotSuggestions() {
  const t = useT();
  const suggested = useApp((s) => s.startCard?.template?.id ?? null);
  const runs = useApp((s) => s.runs);
  const stripRun = useApp((s) => s.stripRun);
  const data = runs.filter((r) => r.format !== "derived");
  const run = data.find((r) => r.id === stripRun) ?? data[0];
  const { all, fitOf } = useFits();
  const chain = useMemo(() => !!run && findIn(run, runs).some((f) => f.id === "gnc" || f.id === "truthnav"), [run, runs]);
  const { compare, views, quick } = useMemo(() => {
    const f = (x: Template) => fitOf?.get(x.id) ?? 0;
    // a view made for other formats (an ArduPilot view for a .bin) comes after those made for this one (RV5)
    const forMe = (x: Template) => x.slots.every((sl) => !sl.formats?.length || !run || sl.formats.includes(run.format));
    // the start's own suggestion first (smartStart's ranking), then the best fits, then the position and the pairs
    const fitting = all.filter((x) => !x.generator && !x.broken && f(x) > 0.15).sort((a, b) => Number(b.id === suggested) - Number(a.id === suggested) || Number(forMe(b)) - Number(forMe(a)) || f(b) - f(a));
    // (a run with its chain has its map in the first button: no second one)
    const own = all.filter((x) => ((x.generator === "objects" && !chain) || x.generator === "pairs") && f(x) > 0);
    // the start's suggestion is this file's own fit (smartStart): offered also where the other open files dilute it
    const lead = all.filter((x) => x.id === suggested && !x.generator && !x.broken && !fitting.includes(x));
    return {
      compare: data.length > 1 ? all.filter((x) => x.generator === "compare").slice(0, 1) : [],
      views: [...lead, ...fitting, ...own].slice(0, 2),
      quick: all.filter((x) => x.generator === "quicklook").slice(0, 1),
    };
  }, [all, fitOf, suggested, run, data.length, chain]);
  const onItsWay = useApp((s) => !!s.starting);
  const offered = run && !onItsWay ? [...(chain ? ["gnc"] : []), ...views.flatMap((x) => SAME_AS[x.generator ?? ""] ?? [])].map((id) => `${run.id}:${id}`).join("|") : "";
  useEffect(() => {
    useApp.setState({ emptyOffers: offered ? offered.split("|") : [] });
    return () => useApp.setState({ emptyOffers: [] });
  }, [offered]);
  // on the tab the view is being made on, and no other
  const starting = useApp((s) => (s.starting?.tabId === activeTab(s.ws).id ? s.runs.find((r) => r.id === s.starting?.runId)?.name : undefined));
  // LEAP C: a recording that comes with its own requirements and did not meet them: what was found, and one press to see it on the signal
  const judged = useApp((s) => (run ? s.checksOf[run.id] : undefined));
  useApp((s) => s.settingsOpen);          // (the choice below may have been changed there)
  if (starting) return <div className="plot-empty plot-empty-start" data-tour="templates"><p role="status">{t("emptyPlotStarting", { file: starting })}</p></div>;
  const failed = judged?.results.filter((r) => r.status === "fail").length ?? 0, picture = judged?.answers?.find((p) => !p.met);
  const strong = failed ? undefined : compare[0]?.id ?? (chain ? null : views[0]?.id ?? quick[0]?.id);
  const alwaysView = () => {
    useApp.setState({ settingsOpen: true, settingsSection: "work" });
    // the row itself, once the section is laid out
    window.setTimeout(() => {
      const row = document.querySelector(".set-open-view");
      row?.scrollIntoView({ block: "center" });
      row?.querySelector<HTMLElement>("button[aria-checked='true']")?.focus();
    }, 150);
  };
  return (
    <div className="plot-empty plot-empty-start" data-tour="templates">
      {run && judged?.file && failed > 0 && (
        <div className="empty-answer" data-failed={failed}>
          <p className="empty-answer-from">{t("olAgainst", { file: run.name, checks: judged.file.slice(Math.max(judged.file.lastIndexOf("/"), judged.file.lastIndexOf("\\")) + 1) })}</p>
          <p className="empty-answer-said">{picture && picture.checks.length === failed ? picture.head : t("olFailed", { k: failed, n: judged.results.filter((r) => r.status !== "waived").length })}</p>
          {picture ? <button className="btn primary" onClick={() => openAnswer(run.id, picture)}>{t("olShow")}</button>
            : <button className="btn primary" onClick={() => useApp.setState({ panel: "log" })}>{t("olWhich")}</button>}
        </div>
      )}
      <p>{t(failed ? "emptyPlotElse" : "emptyPlotStart")}</p>
      {fitOf && run && (
        <div className="tpl-chips-row tpl-chips">
          <TemplateChips picks={compare} strong={strong} />
          {chain && (
            <button className={`chipbtn empty-map${compare.length || failed ? "" : " strong"}`} title={t("fndGncHint")}
              onClick={() => { askNow(); markFound(run.id, "gnc"); focusWhereNext(); void runFind("gnc", run); }}>
              {t("emptyMapCheck")}
            </button>
          )}
          <TemplateChips picks={[...views, ...quick]} suggested={suggested} strong={strong} />
          {/* OR-N1: the judged answer beside the views - the automatic report of the open files, in one click */}
          <button className="chipbtn chip-report" data-testid="chip-auto-report" title={t("rpReadyAutoHint")}
            onClick={() => { askNow(); void import("../reportReady").then((m) => m.openAutoReport("auto")); }}>
            <Icon.Report width={13} height={13} /> {t("chipAutoReport")}
          </button>
          <button className="linkbtn" onClick={() => openTemplates()}>{t("tplAll")}</button>
        </div>
      )}
      {openView() === "empty" && <button className="linkbtn empty-always" onClick={alwaysView}>{t("emptyAlwaysView")}</button>}
    </div>
  );
}

/* Templates in the file panel, for ANY kind of file (CSV, MAT, flight logs): the few that fit the open
   files best, the whole library, and saving the current plots as a template. W3: only once something is
   plotted - before that the suggestions are in the empty plot itself (one place at a time). */
export default function TemplateStrip() {
  countRender("TemplateStrip");
  const t = useT();
  const runs = useApp((s) => s.runs);
  const hasPlots = useApp((s) => s.ws.tabs.some(tabHasContent));
  // U7: once something is plotted the suggestions fold away (a click on the title shows them)
  const [unfold, setUnfold] = useState(false);
  const picks = useTemplatePicks();
  if (!runs.some((r) => r.format !== "derived") || !hasPlots) return null;
  return (
    <div className="tpl-strip" role="group" aria-label={t("tplStripTitle")}>
      <div className="tpl-strip-head">
        <Icon.Layout />
        <h3><button className="linklike tpl-strip-fold fold" aria-expanded={unfold} title={t("tplStripHint")}
          onClick={() => setUnfold(!unfold)}>{t("tplStripTitle")} <span className="muted">({picks.length})</span></button></h3>
        {/* 26.U3: folded, the strip is one line - the library is in the tabs' menu (+ ▾) and here again when
            unfolded. US-1: saving a template is in File ▾ (it was looked for there), not a second button here */}
        {unfold && <button className="linkbtn" onClick={() => openTemplates()}>{t("tplAll")}</button>}
      </div>
      {unfold && <div className="tpl-strip-picks tpl-chips"><TemplateChips picks={picks} /></div>}
    </div>
  );
}
