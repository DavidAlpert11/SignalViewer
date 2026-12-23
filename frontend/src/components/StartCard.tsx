import { useEffect, useState } from "react";
import { tabHasContent, useApp, fileLabel } from "../store";
import { fmtNum, useT } from "../i18n";
import { Icon } from "../icons";
import { judgeAgainst } from "../judge";
import HealthRow from "./HealthRow";
import { looksLikeRuns } from "../recGroups";

/** T29: after the first file opens - the next step for it and, for a flight log, the findings of its health
 *  check most worth a look (the views that fit are offered by the empty plot, RW-1.3). Floats over the plot area (it does not
 *  take room from the plots) until closed or used. U2: once there is no template left to offer (the
 *  view is open), the findings are docked beside the timeline as "N findings" (FindingsDock) - they
 *  no longer cover the plots' data - and open over the plots only when asked. */
export default function StartCard() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const card = useApp((s) => s.startCard);
  const runs = useApp((s) => s.runs);
  const open = useApp((s) => s.findingsOpen);
  // a suggested view is for the start (the workspace was empty when it was offered): once anything is
  // plotted - a signal added, a plot moved to a new tab - it goes, instead of floating over the plots
  const underWay = useApp((s) => s.ws.tabs.some(tabHasContent));
  useEffect(() => {
    if (card?.template && underWay) useApp.setState({ startCard: card.health?.length || card.golden ? { ...card, template: null } : null });
  }, [card, underWay]);
  if (!card || !runs.some((r) => r.id === card.runId)) return null;
  if (!card.template && !card.golden && !open) return null;   // docked: FindingsDock
  // RW-1.3: the card no longer offers a view - the empty plot beside it does (its chips, All templates…); two blocks
  // offered the same template. A card with nothing of its own to say (no next step, no findings, no golden run) is not drawn.
  if (!card.golden && !card.health && !hasNext(card)) return null;
  // X folds the findings back into the dock (beside the timeline); a card without findings just closes
  const close = () => useApp.setState(card.golden || !card.health?.length ? { startCard: null }
    : { startCard: { ...card, template: null }, findingsOpen: false });
  const judge = async () => {
    const g = card.golden!;
    useApp.setState({ startCard: { ...card, golden: null }, findingsOpen: false });
    await judgeAgainst(card.runId, g);
  };
  return (
    <section className="start-card" role="dialog" aria-modal="false" aria-label={t("startTitle")}>
      <div className="start-head">
        <h3>{t("startTitle")} <span className="muted">{card.files ? t("startFiles", { n: card.files }) : fileLabel(runs, card.runId)}</span></h3>
        <button className="iconbtn" onClick={close} aria-label={t("close")} title={t("close")}><Icon.X /></button>
      </div>
      <NextStep card={card} />
      {card.golden && (
        <div className="start-tpl start-judge">
          <p>★ <b>{t("startJudge", { name: card.golden.name })}</b>
            <span className="muted"> · {t("startJudgeWhy", { p: fmtNum(Math.round(card.golden.share * 100), lang) })}</span></p>
          <div className="arow"><button className="btn primary" onClick={judge}>{t("startJudgeBtn")}</button></div>
        </div>
      )}
      {card.health && (
        <div className="start-health health">
          <h4>{card.health.length ? t("startWorthALook") : t("startHealthOk")}</h4>
          {card.health.length > 0 && <ol className="health-list">
            {card.health.map((f, i) => <HealthRow key={i} f={f} runId={card.runId} maxSpans={2} />)}
          </ol>}
          <button className="linklike" onClick={() => useApp.setState({ panel: "log" })}>{t("startLogPanel")}</button>
        </div>
      )}
    </section>
  );
}

/** U2: the health check's findings docked beside the timeline - "! 3 findings" opens them (the start
 *  card's list), × puts them away (the Log panel has them all, the timeline keeps their marks). */
export function FindingsDock() {
  const t = useT();
  const card = useApp((s) => s.startCard);
  const runs = useApp((s) => s.runs);
  const open = useApp((s) => s.findingsOpen);
  if (!card || card.template || !card.health?.length || !runs.some((r) => r.id === card.runId)) return null;
  const n = card.health.length;
  const level = card.health.some((f) => f.level === "error") ? "error" : "warning";
  return (
    <span className={`findings-dock ${level}`}>
      <button className="findings-btn" aria-expanded={open} onClick={() => useApp.setState({ findingsOpen: !open })}
        title={t("findingsShow")}>
        <span className={`hicon ${level}`} aria-hidden="true">{level === "error" ? "✕" : "!"}</span>
        {n === 1 ? t("findingsOne") : t("findingsN", { n })}
      </button>
      <button className="iconbtn sm" onClick={() => useApp.setState({ startCard: null, findingsOpen: false })}
        title={t("findingsHide")} aria-label={t("findingsHide")}><Icon.X width={12} height={12} /></button>
    </span>
  );
}

/* W4: the start card's second line names the next step for this file - several files: Compare; a flight log
   with findings: its N findings; a golden run fits: Judge it; otherwise nothing. One sentence, a link to the
   place; each reason is said once per session. */
const said = new Set<string>();
/** two files open that look like runs of one system (the Join question's own test), not parts of one recording */
function twoRuns(): boolean {
  const runs = useApp.getState().runs;
  const files = runs.filter((r) => r.format !== "derived" && r.format !== "group");
  const joined = runs.filter((r) => r.format === "group").flatMap((r) => r.group?.members ?? []);
  return files.length === 2 && !files.some((f) => joined.includes(f.id)) && looksLikeRuns(runs, files.map((f) => f.id));
}
type Next = { reason: string; text: string; link: string; go: () => void; link2?: string; go2?: () => void };
type Card = NonNullable<ReturnType<typeof useApp.getState>["startCard"]>;
function nextStepOf(t: ReturnType<typeof useT>, card: Card): Next | null {
  // IV (the sceptical pass): two runs of one system get no Join question - nothing else told a first-time user that
  // the app can say where they parted; two files: that question beside Compare
  if (card.files && card.files >= 2) return { reason: "compare", text: t("nextCompare", { n: card.files }), link: t("nextCompareLink"), go: () => useApp.setState({ panel: "compare" }),
    ...(card.files === 2 && twoRuns() ? { link2: t("nextPartedLink"), go2: () => { void import("../compareRuns").then((m) => m.openWhereTheyParted()); } } : {}) };
  if (card.health?.length) return { reason: "findings", text: card.health.length === 1 ? t("nextFindingsOne") : t("nextFindings", { n: card.health.length }),
    link: t("nextFindingsLink"), go: () => useApp.setState({ panel: "log" }) };
  if (card.golden) return { reason: "judge", text: t("nextJudge", { name: card.golden.name }), link: t("nextJudgeLink"), go: () => { const g = card.golden!; useApp.setState({ startCard: { ...card, golden: null } }); void judgeAgainst(card.runId, g); } };
  return null;
}

/** Whether the card has a next step to name (not yet said in this session, or said by this very card). */
const saidBy = new Map<string, string>();           // reason -> the recording whose card said it
function hasNext(card: Card): boolean {
  const next = nextStepOf((k) => k, card);
  return !!next && (!said.has(next.reason) || saidBy.get(next.reason) === card.runId);
}

function NextStep({ card }: { card: Card }) {
  const t = useT();
  const next = nextStepOf(t, card);
  // once per session per reason: the first card that has it keeps it while it is open
  const [mine] = useState(() => (next && (!said.has(next.reason) || saidBy.get(next.reason) === card.runId)
    ? (said.add(next.reason), saidBy.set(next.reason, card.runId), next.reason) : null));
  if (!next || next.reason !== mine) return null;
  return <p className="start-next" data-reason={next.reason}>{next.text} · <button className="linklike" onClick={next.go}>{next.link}</button>
    {next.link2 && next.go2 && <> · <button className="linklike start-next2" onClick={next.go2}>{next.link2}</button></>}</p>;
}
