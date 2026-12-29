/* KEY-1: the letters over the controls (letters.ts). While they are shown the keyboard is theirs: a letter goes on, Backspace takes one
   back, anything else - Esc, a click, a scroll, another window size - takes them away. */
import { useEffect, useState, useSyncExternalStore } from "react";
import { keyOf } from "../keys";
import { assign, controls, lettersOpen, onLetters, press, showLetters, typedTo, wanted } from "../letters";
import "../styles/letters.css";

interface Mark { el: HTMLElement; label: string; x: number; y: number }

const place = (el: HTMLElement) => {
  const r = el.getBoundingClientRect(), rtl = document.documentElement.dir === "rtl";
  return { x: Math.max(0, Math.min(innerWidth - 18, rtl ? r.right - 12 : r.left - 4)), y: Math.max(0, Math.min(innerHeight - 16, r.top - 5)) };
};

function marks(): Mark[] {
  const all = controls(), labels = assign(all.map(wanted));
  return all.map((el, i) => ({ el, label: labels[i], ...place(el) }));
}

export default function LettersLayer() {
  const on = useSyncExternalStore(onLetters, lettersOpen);
  return on ? <Letters /> : null;
}

function Letters() {
  const [all] = useState(marks);
  const [typed, setTyped] = useState("");
  const [at, setAt] = useState(() => all.map(({ x, y }) => ({ x, y })));
  // what is under them may move while they are shown (an answer arrives, a font): each letter stays on its control
  useEffect(() => {
    const h = window.setInterval(() => setAt((was) => {
      const now = all.map((m, i) => (m.el.isConnected ? place(m.el) : was[i]));
      return now.some((p, i) => p.x !== was[i].x || p.y !== was[i].y) ? now : was;
    }), 200);
    return () => window.clearInterval(h);
  }, [all]);
  useEffect(() => {
    const close = () => showLetters(false);
    if (!all.length) { close(); return; }
    let now = "";
    const key = (e: KeyboardEvent) => {
      if (["Control", "Shift", "Alt", "Meta", "CapsLock"].includes(e.key)) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      const k = keyOf(e);
      if (k === "Backspace" && now) { now = now.slice(0, -1); setTyped(now); return; }
      if (e.ctrlKey || e.metaKey || e.altKey || !/^[a-z]$/.test(k)) { close(); return; }
      const got = typedTo(all.map((m) => m.label), now + k);
      if (got.at >= 0) { close(); press(all[got.at].el); return; }
      if (got.left) { now += k; setTyped(now); }                      // (a letter that leads nowhere changes nothing)
    };
    window.addEventListener("keydown", key, true);
    window.addEventListener("pointerdown", close, true);
    window.addEventListener("wheel", close, { capture: true, passive: true });
    window.addEventListener("resize", close);
    window.addEventListener("blur", close);
    return () => {
      window.removeEventListener("keydown", key, true);
      window.removeEventListener("pointerdown", close, true);
      window.removeEventListener("wheel", close, true);
      window.removeEventListener("resize", close);
      window.removeEventListener("blur", close);
    };
  }, [all]);
  return (
    <div className="letters" aria-hidden="true">
      {all.map((m, i) => m.label.startsWith(typed) && <kbd key={m.label} data-letter={m.label} dir="ltr" style={{ left: at[i].x, top: at[i].y }}>
        {typed && <span className="done">{typed.toUpperCase()}</span>}{m.label.slice(typed.length).toUpperCase()}</kbd>)}
    </div>
  );
}
