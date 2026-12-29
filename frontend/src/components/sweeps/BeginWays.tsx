/* SWP-1 (owner, 2026-12-28: a new study was one empty row on an empty screen): Columns and goal of a study with no column
   yet - *How do you want to begin?*, three ways of equal weight, each usable at once, and a finished table as an example. */
import { useEffect, useState } from "react";
import { joined } from "../../i18n/drawn";
import { useT } from "../../i18n";
import { useSweeps } from "../../sweeps/state";
import { helpApi } from "../../sweeps/helpApi";
import { openSetup } from "../../sweeps/setups";
import { editStudy } from "../../sweeps/studyStore";
import { addTyped, fromResultsFile } from "../../sweeps/pasteHeader";
import { EXAMPLE_AT_MOST, EXAMPLE_COLUMNS, exampleColumns } from "../../sweeps/pasteColumns";
import { roleList } from "../../sweeps/columnRoles";

export default function BeginWays() {
  const t = useT();
  const [text, setText] = useState("");
  const [kept, setKept] = useState(false);             // columns were saved before: loading them is one of the ways
  useEffect(() => {
    let live = true;
    helpApi.setups().then((r) => { if (live) setKept(r.setups.some((x) => x.whose !== "example" && x.has.includes("columns"))); }).catch(() => {});
    return () => { live = false; };
  }, []);
  const add = () => { if (text.trim()) addTyped(t, text); };
  const role = (r: string) => t(roleList("plan").find((x) => x.r === r)!.short);
  return (
    <div className="bg-begin">
      <div className="bg-ways">
        <section className="bg-way" data-way="type">
          <h2>{t("bgType")}</h2>
          <textarea className="su-in bg-names" rows={2} dir="ltr" spellCheck={false} aria-label={t("bgType")} placeholder="Kp, Ki, wind, miss_m" value={text}
            onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); add(); } }} />
          <button type="button" className="btn outline bg-add" disabled={!text.trim()} onClick={add}>{t("bgAdd")}</button>
        </section>
        <section className="bg-way" data-way="file">
          <h2>{t("bgFile")}</h2>
          <p className="hint">{t("bgFileHint")}</p>
          <button type="button" className="btn outline bg-file" onClick={() => { void fromResultsFile(t); }}>{t("bgFileGo")}…</button>
        </section>
        <section className="bg-way" data-way="template">
          <h2>{t("bgTemplate")}</h2>
          <p className="hint">{t("bgTemplateHint")}</p>
          <button type="button" className="btn outline bg-template" onClick={() => useSweeps.setState({ templatesOpen: true })}>{t("bgTemplateGo")}…</button>
          {kept && <button type="button" className="btn outline bg-load-columns" onClick={() => openSetup("load")}>{t("plLoadColumns")}</button>}
        </section>
      </div>
      <section className="bg-example" aria-label={t("bgExample")}>
        <span className="eyebrow">{t("bgExample")}</span>
        <table>
          <thead><tr><th>{t("swColumn")}</th><th>{t("swRole")}</th><th>{t("plEnvelope")}</th><th>{t("ecGood")}</th></tr></thead>
          <tbody>{EXAMPLE_COLUMNS.map((c) => (
            <tr key={c.name}><td><bdi dir="ltr">{c.name}</bdi></td><td>{role(c.role)}</td><td>{c.name === "angle" ? <bdi>{t("bgExRange")}</bdi> : c.values && <bdi dir="ltr">{c.values}</bdi>}</td>
              <td>{c.role === "output" && joined([t("bgAtMost", { v: EXAMPLE_AT_MOST }), t("bgSmaller")], ", ")}</td></tr>))}</tbody>
        </table>
        <button type="button" className="btn outline sm bg-example-go" onClick={() => editStudy(exampleColumns)}>{t("bgExampleGo")}</button>
      </section>
    </div>
  );
}
