# Roadmap

Every task has an ID; code, tests and commit messages use it. This file holds the **open** tasks and, for each finished round, a line of what it brought.
Rules for every task: `/CLAUDE.md`. Tick `[x]` only when "Done when" is met. The work in hand and the open faults: `TASKS.md`.

**Finding an ID** (from a comment, a test or a commit). The finished tasks' notes are in git:

    git show 087c21c:docs/dev/ROADMAP.md | grep -n -- 'RE2.3'
    git show 087c21c:docs/dev/TASKS.md   | grep -n -- 'CMP-1'

Not there (specs of older rounds: Q.., S.., MSG..): the same on `bd6f0535:docs/dev/TASKS.md`, `1b2888ef:docs/dev/TASKS.md`, `4f514f27:docs/dev/TASKS.md`, `7b16eef:docs/dev/TASKS.md`,
`6477fd8:docs/dev/TASKS.md`. Spec files of finished milestones: `git show 7b16eef:docs/dev/<name>` (SWEEPS_MODEFRONTIER, NAVIGATION, REVIEW_2026-11-16, E2E_MAP, AGENT_PROMPT_*),
`1b2888ef:docs/dev/SPEC_1_38.md`, `087c21c:docs/dev/<name>` (the rest).

---

## Open

- [ ] 2.0: `briefs/NEXT.md` (state), `VISION.md` (the flagships), `briefs/ENG_2_0.md` (E0 - E4, the engineering base).
- [~] MAP M7 (`briefs/MAP_2_0.md`) houses, trees and bridges by rule on *Landscape*: on main; left: half a bridge beside a low live flight, a graphics card's pictures a second, and his eyes on the pictures.
- [~] T55 User guide and a 3-minute tour (Q60). Guide done (`docs/GUIDE*.md`); the tour video: the owner.
- [~] REV-S3 the names file - parts 1-3 done (`svcore/names.py`, Checks ▸ *Mark a signal…*, `--names`); open: sensor / truth roles, units, objects' *Advanced…* into the file.
- [ ] U5 (optional) check for an update again at start when the updates folder is newer than the last check: needs a pending-style answer from `check()` (no share read on the request thread); *Check now* covers it.
- [ ] SF / SF-7 Sweeps laid out anew: built and released (1.62.0 on); left: the last signers (`TASKS.md`, *Sweeps was never declared done*).
- [ ] INS-L an inspection in local metres: built, with `examples/inspection_local`; left: the small ones in `TASKS.md`.
- The faults and the offers not built: `TASKS.md`.

## What each finished round brought

The IDs of a round are in brackets. Versions: `CHANGELOG.md`.

**1.1 - 1.12: the base**
- M1 1.1.0 fixes, file finding, a cleaner screen (T01-T11, F01-F09). M2 1.2.0 flight-test tools (T12-T17). M3 1.3.0 smoother work, live MAVLink (T18-T31). M4 1.4.0 trust, real filters, video, Python operations (T32-T43, F08).
- M5 1.6.0 examples, cleaner code. M6 / 6b / 7 1.6.1 - 1.7.0 usability, file colours and tags (F10-F22, T24, T44-T52). M8 1.8.0 installer, pip, user guide (F23-F30, T53-T56). M9 1.9.0 `check` / `compare` for CI, CAN with DBC (F31, F32, T57-).
- M10 1.10.0 numbers checked against a reference (A1-, B-, C-). M11 1.11.0 adoption (F37, T64-T67). M12 1.12.0 several signals at once (F38, F39, T68).

**1.13 - 1.28: investigation, Sweeps, the map**
- M13-M16 1.13 - 1.16: work copied part by part; very large logs, live map; *Investigate* (F40-F45, T69-T74, Q88-Q123).
- M17-M24 1.17 - 1.19: the Sweeps area and its redesigns; signals in investigation (S00-S27, MF00-MF11, Q124-Q137). The owner's review notes 1.20.0.
- 1.21 ArduPilot's filter review offline. M25-M30 1.22 - 1.26: opening a file, the offline judge, map objects, 3D, live report pages, Tacview (U1-U9, C / P / T, N0-N9, L0-L13, P1-P11).
- M31-M36 1.27 - 1.29.1: the redesign, Sweeps as one workspace, no point left out, a smaller download (W1-, D1-D14, RV1-, FR1-FR12, FT1-FT9, CL, CP).

**1.30 - 1.50: reports, messages, a calm app**
- RE1 / RE2 1.31 - 1.33 the report editor, ready-made parts, LaTeX (RE1.*, RE2.*, RE3). TB top bar, Confluence, new plots (TB1-). MS / MSG / LINK / CH 1.32 - 1.39 messages from bytes, links, patterns (MS1-MS7, CH1-CH13).
- UX 1.35 - 1.36 one app, pages (UX1-UX5). RW, CC 1.37 - 1.38 a review of three agents; calm, clear, any data (RW1-RW12, CC0-CC22). AU automatic finds (AU1-AU5).
- PF, UR 1.40 a quick app; two reviewers (PF1-PF12, UR1-UR23). R41 1.41 five reviewers (UX-*, INS*). TR 1.44 - 1.48 Sweeps by values, assumptions, decision page (TR1-TR14). R48-A / C / E / F / G design reviews.
- MT, N maps, names, operations on several signals, the chain (MT1-MT6, N1-N16). R50, AU51, AR51 the automatic report (1.50.0).

**1.51 - 1.59: the chain, methods, several recordings**
- IN, MV, BL, FI, EX 1.51: an inspection mission, attitude view, ballistics example, examples in order (IN1-IN9, MV1-MV6). OR, REV an outside review and its verification.
- EV, AG, SX 1.52 - 1.53: envelope runs from the app; the app for AI agents (CLI, MCP, skills); Sweeps explained (EV0-EV9, AG0-AG13, SX0-SX12). RV, RL, RC persona reviews and leftovers.
- TM 1.54 one test method for every report (TM0-TM8). SR, GN, AF, SK 1.55 - 1.56 every stage of the chain checked; fast limits (SR1-SR11, GN0-GN10, AF1-AF6, SK1-SK3).
- RG, UP, MR, LY, AN 1.57 - 1.58 several files as one recording, updates, colours, measuring (RG1-RG12, UP1-UP9, MR1-MR11, LY1-LY5, AN). IV 1.59 *Where they parted* (IV1-IV11).

**1.60 - 1.65**
- NR 1.60 updates and Sweeps rounds that end. SM 1.61 Monte Carlo, own-program command line, contour (SM-A.. - SM-E..). SF 1.62 Sweeps in four steps (SF-1 - SF-9, rules A - V of `RUN_SWEEPS_FLOW.md`).
- WOW 1.63 a recording opens on its answer, 3D maps only (WA-1 - WA-15, INS-L). 1.64 two objects side by side, what became of each target, flight numbers (ARCH-1, PT-1, FD-1, FD-2, PAIR-1).
- 1.65.0 (ARCH-2, ARCH-3, TST-1, MENU-1, IMP-1, IMP-2, CMP-1, WCH-1, HIP-1, DRV-1, MAP-1, XY-1, SWP-1 - SWP-5, SAVE-1, HPC-1, KEY-1, RES-1, FIN-1, RMT-1, AGT-1): operations as cards, Compare says *cannot tell*, Sweeps searches by the limits, runs on another computer.
- 1.65.1 (ONE-1, MS-2): each thing in Sweeps is set in one place.
