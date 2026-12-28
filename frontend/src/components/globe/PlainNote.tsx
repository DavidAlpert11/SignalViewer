/* What the plain ground says of itself: the side of a square, and - for objects a person put there - where it really is: one origin for all of them
   (XY-1). A run the app opened itself is asked over its map (RunAnswerBar), and its answer is kept beside the recording. */
import { useState } from "react";
import { placePlain } from "../../flatGround";
import { useT } from "../../i18n";
import { fmtDistance } from "../../mapObjects";
import { useApp, type Plot } from "../../store";
import { useEscape } from "../Overlays";

export default function PlainNote({ plot, step }: { plot: Plot; step: number }) {
  const t = useT(), lang = useApp((s) => s.lang), [open, setOpen] = useState(false);
  return <>
    <div className="geo-readout grid-note" role="note">{t("mapPlain", { d: fmtDistance(step, lang) })}
      {!plot.relief && <> · <button className="linkbtn grid-where" onClick={() => setOpen(true)}>{t("flatPlace")}</button></>}</div>
    {open && <WhereIsIt plotId={plot.id} close={() => setOpen(false)} />}
  </>;
}

function WhereIsIt({ plotId, close }: { plotId: string; close: () => void }) {
  const t = useT(), [text, setText] = useState(""), [north, setNorth] = useState("0"), [busy, setBusy] = useState(false);
  useEscape(close, true);
  const v = text.split(/[\s,;]+/).filter(Boolean).map(Number), up = Number(north);
  const ok = (v.length === 2 || v.length === 3) && v.every(Number.isFinite) && Math.abs(v[0]) <= 90 && Math.abs(v[1]) <= 180 && north.trim() !== "" && Number.isFinite(up);
  const put = async () => {
    setBusy(true);
    try {
      const left = await placePlain(plotId, [v[0], v[1], v[2] ?? 0], up);
      if (left.length) useApp.getState().toast({ kind: "info", text: t("flatPlaceLeft", { list: left.join(", ") }) });
      close();
    } catch (e) { useApp.getState().toast({ kind: "error", text: (e as Error).message }); setBusy(false); }
  };
  return (
    <div className="scrim" onMouseDown={close} onDoubleClick={(e) => e.stopPropagation()}>
      <form className="dialog small flat-place" role="dialog" aria-modal="true" aria-label={t("flatPlaceTitle")} onMouseDown={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}
        onSubmit={(e) => { e.preventDefault(); if (ok && !busy) void put(); }}>
        <div className="dialog-head"><h2>{t("flatPlaceTitle")}</h2></div>
        <div className="dialog-body">
          <label className="field"><span>{t("flatPlaceAt")}</span><input dir="ltr" className="flat-at" autoFocus value={text} placeholder="47.3921, 9.6512, 412" onChange={(e) => setText(e.target.value)} /></label>
          <label className="field"><span>{t("flatPlaceNorth")}</span><input dir="ltr" className="flat-north" type="number" step="any" value={north} onChange={(e) => setNorth(e.target.value)} /></label>
          <p className="hint">{t("flatPlaceHint")}</p>
        </div>
        <div className="dialog-foot"><span className="spacer" /><button type="button" className="btn" onClick={close}>{t("cancel")}</button><button type="submit" className="btn primary" disabled={!ok || busy}>{t("flatPlaceGo")}</button></div>
      </form>
    </div>
  );
}
