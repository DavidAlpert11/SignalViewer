import { useEffect, useRef, useState } from "react";
import { api, type BesideFiles, type BesideKind } from "../api";
import { useT, type TKey } from "../i18n";
import { actions, pickPath, useApp } from "../store";
import { baseName } from "../templates";
import { confirmAsk } from "./Overlays";

/* The files beside a recording that it is judged by - its requirements (checks.json), its site (site.json), its model's data
   (model.json): what is there, a file of one's own put there, and what was set in the window - the limits of its signals, the places
   of the map - written as one (backend/app/beside.py). The command line and the report read the same files. */
const EXTS: Record<BesideKind, string[]> = { checks: [".json"], site: [".json"], model: [".json", ".csv", ".m"] };

export function ChecksBeside({ runId, runKey, limits, onChanged }: { runId: string; runKey: string; onChanged: () => void;
  limits: { id: string; lo: number | null; hi: number | null; scale: number; offset: number }[] }) {
  const t = useT();
  const open = useApp((s) => s.besideOpen);
  const places = useApp((s) => s.ws.places);
  const [info, setInfo] = useState<BesideFiles | null>(null);
  const [busy, setBusy] = useState(false);
  const [k, again] = useState(0);
  const box = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    let gone = false;
    api.besideFiles(runId).then((r) => { if (!gone) setInfo(r); }).catch(() => { if (!gone) setInfo(null); });
    return () => { gone = true; };
  }, [runId, runKey, k]);
  useEffect(() => { if (open && info) box.current?.scrollIntoView({ block: "center" }); }, [open, info]);
  if (!info?.stem) return null;                 // a recording with no file of its own (made of others, pushed)
  const say = (text: string, kind: "info" | "error" = "info") => useApp.getState().toast({ kind, text });
  const run = async (body: Parameters<typeof api.putBeside>[1], ask = true): Promise<void> => {
    setBusy(true);
    try {
      const r = await api.putBeside(runId, body);
      if (r.exists) {
        if (ask && await confirmAsk(t("bsReplace"), t("bsReplaceText", { file: baseName(r.exists) }), t("bsReplaceOk"))) await run({ ...body, replace: true }, false);
        return;
      }
      const said = [t(body.path ? "bsPut" : body.kind === "model" ? "bsFill" : "bsSaved", { file: `\u2066${baseName(r.file!)}\u2069` }),
        ...(r.kept ? [t("bsKept", { n: r.kept })] : []), ...(r.left ? [t("bsLeft", { n: r.left })] : []), ...(r.filled ? [t("bsFilled", { n: r.filled })] : [])];
      say(said.join(" "));
      if (r.used?.length) actions.placesOfFile(r.used, r.places ?? []);       // now the file's own: judged once, and never added twice
      useApp.setState((s) => ({ runs: s.runs.map((x) => (x.id === runId && r.run ? r.run : x)), chainOf: {}, siteModelsKey: s.siteModelsKey + 1 }));
      again((n) => n + 1); onChanged();
    } catch (e) { say(String((e as Error).message), "error"); } finally { setBusy(false); }
  };
  const use = async (kind: BesideKind) => {
    const path = await pickPath({ mode: "open", title: t(`bsUse_${kind}` as TKey), exts: EXTS[kind] });
    if (path) await run({ kind, path });
  };
  const name = (id: string) => id.slice(id.indexOf("/") + 1);
  const forSite = (places ?? []).filter((p) => p.model || (p.kind === "area" && p.top !== undefined) || (p.kind === "point" && p.icon === "camera" && p.alt !== undefined));
  const save: Record<BesideKind, { on: boolean; text: string; why: TKey; go: () => void }> = {
    checks: { on: limits.length > 0, text: t("bsSaveChecks", { n: limits.length }), why: "bsWhyChecks",
      go: () => void run({ kind: "checks", limits: limits.map((l) => ({ signal: name(l.id), lo: l.lo, hi: l.hi, scale: l.scale, offset: l.offset })) }) },
    site: { on: forSite.length > 0, text: t("bsSaveSite", { n: forSite.length }), why: "bsWhySite", go: () => void run({ kind: "site", places: places ?? [] }) },
    model: { on: !info.model.file, text: t("bsSaveModel"), why: "bsWhyModel", go: () => void run({ kind: "model" }) },
  };
  return (
    <details className="checks-sec chk-beside" ref={box} open={open} onToggle={(e) => useApp.setState({ besideOpen: e.currentTarget.open })}>
      <summary className="eyebrow">{t("bsTitle")}</summary>
      <p className="hint">{t("bsHint")}</p>
      <ul className="chk-thr-list">
        {(["checks", "site", "model"] as const).map((kind) => (
          <li key={kind} data-beside={kind} data-file={info[kind].file ? baseName(info[kind].file!) : ""}>
            <b>{t(`bs_${kind}` as TKey)}</b>{" "}
            <span className="muted" title={info[kind].file ?? undefined}>{info[kind].file ? <bdi dir="ltr">{baseName(info[kind].file!)}</bdi> : t("bsNone")}</span>
            {info[kind].error && <p className="hint warn">{info[kind].error}</p>}
            <div className="chk-beside-acts">
              <button className="linklike" data-testid={`bs-use-${kind}`} disabled={busy} onClick={() => void use(kind)}>{t("bsUse")}</button>
              {!(kind === "model" && info.model.file) && <button className="linklike" data-testid={`bs-save-${kind}`} disabled={busy || !save[kind].on} title={save[kind].on ? undefined : t(save[kind].why)}
                onClick={save[kind].go}>{save[kind].text}</button>}
            </div>
            {!save[kind].on && kind !== "model" && <p className="card-meta">{t(save[kind].why)}</p>}
          </li>))}
      </ul>
    </details>
  );
}
