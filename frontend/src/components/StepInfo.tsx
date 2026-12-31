import { useEffect, useRef, useState } from "react";
import { momentText, momentFull } from "../moment";
import { api, type StepInfo as SI } from "../api";
import { signalName, useApp, type PlotSignal } from "../store";
import MomentInput from "./MomentInput";
import { fmtNum, useT } from "../i18n";
import { unitOf } from "../units";
import { copyText } from "../errorReport";
import { Icon } from "../icons";

/** M1 (student review): MATLAB's stepinfo for the selected signal, in the window the statistics use (the cursors'
 *  region, else what is shown). The numbers are svcore/requirements.py's - the same as the command line's `check`. */
export default function StepInfo({ ps, region, startOpen = false }: { ps: PlotSignal; region: [number, number] | null; startOpen?: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const dataVersion = useApp((s) => s.dataVersion);
  const [open, setOpen] = useState(startOpen);     // ANB F8: the span's *Step-response numbers* opens it unfolded
  // (a line already selected, its numbers folded: unfolded when asked again - adjusted while rendering, not in an effect)
  const [asked, setAsked] = useState(startOpen);
  if (asked !== startOpen) { setAsked(startOpen); if (startOpen) setOpen(true); }
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!startOpen) return;
    box.current?.scrollIntoView?.({ block: "nearest" });
    useApp.setState({ stepInfoFor: null });         // once: a later selection of the line opens it folded, as before
  }, [startOpen]);
  const [band, setBand] = useState(2);
  const [target, setTarget] = useState("");
  const [stepAt, setStepAt] = useState<number | null>(null);
  const [res, setRes] = useState<SI | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const off = ps.tOffset ?? 0;
  const a = region ? region[0] - off : null, b = region ? region[1] - off : null;
  const k = ps.scale || 1;
  const num = (s: string) => (s.trim() === "" || !Number.isFinite(Number(s)) ? null : Number(s));
  // a target / values shown are on the plot's scale; the backend measures the raw signal
  const rawTarget = num(target) === null ? null : (num(target)! - ps.offset) / k;
  const rawStep = stepAt === null ? null : stepAt - off;

  useEffect(() => {
    if (!open) return;
    let cancel = false;
    const h = setTimeout(() => {
      api.stepInfo({ signal: ps.sig, t0: a, t1: b, stepAt: rawStep, target: rawTarget, bandPct: band })
        .then((r) => { if (!cancel) { setRes(r); setErr(null); } })
        .catch((e) => { if (!cancel) { setRes(null); setErr(String(e?.message ?? e)); } });
    }, 250);
    return () => { cancel = true; clearTimeout(h); };
  }, [open, ps.sig, a, b, rawStep, rawTarget, band, dataVersion]);

  const unit = unitOf(signalName(runs, ps.sig, false));
  const v = (x: number) => fmtNum(x * ps.scale + ps.offset, lang, 4) + (unit ? ` ${unit}` : "");
  const sec = (x: number | null) => (x === null ? t("siNever") : `${fmtNum(x, lang, 3)} s`);
  const src = res ? (res.stepSource === "command" && res.command
    ? t("siSrc_command", { name: signalName(runs, res.command, false) }) : t(res.stepSource === "detected" && res.step < 0 ? "siSrc_detectedFall" : `siSrc_${res.stepSource}` as "siSrc_given")) : "";
  const rows: [string, string, string][] = res ? [
    ["stepAt", t("siStepAt"), `${momentFull(res.stepAt + off, lang, 4)} · ${src}`],
    ["range", t("siInitialFinal"), `${v(res.initial)} → ${v(res.final)}`],
    ["overshoot", t("siOvershoot"), `${fmtNum(res.overshootPct ?? 0, lang, 3)} %`],
    ["peak", t("siPeak"), t("siPeakAt", { v: v(res.peak), t: momentText(res.peakTime, lang, 3) })],
    ["rise", t("siRise"), sec(res.riseTime)],
    ["settling", t("siSettling", { b: fmtNum(res.bandPct, lang) }), sec(res.settlingTime)],
    ...(res.ssError !== null ? [["sserror", t("siSsError"), fmtNum(res.ssError * Math.abs(k), lang, 4) + (unit ? ` ${unit}` : "")] as [string, string, string]] : []),
  ] : [];
  const copy = () => copyText([signalName(runs, ps.sig, false), ...rows.map((r) => `${r[1]}\t${r[2]}`)].join("\n"));

  return (
    <div className="step-info" ref={box}>
      <button className={`linklike si-toggle fold${open ? " on" : ""}`} aria-expanded={open} onClick={() => setOpen(!open)} title={t("siHint")}>
        {t("siTitle")}</button>
      {open && <>
        <div className="si-opts">
          <label className="afield"><span>{t("siBand")}</span>
            <select className="si-band" value={band} onChange={(e) => setBand(Number(e.target.value))}>
              {[1, 2, 5, 10].map((x) => <option key={x} value={x}>±{x} %</option>)}
            </select></label>
          <label className="afield"><span>{t("siTarget")}</span>
            <input className="si-target" inputMode="decimal" value={target} placeholder={t("siTargetAuto")} onChange={(e) => setTarget(e.target.value)} /></label>
          <label className="afield"><span>{t("siStepAt")}</span>
            <MomentInput className="si-step" label={t("siStepAt")} value={stepAt} placeholder={t("siStepAuto")} onCommit={setStepAt} /></label>
        </div>
        {err && <p className="hint si-error">{err}</p>}
        {res && <table className="vals si-table">
          <tbody>{rows.map(([key, label, val]) => <tr key={key} data-k={key}><th>{label}</th><td className="num"><bdi>{val}</bdi></td></tr>)}</tbody>
        </table>}
        {res && <p className="hint si-how">{t("siHow", { final: t(res.finalSource === "target" ? "siHowTarget" : "siHowEnd"), b: fmtNum(res.bandPct, lang) })}</p>}
        {res && <button className="iconbtn sm si-copy" title={t("siCopy")} aria-label={t("siCopy")} onClick={copy}><Icon.Copy /></button>}
      </>}
    </div>
  );
}
