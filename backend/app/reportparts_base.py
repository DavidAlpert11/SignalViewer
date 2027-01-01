"""The report's ready-made parts (app/reportparts.py): what every part shares - the words (en / he), the options each
part takes, the numbers' format, a Markdown table, and Part, the context a part writes into. Split out of
app/reportparts.py (UX5.5).
"""
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore.docfields import format_value
from svcore.time_axis import is_clock, say_moment
from svcore.palette import TRACE_COLORS, color_by_recording
from svcore.sweep.numbers import fixed

PALETTE = list(TRACE_COLORS)                     # MR1: the app's palette (svcore/palette.py)
PARTS = ("toc", "requirements", "overview", "health", "runs", "tracking", "navigation", "states", "stretches", "trajectory", "moments", "differences", "messages", "sweep", "chain", "summary", "answer", "bottomline", "verdicts", "coverage", "quality", "method", "profile", "regression", "fidelity", "campaign", "comparison", "parted", "changed", "gaps")
UNITS = {"position": "m", "velocity": "m/s", "attitude": "deg"}

S: Dict[str, Dict[str, Any]] = {
    "en": {
        # editing hints: said in the app's preview, never in a delivered file (Part.hint)
        "hint": {"story": " - | story full for all", "ref": " - choose another with | ref NAME", "top": " (| top N for more)", "plots": " (| plots N for more plots)",
                 "why_none": " To ask about a result of your own: [[runs max Speed]] or [[runs max Speed > 30]].",
                 "why_few": " A result of your own can still be asked: [[runs max Speed > 30]].",
                 "runs": "To ask why a result is different in some of the runs: [[runs max {s}]] (or with a rule: [[runs max {s} > 30]])."},
        "none_req": "No checks file with the open files - a `<name>.checks.json` beside a recording, or a `checks.json` in its folder (what Checks and signalviewer-cli check read).",
        "req_intro": "**{n} requirements** from {file}, judged on every sample of {runs}: {ok} passed, {bad} failed.",
        "req_verdict_pass": "**Verdict: ✔ every requirement is met.**", "req_verdict_fail": "**Verdict: ✖ {n} not met.**",
        "req_runs": "**{ok} of {n} runs meet every requirement.**", "req_runs_bad": "Not met: {list}.",
        "req_head": ["Requirement", "Verdict", "Measured", "First failed at (s)"], "req_req": "Requirement",
        "req_met": "Met", "req_lim_line": "limit", "req_runs_met": "{k} / {n} runs", "req_times": "{n}× outside", "req_no_fail": "No run fails a requirement.",
        "req_skipped": "– not judged", "req_error": "⚠ error", "req_limit": "limit", "req_outside": "outside {n} times, first at {t} s", "req_outside1": "outside once, at {t} s",
        "n_runs": ["1 run", "{n} runs"], "n_reqs": ["1 requirement", "{n} requirements"],
        "req_hl": "{r} not met - {m}", "req_plot": "{r} - where it failed", "ol_above": "*{head} - drawn above.*",
        # a limit left, said again from its numbers: times as the rest of the report writes them, "worst" with the signal's unit
        "req_msg": "{n} {times} outside, first at {first} s; worst {w} {side} at {t} s", "req_time": ["time", "times"],
        "req_hi": "above the upper limit", "req_lo": "below the lower limit", "req_note": " ({note})",
        "none_trk": "No commanded / measured pairs in the open files (a pair is found by its names: Des…, …_cmd, …_setpoint, target…, …_ref).",
        "trk_intro": "**{n} commanded / measured pairs**, found by their names; each compared on all its samples (error = measured − commanded).",
        "trk_copy": "Not judged - identical to its command (the same channel recorded twice): {list}.",
        "trk_intro1": "**1 commanded / measured pair**, found by its names; compared on all its samples (error = measured − commanded).",
        "trk_head": ["Commanded", "Measured", "RMS error", "Max error", "at (s)", "Mean error", "Delay (s)", "Steps", "Overshoot", "Settling (s)"],
        "trk_tol": ["Outside ±{tol}", "Pass"], "file": "File", "pass": "✔ pass", "fail": "✖ fail",
        "trk_plot": "{m} vs its command", "trk_units_conv": "{m} is in {b} and its command {s} in {a}: {m} was converted to {a} before they were compared.",
        "trk_units_one": "Only one of {s} and {m} names its unit ({u}): they were compared as they are - check that both are in {u}.",
        "trk_units_diff": "{m} is in {b} and its command {s} in {a}, units that do not convert into each other: compared as they are.",
        "error": "error (right axis)", "not_settled": "not settled ({n})",
        "trk_legend": "not settled (n): n of the pair's steps had not settled when the next command came or the recording ended.",
        "trk_cap": "Largest error {max} at {t} s; RMS {rms}.", "trk_cap_jump": "RMS error {rms}; the largest, {max}, is the command's own step at {t} s.", "trk_cap_steps": " {n} steps, overshoot up to {o} (at {to} s).", "trk_cap_steps1": " 1 step, overshoot {o} (at {to} s).",
        "trk_hl": "{m} followed {s} with RMS error {rms} (max {max} at {t} s)", "trk_hl_fail": "{m} outside ±{tol} for {out} % of the time",
        "none_nav": "Fewer than two map objects with a position in the open files - nothing to compare.",
        "nav_intro": "**Navigation errors against {ref}** ({why}); {n} compared on every sample, in north / east / down.",
        "nav_intro_from": "**Differences from {ref}** ({why}); {n} compared on every sample, in north / east / down.",
        "nav_guess": "{cls}{h}", "nav_chosen": "the chosen reference",
        "nav_cls": {"truth": "the truth in the recording", "gnss": "the GNSS in the recording - it has an error of its own", "precise": "the more precise receiver", "chosen": "kept with the recording"},
        "nav_alone": "no truth and no receiver to compare with: these are differences between the solutions, not errors",
        "qty_far": {"position": "3D position"}, "qty": {"position": "Position", "velocity": "Velocity", "attitude": "Attitude"},
        "nav_head": ["Object", "Error", "RMS", "Mean", "95 %", "Max", "at (s)"],
        "nav_axis": "{c} - {q} error [{u}] against {ref}", "nav_hl": "{o}: {q} error up to {max} {u} (at {t} s), 95 % within {p95} {u}",
        "nav_left": "Left out: {list}.", "nav_comp": {}, "nav_far": {"horizontal error": "horizontal distance", "vertical error": "vertical distance", "3D error": "3D distance", "speed error (m/s)": "speed difference (m/s)"}, "nav_what": "Component", "nav_n1": "1 object", "nav_n": "{n} objects", "nav_no": {"no_velocity": "{o} has no velocity", "no_attitude": "{o} has no attitude of its own in angles", "no_origin": "{o} has no origin"},
        "none_st": "No state signals in the open files (a mode, phase or state - text values or a few whole-number levels).",
        "none_st_levels": "No signal named like a mode, phase or state. Signals with a few whole-number levels: {names} - write [[states {first}]] for one of them.",
        "st_intro": "**{name}** - {n} stretches, {c} changes{dropped}.", "st_dropped": " ({n} shorter than {min} s not listed)",
        "st_head": ["#", "State", "From (s)", "To (s)", "Duration (s)", "Where it began"], "st_where": "alt {alt} m, {d} from start",
        "st_steady": "The same all the time: {list}.",
        "st_same": "{name}: the same stretches as {other}.",
        "st_means": "**Each signal's mean in each state of {name}** - on all its samples, weighted by time.",
        "st_means_more": "The first {n} of {m} signals.", "st_means_cols": "The first {n} of {m} states.", "st_means_sig": "Signal",
        "st_most": "Most time in **{s}** ({p} %). Changes: {list}.", "st_more": "and {n} more", "st_hl": "{name}: {n} changes, most time in {s} ({p} %)",
        "none_tr": "No map object with a latitude and a longitude in the open files.", "no_of": "No open recording is named {name} - `| of NAME` takes a recording's name as Recordings shows it.",
        "tr_head": ["", "Value", "at (s)"], "tr_dur": "Duration", "tr_trav": "Distance travelled", "tr_far": "Farthest from the start",
        "tr_high": "Highest", "tr_low": "Lowest", "tr_above": "{v} from the start", "tr_speed": "Fastest (from the positions)", "tr_plot": "Track of {o}", "tr_map": "The tracks on the map", "tr_3d": "The trajectory in 3D - {objs}", "tr_3d_cap": "Each object at its own position and attitude; the dots on {o}'s track: where {s} changed ({n}).", "tr_3d_at": "The whole run, the vehicle at the first departure: {what}, at {t} s. The numbers are the departures' own.", "tr_wp": "Waypoint {k}", "tr_wp_missed": "missed by {d}", "tr_target": "Target",
        "tr_3d_cap0": "Each object at its own position and attitude.", "tr_3d_more": "and {n} more",
        "tr_intro": "**{o}** in {f}, from {t0} s to {t1} s.",
        "tr_hl": "{o}: {d} travelled, {far} from the start at most",
        "none_diff": "One file is open - open two or more to compare them.",
        "diff_intro": "Compared **{others}** with **{base}** (the baseline), in their common time: **{n} signals** in both - "
                      "**{different} beyond their own noise**, {same} within it{unknown}{usual}.",
        "diff_unknown": ", {n} cannot be told", "diff_usual": ", {n} beyond it but no more than the other runs",
        "diff_limit": "By your limits - the same under {tol} of how much each moves, large from {tol2}: {same} the same, {small} with small differences, **{large} with large ones**.",
        "diff_cannot": "*Cannot be told:* {list}.",
        "diff_only": "Only in one file: {list}.", "diff_skip": "Not compared: {n} time / counter signals.",
        "diff_shift": "{other} looks like {base}, {s} s {when} (± {u} s; {n} signals agree) - the differences below are for the times as recorded; line them up (Compare's *Align*, or [[parted]] with `align shift`) to see what differs besides.",
        "diff_later": "later", "diff_earlier": "earlier",
        "diff_region": "**The central region of the change: {a} – {b} s.**",
        "diff_how": "*How it is measured:* *against its noise* - how many times the scatter that two samples of the same signal differ by, read from these recordings; then the difference on every sample as a share of how much the signal moves "
                    "(its 1st–99th percentile span); *overall* over the whole common time, *in its region* in the 1 % slices "
                    "where it is largest - a signal the same everywhere but in one place has a small overall and a large peak.",
        "diff_head": ["Signal", "File", "Against its noise", "Overall", "In its region", "Region (s)", "First diverged (s)", "Shape"],
        "diff_plot": "{name} - {a} – {b} s", "diff_cap": "{others} against {base}: {o} overall, {p} in this region.",
        "diff_where": "Where the files differ", "diff_where_cap": "Each signal's difference over time, as % of how much it moves.",
        "diff_where_y": "difference [% of its span]",
        "diff_states": "**States that differ:**", "diff_params": "**Parameters that differ** ({n})",
        "diff_rest": "**The other differences** ({n})", "diff_hl": "{name} differs from {base} mostly in {a} – {b} s ({p} in its region)",
        "diff_hl_region": "The files differ most in {a} – {b} s{first}",
        "diff_same": "No signal differs beyond its own noise.",
        "diff_kinds": "Not compared: {a} and {b} hold different things - under half of their signals have the same names.",
        "tr_apart": "The tracks are in {n} places too far apart for one map: each has its own.",
        "hp_known": "{f} - the automatic checks: nothing beside the departures already said.", "hp_more": "{f} - the automatic checks, beside the departures already said:",
        "diff_apart": "**Nothing compared: the files have no common time.** {base} covers {b0} – {b1} s, {other} {o0} – {o1} s. "
                      "Align their time first (a file's menu ▸ *Align time with another file…*), then make the report again.", "param": "Parameter",
        "mo_head": ["Time (s)", "Moment", "Detail"], "mo_intro": "**{f}** - {n} moments worth a look, in time order.", "mo_intro1": "**{f}** - one moment worth a look.",
        "mo_none": "Nothing special found in the open files.", "mo_begins": "begins", "mo_ends": "is over", "mo_jump": "{o} jumps by {v} m", "mo_jump_det": "a step its motion does not explain", "mo_run": "**{f}** - {n} moments, in time order: {what}.", "mo_what": {"phase": "where the mode changed", "left": "what stood out and when it was over", "jump": "a position that jumped", "air": "leaving the ground and coming back", "up": "leaving the ground"},
        "mo": {"phase": "{s} begins", "state": "{name}: {a} → {b}", "takeoff": "Leaves the ground", "landing": "Back on the ground",
               "highest": "Highest", "farthest": "Farthest from the start", "stuck": "{sig} stuck", "saturated": "{sig} at its {edge}",
               "gap": "No samples", "dip": "{sig} gone and back", "spike": "{sig} spike", "error": "Largest {m} error", "burst": "{n} signals spike together"},
        "mo_burst": "{k} spikes until {b} s: {list}",
        "mo_det": {"stuck": "at {v} for {d} s", "saturated": "{v} for {d} s", "gap": "{d} s without samples", "dip": "{v} for {d} s", "spike": "{v}", "spikes": "{v} (the largest of {n} spikes, until {b} s)",
                   "highest": "{v} m", "farthest": "{v}", "error": "{v} (command {c})", "takeoff": "{v} m above the start", "landing": ""},
        "edge": {"max": "maximum", "min": "minimum"},
        "ev_hl": "{f}{span} s: {top} - with it {n} more findings: {rest}", "ev_hl1": "{f}{span} s: {top} - with it: {rest}", "mo_hl": "{f}: {what} at {t} s", "mo_times": "{what} ×{n}", "mo_hl_many": "{f}: {n} signals at {t} s - {list}",
        "n_sigs": ["1 signal", "{n} signals"], "ov_quality1": "Data quality: 1 signal needs a look - {kinds}: {list}.",
        "ov_intro": "**{f}** - {n}, {d} s (from {t0} to {t1} s){r}.", "ov_rate": "about {r} samples a second",
        "ov_quality": "Data quality: {n} need a look - {kinds}: {list}.", "ov_clean": "Data quality: nothing to say - no missing values, gaps, repeated or backward time stamps, or rate changes.",
        "ov_kind": {"missing": "missing values", "gaps": "gaps", "duplicates": "repeated time stamps", "backwards": "time going back", "rateChanges": "rate changes", "frozen": "stopped changing"},
        "ov_head": ["Signal", "Min", "Max", "Mean", "Std", "Max at (s)"], "ov_more": "The first {n} of {m} signals{h}.", "ov_const": "(constant)",
        "ov_clock": "Its time is a clock's: the recording starts at {t}.",
        "ov_samples": "Samples: {n} read; every number in this report uses all of them - plots are reduced for drawing only, keeping each pixel's lowest and highest value.",
        "ov_circular": "Mean and Std of {list}: the mean direction and the spread around it (an angle that goes through its wrap).",
        "ov_empty": ["Data quality: 1 column has no values and is left out: {list}.", "Data quality: {n} columns have no values and are left out: {list}."],
        "ov_hl_empty": "{f}: no values in {list}, left out",
        "ov_plots_more": "{n} more signals are not plotted here{h}.",
        "ov_plots_more1": "1 more signal is not plotted here{h}.",
        "ov_states": "State signals (distinct values): {list}.", "ov_hl": "{f}: {n} with data-quality problems ({kinds})",
        "sweep_none": "Nothing open in Sweeps - open a table of runs (or a study) there, then Sweeps' Report… puts its answer here.",
        "sweep_gone": "The Sweeps answer could not be made now: {e}",
        "sweep_no_goal": "No goal was set, so there is no best to compare here. Set one in Columns and goal.",
        "sweep_no_across": "Across a column is not set: Sweeps ▸ Results ▸ Across a column, choose the column.",
        "sweep_across_key": "[[sweep across {k}]]: no such part - {known}.",
        "sweep_no_sets": "No combination to show.",
        "sv_unknown": "{k} are not known: a run gave no result.", "sv_unknown1": "1 is not known: a run gave no result.", "sv_first_of": "The first {n} of {of}.", "sv_first_of1": "The first of {of}.", "sv_first_at": "{at}: the first {n} of {of}", "sv_first_at1": "{at}: the first of {of}", "sv_plain_goals": "The best is by {list} together.",
        "sv_hold": "**{h} of {n} combinations meet** every limit in all {c} scenarios.",
        "sv_hold_w": "**{h} of {n} combinations meet** every limit where they were measured, {k} of them in all {c} scenarios.",
        "sv_hold1": "**1 of {n} combinations meets** every limit in all {c} scenarios.",
        "sv_nolimits": "**{h} of {n} combinations** ran in all {c} scenarios (no limit is set).",
        # SF-1 (C4): with no scenario there is no "in all combinations" and no worst case
        "sv_hold_f": "**{h} of {n} combinations meet** every limit.", "sv_hold1_f": "**1 of {n} combinations meets** every limit.",
        "sv_nolimits_f": "**{n} combinations** ran (no limit is set).",
        "sv_plain_lead_f": "The combinations that meet the limits, best first; beside each limit, how far inside it the combination is (+) or outside it (−), and that as a share of the limit.",
        "sv_margin_f": "value (margin)",
        "sv_left_at": "**{c} was left out:** the best was measured at {c} {v}.", "sv_left": "**{c} was left out** of the question ({n} values).",
        "sv_missed_head": ["In limits", "of", "Best"], "sv_missed_all": "Combinations", "sv_missed_together": "★ the best by {list} together.", "sv_missed_h": "The best at each {h}", "sv_by_table_h": "Each table", "sv_by_table": "Table",
        "sv_measured_at": "Measured at",
        "sv_plain_h": "The best {n}", "sv_plain_h1": "The best one", "sv_closest_h": "The {n} closest", "sv_closest_h1": "The closest", "sv_so_far_h": "What came back so far: the first {n}", "sv_so_far_h1": "What came back so far", "sv_measured": "Measured at", "sv_not_counted": "not counted", "sv_note": "Note", "sv_not_known": "not known",
        "sv_so_far_lead": "By the goal, from what each gave where it was measured.", "sv_plain_lead_n": "By the goal, best first.",
        "sv_plain_lead": "The combinations that meet the limits, best first; beside each limit, how far its worst case is inside it (+) or outside it (−), and that as a share of the limit.",
        "sv_plain_rank": "#", "sv_plain_goal": "{g} ({dir} is best)", "sv_plain_none": "The closest to the limits first; a − is how far a limit is missed.",
        "sv_pareto_h": "The Pareto front", "sv_pareto_apart": "The combinations were measured at different {h}: a front for each of them, and none over all.", "sv_pareto_star": "★ the best by all the goals together, with their weights.", "sv_pareto_knee": "◆ the balanced one: no goal favoured, the weights not counted.", "sv_pareto_lead1": "One combination is the best in every objective at once.", "sv_pareto_lead": "{n} combinations where no objective can be bettered without another getting worse.",
        "sv_opts_h": "The best of each option", "sv_opts_lead": "Each design choice at its own best tuning - the best combination of every choice, its goal, its worst margin and what it costs against the best choice.",
        "sv_opts_lead_at": "Not every combination was measured in every scenario: the best of every choice in each of them; ★ is the best there.",
        "sv_opts_head_at": ["Choice", "Measured at", "Best combination", "Goal", "Meet the limits"],
        "sv_opts_head": ["Choice", "Best combination", "Goal", "Worst margin", "Against the best"], "sv_opts_none": "none meets the limits", "sv_opts_elsewhere": "not told: measured elsewhere", "sv_opts_no_value": "has no {g}", "sv_opts_left": "**{c} was not taken into account**: each choice was measured where it says.",
        "sv_assume_h": "If another assumption is chosen", "sv_details_h": "The details",
        "sv_study_score": "{t} - the score, by weight (each output from its best to its worst value): {list}.",
        "sv_goal_min": "smallest {c}", "sv_goal_max": "largest {c}", "sv_params_file": "each run's parameters", "sv_results_file": "each run's results", "sv_results_dir": "the round's results folder", "sv_param_pairs": "each input and its value", "sv_run_number": "the run's number", "sv_param_count": "the number of inputs",
        "sv_strategy": {"pool": "rounds from the values typed", "left": "all that are left of the values typed", "near": "near the best", "genetic": "evolving from the best", "external": "chosen by a program of yours", "manual": "chosen by hand"},
        "sv_study_run": "Each run: `{cmd}` · {how}", "sv_study_fails": "{n} fail a limit, most often: {list}.", "sv_study_failed": "failed", "sv_study_scenario": "scenario", "sv_study_assumed": "assumption", "sv_study_judged": "{v} (judged at {at})", "sv_study_values": "Values to run",
        "sv_study_answer1": "The answer", "sv_study_holds1": "{n} of {of} combinations meet every limit.", "sv_study_score_col": "score (up to 1)",
        "sv_dir": {"min": "lowest", "max": "highest"},
        "sv_study_mc_better": "Monte Carlo ({n} paired samples, the {stat} of each scenario's samples): the best is better than "
                              "the runner-up with 95 % confidence (difference {lo} .. {hi}).",
        "sv_study_mc_cannot": "Monte Carlo ({n} paired samples, the {stat} of each scenario's samples): the best and the "
                              "runner-up cannot be told apart (difference {lo} .. {hi}) - more samples needed.",
        "sv_study_mc_few": "Monte Carlo: too few samples to compare the best with the runner-up ({n} in common) - run more samples.",
        "sv_worst_margin": "worst (margin)",
        "none_msg": "No byte stream with repeating messages in the open files (a signal of whole numbers 0..255 byte by byte, or columns byte_0..byte_N one message per row).",
        "msg_intro": "**{name}**{file} - **{cnt}** in {d} s ({bytes}); header **{h}**; {cs}.",
        "msg_cs": "checksum {s}", "msg_nocs": "no checksum found",
        "msg_lost": " {o} outside messages.",
        # MSG-1: a count with its word, [one, many] - and the one count of a stream (the Messages panel says the same)
        "msg_n_msgs": ["1 message", "{n} messages"], "msg_n_types": ["1 type", "{n} types"], "msg_n_streams": ["1 stream", "{n} streams"],
        "msg_n_bytes": ["1 byte", "{n} bytes"], "msg_n_errs": ["1 checksum error", "{n} checksum errors"], "msg_n_gaps": ["1 gap", "{n} gaps"],
        "msg_n_good": ["1 good", "{n} good"], "msg_n_bad": ["1 bad checksum", "{n} bad checksum"], "msg_n_broken": ["1 broken", "{n} broken"],
        "msg_n_brokenf": ["1 broken frame", "{n} broken frames"], "msg_tot_lg": [" of {{lg}} s", ", the longest {{lg}} s"],
        "msg_cnt_all": ["1 message, good", "{n} messages, all good"], "msg_cnt_found": "{msgs} found: {parts}",
        "msg_struct_same": "**The packet** - the same as in {name}.",
        "msg_head": ["Type", "Count", "Share", "Length (bytes)", "Rate (Hz)", "Period (s)", "Jitter (ms)", "Duration (ms): median / longest", "Longest interval (s)", "First (s)", "Last (s)", "Checksum errors"],
        "msg_order": "**The order** repeats every {p} messages: {seq} ({f} of the messages follow it).",
        "msg_trans": "**The commonest transitions:** {list}.",
        "msg_gaps": "**No messages for:** {list}.", "msg_gap": "{dt} s from {a} s",
        "msg_rate": "Messages per second, by type", "msg_rate_cap": "Counted in 1-second bins - a dropout falls to zero.",
        "msg_tot": "**In all: {msgs}** of {types} in {streams}, {bytes} - {un} not in any message ({unp}); {errs}; {gaps}{lg}.",
        "msg_tot_head": ["Stream", "Messages", "Types", "Bytes", "Not in a message", "Checksum errors", "Gaps", "Longest gap (s)", "Messages / s"], "msg_tot_all": "all",
        "msg_h_int": "How long between two messages of a type (ms)", "msg_h_int_cap": "Every interval counted: one hump is one rate; two are bursts or two rates; a small hump at a multiple of the period is messages lost.",
        "msg_h_lat": "How long a request waited for its answer (ms)", "msg_h_lat_cap": "Every answered request: the hump is the usual answer; a tail to the right is the slow ones.",
        "msg_h_dur": "How long a message took on the line, first byte to last (ms)", "msg_h_dur_cap": "Every message whose bytes carry their own time: its length over the line's speed, plus any pause inside it.",
        "msg_int": "Interval between messages of a type (s)", "msg_int_cap": "Each type's period over time: jitter, missed messages and dropouts stand out.",
        "msg_err": "Checksum errors (running count)",
        "msg_hl_err": "{name}: {errs} in {msgs}", "msg_hl_gap": "{name}: no messages for {dt} s from {a} s",
        "msg_hl_resync": "{name}: {broken}, resynced", "msg_hl": "{name}: {msgs}, {types}, header {h}",
        "msg_struct": "**The packet** - what every message of this stream is made of:",
        "msg_text": "**Text sentences** - each starts with `{s}` and ends at its line's end; its first word is its type (the structure of its values: the Messages panel).",
        "msg_struct_head": ["Part", "Bytes (from 0)", "What"],
        "msg_f": {"header": "Header", "length": "Length", "type": "Message type", "payload": "Payload", "checksum": "Checksum"},
        "msg_w": {"header": "fixed {h}", "length": "the message's length: message = this byte + {a}", "length2": "the message's length ({n} bytes, {o} first): message = it + {a}", "type": "{n} kinds: {list}",
                  "type_len": "{n} kinds: {list} - each kind its own length", "payload": "{list}",
                  "checksum": "{s} over the bytes from {a} up to it", "none": "no checksum found", "fixed": "every message {bytes}",
                  "stuffed": "{kind}: its delimiters frame the messages, the escapes undone before they are read"},
        "msg_last": ["the last byte", "the last 2 bytes", "the last 3 bytes", "the last 4 bytes"], "msg_per": "{t}: {bytes}",
        "msg_seq_plot": "Message type in order - the first {s} s", "msg_seq_cap": "Each message a step: which kind came after which.",
        "msg_link": "**{a} ↔ {b} - requests and replies** (a reply is the answer in the other direction within {to} s):",
        "msg_link_head": ["Request", "Reply", "Paired by", "Requests", "Answered", "Unanswered", "Retries", "Latency mean (ms)", "95 % (ms)", "Max (ms)", "at (s)", "Replies without a request"],
        "msg_by_id": "byte {j} echoed", "msg_by_next": "the next answer",
        "msg_link_none": "**{a} ↔ {b}:** no message answers another - streaming both ways.",
        "msg_anom": "**Anomalies** - what breaks the channel's patterns, counted on every message:",
        "msg_anom_files": "**Anomalies - the same channel in {n} files** (each cell against the first file, {f}):",
        "msg_anom_head": ["File", "Channel", "All", "The link's", "Likely the capture's", "No effect seen"],
        "msg_anom_cause": "*The link's*: the link itself shows it (a request sent again, no reply until the handshake came again, the device's counter stopped, a late reply). *Likely the capture's*: the link shows the bytes were fine - a sniffer's glitch (a request with a bad checksum answered all the same, a request missing from the capture whose reply is there, the device's counter running on through a silence). *No effect seen*: the link carried on as if nothing happened.",
        "msg_anom_k": {"checksum": "Bad checksum", "broken": "Broken frame", "length": "Wrong length", "unknown": "Unknown type",
                       "counter": "Counter skip", "gap": "Silence", "unanswered": "No reply", "retry": "Sent again", "late": "Late reply",
                       "reconnect": "Reconnect", "handshake": "Handshake differs"},
        "msg_cmp": "**What differs between the files:**",
        "msg_cmp_out": "**{file}** stands out: {n} × {kind} (the other files: {o})",
        "msg_cmp_header": "**{file}** {dir}: header {v} (the other files: {o})",
        "msg_cmp_checksum": "**{file}** {dir}: checksum {v} (the other files: {o})",
        "msg_cmp_framing": "**{file}** {dir}: framed by {v} (the other files: {o})",
        "msg_cmp_type": "**{file}** {dir}: message type {t} only here ({n} ×)",
        "msg_cmp_notype": "**{file}** {dir}: no {t} (the other files have it)",
        "msg_cmp_rate": "**{file}** {dir} {t}: {v} Hz (the other files: {o} Hz)",
        "msg_cmp_latency": "**{file}** {dir} {t} → {r}: answered in {v} ms on average (the other files: {o} ms)",
        "msg_anom_none": "**Anomalies:** none - no checksum failed, no frame broke, every request was answered.",
        "msg_unans": "**Unanswered** ({req}): {n} - at {list} s.", "msg_retry": "**Sent again** ({req}) before an answer: at {list} s.",
        "msg_hs": "**The handshake** at {t} s: {seq}.", "msg_hs_again": "**Again** at {t} s - a reconnect: {seq}.",
        "msg_lat": "Reply latency (s)", "msg_lat_cap": "Each answered request at its time; the gaps are the unanswered ones.",
        "msg_hl_unans": "{a} ↔ {b}: {n} of {m} {req} unanswered", "msg_hl_reconnect": "{a} ↔ {b}: the handshake again at {t} s (a reconnect)",
        "msg_hl_retry": "{a} ↔ {b}: {req} sent again {n} times", "msg_hl_lat": "{a} ↔ {b}: {req} answered in {mean} ms on average, {max} ms at most (at {t} s)",
        "ov_streams": "Byte streams (decoded by [[messages]], their bytes are not measurements): {list}.",
        "toc": "Contents", "toc_none": "No headings yet (## a heading).",
        # AR 1: [[answer]] - the report's answer in one sentence and its key numbers (each part's facts)
        "ans_fail1": "**The answer:** one problem to look at - {top}{warn}.",
        "ans_fail": "**The answer:** {n} problems to look at - the largest: {top}{warn}.",
        "ans_warn_tail1": "; and one warning", "ans_warn_tail": "; and {n} warnings",
        "ans_warn1": "**The answer:** nothing stands out. One point worth knowing: {top}.",
        "ans_warn": "**The answer:** nothing stands out. {n} points worth knowing, the largest: {top}.",
        "ans_ok": "**The answer:** nothing out of the ordinary was found - no problem and no warning in what the parts below checked.",
        "ans_found": "**The answer:** {top}.", "ans_found_too": "**What stands out in the recording:** {top}.", "ans_found_rest": "Also: {list}.",
        "ans_glance": "**At a glance:**",
        "facts": {"lag": "Test after reference", "files": "Files", "dur": "Duration", "trav": "Travelled", "far": "Farthest from the start", "high": "Highest above the start",
                  "speed": "Fastest", "mode": "Most of the time", "req": "Requirements met", "pairs": "Commanded / measured pairs",
                  "runs": "Runs", "sets": "Combinations", "scen": "Scenarios", "best": "Best set"},
        "ans_lead": "**The answer:** {lead}{rest}.", "ans_lead_rest1": "; one point to check - {top}",
        "ans_lead_rest": "; {n} points to check - the largest: {top}",
        "sum_none": "Nothing to point out: the report's automatic parts found nothing unusual.",
        "sum_intro": "**What to look at** - the most important things the parts below found:",
        "sum_more": "and {n} more - show them",
        "sum_go": "details",
        # 1.50: [[runs]] - several runs side by side, and what sets the different ones apart (also [[sweep why COLUMN]])
        "rn_need": "This part compares runs: open two recordings or more.",
        "rn_usage": "[[runs]] compares the runs; [[runs max Speed]] or [[runs max Speed > 30]] asks why a result is different in some of them.",
        "rn_ops": "The result is one of: {ops} - then the signal's name.",
        "rn_no_signal": "None of the open runs has a signal named \"{s}\".",
        "rn_run": "Run", "rn_duration": "Recording length [s]", "rn_param": "parameter {n}", "rn_name_param": "{n} (file name)",
        "rn_stat": {"mean": "mean", "max": "max", "min": "min", "std": "spread (std)", "final": "final", "rms": "rms", "range": "range", "first": "first",
                    "argmax": "time of max", "argmin": "time of min", "overshoot": "overshoot past the last value [%]", "settle": "settling time to the last value ±2 % [s]"},
        "rn_intro": "{n} runs, {m} numeric signals. The table shows the signals whose mean differs most between the runs.",
        "rn_more_runs": "{n} more runs are not listed.",
        "rn_same": "No signal's mean differs between the runs by more than 1 % of its range.",
        "rn_far": "{run} stands apart from the other runs in: {list}.",
        "rn_mark_odd": "● different",
        "rn_why_none": "No signal sets these runs apart: no signal's maximum, mean or final value falls into two clear groups of runs (a gap at least three times any other, at least 5 % of the signal's range and twice its usual spread).",
        "rn_why_few": "With {n} runs any number splits them by chance: five runs at least are needed to find by itself what sets some apart.",
        "rn_why_picked": "The number that splits the runs most clearly is **{what}**.",
        "rn_cap_result": "{what}: the different runs in orange, the others in blue.",
        "rn_cap_apart": "The different runs in orange, the others in blue.",
        "why_unit": {"runs": "runs", "rows": "rows"},
        "why_few": "{what}: only {n} {u} have it - three at least are needed to tell some apart.",
        "why_by_rule": "The different ones are where {what} {rule}.",
        "why_by_gap": "{what} falls into two groups: the {side} group stands apart (the divide is at {thr}).",
        "why_side": {"high": "higher", "low": "lower"},
        "why_groups": "That is {no} of the {n} {u} ({o}) against the other {nr} ({r}).",
        "why_which": "They are: {list}.",
        "why_rule_none": "{what} {rule} names all or none of the {n} {u} (it is between {lo} and {hi}), so there are no two groups to tell apart.",
        "why_smooth": "{what} is between {lo} and {hi} in {n} {u}, with no clear group that stands apart (no gap in the values at least twice any other).",
        "why_follows": "What {what} rises and falls with:",
        "why_follows_head": ["What", "Rank correlation", "Direction", "Its range", "How many"],
        "why_dir": {"up": "higher with higher {what}", "down": "lower with higher {what}"},
        "why_follows_note": "Rank correlation (Spearman): +1 or -1 when the order of the runs is the same (or the reverse). It shows what goes together, not what causes what.",
        "why_follows_none": "Nothing recorded rises or falls clearly with {what} (no rank correlation of 0.5 or more).",
        "why_hl_follows": "{what} goes with {c} (rank correlation {r}).",
        "why_nothing": "None of the {n} numbers compared separates the different {u} from the rest, or leans clearly to one side.",
        "why_hl_nothing": "{what} is different in {no} of {n} {u}, and nothing recorded sets them apart.",
        "why_found": "What separates the different {u} from all the others (\"all above\" / \"all below\": the ranges do not overlap), the clearest first - then what only leans to one side:",
        "why_found_lean": "No number separates the different {u} completely; these lean clearly to one side:",
        "why_head": {"runs": ["What", "The different runs", "The other runs", "How"], "rows": ["Column", "The different rows", "The other rows", "How"]},
        "why_k_apart": {"above": "all above", "below": "all below"},
        "why_k_lean": {"above": "mostly above ({d} spreads)", "below": "mostly below ({d} spreads)"},
        "why_k_values": "other values",
        "why_k_shared": "one value ({pct} % of the others have it)",
        "why_found_shared": "No number separates the different {u} completely, but they all share one value in these (then what only leans to one side):",
        "why_together": "Together: every one of the different {u} has {list} - and only {k} of the other {nr} have all of these at once.",
        "why_hl_shared": "they all have {c} = {v} ({pct} % of the others do)",
        "why_hl_together": "they all have {list} (only {k} of the other {nr} do)",
        "why_tiny": "under 0.1",
        "why_chance": "With {no} against {nr} {u}, a number that means nothing separates them by luck {pct} % of the time ({n} numbers were compared). This shows what goes with the difference, not its cause.",
        "why_chance_high": "Take care: with {no} against {nr} {u}, a number that means nothing separates them by luck {pct} % of the time, and {n} numbers were compared - some of these are probably chance. More runs would tell.",
        "why_hl": "{what} is different in {no} of {n} {u}{runs}: {said}.",
        "why_hl_side": {"above": "only they have {c} at {o} (the others: {r})", "below": "only they have {c} at {o} (the others: {r})"},
        "why_hl_values": "only they have {c} = {v}",
        "why_hl_lean": "{what} is different in {no} of {n} {u}; nothing separates them completely, {c} leans the most.",
        "why_no_column": "The table has no column \"{c}\" (its columns: {known}).",
        "why_not_number": "The column \"{c}\" holds no numbers.",
        "sweep_why_usage": "[[sweep why COLUMN]] or [[sweep why COLUMN > 3]]: name the result column.",
        # 1.50: [[health]] - the automatic check of each file (the Checks panel's findings)
        "hp_finding": "Finding", "hp_when": "At (s)", "hp_said": "**{f}** - the automatic checks (the *Checks* panel's): {v}", "hp_none": "No file is open.", "hp_run": "Run",
        "hp_runs": "**{k} of {n} runs** have something outside the app's own bounds ({c} remarks of the health check); in the others nothing is outside.",
        "hp_runs_none": "Nothing outside the app's own bounds in the {n} runs ({c} checks looked at).",
        "str_usage": "Write the condition, and after a semicolon the signals to draw: [[stretches {Speed} > 12; MotorTemp]].",
        "str_bad": "The condition {c} cannot be read: {e}",
        "str_missing": "{f} has no {list}: the condition cannot be judged there.",
        "str_none": "In {f}, {c} never held.",
        "n_str": ["1 stretch", "{n} stretches"],
        "str_intro": "In **{f}**, {c} held in {n}, {total} s in all; the longest {l} s (from {t} s).",
        "str_hl": "{f}: {c} - {n} stretches, the longest {l} s at {t} s",
        "str_start": "Start [s]", "str_len": "Length [s]", "str_mean": "Mean {s}",
        "str_more": "and {n} more stretches (top N shows more).",
        "str_plot": "{s} in each stretch of {c}", "str_mean_line": "mean", "str_band": "mean ± std",
        "str_cap": "Each of the {n} stretches from its start (0 s), on all its samples; the longest is {l} s.",
        "hp_aside": "{n} findings set aside as not a problem (the names file): {list}.",
        "hp_aside1": "1 finding set aside as not a problem (the names file): {list}.",
        # IV7: [[parted]] - where two runs parted; [[changed]] - what changed between two moments (app/reportparts_investigate.py)
        # IV9: the account of a divergence, one sentence per event - the one wording of both the report and the command
        # line (app/reportparts_investigate.py story_sentence; signalviewer-cli parted prints the English)
        "st": {"ans": {"one": "{name} came first: it left its own noise {at}", "one_digits": "{name} came first: it parted {at}", "at": "at {t} s", "start": "from the first sample on",
                       "by_noise": ", by up to {x} times it", "by_digits": ", by up to {x} times its last written digit (these runs have no noise)",
                       "tie": "{names} came first, together, {at}: too close in time to say which of them was before the others.",
                       "may": "{name} is known only to {at}: it may have been earlier.",
                       "farthest": "Farthest out: {name}, {by}.", "size_noise": "{x} times its noise", "size_digits": "{x} times its last written digit",
                       "stayed": "Of these, only {names} stayed apart most of the time after.", "copy": "The runs are copies of each other until {names} parted, {at}.",
                       "then": "Followed by {list}.", "later": "{names} ({dt} s later)", "later_about": "{names} (about {dt} s later)",
                       "none": "No signal left its own noise.", "already": "Nothing new parted: {n} signals were already apart at the start.",
                       "already1": "Nothing new parted: 1 signal was already apart at the start.",
                       "walks": "No event: {names} drift apart as two sums of noise do.",
                       "left_few": "{n} signals have too few samples to know their noise.", "left_few1": "1 signal has too few samples to know its noise.",
                       "left_unrelated": "{n} signals share no common course in the two runs: only their level and scatter can be compared.",
                       "left_unrelated1": "1 signal shares no common course in the two runs: only its level and scatter can be compared.",
                       "left_wanders": "In {n} signals a slow noise cannot be told from a slow difference.",
                       "left_wanders1": "In 1 signal a slow noise cannot be told from a slow difference."},
               "cell": {"times": "{x} × its noise", "usual": "{x}, as the other runs", "different": "different", "different_digits": "beyond its digits",
                        "different_constant": "another constant", "different_brief": "a sample or two", "same": "within its noise",
                        "same_digits": "the same", "same_step": "one step, now and then", "same_level": "only noise, at one level", "same_constant": "the same", "unknown": "cannot tell",
                        "unknown_missing": "cannot tell: {p} % of the time has no data", "delay": "{t} s later (± {u})", "delay_early": "{t} s earlier (± {u})", "delay_same": ", otherwise the same", "delay_left": "; lined up: {x}",
                        "unknown_short": "cannot tell: too few samples", "unknown_unrelated": "cannot tell: no common course",
                        "unknown_wanders": "cannot tell: slow noise or a slow difference", "unknown_clock": "a clock", "unknown_nodata": "no samples together"},
               "more": " and {n} more", "between": "between {a} and {b} s", "at": "{t} s", "above": "A above B", "below": "B above A",
               "parted": "{sig} parted{first} ({dir})", "parted_tie": "{sig} parted{first}, together (their order cannot be told)",
               "first": " first", "first_tie": " first", "artefact": " - {names}: an artefact of the angles", "then": "; then {list}", "then_one": "{sig} ({t} s)",
               "out_share": ", {pct} % of {ref}'s range beyond it",
               "outside": "{sig} left everything {ref} did: {value} ({ref} stayed within {lo} .. {hi}); at most {extreme}{share}{back}{after}",
               "back": ", back inside at {t} s",
               "limit": "{sig} rests on its {side} limit {value} in {run} only ({until}){after}", "side": {"upper": "upper", "lower": "lower"},
               "until": "until {t} s", "to_end": "to the end",
               "singular": "{r}, {p}, {y}: the angles are singular here in {run} ({p} {value} deg, within {margin} of 90) - {r} and {y} are not defined; their differences from here on are an artefact{arts}",
               "art": "{names} {verb} at {t} s", "arts": " ({list}: that artefact)", "art_jumped": "jumped", "art_parted": "parted", "art_jumped1": "jumped", "art_parted1": "parted",
               "outside_n": "{sig} left everything {ref} did: {value} ({ref} stayed within {lo} .. {hi}); at most {extreme}{share}{back}{after}",
               "limit_n": "{sig} rest on their {side} limit {value} in {run} only ({until}){after}",
               "nodata": "{sig}: {what} in {run} from here, while {oth} has them", "nan": "not a number", "nosamples": "no more samples",
               "gap": "{sig}: no samples in {run} from {t0} to {t1} s - not compared there",
               "gaps": "{sig}: no samples in {run} {n} times - the longest from {t0} to {t1} s; not compared there",
               "ends": "{run} ends here, {by} s before {oth}",
               "state": "{sig} {is_} {val} in {run} from here, where {o} has {oval}{first}", "is1": "is", "isn": "are",
               "state_first": " - the first parting", "switch": " ({o} switches to it at {t} s, {lag} s {when})", "later": "later", "earlier": "earlier",
               "never": " ({o} does not take this value then)", "again": "; the same again from {t} s",
               # a number with few levels (a gain, a current command) steps - it is not a state with a name
               "step_both": "{sig} {steps} to {val} in {run}, where {o} {steps} to {oval}{first}",
               "step_one": "{sig} {steps} from {was} to {val} in {run}, where {o} stays at {oval}{first}",
               "steps1": "steps", "stepsn": "step",
               "step_switch": " ({o} steps to it at {t} s, {lag} s {when})", "step_never": " ({o} does not reach it then)",
               "sched": "; it switches when {name} crosses {levels} in both runs",
               "relation": "{a} no longer tracks {b} in {run}: {a} - {b} = {value}, where {ref} kept it within {lo} .. {hi}{also}{after}",
               "relation_eq": "{a} no longer tracks {b} in {run}: {a} - {b} = {value}, where {ref} kept them equal{also}{after}",
               "also": " (also {list}{more})", "also_more": " and more",
               "jump": "{sig} jumps in {run} only: {frm} -> {to} in one sample ({ref}'s largest step {step}){more}{after}", "with_it": " ({names} with it)",
               "runaway": "{sig}: A - B runs away, doubling every {d} s ({run} moves away){after}",
               "cascade": "{n} of {of} signals not yet apart part within {w} s: the cascade - what parts after it is a consequence",
               "drift": "{sig}: A and B drift apart as two sums of independent noise do - the difference grows like a random walk, with no event",
               "copy": "{sig}: A and B are copies of each other until here - from here each has its own values",
               "copy_n": "{n} signals ({sig}): A and B are copies of each other until here - from here each has its own values",
               "unknown": "{sig}: {kind}",
               "after": "; {dt} s after {names} {what}",
               "after_what": {"parted": "parted", "outside": "left {ref}'s range", "state": "switched", "limit": "came to rest on its limit",
                              "runaway": "ran away", "relation": "stopped tracking", "jump": "jumped", "singular": "became singular", "nodata": "lost its data",
                              "drift": "drifted apart", "copy": "stopped being copies"},
               "shift": "{late} is {early}, {s} s later ({n} signals agree)", "shift1": "{late} is {early}, {s} s later (1 signal agrees)",
               "shift_part": "{sig}: the same in {late} as in {early}, {s} s later; {rest}",
               "shift_part1": "{sig}: the same in {late} as in {early}, {s} s later; {rest}",
               "shift_rest": "the other {n} signals not shifted", "shift_rest1": "the other signal not shifted",
               "shift_all": ": lined up that way nothing parts",
               "shift_some": ": lined up that way {k} of {m} signals still part - the first then is {name} ({at})",
               "shift_some1": ": lined up that way 1 of {m} signals still parts - {name} ({at})",
               "shift_drift": "; it grows from {a} s to {b} s through the run ({t0} s to {t1} s): clocks at different rates?",
               "shift_checked": " (judged again: the first {n} that parted)",
               "shift_row": "Time: {late} {s} s later than {early}", "shift_row_part": "Time: {sig} {s} s later in {late}",
               "shift_row_part1": "Time: {sig} {s} s later in {late}",
               "shift_row_drift": ", growing from {a} s to {b} s",
               "shift_all_note": "Lined up as now, every parting below is the shift.",
               "shift_before": "As recorded, before lining up by {s} s - the shift's partings:",
               "look_label": "Also worth a look",
               "look_event": "the first thing {run} did that {ref} never did: {what} ({at})", "look_of": "{kind} - {names}",
               # the screen's words (frontend i18n stK_*)
               "kinds": {"parted": "parted", "outside": "left the reference's range", "relation": "two signals stopped tracking",
                         "jump": "a jump", "limit": "came to rest on a limit", "state": "a switch", "runaway": "a runaway",
                         "nodata": "lost its data", "ends": "ended early", "singular": "a singular attitude", "cascade": "the cascade",
                         "shift": "a shift in time", "drift": "a drift of sums of noise", "copy": "copies until here"}},
        "pa_story": "**What happened, in order** ({ref} is the reference; the brief account: {n} of {m} lines{hint}):",
        "pa_story_full": "**What happened, in order** ({ref} is the reference; every line of the account, {m}):",
        "pa_story_head": ["#", "When", "What happened"], "pa_story_left": "{n} more partings after the cascade - the ranking below has them all.",
        "pa_note": "Note", "pa_notes": {"attitudeAngle": "the two runs' attitudes compared", "artefact": "an artefact of the angles",
                                        "afterCascade": "after the cascade - a consequence",
                                        "drift": "two sums of noise drifting apart - no event",
                                        "copy": "A and B copies of each other until here",
                                        "fromStart": "apart from the first sample"},
        "pa_short": "Differs for single samples - too short to count as a parting: {list}.",
        "pa_short_head": "{n} signals differ for single samples - see below.", "pa_short_head1": "1 signal differs for single samples - see below.",
        "pa_short_one": "{name} ({n} times, first at {t} s)", "pa_short_once": "{name} (once, at {t} s)",
        "pa_only_noise": "**Nothing but noise in both runs - only their level and scatter were compared** ({n}): {list}.",
        "pa_unrelated": "**A and B share no common variation - only their level and spread can be compared** ({n}): {list}.",
        "pa_heat_story": "the account's lines",
        "pa_need": "This part compares two runs: open two recordings (or name them: [[parted A B]]).",
        "pa_no_rec": "No open recording is named like \"{name}\" (open: {list}). Name it by its name or its tag (A, B ...).",
        "pa_same_rec": "Name two different recordings: A and B are both {name}.",
        "pa_args": "Name at most two recordings, [[parted A B]] (a name with spaces in quotes), and one for [[changed FILE]].",
        "pa_span_event": "A span (from, to) or an event, not both.",
        "pa_bad_align": "align: one of start, aligned, auto [SIGNAL], state SIGNAL, shift SECONDS.",
        "pa_bad_ignore": "ignore: a share of each signal's range, e.g. ignore 2% (at most 100%).",
        "pa_bad_reference": "reference: A or B - the run that is fine (the account tells what the other one did).",
        "pa_bad_story": "story: brief (the default), full (every line of the account) or off.",
        "pa_intro": "**Where {a} (A) and {b} (B) parted** - {how}{shift}; {rng}: {t0} – {t1} s (B's time).",
        "pa_how": {"start": "lined up from each one's start", "aligned": "lined up as the files' times say",
                   "state": "lined up from the start of {state} ({value})", "auto": "lined up by matching {signal}",
                   "shift": "lined up by a given shift"},
        "pa_shift": ", A moved by {s} s",
        "pa_rng": {"whole": "the whole time both cover", "span": "the span", "event": "up to the event at {e} s"},
        "pa_caveat": "An order of events, never a cause: where they parted and what happened show how a change spread, not what caused it - the first parting and the first event are where to look.",
        "pa_inputs": "**What differs in the inputs** (the constants of every signal both runs have):",
        "pa_few": "These two share only {n} signal names ({ta} has {a}, {tb} has {b}): are they runs of one system? Only those {n} are compared.",
        "pa_few1": "These two share only 1 signal name ({ta} has {a}, {tb} has {b}): are they runs of one system? Only that one is compared.",
        "pa_inputs_head": ["Constant", "A", "B"], "pa_inputs_none": "No constant differs between the runs.",
        "pa_only": "Only in {side}: {n} signals ({list}).",
        "pa_paired": "Paired apart from a unit or separator in the name ({n}): {list}.",
        "pa_units": "Not compared, their units differ: {list}.",
        "pa_stamps": "Also differ, as any two recordings' dates do: {list}.",
        "pa_ranked": "**Parted, earliest first** - {n} of {m} signals compared{tie}:",
        "pa_tie": "; the same letter is a tie: their order cannot be told",
        "pa_head": ["#", "Signal", "Parted at (s)", "Largest A − B", "Where it parted", "Threshold (set by)", "Follows"],
        "pa_at": "{d} at {t} s", "pa_up": "A above B", "pa_down": "A below B",
        "pa_thr": "{v} ({by})", "pa_by": {"noise": "noise", "resolution": "written precision", "sensitivity": "your setting"},
        "pa_follows_lag": "same shape as {name}, about {lag} s behind", "pa_follows_order": "after {name} (the order only)",
        "pa_more": "{n} more parted, later: {list}.",
        "pa_none": "Nothing parted in the range: every signal compared stayed within its threshold.",
        # nothing parted, but some signals share no variation with each other (two byte streams): never "the same"
        "pa_none_unrelated": "Nothing parted that can be compared; {n} signals share no common variation - they cannot be judged.",
        "pa_none_unrelated1": "Nothing parted that can be compared; 1 signal shares no common variation - it cannot be judged.",
        "pa_heat_alt": "Where they parted - heat map",
        "pa_heat_cap": "The heat map: one row per signal of the table, in its order; the colour is |A − B| against the signal's threshold (log scale: grey under it, warm from 1 = the threshold up), the largest in each column of every sample; the black tick is where it parted, the line through it its uncertainty; the numbers on top are the lines of “What happened” (a signal made here, as the attitudes' angle, has no row).",
        "pa_heat_axis": "time (s, B's time)", "pa_heat_bar": "|A − B| / threshold", "pa_heat_mark": "parted (± uncertainty)",
        "pa_heat_thr": "= threshold", "pa_heat_nodata": "no samples together", "pa_heat_event": "the event",
        "pa_already": "**Already different at the span's start** ({n}): {list}.", "pa_already_one": "{name} (parted at {t} s)",
        "pa_same": "**The same in the range** ({n}): {list}.", "pa_left": "**Left out** ({n}): {list}.",
        "pa_skip": {"constant": "constant", "constantDiffers": "a constant that differs - see the inputs", "counter": "a counter",
                    "heartbeat": "a clock / heartbeat"},
        "pa_nodata": "**No samples together in the range** ({n}): {list}.",
        "pa_hl": "{a} and {b}: {said}{inputs}",
        "pa_hl_inputs": "; what differs in the inputs: {list}",
        "wc_args": "Name one recording: [[changed FILE | from T0, to T1]].",
        "wc_need_span": "What changed needs the moment: [[changed FILE | from T0, to T1]] (seconds, the second after the first).",
        "wc_head": "**What changed?** - {a} – {b} s · {rec}",
        "wc_summary": "{n} signals changed. The first: {first} at {abs} s ({at} s from the span's start); the likeliest to matter: {likely}.",
        "wc_summary1": "1 signal changed. The first: {first} at {abs} s ({at} s from the span's start); the likeliest to matter: {likely}.",
        "wc_base": "Each signal against how it behaved before the moment ({b0} – {b1} s, and all it did earlier).",
        "wc_caveat": "Earlier is a candidate, not a cause: what moved first is where to look, not proof of what caused it.",
        "wc_event": "The moment's own signal: {list}.", "wc_at": "{t} s",
        "wc_cols": ["Signal", "First change (s from the span's start)", "Direction", "Size (× its usual noise)", "Likely to matter (0-100)"],
        "wc_col_in": "In {name}", "wc_up": "rose", "wc_down": "fell",
        # WCH-1: what changed in its behaviour, and how much of it
        "wc_kind": {"faster": "climbs faster", "slower": "climbs slower", "drops_faster": "falls faster", "drops_slower": "falls slower", "turned": "turned back", "cycle": "left its regular motion",
                    "more": "shakes more", "less": "shakes less", "frozen": "froze"},
        "wc_size": {"scatter": "{x} × its usual scatter", "frozen": "still for {s} s", "steps": "no noise before"},
        "wc_unsure": "**Cannot tell** ({n}), too few samples before the moment: {list}.",
        "wc_in": {"changed": "changed at {rel} s", "unsure": "cannot tell", "same": "no change", "nodata": "no data there", "missing": "not in this recording"},
        "wc_cmp": "{name}: the same analysis against its own usual level, lined up {how} (its time = this one's + {s} s).",
        "wc_cmp_how": {"start": "from the start", "state": "from the start of {state}"},
        "wc_cmp_failed": "{name} could not be lined up ({why}): its column is left out.",
        "wc_why": {"nostate": "it never enters the same state", "nostart": "it has no start time"},
        "wc_more": "{n} more changed, later: {list}.", "wc_none": "Nothing changed: every signal went on as it did before.",
        "wc_noroom": "Nothing in {rec} before {a} s to learn each signal's usual level from: put from later, after the recording has run a while.",
        "wc_same": "**The same** ({n}): {list}.", "wc_left": "**Left out**: {list}.",
        "wc_nodata": "**No samples around the moment** ({n}): {list}.",
        "wc_hl": "{rec}: {n} signals changed between {a} and {b} s, the first {name} at {t} s",
        "bad_num": "{part}: \"{o}\" needs a number, e.g. {key} 2.",
        "part_failed": "The {part} part could not be made, a fault of the app ({e}). The rest of the report is whole; Help > Copy error details has what is needed to report it.",
        "bad_opt": "{part}: the option \"{o}\" is not known (known: {known}).",
        "pa_no_match": "No signal of {f} matches \"{n}\".",
        "no_ref": "No object named \"{r}\" (objects: {list}).", "no_base": "No open file named like \"{b}\" (files: {list}).",
    },
    "he": {
        "hint": {"story": " - | story full לכולן", "ref": " - לבחירת אחר | ref שם", "top": " (| top N ליותר)", "plots": " (| plots N ליותר גרפים)",
                 "why_none": " כדי לשאול על תוצאה משלכם: [[runs max Speed]] או [[runs max Speed > 30]].",
                 "why_few": " עדיין אפשר לשאול על תוצאה משלכם: [[runs max Speed > 30]].",
                 "runs": "כדי לשאול למה תוצאה שונה בחלק מהריצות: [[runs max {s}]] (או עם כלל: [[runs max {s} > 30]])."},
        "none_req": "אין קובץ בדיקות לקבצים הפתוחים - `<name>.checks.json` ליד הקלטה, או `checks.json` בתיקייה שלה (מה שהבדיקות ו-signalviewer-cli check קוראים).",
        "req_intro": "**{n} דרישות** מתוך {file}, נבדקו על כל דגימה של {runs}: {ok} עברו, {bad} נכשלו.",
        "req_verdict_pass": "**הכרעה: ✔ כל הדרישות מתקיימות.**", "req_verdict_fail": "**הכרעה: ✖ {n} לא מתקיימות.**", "req_verdict_fail1": "**הכרעה: ✖ דרישה אחת לא מתקיימת.**",
        "req_runs": "**{ok} מתוך {n} ריצות עומדות בכל הדרישות.**", "req_runs_bad": "לא עומדות: {list}.",
        "req_head": ["דרישה", "הכרעה", "נמדד", "נכשלה לראשונה (ש')"], "req_req": "דרישה",
        "req_met": "התקיימו", "req_lim_line": "גבול", "req_runs_met": "{k} / {n} ריצות", "req_times": "{n}× מחוץ לגבול", "req_no_fail": "אף ריצה לא נכשלת בדרישה.",
        "req_skipped": "– לא נבדקה", "req_error": "⚠ שגיאה", "req_limit": "גבול", "req_outside": "מחוץ לגבול {n} פעמים, לראשונה ב-{t} ש'", "req_outside1": "מחוץ לגבול פעם אחת, ב-{t} ש'",
        "n_runs": ["ריצה אחת", "{n} ריצות"], "n_reqs": ["דרישה אחת", "{n} דרישות"],
        "req_hl": "{r} לא מתקיימת - {m}", "req_plot": "{r} - היכן נכשלה", "ol_above": "*{head} - מצויר למעלה.*",
        "req_msg": "{n} {times}, הראשונה ב-{first} ש'; החמורה {w} {side} ב-{t} ש'", "req_time": ["חריגה", "חריגות"],
        "req_hi": "מעל הגבול העליון", "req_lo": "מתחת לגבול התחתון",
        "unit_words": {"deg": "מעלות", "deg/s": "מעלות/ש'", "m/s²": "מ/ש²", "m/s": "מ/ש", "m": "מ'", "s": "ש'"},
        # lecturer review 3.6: the requirements' own sentences (svcore/requirements.py writes them in English) said again;
        # (pattern on the English, the Hebrew with the same groups); a number stays left to right inside the line
        "req_say": [
            (r"settles within ±(\S+) of (\S+) after (\S+) s counted from (\S+) s \((at most|more than) (\S+) s\)",
             "מתייצב בתוך ±\u2066{0}\u2069 סביב \u2066{1}\u2069 אחרי \u2066{2}\u2069 ש', מנקודת הזמן \u2066{3}\u2069 ש' ({4}\u2066{5}\u2069 ש')"),
            (r"never settles within ±(\S+) of (\S+) \(still outside at the end, (\S+) s\)",
             "לא מתייצב בתוך ±\u2066{0}\u2069 סביב \u2066{1}\u2069 (עדיין מחוץ בסוף, \u2066{2}\u2069 ש')"),
            (r"overshoot (\S+) % of the step (\S+) → (\S+)(?: at (\S+) s)? \((at most|more than) (\S+) %\)",
             "חריגת יתר של \u2066{0}\u2069% מהמדרגה \u2066{1} → {2}\u2069{3} ({4}\u2066{5}\u2069%)"),
            (r"rise time \(10 → 90 %\) (\S+) s \((at most|more than) (\S+) s\)",
             "זמן עלייה (\u206610 → 90%\u2069) \u2066{0}\u2069 ש' ({1} \u2066{2}\u2069 ש')"),
            (r"never reaches 90 % of the step (\S+) → (\S+)", "לא מגיע ל־90% מהמדרגה \u2066{0} → {1}\u2069"),
            (r"steady-state error (\S+) over the last (\S+) s \((at most|more than) (\S+)\)",
             "שגיאה במצב מתמיד \u2066{0}\u2069 ב־\u2066{1}\u2069 השניות האחרונות ({2} \u2066{3}\u2069)"),
            (r"fastest change (\S+) per s at (\S+) s \((at most|more than) (\S+) per s\)",
             "השינוי המהיר ביותר \u2066{0}\u2069 לשנייה ב־\u2066{1}\u2069 ש' ({2} \u2066{3}\u2069 לשנייה)"),
            (r"follows its reference within the tolerance \(largest error (\S+)\)",
             "עוקב אחרי הייחוס בתוך הסובלנות (השגיאה הגדולה \u2066{0}\u2069)"),
            (r"off its reference by up to (\S+) at (\S+) s \(tolerance (\S+)\); outside for (\S+) s from (\S+) s",
             "רחוק מהייחוס עד \u2066{0}\u2069 ב־\u2066{1}\u2069 ש' (סובלנות \u2066{2}\u2069); מחוץ לה \u2066{3}\u2069 ש' מ־\u2066{4}\u2069 ש'"),
            (r'(\d+) places? like "(.+)" \(at most (\d+)\)(?:, the first at (\S+) s)?', "מקומות כמו \u2068{1}\u2069: \u2066{0}\u2069 (לכל היותר \u2066{2}\u2069)"),
            (r'(\d+) places? like "(.+)" \(at least (\d+)\)(?:, the first at (\S+) s)?', "מקומות כמו \u2068{1}\u2069: \u2066{0}\u2069 (לפחות \u2066{2}\u2069)"),
        ],
        "req_say_words": {"at most": "לכל היותר ", "more than": "יותר מ־", " at ": "ב־\u2066{0}\u2069 ש'"},
        "none_trk": "אין בקבצים הפתוחים זוגות פקודה / ביצוע (זוג נמצא לפי השמות: Des…, …_cmd, …_setpoint, target…, …_ref).",
        "trk_intro": "**{n} זוגות פקודה / ביצוע**, שנמצאו לפי השמות; כל זוג מושווה על כל הדגימות (שגיאה = ביצוע − פקודה).",
        "trk_copy": "לא נשפט - זהה לפקודה שלו (אותו ערוץ הוקלט פעמיים): {list}.",
        "trk_intro1": "**זוג אחד של פקודה / ביצוע**, שנמצא לפי השמות; מושווה על כל הדגימות (שגיאה = ביצוע − פקודה).",
        "trk_head": ["פקודה", "ביצוע", "שגיאת RMS", "שגיאה מרבית", "בזמן (ש')", "שגיאה ממוצעת", "השהיה (ש')", "מדרגות", "חריגת יתר", "התייצבות (ש')"],
        "trk_tol": ["מחוץ ל-±{tol}", "תקין"], "file": "קובץ", "pass": "✔ תקין", "fail": "✖ נכשל",
        "trk_plot": "{m} מול הפקודה", "trk_units_conv": "{m} ביחידות {b} והפקודה שלו {s} ב-{a}: {m} הומר ל-{a} לפני ההשוואה.",
        "trk_units_one": "רק אחד מ-{s} ו-{m} מציין את היחידה שלו ({u}): הושוו כמו שהם - כדאי לוודא ששניהם ב-{u}.",
        "trk_units_diff": "{m} ביחידות {b} והפקודה שלו {s} ב-{a}, יחידות שאינן ממירות זו לזו: הושוו כמו שהם.",
        "error": "שגיאה (ציר ימני)", "not_settled": "לא התייצב ({n})",
        "trk_legend": "לא התייצב (n): n מהמדרגות של הזוג לא התייצבו עד שהגיעה הפקודה הבאה או עד סוף ההקלטה.",
        "trk_cap": "השגיאה הגדולה ביותר {max} בזמן {t} ש'; RMS {rms}.", "trk_cap_jump": "שגיאת RMS {rms}; הגדולה ביותר, {max}, היא המדרגה של הפקודה עצמה בשנייה {t}.", "trk_cap_steps": " {n} מדרגות, חריגת יתר עד {o} (בזמן {to} ש').", "trk_cap_steps1": " מדרגה אחת, חריגת יתר {o} (בזמן {to} ש').",
        "trk_hl": "{m} עקב אחרי {s} בשגיאת RMS {rms} (מרבית {max} בזמן {t} ש')", "trk_hl_fail": "{m} מחוץ ל-±{tol} ב-{out} % מהזמן",
        "none_nav": "פחות משני אובייקטים עם מיקום בקבצים הפתוחים - אין מה להשוות.",
        "nav_intro": "**שגיאות ניווט מול {ref}** ({why}); {n} על כל הדגימות, בצפון / מזרח / מטה.",
        "nav_intro_from": "**הפרשים מ־{ref}** ({why}); {n} על כל הדגימות, בצפון / מזרח / מטה.",
        "nav_guess": "{cls}{h}", "nav_chosen": "הייחוס שנבחר",
        "nav_cls": {"truth": "האמת שבהקלטה", "gnss": "ה־GNSS שבהקלטה - יש לו שגיאה משלו", "precise": "המקלט המדויק יותר", "chosen": "נשמר עם ההקלטה"},
        "nav_alone": "אין אמת ואין מקלט להשוות אליהם: אלה הפרשים בין הפתרונות, לא שגיאות",
        "qty_far": {"position": "המיקום התלת־ממדית"}, "qty": {"position": "מיקום", "velocity": "מהירות", "attitude": "זוויות"},
        "nav_head": ["אובייקט", "שגיאה", "RMS", "ממוצע", "95 %", "מרבית", "בזמן (ש')"],
        "nav_axis": "{c} - שגיאת {q} [{u}] מול {ref}", "nav_hl": "{o}: שגיאת {q} עד {max} {u} (בזמן {t} ש'), 95 % בתוך {p95} {u}",
        "nav_left": "לא הושוו: {list}.", "nav_no": {"no_velocity": "ל־{o} אין מהירות", "no_attitude": "ל־{o} אין זוויות משלו", "no_origin": "ל־{o} אין נקודת מוצא"},
        "nav_far": {"horizontal error": "מרחק אופקי", "vertical error": "מרחק אנכי", "3D error": "מרחק תלת־ממדי", "speed error (m/s)": "הפרש מהירות (מ׳/שנ׳)"}, "nav_what": "רכיב", "nav_n1": "אובייקט אחד, בהשוואה", "nav_n": "{n} אובייקטים, בהשוואה",
        "nav_comp": {"Δnorth": "הפרש צפון", "Δeast": "הפרש מזרח", "Δdown": "הפרש מטה", "Δup": "הפרש מעלה", "horizontal error": "שגיאה אופקית", "vertical error": "שגיאה אנכית", "3D error": "שגיאה תלת־ממדית",
                     "Δv north": "הפרש מהירות צפון", "Δv east": "הפרש מהירות מזרח", "Δv down": "הפרש מהירות מטה", "speed error (m/s)": "שגיאת מהירות (מ׳/שנ׳)", "Δroll": "הפרש גלגול", "Δpitch": "הפרש עלרוד", "Δyaw": "הפרש סבסוב"},
        "none_st": "אין בקבצים הפתוחים סיגנלי מצב (מוד, שלב או מצב - ערכי טקסט או כמה רמות שלמות).",
        "none_st_levels": "אין סיגנל ששמו כמו מוד, שלב או מצב. סיגנלים עם כמה רמות שלמות: {names} - כתבו [[states {first}]] לאחד מהם.",
        "st_intro": "**{name}** - {n} קטעים, {c} מעברים{dropped}.", "st_dropped": " ({n} קצרים מ-{min} ש' לא ברשימה)",
        "st_head": ["#", "מצב", "מ- (ש')", "עד (ש')", "משך (ש')", "איפה התחיל"], "st_where": "גובה {alt} מ', {d} מנקודת ההתחלה",
        "st_steady": "ללא שינוי כל הזמן: {list}.",
        "st_same": "{name}: אותם קטעים כמו {other}.",
        "st_means": "**הממוצע של כל סיגנל בכל מצב של {name}** - על כל הדגימות שלו, משוקלל בזמן.",
        "st_means_more": "{n} הראשונים מתוך {m} סיגנלים.", "st_means_cols": "{n} הראשונים מתוך {m} מצבים.", "st_means_sig": "סיגנל",
        "st_most": "רוב הזמן ב-**{s}** ({p} %). מעברים: {list}.", "st_more": "ועוד {n}", "st_hl": "{name}: {n} מעברים, רוב הזמן ב-{s} ({p} %)",
        "none_tr": "אין בקבצים הפתוחים אובייקט עם קו רוחב וקו אורך.", "no_of": "אין הקלטה פתוחה בשם {name} - ‏`| of NAME` מקבל את שם ההקלטה כפי שהוא מופיע בהקלטות.",
        "tr_head": ["", "ערך", "בזמן (ש')"], "tr_dur": "משך", "tr_trav": "מרחק שעבר", "tr_far": "הכי רחוק מההתחלה",
        "tr_high": "הגובה הרב ביותר", "tr_low": "הגובה הנמוך ביותר", "tr_above": "{v} ביחס להתחלה", "tr_speed": "המהירות הגבוהה ביותר (מחושבת מהמיקומים)", "tr_plot": "המסלול של {o}", "tr_map": "המסלולים על המפה", "tr_3d": "המסלול בתלת-ממד - {objs}", "tr_3d_cap": "כל אובייקט במיקום ובוויסות שלו; הנקודות על המסלול של {o}: היכן {s} השתנה ({n}).", "tr_3d_at": "כל הריצה, הכלי בחריגה הראשונה: {what}, בשנייה {t}. המספרים הם מספרי החריגות.", "tr_wp": "נקודת ציון {k}", "tr_wp_missed": "הוחמצה ב־{d}", "tr_target": "המטרה",
        "tr_3d_cap0": "כל אובייקט במיקום ובוויסות שלו.", "tr_3d_more": "ועוד {n}",
        "tr_intro": "**{o}** ב-{f}, מ-{t0} ש' עד {t1} ש'.",
        "tr_hl": "{o}: עבר {d}, התרחק עד {far} מההתחלה",
        "none_diff": "פתוח קובץ אחד - פתח שניים או יותר כדי להשוות.",
        "diff_intro": "**{others}** הושוו מול **{base}** (הבסיס), בזמן המשותף: **{n} סיגנלים** בשני הקבצים - "
                      "**{different} מעבר לרעש של עצמם**, {same} בתוכו{unknown}{usual}.",
        "diff_unknown": ", על {n} אי אפשר לדעת", "diff_usual": ", {n} מעבר לו אבל לא יותר משאר הריצות",
        "diff_limit": "לפי הגבולות שלך - זהה מתחת ל-{tol} מכמה שכל אחד זז, גדול מ-{tol2}: {same} זהים, {small} בהבדל קטן, **{large} בהבדל גדול**.",
        "diff_cannot": "*אי אפשר לדעת:* {list}.",
        "diff_only": "רק בקובץ אחד: {list}.", "diff_skip": "לא הושוו: {n} סיגנלי זמן / מונה.",
        "diff_shift": "{other} נראה כמו {base}, {s} ש' {when} (± {u} ש'; {n} סיגנלים מסכימים) - ההבדלים למטה הם לפי הזמנים כפי שנרשמו; יישרו אותם (*יישור* בהשוואה, או [[parted]] עם `align shift`) כדי לראות מה שונה מלבד זה.",
        "diff_later": "מאוחר יותר", "diff_earlier": "מוקדם יותר",
        "diff_region": "**האזור המרכזי של השינוי: {a} – {b} ש'.**",
        "diff_how": "*איך זה נמדד:* *מול הרעש שלו* - פי כמה מהפיזור שבו שתי דגימות של אותו סיגנל שונות זו מזו, כפי שנקרא מההקלטות האלה; אחר כך ההפרש על כל דגימה ביחס לכמה שהסיגנל זז (טווח האחוזונים 1–99); *כולל* על כל הזמן המשותף, "
                    "*באזור שלו* בפרוסות של 1 % שבהן הוא הגדול ביותר - סיגנל זהה בכל מקום חוץ ממקום אחד מקבל כולל קטן ושיא גדול.",
        "diff_head": ["סיגנל", "קובץ", "מול הרעש שלו", "כולל", "באזור שלו", "אזור (ש')", "סטה לראשונה (ש')", "צורה"],
        "diff_plot": "{name} - {a} – {b} ש'", "diff_cap": "{others} מול {base}: {o} כולל, {p} באזור הזה.",
        "diff_where": "איפה הקבצים שונים", "diff_where_cap": "ההפרש של כל סיגנל לאורך הזמן, באחוזים מכמה שהוא זז.",
        "diff_where_y": "הפרש [% מהטווח שלו]",
        "diff_states": "**מצבים שונים:**", "diff_params": "**פרמטרים שונים** ({n})",
        "diff_rest": "**שאר ההבדלים** ({n})", "diff_hl": "{name} שונה מ-{base} בעיקר ב-{a} – {b} ש' ({p} באזור שלו)",
        "diff_hl_region": "הקבצים שונים בעיקר ב-{a} – {b} ש'{first}",
        "diff_same": "אף סיגנל לא שונה מעבר לרעש של עצמו.",
        "diff_kinds": "לא הושוו: \u2068{a}\u2069 ו־\u2068{b}\u2069 מכילים דברים שונים - לפחות ממחצית הסיגנלים שלהם יש אותם שמות.",
        "tr_apart": "המסלולים ב־{n} מקומות רחוקים מדי למפה אחת: לכל אחד מפה משלו.",
        "hp_known": "\u2068{f}\u2069 - הבדיקות האוטומטיות: שום דבר מעבר לחריגות שכבר נאמרו.", "hp_more": "\u2068{f}\u2069 - הבדיקות האוטומטיות, מעבר לחריגות שכבר נאמרו:",
        "diff_apart": "**לא הושווה דבר: אין לקבצים זמן משותף.** {base} מכסה {b0} – {b1} ש', {other} ‏{o0} – {o1} ש'. "
                      "יש ליישר קודם את הזמן שלהם (התפריט של קובץ ▸ *יישור זמן מול קובץ אחר…*), ואז להפיק את הדוח שוב.", "param": "פרמטר",
        "mo_head": ["זמן (ש')", "רגע", "פירוט"], "mo_intro": "**{f}** - {n} רגעים ששווה להסתכל עליהם, לפי סדר הזמן.", "mo_intro1": "**{f}** - רגע אחד ששווה להסתכל עליו.",
        "mo_none": "לא נמצא שום דבר מיוחד בקבצים הפתוחים.",
        "mo_begins": "מתחיל", "mo_ends": "נגמר", "mo_jump": "{o} קופץ ב־{v} מ'", "mo_jump_det": "צעד שהתנועה שלו לא מסבירה", "mo_run": "**{f}** - {n} רגעים לפי סדר הזמן: {what}.", "mo_what": {"phase": "היכן המוד השתנה", "left": "מה בלט ומתי נגמר", "jump": "מיקום שקפץ", "air": "ההמראה והנחיתה", "up": "ההמראה"},
        "mo": {"phase": "{s} מתחיל", "state": "{name}: \u2066{a} → {b}\u2069", "takeoff": "עוזב את הקרקע", "landing": "חוזר לקרקע",
               "highest": "הגובה הרב ביותר", "farthest": "הכי רחוק מההתחלה", "stuck": "{sig} תקוע", "saturated": "{sig} ב{edge} שלו",
               "gap": "אין דגימות", "dip": "{sig} עבר לערך אחר וחזר", "spike": "קפיצה ב-{sig}", "error": "השגיאה הגדולה ביותר של {m}", "burst": "קפיצות ב-{n} סיגנלים יחד"},
        "mo_burst": "{k} קפיצות עד {b} ש': {list}",
        "mo_det": {"stuck": "על {v} במשך {d} ש'", "saturated": "{v} במשך {d} ש'", "gap": "{d} ש' בלי דגימות", "dip": "{v} במשך {d} ש'", "spike": "{v}", "spikes": "{v} (הגדולה מבין {n} קפיצות, עד {b} ש')",
                   "highest": "{v} מ'", "farthest": "{v}", "error": "{v} (פקודה {c})", "takeoff": "{v} מ' מעל ההתחלה", "landing": ""},
        "edge": {"max": "מקסימום", "min": "מינימום"},
        "ev_hl": "{f}{span} ש': {top} - ואיתו עוד {n} ממצאים: {rest}", "ev_hl1": "{f}{span} ש': {top} - ואיתו: {rest}", "mo_hl": "{f}: {what} בזמן {t} ש'", "mo_times": "{what} ×{n}", "mo_hl_many": "{f}: {n} סיגנלים בזמן {t} ש' - {list}",
        "n_sigs": ["סיגנל אחד", "{n} סיגנלים"], "ov_quality1": "איכות הנתונים: סיגנל אחד דורש בדיקה - {kinds}: {list}.",
        "ov_intro": "**{f}** - {n}, {d} ש' (מ-{t0} עד {t1} ש'){r}.", "ov_rate": "בערך {r} דגימות בשנייה",
        "ov_quality": "איכות הנתונים: {n} דורשים בדיקה - {kinds}: {list}.", "ov_clean": "איכות הנתונים: אין מה לציין - אין ערכים חסרים, חורים, חותמות זמן כפולות או אחורה, או שינויי קצב.",
        "ov_kind": {"missing": "ערכים חסרים", "gaps": "חורים", "duplicates": "חותמות זמן כפולות", "backwards": "זמן שחוזר אחורה", "rateChanges": "שינויי קצב", "frozen": "הפסיק להשתנות"},
        "ov_clock": "הזמן שלה הוא זמן שעון: ההקלטה מתחילה ב-{t}.",
        "ov_samples": "דגימות: {n} נקראו; כל מספר בדוח הזה מחושב על כולן - הגרפים מוקטנים לציור בלבד, תוך שמירת הערך הנמוך והגבוה של כל פיקסל.",
        "ov_circular": "הממוצע וסטיית התקן של {list}: הכיוון הממוצע והפיזור סביבו (זווית שעוברת דרך נקודת הגלישה שלה).",
        "ov_head": ["סיגנל", "מינימום", "מקסימום", "ממוצע", "סטיית תקן", "מקסימום בזמן (ש')"], "ov_more": "{n} הראשונים מתוך {m} סיגנלים{h}.", "ov_const": "(קבוע)",
        "ov_empty": ["איכות הנתונים: עמודה אחת ללא ערכים הושמטה: {list}.", "איכות הנתונים: {n} עמודות ללא ערכים הושמטו: {list}."],
        "ov_hl_empty": "{f}: אין ערכים ב-{list}, הושמטו",
        "ov_plots_more": "עוד {n} סיגנלים לא משורטטים כאן{h}.", "ov_plots_more1": "עוד סיגנל אחד לא משורטט כאן{h}.",
        "ov_states": "סיגנלי מצב (מספר ערכים): {list}.", "ov_hl": "{f}: {n} עם בעיות איכות נתונים ({kinds})",
        "sweep_none": "אין דבר פתוח במעטפות ריצה - פתחו שם טבלת ריצות (או מחקר), ואז דוח… של מעטפות ריצה מכניס לכאן את התשובה שלה.",
        "sweep_gone": "לא ניתן היה להכין עכשיו את התשובה של מעטפות הריצה: {e}",
        "sweep_no_goal": "לא נקבעה מטרה, ולכן אין כאן טוב ביותר להשוות. אפשר לקבוע אותה בעמודות ומטרה.",
        "sweep_no_across": "לאורך עמודה לא הוגדר: מעטפות ריצה ▸ תוצאות ▸ לאורך עמודה, ובוחרים עמודה.",
        "sweep_across_key": "[[sweep across {k}]]: אין חלק כזה - {known}.",
        "sweep_no_sets": "אין צירוף להציג.",
        "sv_unknown": "{k} לא ידועים: לריצה אין תוצאה.", "sv_unknown1": "אחד לא ידוע: לריצה אין תוצאה.", "sv_first_of": "{n} הראשונים מתוך {of}.", "sv_first_of1": "הראשון מתוך {of}.", "sv_first_at": "{at}: {n} הראשונים מתוך {of}", "sv_first_at1": "{at}: הראשון מתוך {of}", "sv_plain_goals": "הטוב ביותר הוא לפי {list} יחד.",
        "sv_hold": "**{h} מתוך {n} הצירופים בתוך כל הגבולות**, בכל {c} התרחישים.",
        "sv_hold_w": "**{h} מתוך {n} הצירופים בתוך כל הגבולות** היכן שנמדדו, {k} מהם בכל {c} התרחישים.",
        "sv_hold1": "**צירוף אחד מתוך {n} בתוך כל הגבולות**, בכל {c} התרחישים.",
        "sv_nolimits": "**{h} מתוך {n} צירופים** רצו בכל {c} התרחישים (לא הוגדר גבול).",
        "sv_hold_f": "**{h} מתוך {n} הצירופים בתוך כל הגבולות**.", "sv_hold1_f": "**צירוף אחד מתוך {n} בתוך כל הגבולות**.",
        "sv_nolimits_f": "**{n} צירופים** רצו (לא הוגדר גבול).",
        "sv_plain_lead_f": "הצירופים שבתוך הגבולות, הטוב ביותר תחילה; ליד כל גבול, כמה הצירוף בתוכו (+) או מחוצה לו (−), וזה כחלק מהגבול.",
        "sv_margin_f": "ערך (מרווח)",
        "sv_left_at": "**{c} לא נלקח בחשבון:** הטוב ביותר נמדד ב-{c} {v}.", "sv_left": "**{c} לא נלקח בחשבון** ({n} ערכים).",
        "sv_missed_head": ["בתוך הגבולות", "מתוך", "הטוב ביותר"], "sv_missed_all": "צירופים", "sv_missed_together": "★ הטוב ביותר לפי {list} יחד.", "sv_missed_h": "הטוב ביותר בכל ערך של {h}", "sv_by_table_h": "כל טבלה", "sv_by_table": "טבלה",
        "sv_measured_at": "נמדד ב",
        "sv_plain_h": "{n} הטובים ביותר", "sv_plain_h1": "הטוב ביותר", "sv_closest_h": "{n} הקרובים ביותר", "sv_closest_h1": "הקרוב ביותר", "sv_so_far_h": "מה שחזר עד כה: {n} הראשונים", "sv_so_far_h1": "מה שחזר עד כה", "sv_measured": "נמדד ב", "sv_not_counted": "לא נספר", "sv_note": "הערה", "sv_not_known": "לא ידוע",
        "sv_so_far_lead": "לפי המטרה, ממה שכל אחד נתן היכן שנמדד.", "sv_plain_lead_n": "לפי המטרה, הטוב ביותר תחילה.",
        "sv_plain_lead": "הצירופים שבתוך הגבולות, הטוב ביותר תחילה; ליד כל גבול, כמה המקרה הגרוע שלו בתוכו (+) או מחוצה לו (−), וזה כחלק מהגבול.",
        "sv_plain_rank": "#", "sv_plain_goal": "{g} ({dir} עדיף)", "sv_plain_none": "הקרובים ביותר לגבולות תחילה; − הוא כמה הגבול מוחמץ.",
        "sv_pareto_h": "חזית פארטו", "sv_pareto_apart": "הצירופים נמדדו ב-{h} שונים: חזית לכל אחד מהם, ואין אחת על פני כולם.", "sv_pareto_star": "★ הטוב ביותר לפי כל המטרות יחד, עם המשקלים שלהן.", "sv_pareto_knee": "◆ המאוזן: אף מטרה לא מועדפת, בלי המשקלים.", "sv_pareto_lead1": "צירוף אחד הוא הטוב ביותר בכל היעדים יחד.", "sv_pareto_lead": "{n} צירופים שבהם אי אפשר לשפר יעד אחד בלי שיעד אחר ייפגע.",
        "sv_opts_h": "הטוב ביותר בכל אפשרות", "sv_opts_lead": "כל בחירת תכן בכיוונון הטוב ביותר שלה - הצירוף הטוב ביותר של כל בחירה, היעד שלו, השוליים הגרועים שלו ומה הוא עולה מול הבחירה הטובה ביותר.",
        "sv_opts_lead_at": "לא כל צירוף נמדד בכל התרחישים: הטוב ביותר של כל בחירה בכל אחד מהם; ★ הוא הטוב ביותר שם.",
        "sv_opts_head_at": ["בחירה", "נמדד ב", "הצירוף הטוב ביותר", "יעד", "בתוך הגבולות"],
        "sv_opts_head": ["בחירה", "הצירוף הטוב ביותר", "יעד", "השוליים הגרועים", "מול הטוב ביותר"], "sv_opts_none": "אף צירוף לא בתוך הגבולות", "sv_opts_elsewhere": "לא ידוע: נמדד בתרחיש אחר", "sv_opts_no_value": "אין בה {g}", "sv_opts_left": "**{c} לא נלקח בחשבון**: כל בחירה נמדדה היכן שכתוב לידה.",
        "sv_assume_h": "אם נבחרת הנחה אחרת", "sv_details_h": "הפרטים",
        "sv_study_score": "{t} - הציון, לפי משקל (כל פלט מהערך הטוב שלו ועד הגרוע): {list}.",
        "sv_goal_min": "{c} הכי קטן", "sv_goal_max": "{c} הכי גדול", "sv_params_file": "הפרמטרים של הריצה", "sv_results_file": "התוצאות של הריצה", "sv_results_dir": "תיקיית התוצאות של הסבב", "sv_param_pairs": "כל קלט וערכו", "sv_run_number": "מספר הריצה", "sv_param_count": "מספר הקלטים",
        "sv_strategy": {"pool": "סבבים מהערכים שהוקלדו", "left": "כל מה שנשאר מהערכים שהוקלדו", "near": "קרוב לטוב ביותר", "genetic": "התפתחות מהטוב ביותר", "external": "נבחר על ידי תוכנית שלכם", "manual": "נבחר ביד"},
        "sv_study_run": "כל ריצה: `{cmd}` · {how}", "sv_study_fails": "{n} חורגים מגבול, לרוב: {list}.", "sv_study_failed": "נכשלו", "sv_study_scenario": "תרחיש", "sv_study_assumed": "הנחה", "sv_study_judged": "{v} (נשפט לפי {at})", "sv_study_values": "הערכים להרצה",
        "sv_study_answer1": "התשובה", "sv_study_holds1": "{n} מתוך {of} צירופים בתוך כל הגבולות.", "sv_study_score_col": "ציון (עד 1)",
        "sv_dir": {"min": "נמוך", "max": "גבוה"},
        "sv_study_mc_better": "מונטה קרלו ({n} דגימות מזווגות, ה-{stat} של הדגימות בכל תרחיש): הטוב ביותר עדיף על השני "
                              "בביטחון של 95 % (הפרש {lo} .. {hi}).",
        "sv_study_mc_cannot": "מונטה קרלו ({n} דגימות מזווגות, ה-{stat} של הדגימות בכל תרחיש): אי אפשר להבחין בין הטוב ביותר "
                              "לשני (הפרש {lo} .. {hi}) - נדרשות דגימות נוספות.",
        "sv_study_mc_few": "מונטה קרלו: מעט מדי דגימות כדי להשוות את הטוב ביותר לשני ({n} משותפות) - הריצו דגימות נוספות.",
        "sv_worst_margin": "הגרוע (מרווח)",
        "none_msg": "אין בקבצים הפתוחים זרם בתים עם הודעות חוזרות (סיגנל של מספרים שלמים 0..255 בית אחר בית, או עמודות byte_0..byte_N הודעה בשורה).",
        "msg_intro": "**{name}**{file} - **{cnt}** ב-{d} ש' ({bytes}); כותרת **{h}**; {cs}.",
        "msg_cs": "checksum {s}", "msg_nocs": "לא נמצא checksum",
        "msg_lost": " {o} מחוץ להודעות.",
        "msg_n_msgs": ["הודעה אחת", "{n} הודעות"], "msg_n_types": ["סוג אחד", "{n} סוגים"], "msg_n_streams": ["זרם אחד", "{n} זרמים"],
        "msg_n_bytes": ["בית אחד", "{n} בתים"], "msg_n_errs": ["שגיאת checksum אחת", "{n} שגיאות checksum"], "msg_n_gaps": ["פער אחד", "{n} פערים"],
        "msg_n_good": ["אחת תקינה", "{n} תקינות"], "msg_n_bad": ["אחת עם checksum שגוי", "{n} עם checksum שגוי"], "msg_n_broken": ["אחת שבורה", "{n} שבורות"],
        "msg_n_brokenf": ["הודעה שבורה אחת", "{n} הודעות שבורות"], "msg_tot_lg": [" של {{lg}} ש'", ", הארוך ביותר {{lg}} ש'"],
        "msg_cnt_all": ["הודעה אחת, תקינה", "{n} הודעות, כולן תקינות"], "msg_cnt_found": "נמצאו {msgs}: {parts}",
        "msg_struct_same": "**הפקטה** - כמו ב-{name}.",
        "msg_head": ["סוג", "כמות", "חלק", "אורך (בתים)", "קצב (Hz)", "מחזור (ש')", "ריצוד (ms)", "משך (ms): חציון / הארוך", "המרווח הארוך ביותר (ש')", "ראשונה (ש')", "אחרונה (ש')", "שגיאות checksum"],
        "msg_order": "**הסדר** חוזר כל {p} הודעות: {seq} ({f} מההודעות לפיו).",
        "msg_trans": "**המעברים הנפוצים:** {list}.",
        "msg_gaps": "**אין הודעות במשך:** {list}.", "msg_gap": "{dt} ש' מ-{a} ש'",
        "msg_rate": "הודעות בשנייה, לפי סוג", "msg_rate_cap": "נספר בחלונות של שנייה - נפילה של הקשר יורדת לאפס.",
        "msg_tot": "**בסך הכול: {msgs}**, {types}, {streams}, {bytes} - {un} אינם באף הודעה ({unp}); {errs}; {gaps}{lg}.",
        "msg_tot_head": ["זרם", "הודעות", "סוגים", "בתים", "לא בהודעה", "שגיאות checksum", "פערים", "הפער הארוך (ש')", "הודעות לשנייה"], "msg_tot_all": "הכול",
        "msg_h_int": "כמה זמן בין שתי הודעות מאותו סוג (מ\"ש)", "msg_h_int_cap": "כל מרווח נספר: גבעה אחת היא קצב אחד; שתיים הן פרצים או שני קצבים; גבעה קטנה בכפולה של המחזור היא הודעות שאבדו.",
        "msg_h_lat": "כמה זמן בקשה חיכתה לתשובה (מ\"ש)", "msg_h_lat_cap": "כל בקשה שנענתה: הגבעה היא התשובה הרגילה; זנב לימין הוא האיטיות.",
        "msg_h_dur": "כמה זמן הודעה נמשכה על הקו, מהבית הראשון לאחרון (מ\"ש)", "msg_h_dur_cap": "כל הודעה שהבתים שלה נושאים זמן משלהם: האורך שלה חלקי מהירות הקו, ועוד כל הפסקה בתוכה.",
        "msg_int": "המרווח בין הודעות מאותו סוג (ש')", "msg_int_cap": "המחזור של כל סוג לאורך הזמן: ריצוד, הודעות חסרות ונפילות בולטים.",
        "msg_err": "שגיאות checksum (ספירה מצטברת)",
        "msg_hl_err": "{name}: {errs}, מתוך {msgs}", "msg_hl_gap": "{name}: אין הודעות במשך {dt} ש' מ-{a} ש'",
        "msg_hl_resync": "{name}: {broken} - סונכרן מחדש", "msg_hl": "{name}: {msgs}, {types}, כותרת {h}",
        "msg_struct": "**הפקטה** - ממה בנויה כל הודעה בזרם הזה:",
        "msg_text": "**משפטי טקסט** - כל אחד מתחיל ב-`{s}` ונגמר בסוף שורתו; המילה הראשונה בו היא סוגו (מבנה הערכים שבו: בחלונית ההודעות).",
        "msg_struct_head": ["חלק", "בתים (מ-0)", "מה"],
        "msg_f": {"header": "כותרת", "length": "אורך", "type": "סוג ההודעה", "payload": "תוכן", "checksum": "checksum"},
        "msg_w": {"header": "קבועה {h}", "length": "אורך ההודעה: ההודעה = הבית הזה + {a}", "length2": "אורך ההודעה ({n} בתים, {o} קודם): ההודעה = הוא + {a}", "type": "{n} סוגים: {list}",
                  "type_len": "{n} סוגים: {list} - לכל סוג אורך משלו", "payload": "{list}",
                  "checksum": "{s} על הבתים מ-{a} ועד לפניו", "none": "לא נמצא checksum", "fixed": "כל הודעה {bytes}",
                  "stuffed": "{kind}: התווים המפרידים שלו תוחמים את ההודעות, ותווי הבריחה בוטלו לפני הקריאה"},
        "msg_last": ["הבית האחרון", "2 הבתים האחרונים", "3 הבתים האחרונים", "4 הבתים האחרונים"], "msg_per": "{t}: {bytes}",
        "msg_seq_plot": "סוג ההודעה לפי הסדר - {s} השניות הראשונות", "msg_seq_cap": "כל הודעה מדרגה: איזה סוג בא אחרי איזה.",
        "msg_link": "**{a} ↔ {b} - בקשות ותשובות** (תשובה היא ההודעה בכיוון השני בתוך {to} ש'):",
        "msg_link_head": ["בקשה", "תשובה", "הותאמו לפי", "בקשות", "נענו", "לא נענו", "שליחות חוזרות", "השהיה ממוצעת (ms)", "95 % (ms)", "מרבית (ms)", "בזמן (ש')", "תשובות בלי בקשה"],
        "msg_by_id": "בית {j} חוזר בתשובה", "msg_by_next": "התשובה הבאה",
        "msg_link_none": "**{a} ↔ {b}:** אף הודעה לא עונה לאחרת - זרימה בשני הכיוונים.",
        "msg_anom": "**חריגות** - מה ששובר את תבניות הערוץ, נספר על כל הודעה:",
        "msg_anom_files": "**חריגות - אותו ערוץ ב-{n} קבצים** (כל תא מול הקובץ הראשון, {f}):",
        "msg_anom_head": ["קובץ", "ערוץ", "הכול", "של הקו", "כנראה של ההסנפה", "בלי השפעה שנראתה"],
        "msg_anom_cause": "*של הקו*: הקו עצמו מראה אותה (בקשה שנשלחה שוב, אין תשובה עד שלחיצת היד חזרה, המונה של ההתקן נעצר, תשובה מאוחרת). *כנראה של ההסנפה*: הקו מראה שהבתים היו תקינים - תקלה של הסניפר (בקשה עם checksum שגוי שנענתה בכל זאת, בקשה שחסרה בהקלטה והתשובה שלה קיימת, המונה של ההתקן ממשיך לרוץ דרך השקט). *בלי השפעה שנראתה*: הקו המשיך כאילו לא קרה כלום.",
        "msg_anom_k": {"checksum": "checksum שגוי", "broken": "הודעה שבורה", "length": "אורך חריג", "unknown": "סוג לא מוכר",
                       "counter": "דילוג במונה", "gap": "שקט", "unanswered": "ללא תשובה", "retry": "נשלח שוב", "late": "תשובה מאוחרת",
                       "reconnect": "התחברות מחדש", "handshake": "לחיצת יד שונה"},
        "msg_cmp": "**מה שונה בין הקבצים:**",
        "msg_cmp_out": "**{file}** בולט: {n} × {kind} (שאר הקבצים: {o})",
        "msg_cmp_header": "**{file}** {dir}: כותרת {v} (שאר הקבצים: {o})",
        "msg_cmp_checksum": "**{file}** {dir}: checksum {v} (שאר הקבצים: {o})",
        "msg_cmp_framing": "**{file}** {dir}: מבנה {v} (שאר הקבצים: {o})",
        "msg_cmp_type": "**{file}** {dir}: סוג הודעה {t} רק כאן ({n} ×)",
        "msg_cmp_notype": "**{file}** {dir}: אין {t} (בשאר הקבצים יש)",
        "msg_cmp_rate": "**{file}** {dir} {t}: {v} Hz (שאר הקבצים: {o} Hz)",
        "msg_cmp_latency": "**{file}** {dir} {t} → {r}: נענה בממוצע תוך {v} ms (שאר הקבצים: {o} ms)",
        "msg_anom_none": "**חריגות:** אין - אף checksum לא נכשל, אף הודעה לא נשברה, כל בקשה נענתה.",
        "msg_unans": "**לא נענו** ({req}): {n} - בזמנים {list} ש'.", "msg_retry": "**נשלחו שוב** ({req}) לפני תשובה: בזמנים {list} ש'.",
        "msg_hs": "**לחיצת היד** בזמן {t} ש': {seq}.", "msg_hs_again": "**שוב** בזמן {t} ש' - התחברות מחדש: {seq}.",
        "msg_lat": "השהיית התשובה (ש')", "msg_lat_cap": "כל בקשה שנענתה בזמן שלה; החורים הם הבקשות שלא נענו.",
        "msg_hl_unans": "{a} ↔ {b}: {n} מתוך {m} {req} לא נענו", "msg_hl_reconnect": "{a} ↔ {b}: לחיצת היד שוב בזמן {t} ש' (התחברות מחדש)",
        "msg_hl_retry": "{a} ↔ {b}: {req} נשלחה שוב {n} פעמים", "msg_hl_lat": "{a} ↔ {b}: {req} נענתה בממוצע תוך {mean} ms, לכל היותר {max} ms (בזמן {t} ש')",
        "ov_streams": "זרמי בתים (מפוענחים ב-[[messages]], הבתים שלהם אינם מדידות): {list}.",
        "toc": "תוכן העניינים", "toc_none": "אין עדיין כותרות (## כותרת).",
        "ans_fail1": "**התשובה:** בעיה אחת לבדיקה - {top}{warn}.",
        "ans_fail": "**התשובה:** {n} בעיות לבדיקה - הגדולה שבהן: {top}{warn}.",
        "ans_warn_tail1": "; ועוד אזהרה אחת", "ans_warn_tail": "; ועוד {n} אזהרות",
        "ans_warn1": "**התשובה:** שום דבר לא בולט. נקודה אחת שכדאי להכיר: {top}.",
        "ans_warn": "**התשובה:** שום דבר לא בולט. {n} נקודות שכדאי להכיר, הגדולה שבהן: {top}.",
        "ans_ok": "**התשובה:** לא נמצא דבר חריג - אין בעיה ואין אזהרה במה שהחלקים שלהלן בדקו.",
        "ans_found": "**התשובה:** {top}.", "ans_found_too": "**מה בולט בהקלטה:** {top}.", "ans_found_rest": "ועוד: {list}.",
        "ans_glance": "**במבט אחד:**",
        "facts": {"lag": "הניסוי אחרי הייחוס", "files": "קבצים", "dur": "משך", "trav": "מרחק שעבר", "far": "הכי רחוק מההתחלה", "high": "הגובה המרבי מעל ההתחלה",
                  "speed": "המהירות הרבה ביותר", "mode": "רוב הזמן", "req": "דרישות שעמדו", "pairs": "זוגות פקודה / מדידה",
                  "runs": "ריצות", "sets": "צירופים", "scen": "תרחישים", "best": "הצירוף הטוב ביותר"},
        "ans_lead": "**התשובה:** {lead}{rest}.", "ans_lead_rest1": "; נקודה אחת לבדיקה - {top}",
        "ans_lead_rest": "; {n} נקודות לבדיקה - הגדולה שבהן: {top}",
        "sum_none": "אין מה להדגיש: החלקים האוטומטיים של הדוח לא מצאו דבר חריג.",
        "sum_intro": "**על מה להסתכל** - הדברים החשובים ביותר שהחלקים שלהלן מצאו:",
        "sum_more": "ועוד {n} - להצגה",
        "sum_go": "פרטים",
        "rn_need": "החלק הזה משווה ריצות: פתחו שתי הקלטות או יותר.",
        "rn_usage": "[[runs]] משווה את הריצות; [[runs max Speed]] או [[runs max Speed > 30]] שואל למה תוצאה שונה בחלק מהן.",
        "rn_ops": "התוצאה היא אחת מ: {ops} - ואחריה שם הסיגנל.",
        "rn_no_signal": "באף אחת מהריצות הפתוחות אין סיגנל בשם \"{s}\".",
        "rn_run": "ריצה", "rn_duration": "אורך ההקלטה [s]", "rn_param": "פרמטר {n}", "rn_name_param": "{n} (שם הקובץ)",
        "rn_stat": {"mean": "ממוצע", "max": "מקסימום", "min": "מינימום", "std": "פיזור (std)", "final": "ערך סופי", "rms": "rms", "range": "טווח", "first": "ערך ראשון",
                    "argmax": "זמן המקסימום", "argmin": "זמן המינימום", "overshoot": "חריגה מעבר לערך האחרון [%]", "settle": "זמן התייצבות לערך האחרון ±2% [s]"},
        "rn_intro": "{n} ריצות, {m} סיגנלים מספריים. בטבלה הסיגנלים שהממוצע שלהם שונה ביותר בין הריצות.",
        "rn_more_runs": "עוד {n} ריצות אינן מפורטות.",
        "rn_same": "אין סיגנל שהממוצע שלו שונה בין הריצות ביותר מ-1 % מהטווח שלו.",
        "rn_far": "{run} חריגה משאר הריצות ב: {list}.",
        "rn_mark_odd": "● שונה",
        "rn_why_none": "אין סיגנל שמייחד את הריצות האלה: המקסימום, הממוצע או הערך הסופי של אף סיגנל אינם מתחלקים לשתי קבוצות ריצות ברורות (רווח גדול לפחות פי שלושה מכל רווח אחר, לפחות 5% מטווח הסיגנל ולפחות פי שניים מהסטייה הרגילה שלו).",
        "rn_why_few": "עם {n} ריצות כל מספר מחלק אותן במקרה: צריך חמש ריצות לפחות כדי למצוא לבד מה מייחד חלק מהן.",
        "rn_why_picked": "המספר שמחלק את הריצות בצורה הברורה ביותר הוא **{what}**.",
        "rn_cap_result": "{what}: הריצות השונות בכתום, האחרות בכחול.",
        "rn_cap_apart": "הריצות השונות בכתום, האחרות בכחול.",
        "why_unit": {"runs": "ריצות", "rows": "שורות"},
        "why_few": "{what}: רק ל-{n} {u} יש ערך - צריך שלוש לפחות כדי להבדיל ביניהן.",
        "why_by_rule": "השונות הן אלה שבהן {what} {rule}.",
        "why_by_gap": "{what} מתחלק לשתי קבוצות: הקבוצה ה{side} חריגה (הגבול ב-{thr}).",
        "why_side": {"high": "גבוהה", "low": "נמוכה"},
        "why_groups": "אלה {no} מתוך {n} ה{u} ({o}) מול {nr} האחרות ({r}).",
        "why_which": "הן: {list}.",
        "why_rule_none": "{what} {rule} מתקיים בכל {n} ה{u} או באף אחת מהן (הערך בין {lo} ל-{hi}), ולכן אין שתי קבוצות להבדיל ביניהן.",
        "why_smooth": "{what} נע בין {lo} ל-{hi} ב-{n} {u}, בלי קבוצה חריגה ברורה (אין רווח בערכים שגדול לפחות פי שניים מכל רווח אחר).",
        "why_follows": "עם מה {what} עולה ויורד:",
        "why_follows_head": ["מה", "מתאם דירוגים", "כיוון", "הטווח שלו", "כמה"],
        "why_dir": {"up": "גבוה יותר כש-{what} גבוה", "down": "נמוך יותר כש-{what} גבוה"},
        "why_follows_note": "מתאם דירוגים (Spearman): ‎+1 או ‎-1 כשסדר הריצות זהה (או הפוך). הוא מראה מה הולך יחד, לא מה גורם למה.",
        "why_follows_none": "שום דבר שהוקלט אינו עולה או יורד בבירור עם {what} (אין מתאם דירוגים של 0.5 ומעלה).",
        "why_hl_follows": "{what} הולך יחד עם {c} (מתאם דירוגים {r}).",
        "why_nothing": "אף אחד מ-{n} המספרים שנבדקו אינו מפריד את ה{u} השונות מהשאר, או נוטה בבירור לצד אחד.",
        "why_hl_nothing": "{what} שונה ב-{no} מתוך {n} {u}, ושום דבר שהוקלט אינו מייחד אותן.",
        "why_found": "מה מפריד את ה{u} השונות מכל האחרות (\"כולן מעל\" / \"כולן מתחת\": הטווחים אינם חופפים), הברור ביותר ראשון - ואחריו מה שרק נוטה לצד אחד:",
        "why_found_lean": "אין מספר שמפריד לגמרי את ה{u} השונות; אלה נוטים בבירור לצד אחד:",
        "why_head": {"runs": ["מה", "הריצות השונות", "שאר הריצות", "איך"], "rows": ["עמודה", "השורות השונות", "שאר השורות", "איך"]},
        "why_k_apart": {"above": "כולן מעל", "below": "כולן מתחת"},
        "why_k_lean": {"above": "לרוב מעל ({d} פיזורים)", "below": "לרוב מתחת ({d} פיזורים)"},
        "why_k_values": "ערכים אחרים",
        "why_k_shared": "ערך אחד (יש אותו ל-{pct} % מהאחרות)",
        "why_found_shared": "אין מספר שמפריד לגמרי את ה{u} השונות, אבל לכולן ערך אחד משותף באלה (ואחריהם מה שרק נוטה לצד אחד):",
        "why_together": "יחד: לכל אחת מה{u} השונות יש {list} - ורק ל-{k} מתוך {nr} האחרות יש את כולם יחד.",
        "why_hl_shared": "לכולן {c} = {v} (כך גם ב-{pct} % מהאחרות)",
        "why_hl_together": "לכולן {list} (כך רק ב-{k} מתוך {nr} האחרות)",
        "why_tiny": "פחות מ-0.1",
        "why_chance": "עם {no} מול {nr} {u}, מספר חסר משמעות מפריד ביניהן במקרה ב-{pct} % מהמקרים (נבדקו {n} מספרים). זה מראה מה הולך יחד עם ההבדל, לא את הסיבה.",
        "why_chance_high": "זהירות: עם {no} מול {nr} {u}, מספר חסר משמעות מפריד ביניהן במקרה ב-{pct} % מהמקרים, ונבדקו {n} מספרים - סביר שחלק מאלה מקריים. ריצות נוספות יכריעו.",
        "why_hl": "{what} שונה ב-{no} מתוך {n} {u}{runs}: {said}.",
        "why_hl_side": {"above": "רק בהן {c} הוא {o} (באחרות: {r})", "below": "רק בהן {c} הוא {o} (באחרות: {r})"},
        "why_hl_values": "רק בהן {c} = {v}",
        "why_hl_lean": "{what} שונה ב-{no} מתוך {n} {u}; שום דבר אינו מפריד אותן לגמרי, {c} נוטה הכי הרבה.",
        "why_no_column": "בטבלה אין עמודה \"{c}\" (העמודות: {known}).",
        "why_not_number": "בעמודה \"{c}\" אין מספרים.",
        "sweep_why_usage": "[[sweep why COLUMN]] או [[sweep why COLUMN > 3]]: כתבו את שם עמודת התוצאה.",
        "hp_finding": "ממצא", "hp_when": "בזמן (ש')", "hp_said": "**{f}** - הבדיקות האוטומטיות (של חלונית *הבדיקות*): {v}", "hp_none": "אין קובץ פתוח.", "hp_run": "ריצה",
        "hp_runs": "**ב-{k} מתוך {n} ריצות** יש משהו מחוץ לגבולות של האפליקציה עצמה ({c} ממצאים); באחרות אין חריגה.",
        "hp_runs_none": "אין חריגה מהגבולות של האפליקציה עצמה ב-{n} הריצות ({c} בדיקות נבדקו).",
        "str_usage": "כתבו את התנאי, ואחרי נקודה-פסיק את הסיגנלים לציור: [[stretches {Speed} > 12; MotorTemp]].",
        "str_bad": "לא ניתן לקרוא את התנאי {c}: {e}",
        "str_missing": "ב-{f} אין {list}: לא ניתן לבדוק בו את התנאי.",
        "str_none": "ב-{f}, {c} לא התקיים אף פעם.",
        "n_str": ["קטע אחד", "{n} קטעים"],
        "str_intro": "ב-**{f}**, {c} התקיים ב{n}, {total} ש' בסך הכול; הארוך ביותר {l} ש' (מ-{t} ש').",
        "str_hl": "{f}: {c} - {n} קטעים, הארוך ביותר {l} ש' ב-{t} ש'",
        "str_start": "התחלה [s]", "str_len": "אורך [s]", "str_mean": "ממוצע {s}",
        "str_more": "ועוד {n} קטעים (top N מציג יותר).",
        "str_plot": "{s} בכל קטע של {c}", "str_mean_line": "ממוצע", "str_band": "ממוצע ± סטיית תקן",
        "str_cap": "כל אחד מ-{n} הקטעים מתחילתו (0 ש'), על כל הדגימות שלו; הארוך ביותר {l} ש'.",
        "hp_aside": "{n} ממצאים הוצאו כלא-בעיה (קובץ השמות): {list}.",
        "hp_aside1": "ממצא אחד הוצא כלא-בעיה (קובץ השמות): {list}.",
        "st": {"ans": {"one": "ראשון: {name}. הוא יצא מהרעש של עצמו {at}", "one_digits": "ראשון: {name}. הוא נפרד {at}", "at": "ב־{t} שנ׳", "start": "כבר מהדגימה הראשונה",
                       "by_noise": ", עד פי {x} ממנו", "by_digits": ", עד פי {x} מהספרה האחרונה שנכתבה (בריצות האלה אין רעש)",
                       "tie": "ראשונים, יחד: {names}, {at}. הם קרובים מדי בזמן, ואי אפשר לדעת מי מהם היה לפני האחרים.",
                       "may": "על {name} ידוע רק שזה היה {at}: אולי קודם.",
                       "farthest": "הכי רחוק: {name}, {by}.", "size_noise": "פי {x} מהרעש שלו", "size_digits": "פי {x} מהספרה האחרונה שנכתבה",
                       "stayed": "מתוכם נשארו רחוקים רוב הזמן אחר כך רק: {names}.", "copy": "הריצות הן העתק זו של זו עד ש־{names} נפרד {at}.",
                       "then": "אחריו בזמן: {list}.", "later": "{names} ({dt} שנ׳ אחר כך)", "later_about": "{names} (בערך {dt} שנ׳ אחר כך)",
                       "none": "אף סיגנל לא יצא מהרעש של עצמו.", "already": "שום דבר חדש לא נפרד: {n} סיגנלים היו שונים כבר בהתחלה.",
                       "already1": "שום דבר חדש לא נפרד: סיגנל אחד היה שונה כבר בהתחלה.",
                       "walks": "אין אירוע: {names} מתרחקים זה מזה כמו שני סכומים של רעש.",
                       "left_few": "ל־{n} סיגנלים יש מעט מדי דגימות כדי לדעת מה הרעש שלהם.", "left_few1": "לסיגנל אחד יש מעט מדי דגימות כדי לדעת מה הרעש שלו.",
                       "left_unrelated": "ל־{n} סיגנלים אין מהלך משותף בשתי הריצות: אפשר להשוות רק את הרמה והפיזור שלהם.",
                       "left_unrelated1": "לסיגנל אחד אין מהלך משותף בשתי הריצות: אפשר להשוות רק את הרמה והפיזור שלו.",
                       "left_wanders": "ב־{n} סיגנלים אי אפשר להבחין בין רעש איטי להבדל איטי.",
                       "left_wanders1": "בסיגנל אחד אי אפשר להבחין בין רעש איטי להבדל איטי."},
               "cell": {"times": "פי {x} מהרעש שלו", "usual": "{x}, כמו שאר הריצות", "different": "שונה", "different_digits": "מעבר לספרות שנכתבו",
                        "different_constant": "קבוע אחר", "different_brief": "דגימה או שתיים", "same": "בתוך הרעש שלו",
                        "same_digits": "זהה", "same_step": "מדרגה אחת, מדי פעם", "same_level": "רק רעש, באותה רמה", "same_constant": "זהה", "unknown": "אי אפשר לדעת",
                        "unknown_missing": "אי אפשר לדעת: ב-{p}% מהזמן אין נתונים", "delay": "{t} שנ' מאוחר יותר (± {u})", "delay_early": "{t} שנ' מוקדם יותר (± {u})", "delay_same": ", ומלבד זה זהה", "delay_left": "; אחרי יישור בזמן: {x}",
                        "unknown_short": "אי אפשר לדעת: מעט מדי דגימות", "unknown_unrelated": "אי אפשר לדעת: אין מהלך משותף",
                        "unknown_wanders": "אי אפשר לדעת: רעש איטי או הבדל איטי", "unknown_clock": "שעון", "unknown_nodata": "אין דגימות משותפות"},
               "more": " ועוד {n}", "between": "בין {a} ל-{b} ש'", "at": "{t} ש'", "above": "A מעל B", "below": "B מעל A",
               "parted": "{sig} נפרד{first} ({dir})", "parted_tie": "{sig} נפרדו{first}, יחד (אי אפשר לקבוע את הסדר ביניהם)",
               "first": " ראשון", "first_tie": " ראשונים", "artefact": " - {names}: תוצר של הזוויות", "then": "; אחר כך {list}", "then_one": "{sig} ({t} ש')",
               "out_share": ", {pct} % מעבר לטווח של {ref}",
               "outside": "{sig} יצא מכל מה ש-{ref} עשה: {value} ({ref} נשאר בתוך {lo} .. {hi}); לכל היותר {extreme}{share}{back}{after}",
               "back": ", חזר פנימה ב-{t} ש'",
               "limit": "{sig} נח על הגבול ה{side} שלו {value} רק ב-{run} ({until}){after}", "side": {"upper": "עליון", "lower": "תחתון"},
               "until": "עד {t} ש'", "to_end": "עד הסוף",
               "singular": "{r}, {p}, {y}: הזוויות סינגולריות כאן ב-{run} ({p} {value} מעלות, בטווח {margin} מ-90) - {r} ו-{y} אינן מוגדרות; ההפרשים שלהן מכאן והלאה הם תוצר{arts}",
               "art": "{names} {verb} ב-{t} ש'", "arts": " ({list}: התוצר הזה)", "art_jumped": "קפצו", "art_parted": "נפרדו", "art_jumped1": "קפץ", "art_parted1": "נפרד",
               "outside_n": "{sig} יצאו מכל מה ש-{ref} עשה: {value} ({ref} נשאר בתוך {lo} .. {hi}); לכל היותר {extreme}{share}{back}{after}",
               "limit_n": "{sig} נחים על הגבול ה{side} שלהם {value} רק ב-{run} ({until}){after}",
               "nodata": "{sig}: {what} ב-{run} מכאן, בעוד של-{oth} יש", "nan": "לא מספר", "nosamples": "אין עוד דגימות",
               "gap": "{sig}: אין דגימות ב-{run} מ-{t0} עד {t1} ש' - שם לא הושווה",
               "gaps": "{sig}: אין דגימות ב-{run} {n} פעמים - הארוך מ-{t0} עד {t1} ש'; שם לא הושווה",
               "ends": "{run} מסתיימת כאן, {by} ש' לפני {oth}",
               "state": "{sig} {is_} {val} ב-{run} מכאן, כשב-{o} {oval}{first}", "is1": "הוא", "isn": "הם",
               "state_first": " - ההיפרדות הראשונה", "switch": " ({o} עובר לזה ב-{t} ש', {lag} ש' {when})", "later": "אחר כך", "earlier": "לפני כן",
               "never": " ({o} לא מקבל את הערך הזה אז)", "again": "; שוב אותו דבר מ-{t} ש'",
               "step_both": "{sig} {steps} ל-{val} ב-{run}, כש-{o} {steps} ל-{oval}{first}",
               "step_one": "{sig} {steps} מ-{was} ל-{val} ב-{run}, כש-{o} נשאר ב-{oval}{first}",
               "steps1": "עובר", "stepsn": "עוברים",
               "step_switch": " ({o} עובר לזה ב-{t} ש', {lag} ש' {when})", "step_never": " ({o} לא מגיע אליו אז)",
               "sched": "; הוא מתחלף כש-{name} חוצה את {levels} בשתי הריצות",
               "relation": "{a} כבר לא עוקב אחרי {b} ב-{run}: {a} - {b} = {value}, כש-{ref} שמר אותו בתוך {lo} .. {hi}{also}{after}",
               "relation_eq": "{a} כבר לא עוקב אחרי {b} ב-{run}: {a} - {b} = {value}, כש-{ref} שמר אותם שווים{also}{after}",
               "also": " (גם {list}{more})", "also_more": " ועוד",
               "jump": "{sig} קופץ רק ב-{run}: \u2066{frm} → {to}\u2069 בדגימה אחת (הצעד הגדול ביותר של {ref}: {step}){more}{after}", "with_it": " ({names} איתו)",
               "runaway": "{sig}: A - B בורח, מוכפל כל {d} ש' ({run} מתרחק){after}",
               "cascade": "{n} מתוך {of} סיגנלים שעוד לא נפרדו נפרדים בתוך {w} ש': המפל - מה שנפרד אחריו הוא תוצאה",
               "drift": "{sig}: A ו-B מתרחקות זו מזו כמו שני סכומים של רעש בלתי תלוי - ההפרש גדל כמו הילוך מקרי, בלי אירוע",
               "copy": "{sig}: A ו-B הן העתקים זו של זו עד כאן - מכאן לכל אחת ערכים משלה",
               "copy_n": "{n} סיגנלים ({sig}): A ו-B הן העתקים זו של זו עד כאן - מכאן לכל אחת ערכים משלה",
               "unknown": "{sig}: {kind}",
               "after": "; {dt} ש' אחרי ש-{names} {what}",
               "after_what": {"parted": "נפרד", "outside": "יצא מהטווח של {ref}", "state": "התחלף", "limit": "נח על הגבול שלו",
                              "runaway": "ברח", "relation": "הפסיק לעקוב", "jump": "קפץ", "singular": "נעשה סינגולרי", "nodata": "איבד את הנתונים שלו",
                              "drift": "התרחק", "copy": "הפסיק להיות העתק"},
               "after_what_n": {"parted": "נפרדו", "outside": "יצאו מהטווח של {ref}", "state": "התחלפו", "limit": "נחו על הגבול שלהם",
                                "runaway": "ברחו", "relation": "הפסיקו לעקוב", "jump": "קפצו", "singular": "נעשו סינגולריים", "nodata": "איבדו את הנתונים שלהם",
                                "drift": "התרחקו", "copy": "הפסיקו להיות העתקים"},
               "shift": "{late} זהה ל-{early}, {s} ש' מאוחר יותר ({n} סיגנלים מסכימים)", "shift1": "{late} זהה ל-{early}, {s} ש' מאוחר יותר (סיגנל אחד מסכים)",
               "shift_part": "{sig}: זהים ב-{late} וב-{early}, {s} ש' מאוחר יותר; {rest}",
               "shift_part1": "{sig}: זהה ב-{late} וב-{early}, {s} ש' מאוחר יותר; {rest}",
               "shift_rest": "{n} הסיגנלים האחרים אינם מוזזים", "shift_rest1": "הסיגנל האחר אינו מוזז",
               "shift_all": ": כשמיישרים כך אף סיגנל לא נפרד",
               "shift_some": ": כשמיישרים כך {k} מתוך {m} סיגנלים עדיין נפרדים - הראשון אז הוא {name} ({at})",
               "shift_some1": ": כשמיישרים כך סיגנל אחד מתוך {m} עדיין נפרד - {name} ({at})",
               "shift_drift": "; ההזזה גדלה מ-{a} ש' ל-{b} ש' לאורך הריצה ({t0} ש' עד {t1} ש'): שעונים בקצב שונה?",
               "shift_checked": " (נבחנו שוב: {n} הראשונים שנפרדו)",
               "shift_row": "זמן: {late} מאוחרת ב-{s} ש' מ-{early}", "shift_row_part": "זמן: {sig} מאוחרים ב-{s} ש' ב-{late}",
               "shift_row_part1": "זמן: {sig} מאוחר ב-{s} ש' ב-{late}",
               "shift_row_drift": ", וההפרש גדל מ-{a} ש' ל-{b} ש'",
               "shift_all_note": "כפי שמיושרות עכשיו, כל התפצלות למטה היא ההזזה.",
               "shift_before": "כפי שנרשמו, לפני יישור לפי {s} ש' - ההתפצלויות של ההזזה:",
               "look_label": "שווה להסתכל גם על זה",
               "look_event": "הדבר הראשון ש-{run} עשה ש-{ref} אף פעם לא עשה: {what} ({at})", "look_of": "{kind} - {names}",
               "kinds": {"parted": "נפרד", "outside": "יצא מהטווח של הייחוס", "relation": "שני סיגנלים הפסיקו לעקוב זה אחרי זה",
                         "jump": "קפיצה", "limit": "נח על גבול", "state": "החלפה", "runaway": "בריחה", "nodata": "איבד את הנתונים שלו",
                         "ends": "הסתיימה מוקדם", "singular": "מצב סינגולרי", "cascade": "המפל", "shift": "הזזה בזמן",
                         "drift": "התרחקות של סכומי רעש", "copy": "העתקים עד כאן"}},
        "pa_story": "**מה קרה, לפי הסדר** ({ref} היא הייחוס; התיאור המקוצר: {n} מתוך {m} שורות{hint}):",
        "pa_story_full": "**מה קרה, לפי הסדר** ({ref} היא הייחוס; כל שורות התיאור, {m}):",
        "pa_story_head": ["#", "מתי", "מה קרה"], "pa_story_left": "עוד {n} היפרדויות אחרי המפל - כולן בדירוג למטה.",
        "pa_note": "הערה", "pa_notes": {"attitudeAngle": "השוואת הכיוונים במרחב של שתי הריצות", "artefact": "תוצר של הזוויות",
                                        "afterCascade": "אחרי המפל - תוצאה",
                                        "drift": "שני סכומים של רעש שמתרחקים - בלי אירוע",
                                        "copy": "A ו-B העתקים זו של זו עד כאן",
                                        "fromStart": "שונות מהדגימה הראשונה"},
        "pa_short": "שונה בדגימות בודדות - קצר מכדי להיחשב התפצלות: {list}.",
        "pa_short_head": "{n} סיגנלים שונים בדגימות בודדות - ראו למטה.", "pa_short_head1": "סיגנל אחד שונה בדגימות בודדות - ראו למטה.",
        "pa_short_one": "{name} ({n} פעמים, לראשונה ב-{t} ש')", "pa_short_once": "{name} (פעם אחת, ב-{t} ש')",
        "pa_only_noise": "**רק רעש בשתי הריצות - הושוו רק הרמה והפיזור** ({n}): {list}.",
        "pa_unrelated": "**ל-A ול-B אין שום שונות משותפת - אפשר להשוות רק את הרמה והפיזור שלהם** ({n}): {list}.",
        "pa_heat_story": "שורות התיאור",
        "pa_need": "החלק הזה משווה שתי ריצות: פתחו שתי הקלטות (או ציינו אותן: [[parted A B]]).",
        "pa_no_rec": "אין הקלטה פתוחה בשם כמו \"{name}\" (פתוחות: {list}). ציינו אותה בשמה או בתג שלה (A, B ...).",
        "pa_same_rec": "ציינו שתי הקלטות שונות: A ו-B שתיהן {name}.",
        "pa_args": "ציינו לכל היותר שתי הקלטות, [[parted A B]] (שם עם רווחים במירכאות), ואחת ל-[[changed FILE]].",
        "pa_span_event": "טווח (from, to) או אירוע, לא שניהם.",
        "pa_bad_align": "align: אחד מ-start, aligned, auto [SIGNAL], state SIGNAL, shift SECONDS.",
        "pa_bad_ignore": "ignore: חלק מהטווח של כל סיגנל, למשל ignore 2% (עד 100%).",
        "pa_bad_reference": "reference: A או B - הריצה התקינה (התיאור מספר מה השנייה עשתה).",
        "pa_bad_story": "story: brief (ברירת המחדל), full (כל שורות התיאור) או off.",
        "pa_intro": "**היכן {a} (A) ו-{b} (B) נפרדו** - {how}{shift}; {rng}: {t0} – {t1} ש' (הזמן של B).",
        "pa_how": {"start": "מיושרות מתחילת כל אחת", "aligned": "מיושרות לפי הזמנים בקבצים",
                   "state": "מיושרות מתחילת {state} ({value})", "auto": "מיושרות לפי התאמת {signal}",
                   "shift": "מיושרות לפי הזזה נתונה"},
        "pa_shift": ", A הוזזה ב-{s} ש'",
        "pa_rng": {"whole": "כל הזמן ששתיהן מכסות", "span": "הטווח", "event": "עד האירוע ב-{e} ש'"},
        "pa_caveat": "סדר של אירועים, אף פעם לא סיבה: היכן שהן נפרדו ומה שקרה מראים איך שינוי התפשט, לא מה גרם לו - ההיפרדות הראשונה והאירוע הראשון הם היכן להסתכל.",
        "pa_inputs": "**מה שונה בקלטים** (הקבועים מכל סיגנל שיש בשתי הריצות):",
        "pa_few": "לשתיים האלה רק {n} שמות סיגנלים משותפים (ב-{ta} יש {a}, ב-{tb} יש {b}): האם אלה ריצות של אותה מערכת? מושווים רק {n} אלה.",
        "pa_few1": "לשתיים האלה רק שם סיגנל אחד משותף (ב-{ta} יש {a}, ב-{tb} יש {b}): האם אלה ריצות של אותה מערכת? מושווה רק הוא.",
        "pa_inputs_head": ["קבוע", "A", "B"], "pa_inputs_none": "אף קבוע אינו שונה בין הריצות.",
        "pa_only": "רק ב-{side}: {n} סיגנלים ({list}).",
        "pa_paired": "הותאמו למרות יחידה או מפריד בשם ({n}): {list}.",
        "pa_units": "לא הושוו, היחידות שלהם שונות: {list}.",
        "pa_stamps": "שונים גם, כמו התאריכים של כל שתי הקלטות: {list}.",
        "pa_ranked": "**נפרדו, המוקדם ראשון** - {n} מתוך {m} סיגנלים שהושוו{tie}:",
        "pa_tie": "; אותו סימון (a, b …) הוא תיקו: אי אפשר לקבוע את הסדר ביניהם",
        "pa_head": ["#", "סיגנל", "נפרד ב- (ש')", "הפרש A − B הגדול ביותר", "היכן שנפרד", "סף (נקבע לפי)", "בא אחרי"],
        "pa_at": "{d} ב-{t} ש'", "pa_up": "A מעל B", "pa_down": "A מתחת ל-B",
        "pa_thr": "{v} ({by})", "pa_by": {"noise": "רעש", "resolution": "דיוק הכתיבה", "sensitivity": "ההגדרה שלכם"},
        "pa_follows_lag": "אותה צורה כמו {name}, בערך {lag} ש' אחריו", "pa_follows_order": "אחרי {name} (הסדר בלבד)",
        "pa_more": "עוד {n} נפרדו, מאוחר יותר: {list}.",
        "pa_none": "שום דבר לא נפרד בטווח: כל סיגנל שהושווה נשאר בתוך הסף שלו.",
        "pa_none_unrelated": "שום דבר שאפשר להשוות לא נפרד; ל-{n} סיגנלים אין שונות משותפת - אי אפשר לשפוט אותם.",
        "pa_none_unrelated1": "שום דבר שאפשר להשוות לא נפרד; לסיגנל אחד אין שונות משותפת - אי אפשר לשפוט אותו.",
        "pa_heat_alt": "היכן נפרדו - מפת חום",
        "pa_heat_cap": "מפת החום: שורה לכל סיגנל בטבלה, באותו סדר; הצבע הוא |A − B| ביחס לסף של הסיגנל (סקאלה לוגריתמית: אפור מתחתיו, חם מ-1 = הסף ומעלה), הגדול ביותר בכל עמודה מכל הדגימות; הקו השחור הוא היכן שנפרד, והקו שחוצה אותו - אי הוודאות; המספרים למעלה הם השורות של \"מה קרה\" (לסיגנל שנעשה כאן, כמו הזווית בין הכיוונים, אין שורה).",
        "pa_heat_axis": "זמן (ש', הזמן של B)", "pa_heat_bar": "|A − B| / סף", "pa_heat_mark": "נפרד (± אי ודאות)",
        "pa_heat_thr": "= הסף", "pa_heat_nodata": "אין דגימות משותפות", "pa_heat_event": "האירוע",
        "pa_already": "**כבר שונים בתחילת הטווח** ({n}): {list}.", "pa_already_one": "{name} (נפרד ב-{t} ש')",
        "pa_same": "**זהים בטווח** ({n}): {list}.", "pa_left": "**הושמטו** ({n}): {list}.",
        "pa_skip": {"constant": "קבוע", "constantDiffers": "קבוע ששונה - ראו בקלטים", "counter": "מונה", "heartbeat": "שעון / דופק"},
        "pa_nodata": "**אין דגימות משותפות בטווח** ({n}): {list}.",
        "pa_hl": "{a} ו-{b}: {said}{inputs}",
        "pa_hl_inputs": "; מה שונה בקלטים: {list}",
        "wc_args": "ציינו הקלטה אחת: [[changed FILE | from T0, to T1]].",
        "wc_need_span": "מה השתנה צריך את הרגע: [[changed FILE | from T0, to T1]] (בשניות, השני אחרי הראשון).",
        "wc_head": "**מה השתנה?** - {a} – {b} ש' · {rec}",
        "wc_summary": "{n} סיגנלים השתנו. הראשון: {first} ב-{abs} ש׳ ({at} ש׳ מתחילת הטווח); הסביר ביותר: {likely}.",
        "wc_summary1": "סיגנל אחד השתנה. הראשון: {first} ב-{abs} ש׳ ({at} ש׳ מתחילת הטווח); הסביר ביותר: {likely}.",
        "wc_base": "כל סיגנל מול איך שהתנהג לפני הרגע ({b0} – {b1} ש', וכל מה שעשה לפני כן).",
        "wc_caveat": "מוקדם יותר הוא חשוד, לא סיבה: מה שזז ראשון הוא היכן לחפש, לא הוכחה למה שגרם לזה.",
        "wc_event": "הסיגנל של הרגע עצמו: {list}.", "wc_at": "{t} ש'",
        "wc_cols": ["סיגנל", "השינוי הראשון (ש' מתחילת הקטע)", "כיוון", "גודל (× הרעש הרגיל שלו)", "סיכוי שזה חשוב (0-100)"],
        "wc_col_in": "ב-{name}", "wc_up": "עלה", "wc_down": "ירד",
        "wc_kind": {"faster": "עולה מהר יותר", "slower": "עולה לאט יותר", "drops_faster": "יורד מהר יותר", "drops_slower": "יורד לאט יותר", "turned": "התהפך", "cycle": "יצא מהתנועה הקבועה שלו",
                    "more": "רועד יותר", "less": "רועד פחות", "frozen": "קפא"},
        "wc_size": {"scatter": "פי {x} מהפיזור הרגיל שלו", "frozen": "עומד {s} ש'", "steps": "בלי רעש לפני כן"},
        "wc_unsure": "**אי אפשר לדעת** ({n}), מעט מדי דגימות לפני הרגע: {list}.",
        "wc_in": {"changed": "השתנה ב-{rel} ש'", "unsure": "אי אפשר לדעת", "same": "בלי שינוי", "nodata": "אין שם נתונים", "missing": "לא בהקלטה הזו"},
        "wc_cmp": "{name}: אותו ניתוח מול הרמה הרגילה שלו, מיושר {how} (הזמן שלו = של זה + {s} ש').",
        "wc_cmp_how": {"start": "מההתחלה", "state": "מתחילת {state}"},
        "wc_cmp_failed": "לא ניתן ליישר את {name} ({why}): העמודה שלו הושמטה.",
        "wc_why": {"nostate": "הוא אף פעם לא נכנס לאותו מצב", "nostart": "אין לו זמן התחלה"},
        "wc_more": "עוד {n} השתנו, מאוחר יותר: {list}.", "wc_none": "שום דבר לא השתנה: כל סיגנל המשיך כמו לפני כן.",
        "wc_noroom": "אין ב-{rec} שום דבר לפני {a} ש' ממנו ללמוד את הרמה הרגילה של כל סיגנל: הזיזו את from מאוחר יותר, אחרי שההקלטה רצה זמן מה.",
        "wc_same": "**זהים** ({n}): {list}.", "wc_left": "**הושמטו**: {list}.",
        "wc_nodata": "**אין דגימות סביב הרגע** ({n}): {list}.",
        "wc_hl": "{rec}: {n} סיגנלים השתנו בין {a} ל-{b} ש', הראשון {name} ב-{t} ש'",
        "bad_num": "{part}: \"{o}\" דורש מספר, למשל {key} 2.",
        "part_failed": "החלק {part} לא נוצר בגלל תקלה באפליקציה ({e}). שאר הדוח שלם; בעזרה ◂ העתקת פרטי השגיאה יש מה שצריך כדי לדווח.",
        "bad_opt": "{part}: האפשרות \"{o}\" אינה מוכרת (מוכרות: {known}).",
        # follow-up 14: what the two-runs analysis (svcore/investigate_runs.py, svcore/naming.py) refuses, said in Hebrew -
        # the English pattern, the sentence with its groups; a sentence with no words here stays as written
        "pa_err": [
            (r"A chosen file has no samples\.", "לאחד הקבצים שנבחרו אין דגימות."),
            (r"Choose the state signal both runs are counted from\.", "בחרו את סיגנל המצב ששתי הריצות נספרות ממנו (align state SIGNAL)."),
            (r"The runs cannot be lined up on (.+): one of them never enters the state B is in there\.",
             "אי אפשר ליישר את הריצות לפי {0}: אחת מהן אף פעם לא נכנסת למצב ש-B נמצא בו שם."),
            (r"Choose a signal both runs have, to line them up by\.", "בחרו סיגנל שיש בשתי הריצות, כדי ליישר לפיו (align auto SIGNAL)."),
            (r"The two runs have no signal of the same name: A has (.+?); B has (.+?)\. The names match but their units differ \('(.+?)' in A, '(.+?)' in B\): .*",
             "לשתי הריצות אין סיגנל באותו שם: ב-A יש {0}; ב-B יש {1}. השמות מתאימים אבל היחידות שונות (\"{2}\" ב-A, \"{3}\" ב-B): מספרים ביחידות שונות לא מושווים."),
            (r"The two runs have no signal of the same name: A has (.+?); B has (.+?)\. The names look alike (.+?)\. Signals are paired .*",
             "לשתי הריצות אין סיגנל באותו שם: ב-A יש {0}; ב-B יש {1}. השמות דומים ({2}). סיגנלים מותאמים לפי השם (מלבד יחידה שכתובה בשם, או '/' במקום '.'): תנו להם אותם שמות בשני הקבצים, או בדקו שאלה שתי הריצות שהתכוונתם אליהן."),
            (r"The two runs have no signal of the same name: A has (.+?); B has (.+?)\. Signals are paired .*",
             "לשתי הריצות אין סיגנל באותו שם: ב-A יש {0}; ב-B יש {1}. סיגנלים מותאמים לפי השם (מלבד יחידה שכתובה בשם, או '/' במקום '.'): תנו להם אותם שמות בשני הקבצים, או בדקו שאלה שתי הריצות שהתכוונתם אליהן."),
            (r"(.+?) looks like a table of results, not a recording: its column '(.+?)', read as the time, numbers the runs .*",
             "{0} נראה כמו טבלת תוצאות ולא הקלטה: העמודה \"{1}\", שנקראה כזמן, ממספרת את הריצות (מזהה ריצה) - שורה לכל ריצה? הניתוח הזה משווה הקלטות לאורך זמן. פתחו את הטבלה ב-Sweeps, או בשורת הפקודה: signalviewer-cli why TABLE --result COLUMN, signalviewer-cli sweep TABLE."),
            (r"(.+?) looks like a table of results, not a recording: its column '(.+?)', read as the time, repeats its value in (\d+) % of the rows .*",
             "{0} נראה כמו טבלת תוצאות ולא הקלטה: העמודה \"{1}\", שנקראה כזמן, חוזרת על ערכה ב-{2}% מהשורות (שורה לכל ריצה?). הניתוח הזה משווה הקלטות לאורך זמן. פתחו את הטבלה ב-Sweeps, או בשורת הפקודה: signalviewer-cli why TABLE --result COLUMN, signalviewer-cli sweep TABLE."),
            (r"(\d+) of (A|B)'s files have a signal '(.+)' over the same time - .*",
             "ל-{0} מהקבצים של {1} יש סיגנל \"{2}\" באותו זמן: בחרו אחד מהקבצים, או אחדו אותם כהקלטה אחת (These are one recording) כך שכל אחד ייקרא לפי החלק שלו."),
            (r"None of the signals asked is in both runs \((.+?)\)\. Both have (.+): ask for some of those\.",
             "אף אחד מהסיגנלים שביקשתם אינו בשתי הריצות ({0}). בשתיהן יש {1}: בקשו מהם."),
            (r"Lined up this way the runs do not overlap in time\. Try another way of lining them up\.",
             "כשהן מיושרות כך, הריצות לא חופפות בזמן. נסו דרך יישור אחרת (align)."),
            (r"The range is outside the time both runs cover \((.+?) \.\. (.+?) s on B's clock\)\. Choose a span inside it\.",
             "הטווח מחוץ לזמן ששתי הריצות מכסות ({0} .. {1} ש' בשעון של B): בחרו טווח בתוכו (from / to)."),
            (r"The moment (.+?) s is outside the time both runs cover \((.+?) \.\. (.+?) s on B's clock\)\. Mark a moment inside it\.",
             "הרגע {0} ש' מחוץ לזמן ששתי הריצות מכסות ({1} .. {2} ש' בשעון של B): סמנו רגע בתוכו (event)."),
            (r"Put both cursors around the span \(the second after the first\)\.", "from חייב להיות לפני to."),
            (r"'(.+)' matches several signals in (.+?): (.+)\. Write the full name\.", "\"{0}\" מתאים לכמה סיגנלים ב-{1}: {2}. כתבו את השם המלא."),
            (r"No signal named '(.+)' in (.+?)\. Did you mean (.+)\? Every name: .*", "אין סיגנל בשם \"{0}\" ב-{1}. אולי {2}?"),
            (r"No signal named '(.+)' in (.+?)\. Every name: .*", "אין סיגנל בשם \"{0}\" ב-{1}."),
        ],
        "pa_no_match": "אף סיגנל של {f} אינו מתאים ל-\"{n}\".",
        "no_ref": "אין אובייקט בשם \"{r}\" (אובייקטים: {list}).", "no_base": "אין קובץ פתוח בשם כמו \"{b}\" (קבצים: {list}).",
    },
}
KNOWN = {"requirements": "top N, table, failures, plots", "stretches": "top N, table", "tracking": "top N, table, tol X, outside X%, skip NAME", "navigation": "ref NAME, position, velocity, attitude, top N, table",
         "states": "min Xs, table, times", "trajectory": "3d, map, table", "gaps": "top N, table, quiet", "moments": "top N, quiet, flags, run", "differences": "base NAME, top N, table, small X%, large X%", "summary": "top N", "answer": "", "toc": "", "bottomline": "", "verdicts": "all, observations", "coverage": "", "quality": "quiet", "method": "", "fidelity": "ref NAME, align SIGNAL, top N", "campaign": "[[campaign cpk]]: the capability index (30 runs or more)", "comparison": "base NAME, top N", "regression": "FILE (an earlier report's .results.json), top N", "profile": "KIND: generic | aircraft | uav | drone | missile | ship | vehicle | your profile's name", "health": "quiet, table", "runs": "top N, table, pattern kp_{kp}_wind_{w}; [[runs why]], [[runs max SIGNAL]] or [[runs max SIGNAL > X]]", "overview": "top N, plots N, table, no quality",
         "messages": "header AA55, length N, type N, checksum NAME, stuffing slip|hdlc|cobs, table",
         "chain": "top N, table, recorded, of NAME; [[chain sixdof | model | sensors | navigation | guidance | control | actuators | mixer | table | response | imu | scenarios]]", "sweep": "top N, table; across [summary | violins | constraints | parallel | goal | matrix | margins | sets | values]; why COLUMN [> X]",
         "parted": "[[parted A B]]; align start | aligned | auto [SIGNAL] | state SIGNAL, from T0, to T1, event T, signals NAME; NAME, ignore X%, reference A | B, story brief | full | off, top N, table",
         "changed": "[[changed FILE]]; from T0, to T1 (both needed), compare OTHER, state SIGNAL, signals NAME; NAME, top N"}


class PartError(Exception):
    pass


class WordsError(PartError):
    """A bad option the part explains in its own words (`S[lang][key]`): said in the report's language."""
    def __init__(self, key: str):
        super().__init__(S["en"][key])
        self.words = key


class NumberError(PartError):
    """A numeric option (tol, top...) written without a number: `tol xx`."""
    def __init__(self, o: str, key: str):
        super().__init__(o)
        self.key = key


def fmt(v, digits: str = "") -> str:
    if v is None:
        return "—"
    return format_value(float(v), digits) if not isinstance(v, str) else v


def pct(v: Optional[float]) -> str:
    return "—" if v is None else ("%.3g %%" % (v * 100) if v * 100 < 10 else "%.0f %%" % (v * 100))


_NOT_TEXT = re.compile(r"(```.*?```|`[^`\n]*`|\]\([^)\n]*\)|\[\[[^\]\n]*\]\]|<[^>\n]*>|^##[^\n]*$|[\u2066\u2068][^\u2069\n]*\u2069)", re.S | re.M)


def hold_names(text: str, files: Sequence[str]) -> str:
    """Hebrew text with files' names (and the application's own, with its version) in it: each is held from left to right, or it
    joins the number beside it - "ניסוי_3.csv, 230 s" was read "230.3". Code, links, headings (their anchors) and what is held
    already stay as they are. The one place: every ready part's text goes through it (expand_all)."""
    rx = re.compile(r"(?<![\w/\\])(?:%s)(?!\w)" % "|".join([re.escape(n) for n in sorted({f for f in files if re.search(r"\.\w{1,8}$", f)}, key=len, reverse=True)] + [r"Signal Viewer(?: v?\d+(?:\.\d+)+)?"]))
    return "".join(x if k % 2 else rx.sub(lambda m: "\u2066%s\u2069" % m.group(0), x) for k, x in enumerate(_NOT_TEXT.split(text)))


def secs(v: Optional[float]) -> str:
    if v is not None and is_clock(v):                     # a recording with a clock's time: the time of day, never 1793698289.5
        return say_moment(v)
    return "—" if v is None else ("%.3g" % v if abs(v) < 10 else "%.1f" % v)


def dist(m: Optional[float], lang: str) -> str:
    if m is None:
        return "—"
    if m >= 1000:
        return ("%.2f km" if lang == "en" else "%.2f ק\"מ") % (m / 1000)
    return ("%.0f m" if lang == "en" else "%.0f מ'") % m


def fmt_column(values: Sequence[Any], sig: int = 4) -> List[str]:
    """R48-C5: one column of a report table as text, the same way down the column - whole numbers as such; else as
    many decimals as `sig` significant digits of the column's typical (median) value need, fewer when every value is exact
    with fewer (parameters 0.01 / 0.02 stay so); very large or very small columns in `sig` significant digits.
    The full values are in the CSV exports."""
    out: List[str] = []
    nums: List[float] = []
    for v in values:
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)):
            continue
        f = float(v)
        if math.isfinite(f):
            nums.append(f)
    m = max((abs(x) for x in nums), default=0.0)
    if all(x == int(x) for x in nums) and m < 1e15:
        dec: Optional[int] = 0
    elif m >= 1e6 or m < 1e-3:
        dec = None
    else:
        typ = float(np.median([abs(x) for x in nums if x])) if any(nums) else m
        d_sig = max(0, sig - 1 - int(math.floor(math.log10(typ))))
        dec = next((k for k in range(d_sig + 1) if all(abs(round(x, k) - x) <= 1e-9 * max(1.0, abs(x)) for x in nums)), d_sig)
    for v in values:
        if v is None:
            out.append("–")
        elif isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)):
            out.append(str(v))
        elif not math.isfinite(float(v)):
            out.append("–")
        else:
            t = f"{float(v):.{sig}g}" if dec is None else fixed(float(v), dec)
            out.append("0" + t[2:] if t.startswith("-0") and float(t) == 0 else t)
    return out


def nice_ticks(lo: float, hi: float, n: int = 4) -> List[float]:
    """R48-C6: round numbers inside [lo, hi] for an axis's labels (steps of 1, 2, 2.5 or 5 times a power of ten)."""
    if not (math.isfinite(lo) and math.isfinite(hi)) or hi <= lo:
        return [lo] if math.isfinite(lo) else []
    raw = (hi - lo) / max(n, 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    out, t = [], math.ceil(lo / step - 1e-9) * step
    while t <= hi + 1e-9 * step:
        out.append(round(t, 12) + 0.0)
        t += step
    return out


def axis_names(names: Sequence[str], room: float) -> List[str]:
    """R48-C3: the names over a parallel plot's axes, readable and apart - a name longer than `room` characters (what
    fits over one axis) is broken (up to three lines) at " · ", a space or "_"; when a line is still too long the names stand on two
    rows (every other one lifted by its lines' height: write it with va="bottom"), and only a line longer than two
    axes' room is shortened with "…". Hebrew is ordered by the caller."""
    room = max(room, 4.0)

    def wrap(t: str, depth: int = 2) -> List[str]:
        if len(t) <= room or not depth:
            return [t]
        cuts = [(m.start(), m.end()) for m in re.finditer(r" · | |_|/", t)]
        if not cuts:
            return [t]
        # the shorter longest line wins; " · " (a name and its statistic) is the natural place, so it is preferred
        a, b = min(cuts, key=lambda ab: max(ab[0] + (1 if t[ab[0]] in "_/" else 0), len(t) - ab[1]) - (room / 2 if t[ab[0]:ab[1]] == " · " else 0))
        head = t[:a + 1] if t[a] in "_/" else t[:a]
        return [head, *wrap(t[b:], depth - 1)]

    lines = [wrap(str(t)) for t in names]
    most = int(2 * room - 1)
    lines = [[x if len(x) <= most else x[:most - 1] + "…" for x in ls] for ls in lines]
    rows = max((len(ls) for ls in lines), default=1)
    if any(len(x) > room for ls in lines for x in ls):
        lines = [ls + [" "] * rows if k % 2 else ls for k, ls in enumerate(lines)]
    return ["\n".join(ls) for ls in lines]


def table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    def cell(x) -> str:
        return str(x).replace("|", "\\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(cell(h) for h in head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows])


def options(part: str, opts: Sequence[str]) -> Dict:
    """`| top 5, table, tol 2` -> {"top": 5, "table": True, "tol": 2.0}; anything else is an error said in place."""
    out: Dict = {}
    for o in opts:
        o = o.strip()
        if not o:
            continue
        m = re.fullmatch(r"(top|plots|tol|min|outside|small|large)\s*[= ]?\s*(-?[\d.]+)\s*(%|s)?", o, re.I)
        if m and (m.group(1).lower() != "plots" or part == "overview"):
            v = float(m.group(2))
            out[m.group(1).lower()] = int(v) if m.group(1).lower() in ("top", "plots") else (v / 100 if m.group(3) == "%" or m.group(1).lower() in ("small", "large") else v)
            continue
        if part in ("parted", "changed") and _investigation_option(part, o, out):
            continue
        m = re.fullmatch(r"(header|length|type|checksum|stuffing)\s*[= ]\s*(\S+)", o, re.I)
        if m and part == "messages":
            out[m.group(1).lower()] = m.group(2)
            continue
        m = re.fullmatch(r"(pattern)\s*[= ]\s*(.+)", o, re.I)
        if m and part == "runs":                         # 1.50: the file names' parameters, as the Runs matrix reads them
            out["pattern"] = m.group(2).strip().strip('"')
            continue
        m = re.fullmatch(r"(align)\s*[= ]\s*(.+)", o, re.I)
        if m and part == "fidelity":                     # TM6: the signal the two runs are aligned on
            out["align"] = m.group(2).strip().strip('"')
            continue
        m = re.fullmatch(r"of\s*[= ]\s*(.+)", o, re.I)
        if m:                                            # RG8: only these recordings of the open ones (a flight of several)
            out.setdefault("of", []).append(m.group(1).strip().strip('"'))
            continue
        m = re.fullmatch(r"(ref|base|skip)\s*[= ]\s*(.+)", o, re.I)
        if m:
            k = m.group(1).lower()
            if k == "skip":
                out.setdefault("skip", []).append(m.group(2).strip().strip('"'))
            else:
                out[k] = m.group(2).strip().strip('"')
            continue
        lo = o.lower()
        if lo == "quiet" and part in ("moments", "health", "quality", "gaps"):
            out["quiet"] = True                          # the part writes nothing when it has nothing (its heading goes too)
        elif lo in ("table", "table only"):
            out["table"] = True
        elif lo == "times" and part == "states":
            out["times"] = True                          # when each state was, without the mean of every signal in each
        elif lo == "map" and part == "trajectory":
            out["map"] = True                            # RG8: the map only (the tracks together)
        elif lo in ("no quality", "noquality") and part == "overview":
            out["noQuality"] = True                      # follow-up E: [[quality]] says it in this report - not again here
        elif lo == "3d" and part == "trajectory":
            out["3d"] = True                             # RG6: every object of the recording in one 3D scene, the states on it
        elif lo == "recorded" and part == "chain":
            out["recorded"] = True                       # TM: only the stages this recording lets the app judge
        elif lo == "observations" and part == "verdicts":
            out["observations"] = True                   # RP-1: only what was seen outside and is not [[health]]'s (a suggested profile's limits)
        elif lo == "run" and part == "moments":
            out["run"] = True                            # what happened, in time order: modes, departures, resets, take-off and landing
        elif lo == "flags" and part == "moments":
            out["flags"] = True                          # RP-1: only what the recording flags (spikes, stuck, gaps) - not the states' changes
        elif lo == "all" and part == "verdicts":
            out["all"] = True                            # TM3: the app's observations under the declared criteria
        elif lo == "plots" and part == "requirements":
            out["plots"] = True                          # only the failures' plots (the verdict table is [[verdicts]])
        elif lo in ("failures", "failures only") and part == "requirements":
            out["failures"] = True                       # B1: only what fails
        elif lo in ("position", "velocity", "attitude"):
            out.setdefault("what", []).append(lo)
        else:
            k = re.match(r"(top|plots|tol|min|outside|small|large)\b", o, re.I)
            if k and (k.group(1).lower() != "plots" or part == "overview"):
                raise NumberError(o, k.group(1).lower())
            raise PartError(o)
    return out


_SECONDS = r"(-?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)\s*s?"


def _investigation_option(part: str, o: str, out: Dict) -> bool:
    """IV7: [[parted]] / [[changed]]'s own options (app/reportparts_investigate.py) into `out`; False: not one of them."""
    m = re.fullmatch(r"(from|to|event)(?:\s*[= ]\s*(.*))?", o, re.I)
    if m and (part == "parted" or m.group(1).lower() != "event"):
        n = re.fullmatch(_SECONDS, (m.group(2) or "").strip(), re.I)
        if not n:
            raise NumberError(o, m.group(1).lower())
        out[{"from": "t0", "to": "t1", "event": "event"}[m.group(1).lower()]] = float(n.group(1))
        return True
    m = re.fullmatch(r"signals?\s*[= ]\s*(.+)", o, re.I)
    if m:
        out.setdefault("signals", []).extend(x.strip().strip('"') for x in m.group(1).split(";") if x.strip())
        return True
    m = re.fullmatch(r"(compare|state)\s*[= ]\s*(.+)", o, re.I)
    if m and part == "changed":
        out["compare" if m.group(1).lower() == "compare" else "alignName"] = m.group(2).strip().strip('"')
        return True
    m = re.fullmatch(r"align(?:\s*[= ]\s*(\S+)(?:\s+(.+))?)?", o, re.I)
    if m and part == "parted":
        how = (m.group(1) or "").lower()
        if how not in ("start", "aligned", "auto", "state", "shift") or (how == "state" and not m.group(2)) or (how in ("start", "aligned") and m.group(2)):
            raise WordsError("pa_bad_align")
        out["align"] = how
        if how == "shift":                       # IV10: by a given shift (s: A's time = B's time + it)
            n = re.fullmatch(_SECONDS, (m.group(2) or "").strip(), re.I)
            if not n:
                raise WordsError("pa_bad_align")
            out["shiftBy"] = float(n.group(1))
        elif m.group(2):
            out["alignName"] = m.group(2).strip().strip('"')
        return True
    m = re.fullmatch(r"(reference|story)(?:\s*[= ]\s*(\S+))?", o, re.I)
    if m and part == "parted":
        k, v = m.group(1).lower(), (m.group(2) or "").strip().strip('"')
        ok = ("A", "B") if k == "reference" else ("brief", "full", "off")
        v = v.upper() if k == "reference" else v.lower()
        if v not in ok:
            raise WordsError("pa_bad_" + k)
        out[k] = v
        return True
    m = re.fullmatch(r"ignore(?:\s*[= ]\s*(.*))?", o, re.I)
    if m and part == "parted":
        n = re.fullmatch(r"((?:\d+\.?\d*|\.\d+))\s*(%)?", (m.group(1) or "").strip())
        v = (float(n.group(1)) / (100.0 if n.group(2) else 1.0)) if n else -1.0
        if not 0.0 <= v <= 1.0:
            raise WordsError("pa_bad_ignore")
        out["ignore"] = v
        return True
    return False


class Part:
    """What one part writes: Markdown with ⟦k⟧ markers for its plots, the plot items (appended to the document's),
    the inline series its plots draw (an error is not a recorded signal) and its highlights for [[summary]]."""

    def __init__(self, store, items: List[dict], extra: Dict[str, Tuple[np.ndarray, np.ndarray]], lang: str, final: bool = False):
        self.store, self.items, self.extra, self.lang = store, items, extra, lang
        self.final = final                               # a delivered file (export, command line): no editing hints
        self.foldable = True                             # "and N more" may fold (an HTML page); False: listed in full
        self.S = S.get(lang, S["en"])
        self.md: List[str] = []
        self.highlights: List[Dict] = []
        self.facts: List[Dict] = []                      # AR 1: the key numbers [[answer]] puts at a glance
        self.base = ""                                   # the app's map layer (the part item's "mapBase")
        self.app_maps: Dict[str, Dict[str, Any]] = {}    # the app's own map of a recording, by its id (the part item's "appMaps")
        self.anchors: Dict[str, str] = {}               # [[chain strip]]: a stage's section anchor (expand_all)
        self.level = 1                                   # AR 4: the heading level the part sits under (its own go under it)
        self.among = False                               # about some of the recordings the document is about (`| of NAME`)
        self.only: set = set()                           # the recordings a report of some of the open ones is about, by name (expand_all)
        self.doc_parts: set = set()                      # AR 2: the parts the document has ([[overview]] leaves the map's to it)

    def say(self, text: str):
        self.md.append(text)

    def hint(self, key: str, **kw) -> str:
        """An editing hint (`| top N for more`, `[[runs max X]]`): helps while writing in the app's preview; a reader of the
        PDF / Word / saved page / command line report cannot use it, so a final Part says nothing."""
        return "" if self.final else self.S["hint"][key].format(**kw)

    def plot(self, title: str, signals: List[dict], rng=None, caption: str = "", mode: str = "time", x: Optional[str] = None,
             table: str = "none", ylabel: str = ""):
        # MR2: lines of two or more recordings in the recording's colour and a style by name, as the app draws them
        color_by_recording(signals, lambda sid: recording_of(self.store, sid), styles=mode == "time")
        sp = {"title": title, "caption": caption, "mode": mode, "range": rng, "signals": signals}
        if ylabel:                                       # the value axis said outright (two sources of one quantity)
            sp["yLabel"] = ylabel
        if x:
            sp["xSignal"], sp["xLabel"] = x, x.split("/", 1)[-1]
        self.items.append({"kind": "plots", "plots": [sp], "table": table, "tab": "", "auto": True})
        self.md.append("\u27e6%d\u27e7" % (len(self.items) - 1))

    def map(self, title: str, objects: List[dict], caption: str = "", places: Optional[List[dict]] = None, min_span: float = 200.0,
            scene: Optional[Dict[str, Any]] = None):
        """WA-9 (owner, 2026-12-24: "3D in the report too, no reason at all for a 2D map"): every map of a ready part is the
        3D scene (app/scene3d.py) - live in the page, its picture in PDF / Word - on the map layer the app shows (only the
        tiles it has kept are used; else the offline world map)."""
        sp: Dict[str, Any] = {"title": title, "caption": caption, "mode": "3d", "signals": [],
              "geo": {"objects": objects, "base": self.base or "offline", "cursor": (scene or {}).get("cursor"), "places": list(places or []), "names": True, "trackWidth": 2.5,
                      "minSpan": min_span}}
        if scene:                                        # what the scene opens with: the pair compared, the relief
            sp["scene"] = scene
        self.items.append({"kind": "plots", "plots": [sp], "table": "none", "tab": "", "auto": True})
        self.md.append("\u27e6%d\u27e7" % (len(self.items) - 1))

    def series(self, label: str, t, y) -> str:
        sid = "auto/%d/%s" % (len(self.extra), label)
        self.extra[sid] = (np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64))
        return sid

    def hl(self, level: str, score: float, text: str, key: str = "", weak: bool = False, t: Optional[Tuple[float, float]] = None,
           run: str = ""):
        """`key`: what the finding is about; a `weak` one is left out of What to look at when another part says the
        same thing (the same key) with its numbers. TM2: `t` (from, to) and `run` - findings of one run that happen
        together are one event (ranked_highlights), not one line each."""
        h = {"level": level, "score": float(score), "text": text, "key": key, "weak": weak}
        if t is not None and all(x is not None and np.isfinite(x) for x in t):
            h.update(t0=float(min(t)), t1=float(max(t)), run=run)
        self.highlights.append(h)


    def fact(self, key: str, value: str, order: int):
        """AR 1: a key number of the report (the duration, the distance...) for [[answer]]'s *At a glance*; `order`
        places it in the line; the first part to give a key wins (two files: the first one's)."""
        self.facts.append({"key": key, "label": self.S["facts"][key], "value": value, "order": order})


def recording_of(store, sid: str) -> Optional[Tuple[str, str]]:
    """MR: the recording a signal belongs to (a joined recording in place of its file) and that recording's colour
    (store.mark, the app's tag and colour); None for an inline series, a derived signal or an unknown run."""
    rid = sid.partition("/")[0]
    runs = getattr(store, "runs", None) or {}
    if rid == "derived" or rid not in runs or not hasattr(store, "mark"):
        return None
    if getattr(store, "groups", None):
        rid = next((g for g in store.groups_of([rid]) if g in runs), rid)
    return rid, str(store.mark(rid).get("color") or "")


def run_color(store, rid: str, k: int) -> str:
    """A flight's own colour where a part draws one thing per flight (its track): the recording's, as in the app."""
    r = recording_of(store, rid + "/")
    return r[1] if r and r[1] else PALETTE[k % len(PALETTE)]


def sig_line(sid: str, label: str, k: int, **kw) -> dict:
    if "color" in kw:                                    # a colour given with a meaning: the colour rule keeps it (MR1)
        kw.setdefault("colorSet", True)
    return {"id": sid, "label": label, "color": PALETTE[k % len(PALETTE)], "width": 1.5, "scale": 1, "offset": 0,
            "state": False, "tOffset": 0, **kw}


def _runs(store, ids: Optional[Sequence[str]]) -> List[str]:
    rids = [r for r in (ids or list(store.runs)) if r in store.runs and r != "derived"]
    # RG1: a recording joined from several files is read in place of its files (never both: counted twice)
    return store.collapse_groups(rids) if getattr(store, "groups", None) else rids


def _name(store, rid: str) -> str:
    return store.get(rid).name


def over_text(r: Dict[str, Any], lang: str = "en") -> str:
    """The overshoot of a loop's steps as every table says it (svcore/reportparts.step_summary); a dash: no step of it could be read."""
    if r.get("overshoot") is None:
        return "—"
    return "%.3g %%" % r["overshoot"] + ((" (its noise)" if lang == "en" else " (הרעש שלו)") if r.get("noisy") and r["overshoot"] >= 1.0 else "")


def _sig(store, sid: str):
    t, y = store.signal(sid)
    return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)


def short_names(names: Sequence[str]) -> List[str]:
    """Compact run labels for a legend: the extension and the start every name shares go ("X8-A_2026-09-02.bin" and
    "X8-B_2026-10-17.bin" -> "A_2026-09-02", "B_2026-10-17"); never an empty or a repeated label."""
    if len(names) < 2:
        return list(names)
    base = [re.sub(r"\.[A-Za-z0-9]{1,8}$", "", n) for n in names]
    if len(set(base)) < len(base):
        return list(names)
    pre = 0
    while all(len(b) > pre + 1 and b[pre] == base[0][pre] for b in base):
        pre += 1
    cut = max((m.end() for m in re.finditer(r"[^A-Za-z0-9]", base[0][:pre])), default=0)       # whole words only
    out = [b[cut:] for b in base]
    return out if len(set(out)) == len(out) and all(out) else base


def run_tag(store, rid: str) -> str:
    """The recording's tag as the app shows it (A, B... or the user's; a joined recording's own), "" when it has none."""
    r = recording_of(store, rid + "/")
    try:
        return str(store.mark(r[0]).get("tag") or "") if r else ""
    except Exception:           # a store without marks (a test's stand-in)
        return ""


def tagged_names(store, rids: Sequence[str]) -> List[str]:
    """Several recordings' labels as the app's legend says them: the tag and the compact name ("A X8-A_2026-09-02");
    a compact name that is only the tag again ("run_a" -> "a" beside A) gives way to the whole name ("A run_a")."""
    names = [_name(store, r) for r in rids]
    out = []
    for rid, nm, sh in zip(rids, names, short_names(names)):
        tag = run_tag(store, rid)
        if tag and sh.lower() == tag.lower():
            sh = re.sub(r"\.[A-Za-z0-9]{1,8}$", "", nm)
        out.append("%s %s" % (tag, sh) if tag and sh != tag else sh)
    return out


def run_label(store, sid: str, rids: Sequence[str]) -> str:
    """A line of the signal a plot is titled with: only the run (its tag and compact name) - the signal is the plot's
    title."""
    rid = sid.partition("/")[0]
    if len(rids) < 2 or rid not in rids:
        return sid.partition("/")[2]
    return tagged_names(store, rids)[list(rids).index(rid)]


def _label(store, sid: str, rids: Sequence[str]) -> str:
    rid, _, name = sid.partition("/")
    return name if len(rids) < 2 else "%s: %s" % (_name(store, rid), name)
