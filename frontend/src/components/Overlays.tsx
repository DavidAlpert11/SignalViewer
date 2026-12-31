import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { actions, activeTab, useApp, type MenuItem } from "../store";
import { useT } from "../i18n";
import { Icon } from "../icons";
import { menuRows } from "../menuRows";
import type { Tick } from "../confirmTick";
import { useAway, useEscape } from "./away";
import { focusBefore, giveFocusBack, keyboardFocused } from "../keys";

export { escapeTaken, useEscape } from "./away";

/* ------------------------------------------------------------ dialog focus (F18) */
const FOCUSABLE = 'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])';

/** Every modal dialog (a .dialog on a .scrim) takes the keyboard while it is open: the focus moves
 *  into it (it stayed on the button behind the scrim, so Esc and type-to-filter did nothing until a
 *  click), Tab cycles inside it, and when it closes the focus goes back where it was. One watcher
 *  for all the dialogs, mounted once in App, so a new dialog gets it without doing anything. */
export function ModalFocus() {
  useEffect(() => {
    const stack: { dlg: HTMLElement; before: ReturnType<typeof focusBefore> }[] = [];
    const top = () => {
      const all = Array.from(document.querySelectorAll<HTMLElement>(".scrim > .dialog"));
      return all.find((d) => d.closest(".scrim-top")) ?? all[all.length - 1] ?? null;
    };
    const sync = () => {
      while (stack.length && !document.contains(stack[stack.length - 1].dlg)) {      // closed: focus back
        const { before } = stack.pop()!;
        // after this key's own work is over (the Enter that closed the dialog must not also press what gets the
        // focus), and only when nothing else took the focus meanwhile
        window.setTimeout(() => { const now = top(); if (before && (!now || now.contains(before.el))) giveFocusBack(before); }, 0);
      }
      const d = top();
      if (!d || stack.some((x) => x.dlg === d)) return;
      // KB-1: what had the focus before the dialog (its autoFocus field has it by now), to give it back on closing;
      // and every dialog says it is modal (the page behind is not the screen reader's while it is open)
      stack.push({ dlg: d, before: focusBefore(d) });
      if (!d.hasAttribute("role")) d.setAttribute("role", "dialog");
      if (!d.hasAttribute("aria-modal")) d.setAttribute("aria-modal", "true");
      if (!d.contains(document.activeElement)) {             // an autoFocus field inside keeps its focus
        if (!d.hasAttribute("tabindex")) d.setAttribute("tabindex", "-1");
        d.focus({ preventScroll: true });
      }
    };
    const obs = new MutationObserver(sync);
    obs.observe(document.body, { childList: true, subtree: true });
    const onKey = (e: KeyboardEvent) => {
      const d = top();
      if (e.key !== "Tab" || !d) return;
      const items = Array.from(d.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((x) => x.offsetParent !== null);
      if (!items.length) { e.preventDefault(); d.focus(); return; }
      const first = items[0], last = items[items.length - 1], at = document.activeElement as HTMLElement | null;
      const inside = !!at && d.contains(at);
      if (e.shiftKey && (!inside || at === first || at === d)) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && (!inside || at === last)) { e.preventDefault(); first.focus(); }
    };
    window.addEventListener("keydown", onKey, true);
    return () => { obs.disconnect(); window.removeEventListener("keydown", onKey, true); };
  }, []);
  return null;
}

/* ------------------------------------------------------------ context menu */
const ITEM = '[role^="menuitem"]:not(:disabled)';
export function openMenu(e: React.MouseEvent, items: MenuItem[]) {
  e.preventDefault();
  e.stopPropagation();
  // a button's own menu opens under it, never over it; a right-click's where it was clicked
  const el = e.type === "click" ? (e.currentTarget as HTMLElement | null)?.closest?.("button") : null, r = el?.getBoundingClientRect();
  useApp.setState({ menu: r && r.height > 0 && r.height < 80 ? { x: r.left, y: r.bottom + 4, items } : { x: e.clientX, y: e.clientY, items } });
}

const closeMenu = () => useApp.setState({ menu: null });

export function ContextMenu() {
  const menu = useApp((s) => s.menu);
  const ref = useRef<HTMLDivElement>(null);
  const subRef = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState({ x: 0, y: 0 });
  const [sub, setSub] = useState<number | null>(null);       // the open submenu (T21b)
  const [subFlip, setSubFlip] = useState({ side: false, up: 0 });
  // where it stands is settled before it is seen (layout effects): it was drawn in the corner, or where the last one was, and then jumped -
  // under a quick hand, or on a slow computer, the row that was pressed was not there any more
  useLayoutEffect(() => {
    setSub(null);
    if (!menu) return;
    const el = ref.current, w = el?.offsetWidth ?? 220, h = el?.offsetHeight ?? 200;      // kept inside the window
    setPos({ x: Math.min(menu.x, window.innerWidth - w - 8), y: Math.min(menu.y, window.innerHeight - h - 8) });
  }, [menu]);
  useAway(() => [ref.current], closeMenu, !!menu, true);
  // a submenu that would leave the window opens on the other side / higher
  useLayoutEffect(() => {
    const el = subRef.current;
    if (sub === null || !el) { setSubFlip({ side: false, up: 0 }); return; }
    // where it would be on its usual side, from its item (WC: measured where it was drawn, a submenu opened after a
    // flipped one stayed flipped... and then flipped back off the screen - a long one at the window's edge was lost)
    const w = el.parentElement!.getBoundingClientRect(), width = el.offsetWidth;
    const left = document.documentElement.dir === "rtl" ? w.left + 4 - width : w.right - 4;
    setSubFlip({ side: left + width > window.innerWidth - 4 || left < 4, up: Math.max(0, w.top - 5 + el.offsetHeight - window.innerHeight + 8) });
  }, [sub]);
  useEffect(() => {
    if (!menu) return;
    // KB-1: the focus goes back to what opened the menu when it closes with nothing else taking it (Esc, a click away)
    const at = document.activeElement as HTMLElement | null;
    const opener = at && at !== document.body ? { el: at, kb: keyboardFocused(at) } : null;
    window.addEventListener("blur", closeMenu);
    // FI 14: the keyboard in the menu at once - its first item focused, the arrows move from there
    ref.current?.querySelector<HTMLElement>(ITEM)?.focus({ preventScroll: true });
    return () => {
      window.removeEventListener("blur", closeMenu);
      window.setTimeout(() => giveFocusBack(opener), 0);          // (after the Enter that chose an item: it must not press the opener)
    };
  }, [menu]);
  // a submenu opened from its item (Enter, the arrow, a click): its first item takes the keyboard
  useEffect(() => {
    const el = subRef.current;
    if (sub !== null && el && el.parentElement?.contains(document.activeElement)) el.querySelector<HTMLElement>(ITEM)?.focus({ preventScroll: true });
  }, [sub]);
  if (!menu) return null;
  const rtl = document.documentElement.dir === "rtl";
  // FI 14: up / down / Home / End among the enabled items of the menu the focus is in; back (left, right in RTL)
  // from a submenu to its item
  const onMenuKey = (e: React.KeyboardEvent) => {
    const at = document.activeElement as HTMLElement | null;
    const own = at?.closest<HTMLElement>('[role="menu"]') ?? ref.current;
    if (!own) return;
    const items = Array.from(own.querySelectorAll<HTMLElement>(ITEM)).filter((x) => x.closest('[role="menu"]') === own);
    const k = items.indexOf(at as HTMLElement);
    const go = (n: number) => { e.preventDefault(); e.stopPropagation(); items[(n + items.length) % items.length]?.focus(); };
    if (e.key === "ArrowDown") go(k + 1);
    else if (e.key === "ArrowUp") go(k < 0 ? items.length - 1 : k - 1);
    else if (e.key === "Home") go(0);
    else if (e.key === "End") go(items.length - 1);
    else if (e.key === (rtl ? "ArrowRight" : "ArrowLeft") && own !== ref.current) {
      e.preventDefault(); e.stopPropagation();
      const back = own.parentElement?.querySelector<HTMLElement>(':scope > [role="menuitem"]');
      setSub(null); back?.focus();
    }
  };
  // DS1: a greyed item says why (`why`: its tooltip and a muted second line); `cmd` names it in the registry
  const under = (it: MenuItem) => (it.why && it.disabled ? it.why : it.what);
  const body = (it: MenuItem) => under(it)
    ? <span className="menu-label">{it.label}<small className="menu-why">{under(it)}</small></span> : it.label;
  const leaf = (it: MenuItem, i: number) => it.sep ? <div key={i} className="menu-sep" /> : (
    <button key={i} role={it.checked === undefined ? "menuitem" : "menuitemradio"} aria-checked={it.checked}
      disabled={it.disabled} className={(it.danger ? "danger" : "") + (it.checked ? " checked" : "") + (under(it) ? " has-why" : "")}
      title={it.title ?? it.why} data-cmd={it.cmd}
      onClick={() => { useApp.setState({ menu: null }); it.run(); }}>
      {it.checked !== undefined && <span className="menu-check" aria-hidden="true">{it.checked ? "✓" : ""}</span>}
      {body(it)}
      {it.keys && <span className="menu-keys" aria-hidden="true">{it.keys}</span>}
    </button>
  );
  // an item that opens a submenu (top level only: one level of submenu is the menu's limit)
  const subItem = (it: MenuItem, i: number) => (
    // a click opens the submenu, never toggles it: the hover that comes with the click has
    // opened it already, and a toggle closed it again (a flaky e2e)
    <div key={i} className="menu-subwrap" onMouseEnter={() => setSub(i)} onMouseLeave={() => setSub(null)}>
      <button role="menuitem" aria-haspopup="menu" aria-expanded={sub === i} disabled={it.disabled}
        className={sub === i ? "open" : ""} onClick={() => setSub(i)} title={it.title ?? it.why} data-cmd={it.cmd}
        onKeyDown={(e) => { if (e.key === (rtl ? "ArrowLeft" : "ArrowRight")) { e.preventDefault(); setSub(i); } }}>
        {body(it)}<span className="menu-more caret-mark to-side" aria-hidden="true" />
      </button>
      {sub === i && it.items && (
        <div ref={subRef} role="menu" className={"menu ctx sub" + (subFlip.side ? " flip" : "")}
          style={subFlip.up ? { top: -5 - subFlip.up } : undefined}>
          {list(it.items, `menu-sub-${i}`, false)}
        </div>
      )}
    </div>
  );
  // FI 14: a title and the items under it as one named group (a screen reader says the group's name) - at the top
  // level as in a submenu (DS1: a top-level title was drawn as an item that did nothing)
  const list = (items: MenuItem[], base: string, top: boolean): React.ReactNode[] => {
    const one = (it: MenuItem, i: number) => (top && it.items ? subItem(it, i) : leaf(it, i));
    return menuRows(items).map((r) => r.kind === "item" ? one(r.item, r.i) : (
      <div key={r.i} role="group" aria-labelledby={`${base}-${r.i}`} className="menu-group">
        <div id={`${base}-${r.i}`} className="menu-head">{r.head.label}</div>{r.items.map((x) => one(x.item, x.i))}</div>
    ));
  };
  return (
    <div className={`menu ctx${menu.items.length > 14 && !menu.items.some((it) => it.items) ? " long" : ""}`} ref={ref} role="menu" style={{ left: pos.x, top: pos.y }} onMouseDown={(e) => e.stopPropagation()}
      onKeyDown={onMenuKey}>
      {list(menu.items, "menu-top", true)}
    </div>
  );
}

/* ------------------------------------------------------------ confirm (uses the prompt dialog without a field) */
/** `warn`: a warning shown above the text (e.g. what the app noticed in a command before it runs). */
export function confirmAsk(title: string, text: string, okLabel?: string, danger = false, warn?: string): Promise<boolean> {
  return new Promise((resolve) => useApp.setState({
    promptDialog: { title, label: text, value: "", confirmOnly: true, okLabel, danger, warn, resolve: (v: string | null) => resolve(v !== null) } as never,
  }));
}

/* ------------------------------------------------------------ prompt dialog */
export function prompt(title: string, label: string, value: string, multiline = false, note?: string): Promise<string | null> {
  return new Promise((resolve) => useApp.setState({ promptDialog: { title, label, value, multiline, note, resolve } }));
}

/** CP6: one choice from a list (the dialog of prompt with a select); null when cancelled. */
export function choose(title: string, label: string, options: { value: string; label: string }[], value: string, note?: string): Promise<string | null> {
  return new Promise((resolve) => useApp.setState({ promptDialog: { title, label, value, options, note, resolve } }));
}

/** Several choices from a list (the same dialog, a box per option, and one button for all of them); null when
 *  cancelled. An option with `off` (its reason, in a few words) is listed greyed and cannot be ticked (FI 5c). */
export function chooseMany(title: string, label: string, options: { value: string; label: string; off?: string }[], values: string[], note?: string): Promise<string[] | null> {
  return new Promise((resolve) => useApp.setState({ promptDialog: { title, label, value: values.join("\n"), options, many: true, note,
    resolve: (v: string | null) => resolve(v === null ? null : v ? v.split("\n") : []) } }));
}

export function PromptDialog() {
  const t = useT();
  const d = useApp((s) => s.promptDialog);
  const [v, setV] = useState("");
  useEffect(() => { if (d) setV(d.value); }, [d]);
  useEscape(() => { if (d) { d.resolve(null); useApp.setState({ promptDialog: null }); } }, !!d);
  if (!d) return null;
  const { tick } = d as { tick?: Tick };
  const done = (val: string | null) => { d.resolve(val); useApp.setState({ promptDialog: null }); };
  return (
    <div className="scrim" onMouseDown={() => done(null)}>
      <div className="dialog small" role="dialog" aria-label={d.title} onMouseDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => { if (e.key === "Escape") done(null); if (e.key === "Enter" && !d.multiline) done(v); }}>
        <div className="dialog-head"><h2>{d.title}</h2><button className="iconbtn" onClick={() => done(null)} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-pad">
          {d.options && d.many ? (() => {
            const can = d.options.filter((o) => !o.off).map((o) => o.value);
            const picked = v.split("\n").filter((x) => can.includes(x));
            const every = can.length > 0 && picked.length === can.length;
            return <div className="afield"><span className="prompt-many-head">{d.label}
              {can.length > 1 && <button type="button" className="btn ghost sm prompt-many-all" aria-pressed={every}
                onClick={() => setV(every ? "" : can.join("\n"))}>{every ? t("pickNone") : t("pickAll", { n: can.length })}</button>}</span>
              <span className="prompt-many" role="group" aria-label={d.label}>{d.options.map((o) => { const on = !o.off && v.split("\n").includes(o.value); return (
              <label key={o.value} className={"acheck" + (o.off ? " off" : "")} title={o.off}><input type="checkbox" checked={on} disabled={!!o.off}
                onChange={() => setV(can.filter((x) => (x === o.value ? !on : v.split("\n").includes(x))).join("\n"))} /><bdi>{o.label}</bdi>
                {o.off && <span className="prompt-many-why">{o.off}</span>}</label>); })}</span></div>;
          })()
            : (d as { confirmOnly?: boolean }).confirmOnly ? <>{(d as { warn?: string }).warn && <p className="sw-warn confirm-warn" role="alert">{(d as { warn?: string }).warn}</p>}
              <p className="confirm-text">{d.label}</p>
              {tick && <label className="acheck confirm-tick"><input type="checkbox" checked={v === "1"} onChange={(e) => setV(e.target.checked ? "1" : "")} />
                <span>{tick.label}{tick.note && <small className="muted confirm-tick-note">{tick.note}</small>}</span></label>}</> : <label className="afield"><span>{d.label}</span>
            {d.options ? <select autoFocus className="prompt-choice" value={v} onChange={(e) => setV(e.target.value)}>
                {d.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>
              : d.multiline ? <textarea autoFocus rows={4} value={v} onChange={(e) => setV(e.target.value)} />
              : <input autoFocus value={v} onChange={(e) => setV(e.target.value)} onFocus={(e) => e.target.select()} />}
          </label>}
          {d.note && <p className="hint prompt-note">{d.note}</p>}
        </div>
        <div className="dialog-foot"><span className="spacer" />
          <button className="btn outline" onClick={() => done(null)}>{t("cancel")}</button>
          <button className={`btn primary${(d as { danger?: boolean }).danger ? " danger" : ""}`} onClick={() => done(v)}>{(tick && v === "1" ? tick.okLabel : (d as { okLabel?: string }).okLabel) || t("ok")}</button></div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ axis limits (V-07) */
export function AxisDialog() {
  const t = useT();
  const plotId = useApp((s) => s.axisDialog);
  const ws = useApp((s) => s.ws);
  const tab = activeTab(ws);
  const plot = tab.plots.find((p) => p.id === plotId);
  const [f, setF] = useState({ x0: "", x1: "", y0: "", y1: "", all: false });
  useEffect(() => {
    if (!plot) return;
    setF({ x0: plot.xlim?.[0]?.toString() ?? "", x1: plot.xlim?.[1]?.toString() ?? "",
      y0: plot.ylim?.[0]?.toString() ?? "", y1: plot.ylim?.[1]?.toString() ?? "", all: false });
  }, [plotId]); // eslint-disable-line react-hooks/exhaustive-deps
  useEscape(() => useApp.setState({ axisDialog: null }), !!plot);
  if (!plot) return null;
  const close = () => useApp.setState({ axisDialog: null });
  const pair = (a: string, b: string): [number, number] | null => {
    if (a.trim() === "" || b.trim() === "") return null;
    const x = Number(a), y = Number(b);
    return Number.isFinite(x) && Number.isFinite(y) && x !== y ? [Math.min(x, y), Math.max(x, y)] : null;
  };
  const bad = (a: string, b: string) => (a.trim() !== "" || b.trim() !== "") && !pair(a, b);
  const apply = () => { actions.setAxisLimits(plot.id, pair(f.x0, f.x1), pair(f.y0, f.y1), f.all); close(); };
  const num = (k: "x0" | "x1" | "y0" | "y1", label: string) => (
    <label className="afield"><span>{label}</span>
      <input className="num" inputMode="decimal" value={f[k]} placeholder={t("auto")} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
  );
  return (
    <div className="scrim" onMouseDown={close}>
      <div className="dialog small" role="dialog" aria-label={t("axisLimits")} onMouseDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => { if (e.key === "Escape") close(); if (e.key === "Enter") apply(); }}>
        <div className="dialog-head"><h2>{t("axisLimits")}</h2><button className="iconbtn" onClick={close} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-pad">
          <div className="arow">{num("x0", `X ${t("from")}`)}{num("x1", `X ${t("to")}`)}</div>
          {bad(f.x0, f.x1) && <p className="hint err">{t("limitsInvalid")}</p>}
          <div className="arow">{num("y0", `Y ${t("from")}`)}{num("y1", `Y ${t("to")}`)}</div>
          {bad(f.y0, f.y1) && <p className="hint err">{t("limitsInvalid")}</p>}
          <label className="acheck"><input type="checkbox" checked={f.all} onChange={(e) => setF({ ...f, all: e.target.checked })} />{t("applyAllPlots")}</label>
          <p className="hint" style={{ fontSize: "var(--fs-m)" }}>{t("limitsHint")}</p>
        </div>
        <div className="dialog-foot">
          <button className="btn outline" onClick={() => { actions.setAxisLimits(plot.id, null, null, f.all); close(); }}>{t("clearLimits")}</button>
          <span className="spacer" />
          <button className="btn outline" onClick={close}>{t("cancel")}</button>
          <button className="btn primary" disabled={bad(f.x0, f.x1) || bad(f.y0, f.y1)} onClick={apply}>{t("apply")}</button>
        </div>
      </div>
    </div>
  );
}
