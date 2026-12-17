---
name: sv-ui
description: Add or change a control, a screen part or a user-visible string in Signal Viewer's React UI - where it belongs (TopBar / StageBar / side panel / Inspector / Settings), state and Undo, strings in en + he, RTL, themes, the test hooks e2e uses. Use for any frontend change a user sees.
---

# A control or a string in the UI

Rules: `/CLAUDE.md` ("Before changing anything" §3, "Invariants"). The practical steps:

1. **Where** - TopBar: workspace / file actions. StageBar: about the plots on screen. A side panel (the rail): a tool
   that needs room. Inspector: properties of the selection. Settings: choices made once. One place per control;
   Ctrl+K (`components/CommandPalette.tsx`) and a shortcut are the only second entry points. A panel's guided flow
   (steps) is fine inside the panel - not a dialog beside it.
   **Findable (DS1)**: an action is a command in the registry `frontend/src/commands.ts` (id, label key, group,
   `needs`, `run`) with its words `cmd_<id>` / `kw_<id>` (what a user would type, en + he) / `hp_<id>` in the
   `commands` i18n area; a menu item that does the same thing carries `cmd: "<id>"` (and `why` when it is disabled), and
   Ctrl+K lists it by itself. `commands.test.ts` scans every menu for items without a `cmd`. A task worth teaching gets a
   row in `howTo.ts`; a release's changes a `whatsNew.ts` entry; a one-time tip `hintOnce` in `hints.ts`.
   **Menus (DS2)** - a right-click / ⋯ menu is groups with a heading (`heading: true`) and at most 12 top rows
   (`MENU_ROWS` in `lineMenu.ts`); the rest goes into a submenu (`fitRows` / `flatSub` in `menuRows.ts`, one level). A row
   that cannot run yet stays, greyed, with `why` (what to do first). The chip menu is `lineMenu.ts`, the span's
   `spanActions.ts`, the plot's parts are `PlotView.tsx`'s viewItems / linesItems / thisPlotItems / shareItems (also
   Ctrl+K's submenus through `plotHandles.ts`); a new row goes into the group it belongs to, never a new top row.
2. **State** - a workspace change goes through `useApp.getState().commit((w) => { ...; return w; })` (Undo);
   UI-only state (`store/slices/ui.ts`) is `useApp.setState`. New saved fields are optional with defaults; never
   rename or repurpose one (old sessions must open). Server calls: one function in `api.ts`, one route in
   `backend/app/routes/<area>.py`.
3. **Strings** - every visible word through `useT()` / `translate(lang, key)`; the key in the area's
   `frontend/src/i18n/<area>.ts` (`en`) and `frontend/src/i18n/he/<area>.ts` (`he: typeof en` - tsc fails when one is missing). Hebrew: plain, short, the owner's
   words when he gave them. Numbers / ids / hex inside Hebrew text: `<bdi dir="ltr">`.
4. **RTL** - `margin-inline-start`, `inset-inline-*`, `text-align: start`; a hex / code / table of bytes is
   `dir="ltr"`. Check the screen with the language set to Hebrew.
5. **Themes** - colours only from the CSS variables in `frontend/src/index.css` (`--ink`, `--muted`, `--line`,
   `--panel`, `--select`...); a role colour used by several components goes there as a variable, both themes.
6. **Heavy parts** stay lazy (`lazyPreload` in `App.tsx`); never import Cesium / map data in the main bundle.
7. **Tests** - a logic helper with no screen: a Vitest `src/<name>.test.ts`. A flow: e2e in `tests/e2e/test_<area>.py`
   (Playwright; reach the app by `window.__sv.state()` / `window.__sv.setState(...)`, wait for the END state). Give
   new elements a stable class (`msg-step-2`, `rd-latex`) for the tests and the media script.
8. `npx tsc -b`, the area's e2e files, then `sv-flow` §3.
