import { api } from "./api";
import { useApp } from "./store";
import type { Structure } from "./store/model";
import { translate } from "./i18n";
import { openPaths } from "./files";
import { startLive } from "./live";
import { checkRecording } from "./quality";

/**
 * LINK1 (owner, 2026-11-20: "listen to a UART and parse the variables from there, or to UDP; save it to a file and show
 * it"): the backend records a serial port / UDP / TCP link to a .svraw file (the messages' structure beside it); here
 * the UI waits for the first bytes, opens the file like any file and turns live mode on - it is read again as it grows,
 * decoded by its structure. Stopping keeps the file: a recording that opens again any time. As Live MAVLink (mavlink.ts).
 */
let timer = 0;
let opened: string | null = null;

export async function linkListen(conn: string, opts: { baud?: number; structure?: Structure | null }) {
  const st = useApp.getState();
  try {
    const s = await api.linkStart({ conn, ...opts });
    opened = null;
    useApp.setState({ rawlink: s });
    watch();
    return true;
  } catch (e) {
    st.toast({ kind: "error", text: String((e as Error).message) });
    return false;
  }
}

export async function linkStop() {
  const st = useApp.getState();
  stopWatch();                            // before it is asked: a status on its way, answered after it, said "running" for good
  try {
    const s = await api.linkStop();
    useApp.setState({ rawlink: s });
    if (s.running) watch();               // (its last bytes take longer: watched until it ends)
    if (s.path) st.toast({ kind: "info", text: translate(st.lang, "linkSaved", { path: s.path }), ms: 12000 });
    checkRecording(s.path);
  } catch (e) {
    st.toast({ kind: "error", text: String((e as Error).message) });
    watch();                              // not stopped, as far as is known: what it does is still said
  }
}

function stopWatch() { window.clearInterval(timer); timer = 0; }

function watch() {
  stopWatch();
  let asking = false;
  const mine = timer = window.setInterval(async () => {
    if (asking) return;
    asking = true;
    try {
      let s;
      try { s = await api.linkStatus(); } catch { return; }
      if (timer !== mine) return;         // stopped, or another link, since it was asked
      useApp.setState({ rawlink: s });
      if (!s.running) { stopWatch(); return; }
      if (s.path && !opened && (s.written ?? 0) > 0) {
        opened = s.path;
        await openPaths([s.path]);
        if (timer === mine && !useApp.getState().streaming && !useApp.getState().liveStarting) await startLive();
      }
    } finally { asking = false; }
  }, 1000);
}

/** After a page reload the link may still be running in the backend: show it again. */
export async function linkResume() {
  try {
    const s = await api.linkStatus();
    if (s.running) {
      opened = useApp.getState().runs.some((r) => r.path === s.path) ? s.path! : null;
      useApp.setState({ rawlink: s });
      watch();
    }
  } catch { /* backend not up yet */ }
}
