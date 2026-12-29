import type { SVGProps } from "react";

const base = { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.7, strokeLinecap: "round", strokeLinejoin: "round" } as const;
type P = SVGProps<SVGSVGElement>;
const mk = (d: React.ReactNode) => (p: P) => <svg {...base} aria-hidden="true" {...p}>{d}</svg>;

export const Icon = {
  Replace: (p: P) => <svg {...base} {...p}><path d="M3 7h13l-3-3M21 17H8l3 3" /></svg>,
  // SWP-5: the run bar, filled as a player's (never mirrored in RTL)
  Play: mk(<path d="M8 5.5v13l11-6.5z" fill="currentColor" />),
  Stop: mk(<rect x="6.5" y="6.5" width="11" height="11" rx="1" fill="currentColor" />),
  Data: mk(<><ellipse cx="12" cy="5" rx="7" ry="2.5" /><path d="M5 5v14c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V5" /><path d="M5 12c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5" /></>),
  Analysis: mk(<><path d="M4 19h16" /><path d="M5 15l4-6 4 4 6-8" /></>),
  Split: mk(<><path d="M3 16h7" /><path d="M14 8h7" /><path d="M12 4v16" strokeDasharray="2 3" /></>),       // a level before a moment and the one after it
  Compare: mk(<><path d="M3 16c3-8 6-8 9 0s6 8 9 0" /><path d="M3 12c3-6 6-6 9 0s6 6 9 0" opacity=".5" /></>),
  Report: mk(<><path d="M7 3h7l5 5v13H7z" /><path d="M14 3v5h5" /><path d="M10 13h6M10 17h6" /></>),
  // MSG3: a framed packet - its header, then the payload
  Messages: mk(<><rect x="3" y="7" width="18" height="10" rx="1.5" /><path d="M8 7v10M11 11h7M11 14h4" /></>),
  Log: mk(<><path d="M5 4v16" /><path d="M5 5h11l-2 3 2 3H5" /><path d="M9 15h10M9 19h7" /></>),
  Folder: mk(<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />),
  File: mk(<><path d="M7 3h7l5 5v13H7z" /><path d="M14 3v5h5" /></>),
  Plus: mk(<path d="M12 5v14M5 12h14" />),
  // LY4: a recording shown / hidden everywhere
  Eye: mk(<><path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z" /><circle cx="12" cy="12" r="2.8" /></>),
  EyeOff: mk(<><path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z" opacity=".45" /><path d="M4 4l16 16" /></>),
  // D13: neutral glyphs for plot commands (any data - a chart, a zoom; no vehicle in the frame)
  Chart: mk(<><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M6 15l4-4 3 3 5-6" /></>),
  Zoom: mk(<><circle cx="11" cy="11" r="6" /><path d="M20 20l-4.3-4.3M11 8.5v5M8.5 11h5" /></>),
  X: mk(<path d="M6 6l12 12M18 6L6 18" />),
  Search: mk(<><circle cx="11" cy="11" r="6" /><path d="M20 20l-4.3-4.3" /></>),
  Chevron: mk(<path d="M6 9l6 6 6-6" />),
  Cursor: mk(<><path d="M12 3v18" /><path d="M9 3h6" /></>),
  Dual: mk(<><path d="M8 3v18M16 3v18" /><path d="M8 12h8" strokeDasharray="2 2" /></>),
  Undo: mk(<><path d="M9 14L4 9l5-5" /><path d="M4 9h10a6 6 0 0 1 0 12h-3" /></>),
  Redo: mk(<><path d="M15 14l5-5-5-5" /><path d="M20 9H10a6 6 0 0 0 0 12h3" /></>),
  Sun: mk(<><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>),
  Moon: mk(<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z" />),
  Settings: mk(<><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" /></>),
  Globe: mk(<><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18" /></>),
  Live: mk(<><circle cx="12" cy="12" r="2.5" /><path d="M7.5 7.5a6.4 6.4 0 0 0 0 9M16.5 7.5a6.4 6.4 0 0 1 0 9" /></>),
  /* RW-1.7: the Data panel's two links - the same plot of two files joined; the same operation (ƒ) joined */
  LinkPlots: mk(<><rect x="3" y="3.5" width="18" height="6.5" rx="1.5" /><rect x="3" y="14" width="18" height="6.5" rx="1.5" /><path d="M12 10v4" /><path d="M6 8l3-2 3 1.5 4-2" strokeWidth="1.2" /><path d="M6 18.5l3-2 3 1.5 4-2" strokeWidth="1.2" /></>),
  LinkOps: mk(<><path d="M10.5 4.5c-2.2-.6-3.2.6-3.5 2.6L5.6 17c-.3 2-1.3 3-3.1 2.5" /><path d="M4.2 10.5h5" /><path d="M13 12h8M18 9l3 3-3 3M16 9l-3 3 3 3" strokeWidth="1.4" /></>),
  Link: mk(<><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1" /><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" /></>),
  Reset: mk(<><path d="M4 12a8 8 0 1 0 2.3-5.6L4 8.7" /><path d="M4 4v4.7h4.7" /></>),
  Reload: mk(<><path d="M20 12a8 8 0 1 1-2.3-5.6L20 8.7" /><path d="M20 4v4.7h-4.7" /></>),
  Trash: mk(<><path d="M4 7h16M10 11v6M14 11v6" /><path d="M6 7l1 13h10l1-13M9 7V4h6v3" /></>),
  Eraser: mk(<><path d="M8 20h12" /><path d="M5.5 14.5l8-8a2 2 0 0 1 2.8 0l2.2 2.2a2 2 0 0 1 0 2.8L12 18H8.5z" /><path d="M9.5 10.5l5 5" /></>),
  Edit: mk(<><path d="M4 20h4L19 9l-4-4L4 16z" /></>),
  Layout: mk(<><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M12 4v16M3 12h18" /></>),
  Inspector: mk(<><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M15 4v16" /></>),
  Copy: mk(<><rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" /></>),
  Up: mk(<path d="M12 19V5M5 12l7-7 7 7" />),
  Home: mk(<path d="M4 11l8-7 8 7v9H4z" />),
  Star: mk(<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z" />),
  Drive: mk(<><rect x="3" y="13" width="18" height="7" rx="1.5" /><path d="M5 13l2.5-8h9L19 13M7 16.5h.01" /></>),
  More: mk(<><circle cx="5" cy="12" r="1.3" /><circle cx="12" cy="12" r="1.3" /><circle cx="19" cy="12" r="1.3" /></>),
  Save: mk(<><path d="M5 3h11l3 3v15H5z" /><path d="M8 3v6h8V3M8 21v-7h8v7" /></>),
  Open: mk(<><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v1" /><path d="M3 7v11a2 2 0 0 0 2 2h13l3-9H7l-3 9" /></>),
  Image: mk(<><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="9" cy="10" r="1.6" /><path d="M21 16l-5-5-9 9" /></>),
  Table: mk(<><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M3 10h18M3 15h18M9 4v16" /></>),
  Send: mk(<><path d="M21 3L10 14" /><path d="M21 3l-7 18-4-7-7-4z" /></>),     // R1: a replay page to send
  Download: mk(<><path d="M12 4v11M7 10l5 5 5-5" /><path d="M5 19h14" /></>),
  Pause: mk(<path d="M8 5v14M16 5v14" />),
  Merge: mk(<><path d="M6 4v5a5 5 0 0 0 5 5h1v6M18 4v5a5 5 0 0 1-5 5" /><path d="M9 17l3 3 3-3" /></>),
  // a panel on the whole stage / back beside the plots (rail.ts isFull)
  Expand: mk(<path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7" />),
  Collapse: mk(<path d="M20 10h-6V4M4 14h6v6M14 10l7-7M10 14l-7 7" />),
  Keyboard: mk(<><rect x="2" y="6" width="20" height="12" rx="2" /><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10" /></>),
};

export function BrandMark(p: P) {
  return (
    <svg viewBox="0 0 24 24" className="brand-mark" aria-hidden="true" {...p}>
      <rect x="1" y="1" width="22" height="22" rx="6" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M4 15c2.5 0 3-7 5.5-7s2.5 9 5 9 2.5-5 5.5-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M14.5 4v16" stroke="var(--amber)" strokeWidth="1.6" />
    </svg>
  );
}
