/* U2: the app's window closes while a round of runs is running - keep it running without the window, let it go on in the
   background without the app (SWP-1: the rounds are a process of their own), stop it and go on later, or cancel (unsaved.ts askRounds; the unsaved work is asked about after it). */
import { useEffect, useState } from "react";
import { useT } from "../i18n";
import { useApp } from "../store";
import { roundsAsk } from "../unsaved";
import { waitsWords } from "../sweeps/jobWords";
import { useEscape } from "./Overlays";

/** What the server says of a round that can go on without the app. */
type Apart = { background?: boolean; limit?: { rounds?: number; runs?: number; hours?: number } | null };

export default function RoundsCloseDialog() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [open, setOpen] = useState(false);
  const [stopping, setStopping] = useState(false);
  useEffect(() => {
    const f = () => { setOpen(!!roundsAsk.answer); setStopping(false); };
    roundsAsk.listeners.add(f);
    return () => { roundsAsk.listeners.delete(f); };
  }, []);
  const answer = (a: "keep" | "stop" | null) => { if (a === "stop") setStopping(true); roundsAsk.answer?.(a); };
  useEscape(() => { if (!stopping) answer(null); }, open);
  if (!open) return null;
  // what goes on, and when it ends at the latest (`limit` null: the one round)
  const will = ({ limit }: Apart) => (!limit ? t("rcWillRound") : t("rcWillConverge", { limit: [limit.rounds ? t("rcRounds", { n: limit.rounds }) : "",
    limit.runs ? t("rcRuns", { n: limit.runs }) : "", limit.hours ? t("rcHours", { n: limit.hours }) : ""].filter(Boolean).join(" / ") }));
  // not offered when the app has to end for an update: that replaces the files the rounds run from
  const going = roundsAsk.rounds.filter((r) => !r.begin), waiting = roundsAsk.rounds.filter((r) => r.begin);
  const apart = !roundsAsk.ending && going.every((r) => (r as Apart).background);
  const letGo = async () => {
    try { await fetch("/api/sweeps/rounds-release", { method: "POST" }); } catch { /* no server: nothing to let go */ }
    answer("keep");
  };
  const at = (s: number) => new Date(s * 1000).toLocaleString(lang === "he" ? "he-IL" : "en-GB", { weekday: "long", hour: "2-digit", minute: "2-digit" });
  const title = t(going.length ? "rcCloseTitle" : "rcWaitTitle");
  return (
    <div className="scrim">
      <div className="dialog small rounds-close" role="alertdialog" aria-label={title}>
        <div className="dialog-head"><h2>{title}</h2></div>
        <div className="dialog-pad">
          {going.map((r) => <p key={r.study} className="confirm-text">{t("rcCloseRound", { name: r.name, k: r.round, done: r.done, sent: r.sent, left: r.left })}
            {r.ends_at ? ` ${t("rcCloseEnds", { at: at(r.ends_at) })}` : ""}</p>)}
          {!!going.length && <p className="hint">{t(roundsAsk.ending ? "rcCloseEndHint" : "rcCloseHint")}</p>}
          {waiting.map((r) => <p key={r.study} className="confirm-text rounds-waits">{`\u2068${r.name}\u2069 ${waitsWords(t, r.begin!, lang)}. `}{t(roundsAsk.ending ? "rcWaitEnds" : "rcWaitGoesOn")}</p>)}
          {apart && [...new Set(going.map((r) => will(r as Apart)))].map((line) => <p key={line} className="hint rounds-will">{line}</p>)}
        </div>
        <div className="dialog-foot">
          <button className="btn outline" disabled={stopping} onClick={() => answer(null)}>{t("cancel")}</button>
          <button className={`btn ${roundsAsk.ending ? "primary" : "outline"} rounds-stop`} disabled={stopping} onClick={() => answer("stop")}>{t(stopping ? "rcCloseStopping" : going.length ? "rcCloseStop" : "rcWaitStop")}</button>
          {apart && <button className="btn outline rounds-background" disabled={stopping} onClick={() => void letGo()}>{t("rcCloseBack")}</button>}
          {!roundsAsk.ending && <button className="btn primary rounds-keep" autoFocus disabled={stopping} onClick={() => answer("keep")}>{t("rcCloseKeep")}</button>}
        </div>
      </div>
    </div>
  );
}
