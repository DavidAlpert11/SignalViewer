import { useState } from "react";
import { KEY_COMMANDS, chordOf, isFixedKey, keysNow, setKey, takenBy, withKey, type KeySet } from "../keymap";
import { useApp } from "../store";
import { useT, type TKey } from "../i18n";
import { Icon } from "../icons";

const SETS: [KeySet, TKey][] = [["own", "setKeyOwn"], ["matlab", "setKeyMatlab"], ["left", "setKeyLeft"]];

/** KB-2: Settings ▸ Keyboard - a ready set, and the key of each command: press the new one; one that is taken is swapped, never doubled. */
export default function KeysSettings() {
  const t = useT();
  const map = useApp((s) => s.keymap);
  const [asks, setAsks] = useState<string | null>(null);                                  // the command whose key is asked for
  const [wait, setWait] = useState<{ key: string; fixed: boolean } | null>(null);          // the key pressed that cannot be just taken
  const keys = keysNow(map), own = Object.keys(map.keys).length > 0;
  const words = (id: string) => t(KEY_COMMANDS.find(([x]) => x === id)![1]);
  const done = () => { setAsks(null); setWait(null); };
  const give = (id: string, key: string) => { useApp.setState({ keymap: withKey(map, id, key) }); done(); };
  const pressed = (e: React.KeyboardEvent, id: string) => {
    if (e.key === "Tab" && !e.ctrlKey) { done(); return; }                                 // (the way on for the keyboard)
    e.preventDefault(); e.stopPropagation(); e.nativeEvent.stopImmediatePropagation();       // nothing of the app or the dialog hears it
    const key = chordOf(e.nativeEvent);
    if (!key) return;
    if (key === "Esc") { done(); return; }
    if (isFixedKey(key) && key !== setKey(map, id)) setWait({ key, fixed: true });
    else if (takenBy(map, id, key)) setWait({ key, fixed: false });
    else give(id, key);
  };
  return (
    <>
      <div className="set-row set-keyset"><span>{t("setKeySet")}<small>{t("setKeySetHint")}</small></span>
        <span className="seg" role="radiogroup" aria-label={t("setKeySet")}>
          {SETS.map(([v, l]) => <button key={v} role="radio" aria-checked={map.set === v} className={map.set === v ? "on" : ""} data-set={v}
            onClick={() => { done(); useApp.setState({ keymap: { set: v, keys: {} } }); }}>{t(l)}</button>)}
        </span></div>
      <details className="set-fold set-keys"><summary>{t("setKeyAll")}</summary>
        <ul className="key-list">
          {KEY_COMMANDS.map(([id]) => {
            const key = keys.get(id)!, base = setKey(map, id), on = asks === id;
            return (
              <li key={id} data-key={id}>
                <span>{words(id)}</span>
                {key !== base && !on && <button className="iconbtn sm key-back" title={t("setKeyBack", { key: base })} aria-label={t("setKeyBack", { key: base })} onClick={() => give(id, base)}><Icon.Undo /></button>}
                <button className={`btn sm key-now${on ? " asks" : ""}`} aria-label={`${t("setKeyChange", { name: words(id) })} (${key})`}
                  onClick={() => { setWait(null); setAsks(on ? null : id); }} onKeyDown={on ? (e) => pressed(e, id) : undefined} onBlur={(e) => { if (on && !e.relatedTarget?.closest(".key-ask")) done(); }}>
                  {on ? t("setKeyPress") : <span className="kbd" dir="ltr">{key}</span>}</button>
                {on && wait && <p className="key-ask" role="status">{wait.fixed ? t("setKeyFixed", { key: wait.key }) : <>
                  {t("setKeyTaken", { key: wait.key, name: words(takenBy(map, id, wait.key) ?? id) })} <button className="btn sm key-swap" onClick={() => give(id, wait.key)}>{t("setKeySwap")}</button></>}</p>}
              </li>);
          })}
        </ul>
        {own && <button className="btn sm key-back-all" onClick={() => { done(); useApp.setState({ keymap: { set: map.set, keys: {} } }); }}>{t("setKeyBackAll")}</button>}
      </details>
    </>
  );
}
