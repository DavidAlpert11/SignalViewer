"""1.40 (owner, 2026-11-29: "a splash screen while the app starts, like a modern app"): one splash, shown at once -
in the app window before the server has even started (run.py), and by the page itself while its code loads
(frontend/index.html has the same markup, kept in step by tests/test_splash.py). No file, font or network: it must
show on a computer with nothing but the app."""
import sys
from typing import Optional, Tuple

MARK = """<svg class="sv-splash-mark" viewBox="0 0 32 32" aria-hidden="true">
  <rect x="0.5" y="0.5" width="31" height="31" rx="7" fill="#161d26" stroke="#4a5b70" stroke-width="1"/>
  <path class="sv-splash-trace" d="M4 19 C 7 19, 8 9, 11 9 S 15 23, 18 23 S 22 13, 25 13 S 27 16, 28 16"
        fill="none" stroke="#e6edf3" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
  <line x1="20.5" y1="5" x2="20.5" y2="27" stroke="#f2a93b" stroke-width="2.4" stroke-linecap="round"/>
  <rect x="20.5" y="4" width="6" height="4" rx="1" fill="#f2a93b"/>
</svg>"""

STYLE = """#sv-splash{position:fixed;inset:0;z-index:99999;display:flex;align-items:center;justify-content:center;
background:#0e131a;color:#e6edf3;font:14px/1.5 system-ui,"Segoe UI",Arial,sans-serif;transition:opacity .25s ease}
#sv-splash.sv-gone{opacity:0;pointer-events:none}
#sv-splash .sv-splash-box{display:flex;flex-direction:column;align-items:center;gap:14px;text-align:center}
#sv-splash .sv-splash-mark{width:84px;height:84px;filter:drop-shadow(0 6px 18px rgba(0,0,0,.35))}
#sv-splash .sv-splash-trace{stroke-dasharray:60;stroke-dashoffset:60;animation:sv-draw 1.4s ease-in-out infinite alternate}
#sv-splash h1{margin:4px 0 0;font-size:26px;font-weight:600;letter-spacing:.2px}
#sv-splash p{margin:0;color:#9aa7b4}
#sv-splash .sv-splash-bar{width:220px;height:3px;border-radius:2px;background:#233040;overflow:hidden;margin-top:6px}
#sv-splash .sv-splash-bar i{display:block;width:40%;height:100%;background:#f2a93b;border-radius:2px;animation:sv-slide 1.1s ease-in-out infinite}
#sv-splash .sv-splash-status{font-size:12px;color:#7d8a97;min-height:18px}
@keyframes sv-draw{to{stroke-dashoffset:0}}
@keyframes sv-slide{0%{transform:translateX(-100%)}100%{transform:translateX(250%)}}
@media (prefers-color-scheme: light){#sv-splash{background:#eef1f5;color:#17202a}#sv-splash p{color:#526070}
#sv-splash .sv-splash-bar{background:#d5dce4}#sv-splash .sv-splash-status{color:#6b7886}}
#sv-splash.sv-dark{background:#0e131a;color:#e6edf3}#sv-splash.sv-dark p{color:#9aa7b4}
#sv-splash.sv-dark .sv-splash-bar{background:#233040}#sv-splash.sv-dark .sv-splash-status{color:#7d8a97}
#sv-splash.sv-light{background:#eef1f5;color:#17202a}#sv-splash.sv-light p{color:#526070}
#sv-splash.sv-light .sv-splash-bar{background:#d5dce4}#sv-splash.sv-light .sv-splash-status{color:#6b7886}
@media (prefers-reduced-motion: reduce){#sv-splash .sv-splash-trace,#sv-splash .sv-splash-bar i{animation:none;stroke-dashoffset:0}}"""


# UR4: the same words in the window's splash and the page's (one opening, handed over without a change), in the
# user's language; the version is in Help -> About, not here (the page's copy cannot know it before its code loads)
TEXT = {"en": ("Signal Viewer", "Find what went wrong · prove what is right · send the answer", "Starting…"),
        "he": ("Signal Viewer", "מה השתבש · מה תקין · לשלוח את התשובה", "פותח…")}
BACKGROUND = {"dark": "#0e131a", "light": "#eef1f5"}


def body(lang: str = "en", theme: Optional[str] = None) -> str:
    """The splash's element (the page's #sv-splash). theme None: the computer's light / dark scheme (CSS)."""
    title, tagline, status = TEXT.get(lang, TEXT["en"])
    cls = f' class="sv-{theme}"' if theme in BACKGROUND else ""
    rtl = ' dir="rtl"' if lang == "he" else ""
    return (f'<div id="sv-splash"{cls}{rtl} role="status" aria-live="polite"><div class="sv-splash-box">{MARK}'
            f'<h1>{title}</h1><p>{tagline}</p>'
            f'<div class="sv-splash-bar"><i></i></div><div class="sv-splash-status">{status}</div></div></div>')


def look() -> Tuple[str, Optional[str]]:
    """(language, theme) the user last chose in the app (ui_settings.json); a theme never chosen follows the
    computer's (on Windows read here, so the window's first colour is right; elsewhere left to the page's CSS)."""
    try:
        from app import prefs
        s = prefs.ui_settings()
    except Exception:
        s = {}
    lang = str(s.get("lang")) if s.get("lang") in TEXT else "en"
    theme = str(s.get("theme")) if s.get("theme") in BACKGROUND else _os_theme()
    return lang, theme


def _os_theme() -> Optional[str]:
    if sys.platform != "win32":
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "dark"
    except Exception:
        return None


def page(lang: str = "en", theme: Optional[str] = None) -> str:
    """The whole page shown in the app window while the server starts (run.py)."""
    html_lang = ' lang="he" dir="rtl"' if lang == "he" else ' lang="en"'
    return (f'<!doctype html><html{html_lang}><head><meta charset="utf-8"><title>Signal Viewer</title><style>{STYLE}</style></head>'
            f'<body style="margin:0">{body(lang, theme)}</body></html>')


def personalise(index_html: str, lang: str, theme: Optional[str]) -> str:
    """The page's own copy of the splash (frontend/index.html carries body()) in the user's language and theme, so the
    window's splash hands over to the page's without a flash."""
    return index_html.replace(body(), body(lang, theme), 1)


def stamp(index_html: str, version: str) -> str:
    """UPp: the running version in the page itself - a <meta name="sv-version"> the top row's chip reads at its first
    render (it then never moves the row), and the window's / tab's title."""
    import html
    v = html.escape(version, quote=True)
    out = index_html.replace("<title>Signal Viewer</title>", f"<title>Signal Viewer {v}</title>", 1)
    return out.replace("</head>", f'<meta name="sv-version" content="{v}" />\n  </head>', 1)


def failed(why: str) -> str:
    """The window's page when the server could not start - said where the splash was, not a blank window."""
    import html
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>Signal Viewer</title><style>{STYLE}</style></head>'
            f'<body style="margin:0"><div id="sv-splash"><div class="sv-splash-box">{MARK}<h1>Signal Viewer did not start</h1>'
            f'<p>{html.escape(why)}</p><p>Details for a bug report: ~/.signalviewer/logs/signalviewer.log</p></div></div></body></html>')
