# Unreached - full lists (HEAD 368eb105, outside Sweeps)

Scripts: `lab/unreached/` - `uses.cjs`+`q2.py` (TypeScript symbol uses), `vals.cjs` (values a state field is ever given), `keys.cjs`+`typed.cjs` (i18n), `css.py`, `routes.py`, `graph.py` (Python import graph), vulture. `rm.cjs` = trial removal in a copy.

## A1. Dead i18n keys: 41 (82 strings, 9.8 kB)
`git grep -nw <key> -- . ":!frontend/src/i18n"` finds no use as a key; no helper builds them from a prefix. Lines are the keys' own.

- `signals` i18n/app.ts:7 , i18n/he/app.ts:8
- `duration` i18n/common.ts:57 , i18n/he/common.ts:58
- `delta` i18n/common.ts:59 , i18n/he/common.ts:60
- `playMode` i18n/common.ts:94 , i18n/he/common.ts:95
- `speed` i18n/common.ts:100 , i18n/he/common.ts:101
- `run` i18n/common.ts:133 , i18n/he/common.ts:134
- `compareAll` i18n/compare.ts:189 , i18n/he/compare.ts:190
- `time` i18n/files.ts:83 , i18n/he/files.ts:84
- `openMenuHint` i18n/files.ts:323 , i18n/he/files.ts:322
- `mrjJoinSelHint` i18n/files.ts:633 , i18n/he/files.ts:628
- `logViewsHint` i18n/flightlog.ts:62 , i18n/he/flightlog.ts:62
- `rdExportHint` i18n/live.ts:89 , i18n/he/live.ts:88
- `rpTrackTolHint` i18n/live.ts:139 , i18n/he/live.ts:138
- `rpChainMethodHint` i18n/live.ts:158 , i18n/he/live.ts:157
- `rpChainResponseHint` i18n/live.ts:159 , i18n/he/live.ts:158
- `rpChainImuHint` i18n/live.ts:160 , i18n/he/live.ts:159
- `rpChainIdentifyHint` i18n/live.ts:161 , i18n/he/live.ts:160
- `rpChainFidelityHint` i18n/live.ts:162 , i18n/he/live.ts:161
- `sigDecodeMessagesHint` i18n/live.ts:174 , i18n/he/live.ts:173
- `msgDlgOne` i18n/live.ts:178 , i18n/he/live.ts:177
- `msgStructHint` i18n/live.ts:195 , i18n/he/live.ts:194
- `rpAnswerHint` i18n/live.ts:276 , i18n/he/live.ts:274
- `rpSummaryHint` i18n/live.ts:276 , i18n/he/live.ts:274
- `rpRegressionHint` i18n/live.ts:299 , i18n/he/live.ts:297
- `rpChanged` i18n/live.ts:300 , i18n/he/live.ts:298
- `rpChangedHint` i18n/live.ts:300 , i18n/he/live.ts:298
- `rpRunsAskHint` i18n/live.ts:302 , i18n/he/live.ts:300
- `rpTocHint` i18n/live.ts:314 , i18n/he/live.ts:312
- `modeXyzHint` i18n/mapsAnd3d.ts:60 , i18n/he/mapsAnd3d.ts:61
- `mapNorthUpHint` i18n/mapsAnd3d.ts:145 , i18n/he/mapsAnd3d.ts:146
- `objSuggestHide` i18n/mapsAnd3d.ts:157 , i18n/he/mapsAnd3d.ts:158
- `plMarkHint` i18n/mapsAnd3d.ts:382 , i18n/he/mapsAnd3d.ts:383
- `setLinesApplyHint` i18n/plots.ts:8 , i18n/he/plots.ts:9
- `zoom` i18n/plots.ts:34 , i18n/he/plots.ts:35
- `plotSaveExport` i18n/plots.ts:66 , i18n/he/plots.ts:67
- `preview` i18n/plots.ts:113 , i18n/he/plots.ts:114
- `clearPlot` i18n/plots.ts:204 , i18n/he/plots.ts:204
- `clearMenuHint` i18n/plots.ts:209 , i18n/he/plots.ts:209
- `layoutCustom` i18n/plots.ts:271 , i18n/he/plots.ts:271
- `tplSlotsHint` i18n/templates.ts:98 , i18n/he/templates.ts:99
- `tplFormatHint` i18n/templates.ts:122 , i18n/he/templates.ts:123

The last 11 in kind (`signals duration delta playMode speed run compareAll time clearPlot preview zoom`) are ordinary words: grep hits exist, none is a translation call (checked by type in `typed.cjs`).

## A2. Dead CSS: 22 classes, 40 rules, 3.0 kB (+2 `.areabar` rules)
- `.bar-pop` styles/features.css:81, styles/features.css:82
- `.examples-group` styles/welcome.css:70
- `.examples-group-title` styles/welcome.css:71, styles/welcome.css:72, styles/welcome.css:73
- `.live-more` styles/tools.css:8
- `.mav-path` styles/features.css:39
- `.panel-head` index.css:447, index.css:448, styles/study.css:139
- `.ph-actions` index.css:450
- `.preview-dialog` index.css:934
- `.preview-frame` index.css:935
- `.r-htmlhint` styles/panels.css:59
- `.r-preview` styles/panels.css:58
- `.r-summary` styles/panels.css:53
- `.replay-card` styles/features.css:550, styles/features.css:551, styles/features.css:552, styles/features.css:553, styles/features.css:554, styles/panels.css:47, styles/panels.css:48, styles/panels.css:49, styles/panels.css:50
- `.rplot` index.css:854, index.css:855, index.css:856, index.css:857, index.css:859
- `.rplot-cap` styles/review.css:79
- `.rplot-name` index.css:857, index.css:858
- `.rplots-head` styles/panels.css:51
- `.tpl-strip-save` styles/tools.css:259
- `.obj-suggest-btns` styles/mapobjects.css:62
- `.clickable` index.css:849, index.css:850
- `.coming` index.css:550
- `.disc` index.css:687
- `.areabar` index.css:202, 204 only. **Not** styles/app.css:29 (see D).
- `examples-group`, `tpl-strip-save`: two e2e tests assert `count() == 0`; they pass either way.
- Shared selectors: index.css:447, 854, 855 - take out the one selector, keep the rule.

(Not counted: 41 more class names in `styles/study.css` / `components/sweeps/sweeps.css` had no match - Sweeps, not verified by hand.)

## A3. Dead TypeScript
Functions (no reference but their definition): `linkSet.ts:22 linked`, `updates.ts:100 useUpdatesAtStart`, `derivedLabel.ts:83 labelOfId`, `lineMenu.ts:155 lineTitle`, `lineMenu.ts:156 activePlotId`.
`api` members nobody calls: `api.ts:586 open`, `:628 messagesNmea`, `:654 reload`, `:803 compareAll`, `:813 poorTracking`, `:890 report`.
State: `store/slices/ui.ts:74 templatesTarget` (never given anything but null; read at `TemplateLibrary.tsx:27, 100, 186, 227`).
Saved fields without a control: `store/model.ts:53 Plot.excludeFromReport`, `:139 MapObject.aimFrom`, `:151 ReportMeta.investigation` (sessions may hold them).

## A4. Dead Python
`app/confluence.py:313 recent`, `svcore/chain_mix.py:15 GEOMETRY`, `svcore/latex.py:34 TOOLS`, `svcore/msginspect.py:32 ROLE_ORDER`, `svcore/objects.py:84 NED_XYZ_GROUPS`, `svcore/apart.py:25 RULES`, `svcore/models.py:159 dt_mean` (computed at 224 / 226, never read), `tools/make_readme_media.py:1314 _finish_demo`. Study code, out of scope: `svcore/scenarios.py:251 set_mode`.

## A5. Files nothing points to
(name searched in the whole repository except ROADMAP, TASKS, CHANGELOG)
- `docs/images/38_welcome_cards.png` (389 kB; only its own maker names it)
- `tools/bench_round_merge.py` (99 lines, Sweeps measurement), `tools/report_speed.py` (161 lines)
- `docs/dev/`: `EV_`, `GN_`, `RG_`, `SX_SESSION_PROMPT.md` (353 lines), `OUTREACH.md`, `WOW_APP.md`, `notes/IV_unknowns_findings{,2,3}.md`, `reviews/sf/*`, `reviews/tm/*`, `sketches/results/{data.html,v2/*.html}` (about 955 kB). Working papers; the owner's choice.
- `assets/png/icon-{16,20,24,40,48,64,96,1024}.png`: named only as a folder in docs/development.md.

## B. Alive only for tests
Frontend: `actions.addTabLane` (plots.ts:748; tabStrip.test, and tests/e2e/data/compat157/make_fixtures.py), `chartUtil.ts:249 dragAxes`, `naming.ts:48 NAMING_HEADER`, `investigationKinds.ts:70 kinds`, `shell/serverRestart.ts:18 forgetServer`, state `reportPreviewHtml` (ui.ts:116; ten e2e files).
Backend: `svcore/acmi_check.py` (183 lines), `svcore/templates.py:84 match_signal`, `svcore/vectors.py:198 quat_mul`, `svcore/bytestream.py:175 crc16_ccitt`, `:465 _len_at`, `app/basemap.py:492 elevation_files`, `:632 wait_terrain`, `svcore/memcache.py:113 set_limit`, `app/store.py:785 _poll_lock`, `app/update_helper.py:919 _Crash`.
Routes: `GET /api/messages/nmea` (messages.py:294), `POST /api/tracking/poor` (analysis.py:1225), `POST /api/runs/{id}/reload` (files.py:358), `POST /api/compare/all` (compare.py:238).

## D. Strings the page does not show, but which are the source of `backend/app/report_words.py` (82 keys, 9.9 kB)
healthAllOk healthSummary healthProblems healthProblems_one healthWarnings healthWarnings_one rpReadyLab rpReadyLabHint rpTitleLab rpLabQ rpLabQText rpHLabAnswer rpLabAnswerText rpHReq rpHReproduce rpReproduce rpReadyCompare rpReadyCompareHint rpTitleAuto rpTitleCompare rpHScenario rpHMoments rpHTracking rpHNav rpHParted rpHCompare rpHNotes rpHConclusion rpChainMethod rpChainIdentify rpChainFidelity rpReadyChain rpReadyChainHint rpTitleChain rpFlightOne rpFlightJoined rpFlightSpan rpFlightSecs rpFlightMins rpHTrajectory rpTitleFlights rpHScenarios rpHTracksTogether rpHSignalsDiffer rpHTrack rpHStates rpChainChecked rpIntroChain rpHChainTable rpHMarked rpMarkedHint rpHMessages rpHRecording rpHResults rpHFidelity rpHAgainst rpQAuto rpQRuns rpQCompare rpHCampaign rpHComparison rpHCapability rpHObservations rpHCoverage rpHQuality rpHMethod rpHAppendix rpHHealth rpHRuns rpHRunsWhy rpTitleRuns rpFilesMany rpReadyRuns rpReadyRunsHint rpChainGlance rpReadySweeps rpReadySweepsHint rpReadyCombined rpReadyCombinedHint rpTitleSweeps rpTitleCombined rpHSweeps
