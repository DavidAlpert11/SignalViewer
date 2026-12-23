/* The command field of Next runs (the owner, 2026-12-23: "if I open a brace, let it show me what I can put there"):
   a few wrapping lines of one line of text, as Field's area - and, from the first `{`, the list of what can stand
   there, by its name and by what it means. Arrows and Enter / Tab take one, Esc closes the list, the mouse works too. */
import { useId, useRef, useState } from "react";
import { useT, type TKey } from "../../i18n";
import { complete, completionAt, insertItems, matching, type InsertItem } from "../../sweeps/commandPresets";
import { useStudyPanel } from "../../sweeps/studyStore";
import { Example } from "./Example";

export function CommandField({ value, onDone, label, ex, onCaret }: { value: string; onDone: (v: string) => void; label: string; ex: string; onCaret: (at: [number, number]) => void }) {
  const t = useT();
  const id = useId();
  const study = useStudyPanel((x) => x.study);
  const ref = useRef<HTMLTextAreaElement>(null);
  const [typed, setTyped] = useState<string | null>(null);        // what follows the brace; null: no list
  const [at, setAt] = useState(0);
  const said = (x: InsertItem) => (x.column ? t("suInsValue", { n: x.name }) : t(`suIns_${x.name}` as TKey));
  const items = typed === null || !study ? [] : matching(insertItems(study), typed, said);
  const open = items.length > 0;
  const look = () => {
    const el = ref.current;
    const c = el && el.selectionStart === el.selectionEnd ? completionAt(el.value, el.selectionStart) : null;
    setTyped(c ? c.typed : null);
    setAt(0);
  };
  const take = (x: InsertItem) => {
    const el = ref.current;
    if (!el) return;
    const r = complete(el.value, el.selectionStart, x.name);
    el.value = r.text;
    el.setSelectionRange(r.caret, r.caret);
    setTyped(null);
  };
  const key = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (open) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setAt((at + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length); return; }
      if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); take(items[Math.min(at, items.length - 1)]); return; }
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); setTyped(null); return; }
    }
    if (e.key === "Enter") { e.preventDefault(); e.currentTarget.blur(); }
  };
  return (
    <div className="su-cmd-field">
      <textarea ref={ref} key={value} rows={2} className="su-in num su-command su-area" defaultValue={value} aria-label={label} dir="ltr" spellCheck={false}
        role="combobox" aria-autocomplete="list" aria-expanded={open} aria-controls={`${id}-list`} aria-activedescendant={open ? `${id}-${at}` : undefined}
        onInput={look} onClick={look} onKeyDown={key}
        onBlur={(e) => { setTyped(null); onCaret([e.target.selectionStart, e.target.selectionEnd]); const v = e.target.value.replace(/\s*\n\s*/g, " "); if (v !== value) onDone(v); }} />
      <Example say="command" text={ex} />
      {open && <ul className="su-complete" id={`${id}-list`} role="listbox" aria-label={t("suIns")}>
        {items.map((x, i) => <li key={x.name} id={`${id}-${i}`} role="option" aria-selected={i === at} data-name={x.name} className={i === at ? "on" : ""}
          ref={(el) => { if (el && i === at) el.scrollIntoView({ block: "nearest" }); }}
          onMouseDown={(e) => { e.preventDefault(); take(x); }}><code dir="ltr">{`{{${x.name}}}`}</code><span className="hint">{said(x)}</span></li>)}
      </ul>}
      <p className="hint su-complete-hint">{t("suCompleteHint")}</p>
    </div>
  );
}
