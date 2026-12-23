/* Rule M: seven rounds and more - one line that never grows, already filled in: which rounds to compute on, typed as
   `1-5, 9` (the server reads it, also 1:2:9, 1 to 5, not 3). Applied on Enter or on leaving, one Undo; what is not
   understood changes nothing and says why. */
import { useEffect, useRef, useState } from "react";
import { fmtInt, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { countThese, canTick } from "../../sweeps/strip";
import type { Study } from "../../sweeps/state";
import { iso, roundsText } from "../../sweeps/stripText";
import { stripApi, type Chip, type ReadRounds, type StripAnswer } from "../../sweeps/stripApi";

export default function StripField({ s, rounds, study, onDetails }: { s: StripAnswer; rounds: Chip[]; study: Study; onDetails: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const there = rounds.filter((c) => c.can_count);
  const now = roundsText(rounds.filter((c) => c.counted).map((c) => c.round!));
  const [text, setText] = useState(now);
  const [read, setRead] = useState<ReadRounds | null>(null);
  const asked = useRef(0), typing = useRef(false);
  // what is counted changed elsewhere (a tick in Details, Undo, a round that came back): the field shows it
  useEffect(() => { if (!typing.current) { setText(now); setRead(null); } }, [now]);
  const put = (on: number[]) => {
    typing.current = false; setRead(null);
    setText(roundsText(on));
    countThese(s, (c) => (c.round === undefined ? c.counted : on.includes(c.round)));
  };
  const ask = async (v: string) => {
    const my = ++asked.current;
    const r = await stripApi.readRounds(v, there.map((c) => ({ round: c.round!, runs: c.runs })));
    return my === asked.current ? r : null;
  };
  const type = (v: string) => {
    typing.current = true; setText(v);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => { void ask(v).then((r) => { if (r) setRead(r); }).catch(() => { /* asked again on Enter */ }); }, 250);
  };
  const timer = useRef(0);
  const apply = () => {
    if (!typing.current) return;
    window.clearTimeout(timer.current);
    void ask(text).then((r) => { if (!r) return; if (r.rounds) put(r.rounds); else setRead(r); }).catch(() => { /* the server is away: as it was typed */ });
  };
  const last = (n: number) => put(there.slice(-n).map((c) => c.round!));
  const off = !canTick(study, s);
  return (
    <span className="tp-field" data-rounds={now}>
      <label>{t("tpFieldLabel")} <input dir="ltr" spellCheck={false} value={text} disabled={off} aria-invalid={!!read?.error || undefined}
        onChange={(e) => type(e.target.value)} onBlur={apply} onKeyDown={(e) => { if (e.key === "Enter") apply(); if (e.key === "Escape") { typing.current = false; setText(now); setRead(null); } }} /></label>
      <button className="linklike tp-of" onClick={onDetails}>{t("tpFieldOf", { n: rounds.length })}</button>
      {!off && <>
        <button className="btn outline sm" data-pick="all" onClick={() => put(there.map((c) => c.round!))}>{t("tpAllOf")}</button>
        <button className="btn outline sm" data-pick="last" onClick={() => last(1)}>{t("tpFieldLast")}</button>
        <button className="btn outline sm" data-pick="last5" onClick={() => last(5)}>{t("tpFieldLastN", { n: 5 })}</button></>}
      <span className="tp-field-said" role="status">
        {read?.error ? <span className="sw-error">{t(`tpRd_${read.error.code}` as TKey, args(read.error.args))}{read.error.fix && read.error.code !== "empty" && <> <button className="linklike" onMouseDown={(e) => e.preventDefault()} onClick={() => type(read.error!.fix!)}>{t("tpRdPut", { text: iso(read.error.fix) })}</button></>}</span>
          : read?.ask ? <span>{t("tpRd_minus", args(read.ask.args))} {read.ask.choices.map((c) => <button key={c.code} className="btn outline sm" data-ask={c.code} onMouseDown={(e) => e.preventDefault()}
            onClick={() => { void ask(c.text).then((r) => r?.rounds && put(r.rounds)); }}>{t(`tpRd_${c.code}` as TKey, args(read.ask!.args))}</button>)}</span>
            : read?.rounds ? <span className="hint">{t("tpFieldSeen", { n: read.count ?? 0, runs: fmtInt(read.runs ?? 0, lang) })}</span> : null}{" "}
        <span className="hint tp-field-ex">{t("tpFieldEx")}</span>
      </span>
    </span>
  );
}
const args = (a?: Record<string, unknown>): Record<string, string | number> => Object.fromEntries(Object.entries(a ?? {}).map(([k, v]) => [k, typeof v === "number" ? v : iso(v)]));
