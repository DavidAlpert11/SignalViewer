/* H1 (owner, 2026-12-23): the start screen's three ways, of equal weight - *Run my program* (a line that works, pasted
   where it is asked for; the answer takes the whole card), *I have results* (one or several files in one dialog), *Go on /
   from a template* - and one quiet line of examples. SweepsArea.tsx's welcome holds it. */
import { undrawn } from "../../i18n/drawn";
import { useEffect, useRef, useState } from "react";
import { api, type RecentItem } from "../../api";
import { useApp, type MenuItem } from "../../store";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { openExample } from "../Welcome";
import { sweepApi } from "../../sweeps/api";
import { helpApi } from "../../sweeps/helpApi";
import { lastStudies, useSweeps } from "../../sweeps/state";
import { notify, notifyError } from "../../sweeps/notify";
import { openResults, openStudy, openStudyPath, STUDY_EXT } from "../../sweeps/fileMenu";
import { reopenLastStudies } from "../../sweeps/reopen";
import { startFromSetup } from "../../sweeps/setups";
import { openStudyFile, startFromNothing } from "../../sweeps/studyStore";
import { requestStudy } from "../../sweeps/studyOpen";
import { CasePanel } from "./CaseChecklist";
import AllStudies from "./AllStudies";
import { EMPTY_LINE, type LineState } from "../../sweeps/startLine";
import LineRead from "./StartCommand";
import SampleTable from "./SampleTable";
import StartBuild from "./StartBuild";
import { Example } from "./Example";

/** `leave`: what the welcome does before something else opens; `fromMenu`: shown over an open study (File ▾ New study…). */
export default function StartScreen({ leave, fromMenu }: { leave: () => void; fromMenu: boolean }) {
  const t = useT();
  const [text, setText] = useState(""), [line, setLine] = useState<LineState>(EMPTY_LINE), [build, setBuild] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  const [demoPath, setDemoPath] = useState(""), [gainsPath, setGainsPath] = useState(""), [envelopePath, setEnvelopePath] = useState("");
  const [folderEx, setFolderEx] = useState<Parameters<typeof openExample>[0] | null>(null);
  const [cases, setCases] = useState(false);          // SX8: the guided examples' panel under the three ways
  const [last, setLast] = useState<string[]>([]);
  const [recent, setRecent] = useState<RecentItem[]>([]);     // V9: the studies opened or saved lately (the first five in sight)
  const [all, setAll] = useState(false);                      // B2: all of them, with a search
  const busy = useSweeps((s) => s.busy), restoring = useSweeps((s) => s.restoring);
  useEffect(() => { void lastStudies().then(setLast); }, []);
  useEffect(() => { api.recent().then((r) => setRecent(r.items.filter((x) => x.kind === "study" && x.exists))).catch(() => {}); }, []);
  useEffect(() => {
    api.examples().then((xs) => {
      setFolderEx(xs.find((e) => e.id === "folderOfFlights") ?? null);
      const end = (id: string) => { const x = xs.find((e) => e.id === id); return x ? x.paths[x.paths.length - 1] : ""; };
      // the three drones' study is among the smart-sweep example's files (its guide's last step)
      setDemoPath(end("smartSweepDemo")); setEnvelopePath(end("runEnvelope")); setGainsPath(xs.find((e) => e.id === "smartSweepDemo")?.paths.find((p) => /drones\.svstudy\.json$/.test(p)) ?? "");
    }).catch(() => {});
  }, []);
  const typed = (v: string) => {
    // the rows are another line's now: what was corrected by their number goes; the inputs' answers stay by name
    setLine((s) => ({ ...s, fixes: {}, later: false }));
    setText(v);
  };
  const paste = async () => {
    box.current?.focus();
    try { const v = undrawn(await navigator.clipboard.readText()).trim(); if (v) typed(v); } catch { /* not allowed here: the box waits for Ctrl+V */ }
  };
  const menu = (e: React.MouseEvent, items: MenuItem[]) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    useApp.setState({ menu: { x: r.left, y: r.bottom + 2, items } });
  };
  const example = async () => { leave(); const { path } = await sweepApi.example(); await useSweeps.getState().open(path); };
  // the example's second sweep - finer where the first looked good - as a second table, both
  // merged into a third one, and the steps after Data on it
  const merged = async () => {
    leave();
    const { path, refine } = await sweepApi.example();
    await useSweeps.getState().open(path);
    const st = useSweeps.getState();
    await st.addTable(refine);
    const s = useSweeps.getState().studies[useSweeps.getState().active];
    await st.mergeTables(s.tables.map((x) => x.id), { names: s.tables.map((x) => x.name), how: "concat", keys: [], source: "_source", dedupe: false });
    notify(t("swMergedNew", { n: 2 }));
  };
  const resultEx: MenuItem[] = [
    { label: t("swTryExample"), run: () => { void example().catch(notifyError); } },
    { label: t("swTryMerged"), run: () => { void merged().catch(notifyError); } },
    ...(gainsPath ? [{ label: t("swTryGains"), run: () => { leave(); requestStudy(gainsPath); } }] : []),
    ...(folderEx ? [{ label: t("swTryFolder"), run: () => { leave(); openExample(folderEx); } }] : []),
  ];
  const runEx: MenuItem[] = [
    ...(demoPath ? [{ label: t("swTryDemo"), run: () => { leave(); requestStudy(demoPath, true); } }] : []),
    // EV7: from its own copy (it writes its rounds beside the study) - the same as Help ▸ Examples
    ...(envelopePath ? [{ label: t("swTryEnvelope"), run: () => { leave(); void api.prepareExample("runEnvelope").then((x) => requestStudy(x.paths[x.paths.length - 1])).catch(notifyError); } }] : []),
  ];
  // the user's own first, then the lab's and the examples (asked when the menu opens: one saved a moment ago is in it)
  const templates = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    void helpApi.setups().then(({ setups }) => {
      const items: MenuItem[] = setups.filter((x) => x.has.length).map((x) => ({ label: x.whose === "example" ? t("stplExample", { n: x.name }) : x.whose === "lab" ? t("stplLab", { n: x.name }) : x.name,
        title: x.path, run: () => { leave(); void startFromSetup(x).catch(notifyError); } }));
      useApp.setState({ menu: { x: r.left, y: r.bottom + 2, items: items.length ? items : [{ label: t("stplNone"), disabled: true, run: () => {} }] } });
    }).catch(notifyError);
  };
  const saved = () => { leave(); void openStudy(t("swOpenStudy")).then((m) => m && notify(m, "error")); };
  const openRecent = (p: string) => { leave(); if (p.toLowerCase().endsWith(STUDY_EXT)) void openStudyPath(p).catch(notifyError); else void openStudyFile(p); };
  const hasLast = last.length > 0 && !restoring, reading = !!text.trim();
  // (the study made is shown by its own part: the welcome is left by it)
  if (build) return <StartBuild onDone={() => {}} onBack={() => setBuild(false)} />;
  return (
    <>
      <div className="sw-ways sw-starts" data-reading={reading ? "1" : undefined}>
        <section className="sw-way" data-start="program">
          <h2 className="eyebrow">{t("ssRunTitle")}</h2>
          {!reading && <button className="btn primary sw-start ss-paste" disabled={busy} onClick={() => { void paste(); }}>{t("ssRunPaste")}</button>}
          <textarea ref={box} className="su-in ss-line" dir="ltr" rows={reading ? 1 : 2} value={text} spellCheck={false} aria-label={t("ssRunLabel")} title={t("ssRunLabel")}
            onChange={(e) => typed(e.target.value)} />
          <Example say="line" text={t("ssRunPh")} always />
          {reading ? <>
            <button type="button" className="btn ghost sm ss-back" onClick={() => { setText(""); setLine(EMPTY_LINE); }}>{t("ssBack")}</button>
            <LineRead text={text} state={line} setState={setLine} onDone={() => {}} />
          </> : <>
            <p className="hint">{t("ssRunHint")}</p>
            <div className="ss-links">
              <button className="linklike ss-build-open" onClick={() => setBuild(true)}>{t("ssRunBuild")}</button>
              <button className="linklike sw-start-nothing" disabled={busy} onClick={() => { leave(); startFromNothing(); }}>{t("ssRunEmpty")}</button>
            </div>
          </>}
        </section>
        {!reading && <>
          <section className="sw-way" data-start="have">
            <h2 className="eyebrow">{t("nsHave")}</h2>
            <span className="ss-with-help">
              <button className="btn primary sw-start sw-open-any" disabled={busy}
                onClick={() => { leave(); void openResults(t, fromMenu).catch(notifyError); }}><Icon.Open /> {t("ssHaveOpen")}</button>
              <SampleTable />
            </span>
            <p className="hint">{t("ssHaveHint")}</p>
          </section>
          <section className="sw-way" data-start="continue">
            <h2 className="eyebrow">{t("ssGoOn")}</h2>
            {hasLast ? (
              <button className="btn primary sw-start last-work-open" disabled={busy} title={last.join("\n")}
                onClick={() => { setLast([]); leave(); void reopenLastStudies(); }}><Icon.Open /> {t("swLastOpen")}</button>
            ) : <button className="btn primary sw-start sw-open-saved" disabled={busy} onClick={saved}><Icon.Open /> {t("swOpenStudy")}…</button>}
            {(hasLast || !recent.length) && <p className="hint sw-last-names">{hasLast ? `${last.slice(0, 3).join(", ")}${last.length > 3 ? ", …" : ""}` : t("wlNoLast")}</p>}
            {recent.length > 0 && <ul className="ss-recent" aria-label={t("ssRecent")}>{recent.slice(0, 5).map((x) => <li key={x.path}>
              <button className="linklike" disabled={busy} title={x.path} onClick={() => openRecent(x.path)}><bdi>{x.name.replace(/\.(svstudy\.json|svsweep)$/i, "")}</bdi></button> <span className="hint" dir="ltr">{x.folder.split(/[\\/]/).pop()}</span></li>)}</ul>}
            <div className="ss-links">
              {recent.length > 0 && <button className="linklike sw-all-studies" disabled={busy} onClick={() => setAll(true)}>{t("svAll")}…</button>}
              <button className="linklike sw-from-template" disabled={busy} aria-haspopup="menu" onClick={templates}>{t("ssFromTemplate")} ▾</button>
              {hasLast && <button className="linklike sw-open-saved" disabled={busy} onClick={saved}>{t("swOpenStudy")}…</button>}
            </div>
          </section>
        </>}
      </div>
      {!reading && <p className="hint ss-examples">{t("ssExamples")}{" "}
        <button className="linklike sw-examples" disabled={busy} aria-haspopup="menu" onClick={(e) => menu(e, resultEx)}>{t("ssExReady")} ▾</button>{" · "}
        <button className="linklike sw-cases-open" aria-expanded={cases} aria-controls="sw-cases" onClick={() => setCases(!cases)}>{t("ssExRun")} {cases ? "▴" : "▾"}</button></p>}
      {cases && !reading && <CasePanel before={leave} close={() => setCases(false)} more={runEx} />}
      {all && <AllStudies items={recent} open={(p) => { setAll(false); openRecent(p); }} onClose={() => setAll(false)} />}
    </>
  );
}
