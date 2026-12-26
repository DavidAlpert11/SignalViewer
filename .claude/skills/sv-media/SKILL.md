---
name: sv-media
description: Make Signal Viewer's pictures and films for the README, the docs and the welcome cards from the app itself (tools/make_readme_media.py and friends) - which scene makes what, what needs the internet, how to add a scene. Use when the interface changed before a release, or to show the owner a result.
---

# Pictures and films

All pictures come from the real app.

```bash
python tools/make_readme_media.py --only 48 49        # scenes whose number / name starts with these
python tools/make_readme_media.py --only examples     # the welcome cards' pictures
```

- Each scene is a function `img_<NN>_<name>(b, app)` in `tools/make_readme_media.py`; scenes are found by that name.
  It starts with `ctx, pg = page(b, app)` (a clean app, dark theme), opens files with `open_api(pg, app, "<file
  under examples/>")`, waits for the END state (`pg.wait_for_function(...)` on `window.__sv.state()`), then
  `shot(pg, "<NN>_<name>")` -> `docs/images/<NN>_<name>.png`. Reports: `_report_parts`, `_preview_to(pg, text)`.
- `57_report_latex` needs a LaTeX installed and a Chromium with its PDF view (`SV_CHROMIUM=/opt/pw-browsers/chromium`;
  the default headless shell draws no PDF). Map scenes (05 28 31 44 46 54 63, and the ardupilot welcome card; on the satellite photos since FI 16, `SV_README_MAP=osm` for another layer) need the internet; films need ffmpeg; `06_3d_terrain.png` is not made here.
- **A picture with a map waits for the map (owner, 2026-12-09).** `shot` does it by itself (`map_there`: every tile drawn, four looks in a row; it raises rather than photograph an empty map) - look at the picture all the same. A map is photographed only after it
  has loaded - the base layer / tiles and the track drawn - or the picture shows nothing. Wait for it (a longer
  `--wait` in `tools/view_example.py`; in a scene, wait for the tiles, not a fixed moment) and LOOK at the picture
  before using it. Where the machine reaches no tile server (a sandbox), say so - do not judge or publish an empty map.
- Long films: `tools/make_demo_video.py`, `tools/make_training_video.py`; after scene 00: `tools/make_social_preview.py` (it crops `00_hero.png`).
- The training film is **narrated** (`tools/narration.py`): `pip install piper-tts`; the voice (en_US-lessac-medium) is
  fetched once into `~/.cache/signalviewer/voices` (or `SV_VOICE=<.onnx>`); `--silent` for none. A chapter's words are
  `f.say(...)` / `f.cap(..., say=...)` - the next step waits until the line is said. In a cloud sandbox Playwright's
  video needs `mkdir -p /opt/pw-browsers/ffmpeg-1013 && ln -sf /usr/bin/ffmpeg /opt/pw-browsers/ffmpeg-1013/ffmpeg-linux` (its own ffmpeg is not installed).
  Examples without a welcome card open through Help -> Examples (`help_example`: sideways into the submenu, then down).
- Everything at once: `SV_CHROMIUM=/opt/pw-browsers/chromium python tools/make_readme_media.py` (every scene and the
  welcome cards, ~23-26 min in a cloud sandbox), then `python tools/make_social_preview.py`. An open menu in the picture:
  74 (Operations ▾), 79 (a chip's menu with its headings, Find ▸ open) and the film 47 (the plot's right-click); reached
  through a right-click or ⋯ menu (redo them when the menus change): 20, 53, 65, 71, 72, 75, 76. A row inside a
  submenu: `menu_item(pg, label)` (opens the submenus one by one, as the e2e helper).
  73 starts its own server as an installed copy with a newer Setup in a folder (nothing leaves the machine).
- Look at every picture you made (Read it) before committing; show the owner with the file-sending tool.
- A picture used in the README or docs is referenced as `docs/images/…` / `images/…`; `mkdocs build --strict` checks.
