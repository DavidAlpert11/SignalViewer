/* H: what the open data calls for that only the server can tell - a step in a plotted signal (`steps`), a byte stream in
   a file (`msgFound`). Its own component, like CursorValues: the App does not render again for it. Renders nothing. */
import { useEffect } from "react";
import { api } from "../api";
import { activeTab, useApp } from "../store";
import { isMessageLog } from "../messages";

const MOST = 40;            // lines of a tab asked about

export default function DataCalls() {
  const lines = useApp((s) => (s.streaming ? "" : activeTab(s.ws).plots.flatMap((p) => p.signals.filter((x) => !x.state).map((x) => x.sig)).join("\n")));
  const dataVersion = useApp((s) => s.dataVersion);
  const files = useApp((s) => s.runs.filter((r) => r.format !== "derived" && !isMessageLog(r)).map((r) => r.id).join("\n"));
  useEffect(() => {
    const want = Array.from(new Set(lines.split("\n").filter(Boolean))).slice(0, MOST);
    if (!want.length) return;
    let gone = false;
    const h = window.setTimeout(() => { api.hasStep(want).then((r) => { if (!gone) useApp.setState({ steps: r.steps }); }).catch(() => undefined); }, 400);
    return () => { gone = true; window.clearTimeout(h); };
  }, [lines, dataVersion]);
  useEffect(() => {
    const ids = files.split("\n").filter(Boolean);
    if (!ids.length) { useApp.setState({ msgFound: false }); return; }
    let gone = false;
    // (after the first drawing: it is only a button on the rail)
    const h = window.setTimeout(() => { api.messagesStreams([], ids).then((r) => { if (!gone) useApp.setState({ msgFound: r.streams.length > 0 }); }).catch(() => undefined); }, 1200);
    return () => { gone = true; window.clearTimeout(h); };
  }, [files]);
  return null;
}
