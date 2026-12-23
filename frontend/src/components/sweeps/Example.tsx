/* Rule S (owner, trying it, 2026-12-23: "the moment one starts to type even something small it all disappears, and then one
   does not know what it was ... and it cannot be copied"): a field's example stands beside the field, not in it - what goes
   here in words, the example, and one button: *Put it in* while the field is empty, *Copy* once something is typed. It
   stays while the field has the cursor (`always`: also without it).

   How to use it, anywhere: put <Example .../> right after the <input> / <textarea> and take its `placeholder` away. It finds
   the field by itself (the element before it), whether React holds the field's value or not, also one drawn anew when its
   value is written. It floats over the page - nothing moves - and keeps clear of what one goes to next (sweeps/example.ts). */
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { copyText } from "../../errorReport";
import { helpApi } from "../../sweeps/helpApi";
import { clean, exampleOf, placeBox, type Box } from "../../sweeps/example";
import { useStudyPanel } from "../../sweeps/studyStore";
import type { Study } from "../../sweeps/studyTypes";

type Box1 = HTMLInputElement | HTMLTextAreaElement;
const isField = (e: Element | null | undefined): e is Box1 => e instanceof HTMLInputElement || e instanceof HTMLTextAreaElement;
/** what one may go to next, and what is said or asked at the field */
const CONTROLS = "input, textarea, select, button, [role=listbox], .rl";

export interface ExampleProps {
  /** what goes here, in words (exPat_<say>) */
  say: ExampleWords;
  /** the example itself ... */
  text?: string;
  /** ... or of svcore/field_help.py, made of the study's own columns and program (`text` is shown when there is none) */
  field?: string; column?: string;
  /** another study than the open one (the start screen has none) */
  study?: Study;
  /** S5: no example, the column's range in the data */
  range?: [string, string];
  /** in sight with no cursor in the field (the one field of a screen) */
  always?: boolean;
}
type ExampleWords = Extract<TKey, `exPat_${string}`> extends `exPat_${infer K}` ? K : never;

export function Example({ say, text = "", field, column = "", study, range, always }: ExampleProps) {
  const t = useT();
  const id = useId();
  const mark = useRef<HTMLSpanElement>(null), box = useRef<HTMLDivElement>(null);
  const [on, setOn] = useState(false), [empty, setEmpty] = useState(true), [copied, setCopied] = useState(false);
  const [got, setGot] = useState<{ text: string; or?: string } | null>(null);
  const busy = useRef(false);
  const of = useCallback((): Box1 | null => { const e = mark.current?.previousElementSibling; return isField(e) ? e : null; }, []);
  const shown = on || !!always;

  // the field's own events, heard at its parent: the field may be drawn anew under the same parent
  useEffect(() => {
    const home = mark.current?.parentElement;
    if (!home) return;
    const mine = (e: Event) => e.target === of();
    const enter = (e: Event) => { if (mine(e)) { setEmpty(!of()!.value.trim()); setCopied(false); setOn(true); } };
    const leave = (e: FocusEvent) => { if (mine(e) && !busy.current && !box.current?.contains(e.relatedTarget as Node | null)) setOn(false); };
    const typed = (e: Event) => { if (mine(e)) { setEmpty(!of()!.value.trim()); setCopied(false); } };
    home.addEventListener("focusin", enter); home.addEventListener("focusout", leave); home.addEventListener("input", typed);
    const el = of();
    if (el) { setEmpty(!el.value.trim()); if (document.activeElement === el) setOn(true); }        // (autoFocus came first)
    return () => { home.removeEventListener("focusin", enter); home.removeEventListener("focusout", leave); home.removeEventListener("input", typed); };
  }, [of]);
  // always in sight: the field may be filled or emptied by a button, with no event of its own
  // eslint-disable-next-line react-hooks/exhaustive-deps -- after every drawing on purpose: the value is the field's, not a dependency
  useEffect(() => { if (always) setEmpty(!of()?.value.trim()); });

  useEffect(() => {
    if (!shown || !field) return;
    let live = true;
    helpApi.fieldHelp(study ?? useStudyPanel.getState().study, field, column).then((a) => { if (live) setGot(exampleOf(t, a)); }).catch(() => { if (live) setGot({ text }); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- asked when the field is entered, not at every key (the study's object changes)
  }, [shown, field, column, t]);

  const ex = field ? got : { text };
  const ready = shown && (!!range || !!ex?.text);
  // a screen reader says it with the field
  useEffect(() => {
    const el = of();
    if (!ready || !el) return;
    const had = el.getAttribute("aria-describedby");
    el.setAttribute("aria-describedby", had ? `${had} ${id}` : id);
    return () => { if (had) el.setAttribute("aria-describedby", had); else el.removeAttribute("aria-describedby"); };
  }, [ready, id, of]);

  useLayoutEffect(() => {
    if (!ready || always) return;
    const put = () => {
      const b = box.current, el = of();
      if (!b || !el) return;
      const f = el.getBoundingClientRect(), win = { w: window.innerWidth, h: window.innerHeight };
      // scrolled out of sight: hidden with its field
      const gone = f.bottom < 0 || f.top > win.h || !f.width;
      b.style.visibility = gone ? "hidden" : "visible";
      const td = el.closest("td"), tr = td?.parentElement;
      const p = placeBox(f, { w: b.offsetWidth, h: b.offsetHeight }, win, document.documentElement.dir === "rtl", nextOf(el, b), td && tr ? { cell: td.getBoundingClientRect(), row: tr.getBoundingClientRect() } : undefined);
      b.style.left = `${Math.round(p.left)}px`; b.style.top = `${Math.round(p.top)}px`;
    };
    put();
    // what is under the field changes while one types (what was understood, a question's choices, the list of names)
    const timer = window.setInterval(put, 150);
    window.addEventListener("scroll", put, true); window.addEventListener("resize", put);
    return () => { window.clearInterval(timer); window.removeEventListener("scroll", put, true); window.removeEventListener("resize", put); };
  }, [ready, always, of, ex?.text, empty, copied]);

  const putIn = () => {
    const el = of();
    if (!el || !ex) return;
    el.focus();
    // as if typed: React's own fields hear it, and the field writes it when it is left - one Undo
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), "value")!.set!.call(el, clean(ex.text));
    el.dispatchEvent(new Event("input", { bubbles: true }));
  };
  const copy = async () => {
    const el = of(), at = el && el.type !== "number" ? [el.selectionStart, el.selectionEnd] as const : null, had = document.activeElement === el;
    busy.current = true;                           // (where the clipboard is refused, the old way to copy takes the cursor for a moment)
    try {
      if (await copyText(clean(ex!.text))) setCopied(true);
      const now = of();
      if (had && now && document.activeElement !== now) { now.focus(); if (at) now.setSelectionRange(at[0], at[1]); }
    } finally { busy.current = false; }
  };
  const code = (s: string) => <code className="ex-text" dir="auto">{s}</code>;
  const line = ready && <>
    <span className="ex-say">{t(`exPat_${say}` as TKey)}{range ? "" : <>, {t("exFor")}</>}</span>{" "}
    {range ? <bdi dir="ltr" className="ex-range">{t("exSpan", { a: range[0], b: range[1] })}</bdi>
      : <>{code(ex!.text)}{ex!.or && <> <span className="ex-say">{t("exOr")}</span> {code(ex!.or)}</>}{" "}
        <button type="button" tabIndex={-1} className="btn outline sm ex-btn" data-do={empty ? "put" : "copy"} onMouseDown={(e) => e.preventDefault()}
          onClick={() => { if (empty) putIn(); else void copy(); }}>{t(empty ? "hxPut" : copied ? "exCopied" : "exCopy")}</button></>}
  </>;
  return (
    <>
      <span ref={mark} hidden />
      {always ? ready && <p className="ex-line" id={id} data-example={say}>{line}</p>
        // (its text can be selected: a press on it may take the cursor from the field, the box stays)
        : ready && createPortal(<div ref={box} id={id} className="ex-box" data-example={say} tabIndex={-1} dir={useApp.getState().lang === "he" ? "rtl" : "ltr"}
          onMouseDown={(e) => e.stopPropagation()} onClick={(e) => e.stopPropagation()}
          onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null) && e.relatedTarget !== of()) setOn(false); }}>{line}</div>, document.body)}
    </>
  );
}

/** What the box may not cover: what is said or asked at the field; in a table the rest of its row and the cell under it (and
 *  the row after the last); elsewhere the few controls that come next. */
function nextOf(el: Box1, box: HTMLElement): Box[] {
  const all = [...document.querySelectorAll<HTMLElement>(CONTROLS)].filter((e) => e !== el && !box.contains(e) && !e.closest(".toast, .popover"));
  const td = el.closest("td"), tr = td?.closest("tr");
  let use: HTMLElement[];
  if (td && tr) {
    const below = tr.nextElementSibling?.children[[...tr.children].indexOf(td)] as HTMLElement | undefined;
    use = [...all.filter((e) => tr.contains(e)), ...(below ? [below] : [])];
  } else {
    const after = all.filter((e) => el.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING);
    use = after.slice(0, 6);
  }
  return use.map((e) => e.getBoundingClientRect()).filter((r) => r.width > 0 && r.height > 0);
}
