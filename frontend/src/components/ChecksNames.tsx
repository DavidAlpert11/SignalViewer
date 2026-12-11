/* REV-S3 (owner, 2026-12-11): one place to correct what was guessed from the signals' names - the commanded /
   measured pairs the checks, the chain, the plots' dashed setpoints and the report use. Each pair found is listed with
   where it came from (guessed, or the recording's names file); *Not a pair* leaves one out, *Add a pair…* names one
   the names do not tell. The corrections are written to the names file kept with the recording (`<name>.names.json`,
   or `names.json` in its folder - svcore/names.py), so the command line and the report read them too. The file is
   not the workspace: this section has its own Undo (each change written back as it was). */
import { useEffect, useState } from "react";
import { api, type NamesInfo } from "../api";
import { useT, type TKey } from "../i18n";
import { useApp } from "../store";

const base = (p: string) => p.slice(Math.max(p.lastIndexOf("/"), p.lastIndexOf("\\")) + 1);
type Corr = { pairs: string[][]; notPairs: string[][]; ignore: string[]; states: string[] };
const same = (a: string[], b: string[]) => a[0] === b[0] && a[1] === b[1];

export function ChecksNames({ runId, runKey, onChanged }: { runId: string; runKey: string; onChanged: () => void }) {
  const t = useT();
  const run = useApp((s) => s.runs.find((r) => r.id === runId));
  const [info, setInfo] = useState<NamesInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [adding, setAdding] = useState(false);
  const [cmd, setCmd] = useState(""), [resp, setResp] = useState("");
  const [marking, setMarking] = useState(false), [mSig, setMSig] = useState(""), [mRole, setMRole] = useState<"ignore" | "states">("ignore");
  const [back, setBack] = useState<(Corr | null)[]>([]);      // this section's Undo: the corrections before each change
  useEffect(() => {
    let gone = false;
    api.runNames(runId).then((r) => { if (!gone) setInfo(r); }).catch(() => { if (!gone) setInfo(null); });
    return () => { gone = true; };
  }, [runId, runKey]);
  if (!info || !run) return null;
  const names = run.signals.filter((s) => !s.labels).map((s) => s.name);
  const now: Corr | null = info.file && !info.error ? { pairs: info.pairs, notPairs: info.notPairs, ignore: info.ignore, states: info.states } : null;
  const done = (r: NamesInfo, msg: TKey) => {
    setInfo(r); onChanged();
    void api.listRuns().then((runs) => useApp.setState({ runs }));       // the page's pair finder reads the file too
    useApp.getState().toast({ kind: "info", text: t(msg, { file: base(r.file ?? r.wouldWrite ?? "") }) });
  };
  const write = (next: Corr | null, msg: TKey, remember = true) => {
    setBusy(true);
    const p = next && (next.pairs.length || next.notPairs.length || next.ignore.length || next.states.length) ? api.keepNames(runId, next) : api.removeNames(runId);
    p.then((r) => { if (remember) setBack((b) => [...b.slice(-49), now]); done(r, msg); })
      .catch((e: unknown) => useApp.getState().toast({ kind: "error", text: e instanceof Error ? e.message : String(e) }))
      .finally(() => setBusy(false));
  };
  const cur: Corr = now ?? { pairs: [], notPairs: [], ignore: [], states: [] };
  const notPair = (p: { setpoint: string; measured: string; by: string }) => {
    const pr = [p.setpoint, p.measured];
    write(p.by === "names" ? { ...cur, pairs: cur.pairs.filter((x) => !same(x, pr)) } : { ...cur, notPairs: [...cur.notPairs, pr] }, "chkNmSaved");
  };
  const putBack = (pr: string[]) => write({ ...cur, notPairs: cur.notPairs.filter((x) => !same(x, pr)) }, "chkNmSaved");
  const add = () => {
    if (!cmd || !resp || cmd === resp) return;
    const pr = [cmd, resp];
    write({ ...cur, pairs: [...cur.pairs.filter((x) => !same(x, pr)), pr], notPairs: cur.notPairs.filter((x) => !same(x, pr)) }, "chkNmSaved");
    setAdding(false); setCmd(""); setResp("");
  };
  const mark = () => {
    if (!mSig) return;
    const other = mRole === "ignore" ? "states" : "ignore";
    write({ ...cur, [mRole]: [...cur[mRole].filter((x) => x !== mSig), mSig], [other]: cur[other].filter((x) => x !== mSig) }, "chkNmSaved");
    setMarking(false); setMSig("");
  };
  const unmark = (role: "ignore" | "states", s: string) => write({ ...cur, [role]: cur[role].filter((x) => x !== s) }, "chkNmSaved");
  const undo = () => { const prev = back[back.length - 1]; setBack((b) => b.slice(0, -1)); write(prev ?? null, "chkNmUndone", false); };
  const fileName = info.file ? base(info.file) : "";
  return (
    <section className="checks-sec chk-names" aria-label={t("chkNm")} data-nm-file={fileName} data-nm-found={info.found.length}>
      <h3 className="eyebrow">{t("chkNm")}</h3>
      {info.error && <p className="empty-state"><span>{t("chkNmBroken", { why: info.error })}</span></p>}
      <p className="card-meta">{info.found.length ? t("chkNmPairs", { n: info.found.length }) : t("chkNmNone")}</p>
      {info.found.length > 0 && (
        <ul className="chk-thr-list chk-nm-list">
          {info.found.map((p) => (
            <li key={p.setpoint + "\n" + p.measured} data-nm-pair={`${p.setpoint}|${p.measured}`} data-by={p.by}>
              <bdi dir="ltr">{p.setpoint} → {p.measured}</bdi>{" "}
              <span className="muted">({t(p.by === "names" ? "chkNmByFile" : "chkNmByGuess")})</span>{" "}
              {info.canKeep && <button className="linklike" data-testid="nm-not" disabled={busy} title={t("chkNmNotHint")} onClick={() => notPair(p)}>{t("chkNmNot")}</button>}
            </li>))}
        </ul>
      )}
      {info.notPairs.length > 0 && !info.error && (
        <ul className="chk-thr-list chk-nm-out">
          {info.notPairs.map((pr) => (
            <li key={pr.join("\n")} data-nm-out={pr.join("|")}>
              <span className="muted">{t("chkNmLeftOut")}</span> <bdi dir="ltr">{pr[0]} → {pr[1]}</bdi>{" "}
              <button className="linklike" data-testid="nm-back" disabled={busy} onClick={() => putBack(pr)}>{t("chkNmPutBack")}</button>
            </li>))}
        </ul>
      )}
      {!info.error && (["ignore", "states"] as const).map((role) => info[role].length > 0 && (
        <ul className="chk-thr-list chk-nm-roles" key={role}>
          {info[role].map((s) => (
            <li key={s} data-nm-role={role} data-nm-sig={s}>
              <span className="muted">{t(role === "ignore" ? "chkNmIgnored" : "chkNmState")}</span> <bdi dir="ltr">{s}</bdi>{" "}
              <button className="linklike" data-testid="nm-unmark" disabled={busy} onClick={() => unmark(role, s)}>{t("chkNmPutBack")}</button>
            </li>))}
        </ul>))}
      {/* REV-S3: what else the file says - objects by their signals' names (Objects ▸ Advanced… ▸ Keep with the
          recording), a found object's class, a signal's unit; written by those screens or by hand */}
      {!info.error && (info.objects ?? []).length > 0 && (
        <ul className="chk-thr-list chk-nm-objects">
          {info.objects!.map((o) => (
            <li key={o.name} data-nm-object={o.name}>
              <span className="muted">{t("chkNmObject")}</span> <bdi dir="ltr">{o.name}: {[o.lat, o.lon, o.alt].filter(Boolean).join(", ")}</bdi>{" "}
              <button className="linklike" data-testid="nm-object-remove" disabled={busy} onClick={() => {
                setBusy(true);
                api.keepNamedObject(runId, { name: o.name }, true).then((r) => done(r, "chkNmSaved"))
                  .catch((e: unknown) => useApp.getState().toast({ kind: "error", text: e instanceof Error ? e.message : String(e) }))
                  .finally(() => setBusy(false));
              }}>{t("remove")}</button>
            </li>))}
        </ul>
      )}
      {!info.error && Object.keys(info.roles ?? {}).length + Object.keys(info.units ?? {}).length > 0 && (
        <ul className="chk-thr-list chk-nm-said">
          {Object.entries(info.roles ?? {}).map(([k, v]) => <li key={"r" + k}><span className="muted">{t("chkNmClass")}</span> <bdi dir="ltr">{k}: {v}</bdi></li>)}
          {Object.entries(info.units ?? {}).map(([k, v]) => <li key={"u" + k}><span className="muted">{t("chkNmUnit")}</span> <bdi dir="ltr">{k} [{v}]</bdi></li>)}
        </ul>
      )}
      {marking && (
        <div className="chk-nm-add">
          <select className="mini-select" data-testid="nm-sig" aria-label={t("chkNmSignal")} value={mSig} onChange={(e) => setMSig(e.target.value)}>
            <option value="" />{run.signals.map((s) => <option key={s.name} value={s.name}>{s.name}</option>)}</select>{" "}
          <select className="mini-select" data-testid="nm-role" aria-label={t("chkNmRole")} value={mRole} onChange={(e) => setMRole(e.target.value as "ignore" | "states")}>
            <option value="ignore">{t("chkNmRoleIgnore")}</option><option value="states">{t("chkNmRoleState")}</option></select>{" "}
          <button className="btn sm" data-testid="nm-mark-ok" disabled={busy || !mSig} onClick={mark}>{t("chkNmAddOk")}</button>{" "}
          <button className="linklike" onClick={() => setMarking(false)}>{t("cancel")}</button>
        </div>
      )}
      {adding && (
        <div className="chk-nm-add">
          <label>{t("chkNmCmd")} <select className="mini-select" data-testid="nm-cmd" value={cmd} onChange={(e) => setCmd(e.target.value)}>
            <option value="" />{names.map((n) => <option key={n} value={n}>{n}</option>)}</select></label>{" "}
          <label>{t("chkNmResp")} <select className="mini-select" data-testid="nm-resp" value={resp} onChange={(e) => setResp(e.target.value)}>
            <option value="" />{names.filter((n) => n !== cmd).map((n) => <option key={n} value={n}>{n}</option>)}</select></label>{" "}
          <button className="btn sm" data-testid="nm-add-ok" disabled={busy || !cmd || !resp} onClick={add}>{t("chkNmAddOk")}</button>{" "}
          <button className="linklike" onClick={() => setAdding(false)}>{t("cancel")}</button>
        </div>
      )}
      {info.file && <p className="card-meta" title={info.file}>{t(info.own ? "chkNmFile" : "chkNmFolder", { file: fileName })}</p>}
      <div className="card-next chk-thr-actions">
        {info.canKeep && !adding && <button className="linklike" data-testid="nm-add" disabled={busy} title={t("chkNmAddHint")} onClick={() => setAdding(true)}>{t("chkNmAdd")}</button>}
        {info.canKeep && !marking && <button className="linklike" data-testid="nm-mark" disabled={busy} title={t("chkNmMarkHint")} onClick={() => setMarking(true)}>{t("chkNmMark")}</button>}
        {back.length > 0 && <button className="linklike" data-testid="nm-undo" disabled={busy} onClick={undo}>{t("chkNmUndo")}</button>}
        {info.file && <button className="linklike" data-testid="nm-remove" disabled={busy} title={t("chkNmRemoveHint", { file: fileName })}
          onClick={() => write(null, "chkNmRemoved")}>{t("chkNmRemove")}</button>}
        {!info.canKeep && <span className="muted">{t("chkNmCannot")}</span>}
      </div>
    </section>
  );
}
