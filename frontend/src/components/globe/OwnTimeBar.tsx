/* The view's own time: its play button, its place, its speed */
import { fmtNum, useT } from "../../i18n";
import { actions, useApp, type Plot } from "../../store";
import type { OwnTime } from "./ownTime";

export default function OwnTimeBar({ plot, own: { ownT, setOwnT, ownPlaying, setOwnPlaying, ownSpeed, setOwnSpeed }, ownExt }: { plot: Plot; own: OwnTime; ownExt: [number, number] }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const keepOwn = (v: number) => actions.updatePlot(plot.id, { ownTime: v });
  return (
    <div className="g3-own" role="group" aria-label={t("g3TimeOwn")} onDoubleClick={(e) => e.stopPropagation()}>
      <span className="g3-own-badge">{t("g3TimeOwn")}</span>
      <button className="iconbtn" aria-label={ownPlaying ? t("pause") : t("play")} onClick={() => {
        if (ownPlaying) { setOwnPlaying(false); if (ownT !== null) keepOwn(ownT); }
        else { if ((ownT ?? ownExt[0]) >= ownExt[1]) setOwnT(ownExt[0]); setOwnPlaying(true); }
      }}>{ownPlaying ? "❚❚" : "▶"}</button>
      <input type="range" dir="ltr" aria-label={t("g3TimeOwn")} min={ownExt[0]} max={ownExt[1]} step={(ownExt[1] - ownExt[0]) / 2000}
        value={ownT ?? ownExt[0]} onChange={(e) => { setOwnPlaying(false); setOwnT(Number(e.target.value)); }}
        onPointerUp={(e) => keepOwn(Number((e.target as HTMLInputElement).value))} onKeyUp={(e) => keepOwn(Number((e.target as HTMLInputElement).value))} />
      <bdi dir="ltr" className="g3-own-clock">{fmtNum((ownT ?? ownExt[0]) - ownExt[0], lang, 6)} s</bdi>
      <select value={ownSpeed} dir="ltr" aria-label={t("tlSpeed")} onChange={(e) => setOwnSpeed(Number(e.target.value))}>
        {[0.25, 0.5, 1, 2, 5, 10, 30, 60].map((v) => <option key={v} value={v}>×{v}</option>)}
      </select>
    </div>
  );
}
