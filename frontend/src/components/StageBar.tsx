import { shownKeys } from "../keymap";
import { countRender } from "../perf";
import { openMenu } from "./Overlays";
import { useEffect, useRef, useState } from "react";
import { actions, activeTab, gridCells, MAX_PLOTS, rangeKey, useApp } from "../store";
import { foldedTab, isFolded } from "../foldedTab";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { InspectorToggle, PlotTabs } from "./TopBar";
import { layoutDrops } from "../store/actions/layout";
import { quickOpItems } from "../quickOps";

const QUICK: [number, number][] = [[1, 1], [2, 1], [3, 1], [1, 2], [2, 2], [3, 2], [3, 3]];

function LayoutIcon({ r, c }: { r: number; c: number }) {
  const cells = [];
  for (let i = 0; i < r; i++) for (let j = 0; j < c; j++)
    cells.push(<rect key={`${i}${j}`} x={2 + j * (16 / c) + 0.6} y={3 + i * (14 / r) + 0.6} width={16 / c - 1.2} height={14 / r - 1.2} rx="1" />);
  return <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.3" aria-hidden="true">{cells}</svg>;
}

/** Any rows x columns with at most MAX_PLOTS plots (V-02): hover the grid or type. */
/** The layout popover (T20): the common layouts, then any rows × columns. */
function GridPicker({ rows, cols, anchor, onPick, onClose, solo, onSolo, drops }: { rows: number; cols: number; anchor: DOMRect | null; onPick: (r: number, c: number) => void; onClose: () => void;
  solo?: boolean; onSolo?: () => void; drops?: (r: number, c: number) => number }) {
  const t = useT();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const off = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) onClose(); };
    // F18: Esc closes it wherever the focus is (it worked only with the focus inside)
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); onClose(); } };
    window.addEventListener("mousedown", off);
    window.addEventListener("keydown", esc, true);
    return () => { window.removeEventListener("mousedown", off); window.removeEventListener("keydown", esc, true); };
  }, [onClose]);
  // fixed, so the toolbar (which scrolls horizontally) does not clip it
  const rtl = document.documentElement.dir === "rtl";
  const style: React.CSSProperties = anchor ? { position: "fixed", top: anchor.bottom + 4,
    ...(rtl ? { right: window.innerWidth - anchor.right } : { left: anchor.left }) } : {};
  const [hover, setHover] = useState<[number, number]>([rows, cols]);
  const [r, setR] = useState(String(rows)), [c, setC] = useState(String(cols));
  const ok = (a: number, b: number) => a >= 1 && b >= 1 && a * b <= MAX_PLOTS;
  const nr = Number(r), nc = Number(c);
  return (
    <div className="gridpick" ref={box} style={style} role="dialog" aria-label={t("layout")}
      onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}>
      <div className="gridpick-quick">
        {QUICK.map(([qr, qc]) => (
          <button key={`${qr}x${qc}`} className="iconbtn" aria-pressed={rows === qr && cols === qc}
            onClick={() => onPick(qr, qc)} title={`${qr} × ${qc}`} aria-label={`${t("layout")} ${qr} × ${qc}`}>
            <LayoutIcon r={qr} c={qc} />
          </button>
        ))}
      </div>
      <div className="gridpick-cells">
        {Array.from({ length: MAX_PLOTS * MAX_PLOTS }, (_, k) => {
          const rr = Math.floor(k / MAX_PLOTS) + 1, cc = (k % MAX_PLOTS) + 1;
          const allowed = rr * cc <= MAX_PLOTS;
          return <button key={k} disabled={!allowed} className={allowed && rr <= hover[0] && cc <= hover[1] ? "on" : ""}
            aria-label={`${rr} × ${cc}`} onMouseEnter={() => allowed && setHover([rr, cc])}
            onFocus={() => allowed && setHover([rr, cc])} onClick={() => onPick(rr, cc)} />;
        })}
      </div>
      <div className="gridpick-label" dir="ltr">{hover[0]} × {hover[1]}</div>
      {/* LY2: said before the click - plots with signals that would find no cell in the hovered layout */}
      {!!drops?.(hover[0], hover[1]) && <div className="gridpick-drops" role="status">{t("lyLayoutDrops", { n: drops(hover[0], hover[1]) })}</div>}
      <div className="gridpick-type">
        <input aria-label={t("rows")} inputMode="numeric" value={r} onChange={(e) => setR(e.target.value)} />
        <span>×</span>
        <input aria-label={t("columns")} inputMode="numeric" value={c} onChange={(e) => setC(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && ok(nr, nc)) onPick(nr, nc); }} />
        <button className="btn outline" disabled={!ok(nr, nc)} onClick={() => onPick(nr, nc)}>{t("apply")}</button>
      </div>
      <div className="gridpick-hint">{t("maxPlots", { n: MAX_PLOTS })}</div>
      {/* one plot at a time is a way to lay the tab out, so it is chosen here (and with M) */}
      {onSolo && <button className="btn outline gridpick-solo" aria-pressed={!!solo} onClick={onSolo} title={t("soloHint")}>
        <LayoutIcon r={1} c={1} /><span>{t("soloPlot")}</span><span className="kbd">M</span>
      </button>}
    </div>
  );
}

/** DS1 (b): two or more legend chips Ctrl+clicked - said in the stage bar, with the first operation one click away and
 *  Operations ▾: the same items as the selected chips' right-click (quickOps.ts), a visible way to that menu (as ⋯ is
 *  for the plot's right-click, F25), not a second control. × clears the selection. */
function SelectionSegment() {
  const t = useT();
  const multi = useApp((s) => s.multi);
  useApp((s) => s.runs);                                  // (the names in the items)
  const sel = Array.from(new Set(multi.map((m) => m.sig)));
  if (sel.length < 2) return null;
  const items = () => quickOpItems(sel, multi[0]?.plotId).filter((x, i, a) => !(x.sep && i === a.length - 1));
  const first = items().find((x) => !x.heading && !x.sep && !x.items);
  const open = (e: React.MouseEvent) => {
    e.stopPropagation();
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    useApp.setState({ menu: { x: document.documentElement.dir === "rtl" ? Math.max(8, r.right - 240) : r.left, y: r.bottom + 4, items: items() } });
  };
  return (
    <>
      <span className="sep" />
      <span className="stage-sel" role="group" aria-label={t("selN", { n: sel.length })}>
        <span className="stage-sel-n">{t("selN", { n: sel.length })}</span>
        {first && <button className="btn sm stage-sel-first" title={t("selFirstHint")} onClick={first.run}><bdi>{first.label}</bdi></button>}
        <button className="btn sm stage-sel-ops" aria-haspopup="menu" title={t("selOpsHint")} onClick={open}>
          <span>{t("selOps")}</span><Icon.Chevron /></button>
        <button className="iconbtn sm round stage-sel-clear" aria-label={t("selClear")} title={t("selClear")}
          onClick={() => useApp.setState({ multi: [] })}><Icon.X /></button>
      </span>
    </>
  );
}

export default function StageBar() {
  countRender("StageBar");
  const t = useT();
  const whole = useApp((s) => activeTab(s.ws));
  const tab = isFolded(whole) ? foldedTab(whole) : whole;          // as it is drawn
  // N6: only what the buttons show - the time itself changes every frame of playback
  const cursor = { on: useApp((s) => s.cursor.on), dual: useApp((s) => s.cursor.dual) };
  const streaming = useApp((s) => s.streaming);
  const hasRuns = useApp((s) => s.runs.length > 0);
  const follow = useApp((s) => s.follow);
  const plot = tab.plots[tab.active];
  const canBack = useApp((s) => !!plot && (s.zoomHistory[rangeKey(tab, plot)]?.length ?? 0) > 0);
  const [picker, setPicker] = useState(false);
  const [anchor, setAnchor] = useState<DOMRect | null>(null);
  const solo = useApp((s) => s.soloPlot) && tab.plots.length > 1;
  const spaceFits = useApp((s) => s.spaceDoes) === "fit";          // KB-1: the tooltips name the key Space has now
  const spanCells = gridCells(tab).cells.length;        // LY4: plots that span cells - the grid holds fewer plots
  const linkTabs = useApp((s) => s.linkXTabs);
  const showLink = tab.plots.length > 1 || linkTabs || !tab.linkX;

  return (
    <div className="stage-bar">
      {/* D1 (decision 5): the plot tabs are about the plots - here, at the start of the stage bar */}
      <PlotTabs />
      <span className="sep" />
      {/* T20: one layout button: the current layout; the popover has the common ones and any size */}
      <span className="pick-wrap">
        {/* enlarged, the button says so (which plot of how many) - the mode is never invisible */}
        <button className="btn layout-btn" aria-pressed={solo || undefined} aria-expanded={picker} aria-haspopup="dialog" title={solo ? t("soloOnHint") : t("layoutHint")} aria-label={t("layout")}
          onClick={(e) => { setAnchor((e.currentTarget as HTMLElement).getBoundingClientRect()); setPicker(!picker); }}>
          <LayoutIcon r={solo ? 1 : Math.min(tab.rows, 3)} c={solo ? 1 : Math.min(tab.cols, 3)} />
          <span>{solo ? t("soloOf", { i: tab.active + 1, n: tab.plots.length }) : <><bdi dir="ltr">{tab.rows} × {tab.cols}</bdi>{spanCells < tab.rows * tab.cols ? ` · ${t("ly4LayoutPlots", { n: spanCells })}` : ""}</>}</span>
        </button>
        {picker && <GridPicker rows={tab.rows} cols={tab.cols} anchor={anchor} onClose={() => setPicker(false)}
          onPick={(r, c) => { useApp.setState({ soloPlot: false }); actions.setLayout(r, c); setPicker(false); }}
          solo={solo} onSolo={tab.plots.length > 1 ? () => { useApp.setState({ soloPlot: !solo }); setPicker(false); } : undefined}
          drops={(r, c) => layoutDrops(tab, r, c)} />}
      </span>
      {/* review 2026-11-16: a word, not "X" (it read like a close button) */}
      {/* H: one plot has nothing to be linked with - the two are in ⋯ then; a link switched off, or on every tab, shows */}
      {showLink && <><span className="sep" /><button className="btn link-x" aria-pressed={tab.linkX} onClick={actions.toggleLinkX} title={`${t("linkX")} (${shownKeys("L")})`}><Icon.Link /><span>{t("linkXShort")}</span></button>
      {/* ANB F10: Link X ▾ - also every tab: a tab switched to opens on the same time window */}
      <button className="iconbtn link-x-more" aria-haspopup="menu" aria-pressed={linkTabs || undefined} aria-label={t("anbLinkXMenu")} title={t("anbLinkXMenu")}
        onClick={(e) => openMenu(e, [
          { label: t("anbLinkXTab"), run: actions.toggleLinkX, checked: tab.linkX, cmd: "link" },
          { label: t("anbLinkXTabs"), run: actions.toggleLinkXTabs, checked: linkTabs, cmd: "link-tabs" },
        ])}><Icon.Chevron width={12} height={12} /></button></>}
      {/* W16: linking the value axes is rare - in the More menu (and the palette); shown here while it is on */}
      {tab.linkY && <button className="btn" aria-pressed onClick={actions.toggleLinkY} title={t("linkY")}><Icon.Link /><span className="hide-narrow">{t("linkYShort")}</span></button>}
      <span className="sep" />
      <button className="btn" onClick={actions.resetZoom} title={`${t("resetZoom")} (${shownKeys(spaceFits ? "Space · R" : "R")})`}><Icon.Reset /><span className="hide-narrow">{t("resetZoom")}</span></button>
      {/* T49 item 10: the cursors next to the zoom (they are used together), icon + name, key in the tooltip */}
      <span className="sep" />
      <button className="btn cursor-btn" aria-pressed={cursor.on} onClick={actions.toggleCursor} title={`${t("cursor")} (${shownKeys(spaceFits ? "C" : "C · Space")})`}><Icon.Cursor /><span className="hide-narrow">{t("cursor")}</span></button>
      <button className="btn cursor-btn" aria-pressed={cursor.on && cursor.dual} onClick={actions.toggleDual} title={`${t("dualCursor")} (${shownKeys("D")})`}><Icon.Dual /><span className="hide-narrow">{t("dualCursor")}</span></button>
      {/* U7: the rare things about the plots in one labelled menu. RW-1.11: one place each - "Clear this tab's plots" is
          the first row of the top bar's Clear ▾ (it was here too); the previous zoom is here, not also in every plot's ⋯ ▸ View */}
      <button className="iconbtn stage-more" aria-haspopup="menu" aria-label={t("stageMore")} title={t("stageMore")}
        onClick={(e) => openMenu(e, [
          { label: `${t("zoomBack")} (Backspace)`, run: actions.zoomBack, disabled: !canBack, cmd: "zoomback" },
          { label: t("linkY"), run: actions.toggleLinkY, checked: !!tab.linkY, cmd: "linky" },
          ...(showLink ? [] : [{ label: t("anbLinkXTab"), run: actions.toggleLinkX, checked: tab.linkX, cmd: "link" },
            { label: t("anbLinkXTabs"), run: actions.toggleLinkXTabs, checked: linkTabs, cmd: "link-tabs" }]),
          { label: t("setLinesApply"), run: () => { actions.applyLineDefaults(); }, cmd: "restyle-lines" },     // UR14 (was in Settings)
          // MRp: the tab's states strip is found here too (its own + shows only once it has a row) - the same picker
          { label: t("mrsCmdTab"), run: () => useApp.setState({ stripPick: "tab" }), disabled: !hasRuns, cmd: "mrs-tab" },
        ])}><Icon.More /></button>
      <SelectionSegment />
      {streaming && <>
        <span className="sep" />
        <span className="bar-label">{t("follow")}</span>
        <select className="mini-select" value={follow ?? ""} onChange={(e) => useApp.setState({ follow: e.target.value ? Number(e.target.value) : null })} aria-label={t("follow")}>
          <option value="">{t("followOff")}</option>
          {[10, 30, 60, 300].map((v) => <option key={v} value={v}>{v} {t("seconds")}</option>)}
        </select>
      </>}
      {/* CC1: the Inspector's switch - about the plots, so at the stage bar's end (it was in the top row).
          RW-1.13: pinned to the first row's end (CSS) - when the bar wrapped it stood alone on a second row */}
      <InspectorToggle />
    </div>
  );
}
