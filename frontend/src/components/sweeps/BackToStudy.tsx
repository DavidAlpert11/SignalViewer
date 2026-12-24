/* SF-1b (rule I.3): the study put aside when an example, another study or a new one was opened - one line in sight while
   it waits. The newest one is the button; the others are under it. */
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { useApp } from "../../store";
import { useSweeps } from "../../sweeps/state";
import { backTo, forgetKept } from "../../sweeps/studyStore";
import type { KeptStudy } from "../../sweeps/keptStudies";
import { notifyError } from "../../sweeps/notify";
import { confirmAsk } from "../Overlays";

export default function BackToStudy() {
  const t = useT();
  const kept = useSweeps((s) => s.kept);
  const he = useApp((s) => s.lang === "he");
  if (!kept.length) return null;
  const [k, ...more] = kept;
  const name = (x: KeptStudy) => x.name || t("kpUntitled");
  const back = (x: KeptStudy) => { void backTo(x.id).catch(notifyError); };
  const forget = async () => {
    if (k.unsaved && !(await confirmAsk(t("kpForgetTitle"), t("kpForgetText", { name: name(k) }), t("kpForgetOk"), true))) return;
    forgetKept(k.id);
  };
  const menu = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    useApp.setState({ menu: { x: r.left, y: r.bottom + 2, items: more.map((x) => ({ label: `${t(x.example ? "kpBackExample" : "kpBack")} ${name(x)}`, run: () => back(x) })) } });
  };
  return (
    <div className="sw-back" role="status">
      <button className="linklike sw-back-to" title={t("kpBackTip")} onClick={() => back(k)}>{he ? "▸" : "◂"} {t(k.example ? "kpBackExample" : "kpBack")} <bdi>{name(k)}</bdi></button>
      {more.length > 0 && <button className="linklike sw-back-more" onClick={menu}>{t(more.length === 1 ? "kpMore1" : "kpMore", { n: more.length })} ▾</button>}
      <button className="iconbtn sm" onClick={() => { void forget(); }} title={t("kpForget")} aria-label={t("kpForget")}><Icon.X width={12} height={12} /></button>
    </div>
  );
}
