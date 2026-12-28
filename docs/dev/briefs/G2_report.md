# G2: the builder's own report, 2026-12-28 (branch `claude/v165-G2`, 367a0d92; not merged, not checked by the manager yet)

G2 is finished: all five numbers are built on `claude/v165-G2`, worktree clean, nothing pushed. `python tools/quick_check.py`: all green in 378 s (1,999 backend tests, Vitest, tsc, mypy, lint, arch). `make_api_types`: no change. `mkdocs build --strict`: ok.

## Commits
- `d2bd2290` hooks
- `88707f4f` IMP-1, and Hebrew names with a dot
- `cdb46bae` IMP-2 drawn, and one ground rule
- `06f1fb1c` XY-1
- `47fdeaac` MAP-1
- `367a0d92` small follow-up (cars and ships get no point)

## 1. Hooks: holds
- `Globe3D.tsx` went from 1,805 to 270 lines; 22 new files in `components/globe/`. Two functions are still over 100 lines: `Globe3DView` (117) and the untouched `usePlacesDrawn` (117).
- Five scenes before and after: 0 pixels differ. (Two runs of the old code differ from each other by up to 292 pixels, by at most 4 levels.)
- The lint baseline grew from 134 to 156 warnings. By my reading these are old ref reads during render that the checker did not reach inside the one long function.

## 2. IMP-1 drawn: holds
- On a level flight at 700 m, the ✕ stood at 700 m; now it is at 38 m, with 38 m of ground drawn there. The report's page also puts it on the ground.
- *Also fixed there:* the page's ✕ stopped after its first 60 places.
- `passHeights` now skips impacts only. Commanded positions still use it; the spec says "waypoints / targets only".
- Hebrew names with a middle dot are drawn in the right order.

## 3. IMP-2 drawn: holds
- **What is drawn:** the point with its band, the area, the ✕, a line on how it was worked out, the distance to the real landing, and the caveat in both languages. It is on the map, in the report's page and in the still picture.
- **One command:** a single toggle, with no questions and no signals made. `-shadow-` objects of old sessions still open, now on the ground.
- **Checked on simulated flights only** (none real). Distance from the point to the real landing:

| Flight | Off by |
|---|---|
| glide, still level | 8.96 km |
| glide, sinking, t = 330 s | 190 m |
| glide, t = 375 s | 12 m |
| missile, falling | 14 m |

- **Ground rule:** `chain.end_of_recording` and `outcomes.floor_under` now follow `Floor`. I compared 125 answers over the examples and my simulated files:
  - How recordings ended: none changed.
  - All 13 of the chain's predicted falls moved. 11 moved by 1.2 - 1.4 m.
  - `ardupilot_lanes` went from 84 to 176 m, and `three_objects` from 303 to 689 m. Both start in the air, and the old fall stopped at their starting height.
- **Lost:** the "which objects" dialog and the typed ballistic coefficient. To leave an object out, hide it with its eye.
- One vehicle shown by several sources gets one answer.

## 4. XY-1: holds, with one gap
- Pairs of x / y are offered in *+ Add an object*. They are ticked by themselves only when nothing else can be added. No origin is asked, by hand too.
- x goes right and y up, with a *swap* button. The map opens from above, close, with sharp grid lines.
- *Where is it?* moves everything to the real map in one Undo. A recorded quaternion is not turned with it, and the app says so.
- **Gap:** nothing is offered until the plot is a map. The bar of found objects (`FoundBar.tsx`, not mine) does not mention pairs. The CLI and the agents' tools do not know them either.

## 5. MAP-1: holds; no graphics card here, so the owner must try it
- **Curve through every sample** (5 Hz, 0.3 m noise): the largest turn between two pictures went from 26° to 6°, and the largest velocity step from 13.9 to 2.9 m/s. The spread of the speed itself did not improve (16.0 - 24.3, now 15.4 - 24.9 m/s). Numbers stay as recorded.
- **Real fault found and fixed:** the camera on an object crept upwards while playing, from 35° to 70° in 1,800 pictures. Now it stays at 35.0°.
- **Lighter effects:** no shadows and 1 sample a pixel, only while something moves and pictures come slower than 40 a second.
- **Frame time**, drawn by the processor; other agents' load was low (1.1 - 1.4):

| Mode | Before | After |
|---|---|---|
| full, free camera | 303 / 297 ms | 228 / 209 ms |
| full, on the object | 343 / 338 ms | 234 / 230 ms |
| light mode | 88 - 113 ms | 91 - 108 ms, no gain |

- **Not handled:** a receiver that repeats its place between fixes still moves in steps. At one fix a second, a vehicle in a tight turn is drawn slightly beside its track line.

## e2e
- All 14 files of the brief pass, and so do `map_comes_down` (new), `local_place`, `height_profile`, `nav_hebrew`, `owner_map`, `real_ground`, `pair_side_by_side` and `map_memory`. After the last small commit I re-ran only `map_comes_down` and `map_memory`.
- Tests I changed:
  - `map_memory`: one more listener allowed in the full mode. It failed before that.
  - `chain` and `maps_names_pairs`: rewritten for the new command.
  - `globe3d`, mouse readout: it now waits for the answer. It was flaky on the old code too (1 of 2 runs failed).

## Files changed outside my list
- **Code:** `store/model.ts` (`comesDown`), `plotSpec.ts` (2 lines), `ballistic.py` (`Floor.shift_of`), `mapObjects.ts` (`visualOrder`), `fallPick.ts` (comment), `map.css`; new `flatGround.ts` and `smoothPath.ts`.
- **Docs:** `limitations.md`, `ARCHITECTURE.md`.

## For the manager
1. The old name *Where it would land if it fell now* is still in `docs/GUIDE.md` line 315, `GUIDE.he.md` line 262, `features.md` line 146 and `tools/make_readme_media.py` line 1551. That media script will fail there.
2. Add `comesDown` to the templates' map settings: `templates.ts`, `TplMapLook` in `api.ts`, `MAP_LOOK` in `svcore/templates.py`. Until then a template does not keep it.
3. Offer the x / y pairs in `FoundBar.tsx`.
4. `relation.ts` / `RelationPanel.tsx` still take two objects under 20 m apart for one vehicle. On a small plain ground the box may offer an error surface that the map no longer draws.
5. `/api/objects/drag` has no caller in the UI any more.
6. The function the menus call is still named `shadowImpact`.
7. Ask the owner to try a preview on his PC, playing with the camera on an object.

## Seen by the manager in the pictures, to look at when checking

- In a small map the card *Where it would come down* lies over the vehicle and its ✕.
- Objects named `car1`, `car2` are drawn as aircraft: the name says what they are.
- Never tried on a real landing: the repository has none (the owner was asked for one).
