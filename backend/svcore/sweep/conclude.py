"""What the table says, in at most three sentences (SF-8) - for the Results screen, the automatic report and the command
line: the same rules, the same words. Each sentence is {code, args, text (English)}; the page translates by the code
(frontend/src/i18n/sweepsConclude.ts). Rules, thresholds and how often each was wrong on tables of known truth:
docs/dev/reviews/sf/expert/.

    few, chance                     not yet: too few combinations, or no input shows an effect - said alone
    edge_high, edge_low, edges      still improving where the values tried end
    idle, idle_words, idles         an input that hardly changes the goal
    together                        the best value of one input moves with another

Beside them the facts under the best (`facts`: how much was tried), and for the Data screen the one cut on one input that
separates what meets the limits from what does not (`split`; none does: a value at which none or all hold, `one_value`).

Read on the sets that hold only, so what a broken limit does to the goal is no evidence. gap = the middle set's goal minus
the best's: what a difference is measured by. A step = two sets next to each other on one input, the others equal. z = how
much alike sets a step apart are (the rank correlation over the steps, times the root of their number): noise gives |z| < 2.
Silence says nothing: it is never "all is well" (`silent` says why nothing was looked for).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.special import gammaincc

from svcore.formula import column_of, readable
from svcore.whole import no_star
from svcore.sweep.evaluate import Prepared, _py, tried_sets
from svcore.sweep.grid import Grid
from svcore.sweep.numbers import number

MOST_SETS = 200_000                          # above it nothing is looked for: an answer may not wait for it
SHOWN = 3
HARDLY = .05                                 # of the gap: a change that does not count
REAL = 3.0                                   # z above it: the inputs do something
KEEPS = .75                                  # at the end of a range: the last step's gain against the one before it
CHANCE = 1.64                                # z below it (and no input's groups differ): nothing seen
STEPS, STEPS_LEFT = 30, 60                   # fewer steps than this say nothing about chance (the second: limits took some sets out)
SPLIT_EACH, SPLIT_PURE = 8, .9               # a cut: at least 8 sets that hold and 8 that do not, 90 % right each way

TEXTS = {
    "few": "Only {n} combinations for {k} inputs: the best of these, not yet the optimum.",
    "chance": "No input shows a clear effect on {goal}: this best may be luck. Run it again, and the ones beside it.",
    "edge_high": "{goal} is still improving at {input} = {value}, the highest tried. If it can go higher, try.",
    "edge_low": "{goal} is still improving at {input} = {value}, the lowest tried. If it can go lower, try.",
    "edges": "{goal} is still improving where the values tried end: {at}. If they can go further, try.",
    "idle": "{input} hardly changes {goal} (at most {most}) between {lo} and {hi}: keep one value and save runs.",
    "idle_words": "{input} hardly changes {goal} (at most {most}) in any of its values: keep one and save runs.",
    "idles": "{inputs} hardly change {goal} (each at most {most}): keep one value of each and save runs.",
    "together": "The best {a} depends on {b}: {a1} at {b} = {b1}, {a2} at {b} = {b2}. Change them together.",
    "score": "the score", "the_chosen": "the chosen one",
    # ---- svcore/sweep/conclusion.py: the best, the good places, the assumptions, a preferred value, the decision
    "judged": "{goal} is {then}.",
    "judged_over": "{goal} is {then} {judge} over {over}.",
    "judged_with": "{goal} is {then}, with {assumed}.",
    "judged_over_with": "{goal} is {then} {judge} over {over}, with {assumed}.",
    "judged_some": "{goal} is {then} {judge} over the {k} of {n} scenarios it ran.",
    "repeats": "Each was run {k} times there: the worst of them counts.",
    "repeats_upto": "Some were run up to {k} times there: the worst of them counts.",
    "repeats_by_upto": "Some were run up to {k} times there, and each is judged {judge}.",
    "repeats_by": "Each was run {k} times there, and is judged {judge}.",
    "judge_worst": "at worst", "judge_mean": "on average", "judge_median": "at the median", "judge_p90": "at the 90 % mark", "judge_best": "at best",
    "solid": "Solid: all {all} one step away meet {lim}, the worst of them gives {worst}.",
    "edge_of_area": "Sensitive: {hold} of the {run} beside it meet {lim}.",
    "solid_plain": "Solid: all {all} one step away meet {lim}.",
    "single": "On a single value: none of the {all} one step away meets {lim}.",
    "unknown": "Not known whether it is solid: {run} of the {all} one step away were run, {hold} of them meet {lim}.",
    "fails_beside": "It does not meet {lim}. One step away from it, {hold} of {run} do.",
    "fails_alone": "It does not meet {lim}.",
    "nearest_worst": "The {run} nearest: the worst of them gives {worst}.",
    "nearest": "The {run} nearest: {hold} meet {lim}.",
    "beside_worst": "{run} of the {all} one step away were run, the worst of them gives {worst}.",
    "beside_open": "{run} of the {all} one step away were run; {k} of them known only by a bound, such as {then}.",
    "beside_none": "None of the {all} one step away was run.",
    "alone": "Nothing is beside it: no other combination differs from it in one input only.",
    "assume_breaks": "If {column} is {value}, {n} breaks {lim}: {goal} is {then}.",
    "assume_breaks_by": "If {column} is {value}, {n} breaks {lim}: {items}.",
    "assume_worse": "If {column} is {value}, {n} gives {goal} {then}, still within {lim}.",
    "assume_plain": "If {column} is {value}, {n} gives {goal} {then}.",
    "assume_breaks_many": "If {column} is {value}, {n} breaks {lim}: {now}.",
    "assume_worse_many": "If {column} is {value}, {n} gives {now}, still within {lim}.",
    "assume_plain_many": "If {column} is {value}, {n} gives {now}.",
    "assume_unrun_at": "{n} has no result at {column} = {value}.",
    "assume_fine": "No other value of {column} that was run makes any of them worse.",
    "assume_unrun": "None of them has a result at another {column}.",
    "assume_other_solid": "{n} gives {then} there, and is solid.",
    "assume_other_single": "{n} gives {then} there, but nothing beside it meets {lim}.",
    "assume_other": "{n} gives {then} there, but is not known to be solid.",
    "prefer_is": "The best has {column} = {value} already.",
    "prefer_solid": "With {column} = {value} the best solid one is {set}: {goal} is {then}.",
    "prefer_thin": "With {column} = {value} no solid one was found. The best that meets {lim} is {set}: {goal} is {then}.",
    "prefer_best": "With {column} = {value} the best is {set}: {goal} is {then}.",
    "prefer_cost": "It costs {price} of {goal}.",
    "prefer_apart": "It was measured at {at}, the best at {was}: no price can be told between them.",
    "prefer_goals": "It gives {now}; the best gives {was}.",
    "prefer_free": "It costs nothing in {goal}.",
    "prefer_none": "None of the {n} combinations that were run with {column} = {value} meets {lim}.",
    "prefer_none_open": "None of the {n} combinations that came back with {column} = {value} meets {lim}; {k} more gave no result.",
    "prefer_no_result": "What was run with {column} = {value} gave no result: not known.",
    "prefer_unrun": "No combination with {column} = {value} was run.",
    "prefer_not_input": "{column} is not an input that is chosen here.",
    "closest": "The closest is {set}: it breaks {limits}.",
    "rival_sure": "{k} combinations known only by a bound, such as {then}, are better than {n}",
    "rival_maybe": "{k} combinations known only by a bound, such as {then}, may be better than {n}",
    "chosen_stands": "Nothing found since is better than the chosen one.",
    "chosen_beaten": "{set} is better now: {goal} is {then}, the chosen one gives {now}.",
    "chosen_fails": "The chosen one does not meet {lim} now.",
    "at_one": "{at}",
    "at_or": "or at {at}",
    "change_beside": "One step from ✓, at {items}, {lim} would be broken.",
    "change_unrun_at": "✓ has no result at {at}.",
    "change_unrun_beside": "{n} of the {all} one step away from ✓ were not run.",
    "change_no_steps": "Not known what would change the decision: nothing is one step away from ✓.",
    "change_none": "Nothing that was tried changes the decision: it meets {lim} at every other {columns}, and so do all {all} one step away.",
    "change_none_many": "Nothing that was tried changes the decision: it meets {lim} at every other value of {columns}, each alone, and so do all {all} one step away.",
    "change_none_beside": "Nothing that was tried changes the decision: all {all} one step away meet {lim}.",
    "measured_only": "Measured at {at} only.",
    "limit_at_most": "{column} is {then}, at most {limit}.", "limit_at_least": "{column} is {then}, at least {limit}.",
    "limit_near_most": "{column} is {then} of at most {limit}: only {left} left.", "limit_near_least": "{column} is {then}, and must be at least {limit}: only {left} left.",
    "limit_broken": "{column} is {then}: over the limit of {limit} by {left}.", "limit_broken_least": "{column} is {then}: under the limit of {limit} by {left}.",
    "own_holds": "With {column} {among} {n} meets {lim} too: {goal} is {then} at worst.",
    "own_gives": "With {column} {among} {n} gives {goal} {then} at worst.",
    "own_breaks": "{n} breaks {lim} if {column} is {among}: {goal} is {then}.",
    "out_most": "{column} {then} (at most {limit})",
    "out_least": "{column} {then} (at least {limit})",
    "out_other": "{label} is not met",
    "own_breaks_by": "{n} breaks {lim} if {column} is {among}: {items}.",
    "own_unrun": "{n} has no result at another {column}.",
    "lead_min": "Lowest {goal}: {then}, {how}, at {set}. Solid: {then2}, at {set2}: {cost} more.",
    "lead_max": "Highest {goal}: {then}, {how}, at {set}. Solid: {then2}, at {set2}: {cost} less.",
    "lead_free": "The lowest or highest {goal}, {then}, is {how}, at {set}. As good and solid: {set2}.",
    "it": "it",
    "how_edge": "sensitive", "how_single": "on a single value", "how_unknown": "not known whether it is solid",
    "why_not": "Why not {n} ({set}; {goal} {then}): {reasons}.",
    "why_single": "no combination beside it meets {lim}", "why_edge": "one step in {among} breaks {lim}",
    "why_breaks_by": "it breaks {lim} if {column} is {among}: {items}",
    "why_prefer": "it needs {column} {value}, not {want}", "why_breaks": "it breaks {lim} if {column} is {among}",
    "check_double0": "no double rows", "check_double": "{k} double rows", "check_empty0": "no empty cells", "check_empty": "{k} empty cells",
    "check_shared0": "no combination is in two tables", "check_shared1": "1 combination is in more than one table", "check_shared": "{k} combinations are in more than one table",
    "unequal": "{table} has {k} combinations, the others {others}.",
    "unequal_list": "The tables do not have the same number of combinations: {list}.",
    "pic_stays": "{n} stays good when {input} is one step off",
    "pic_only": "{n} is good only at {input} = {value}",
    "pic_alone": "{n} is good at {input} = {value} and not one step beside it",
    "tried": "{n} of {of} combinations tried.",
    "tried_short": "{k} of them did not run at {at}.",
    "tried_more": "{all} combinations tried: {n} of the {of} typed, and {more} at other values.",
    "combinations": "{n} combinations were tried.",
    "all_hold": "All {n} meet {lim}: nothing is ruled out.",
    "split_low": "{input} separates them: up to {value}, {yes} of {of} meet {lim}; above it, {yes2} of {of2}.",
    "split_high": "{input} separates them: from {value}, {yes} of {of} meet {lim}; below it, {yes2} of {of2}.",
    "judged_worst": "{goal} is {then} at the worst {col} of {among}.",
    "judged_worst_with": "{goal} is {then} at the worst {col} of {among}, with {assumed}.",
    "and": "{a} and {b}",
    "never_holds": "{input} {value} never meets {lim}: 0 of {of}.",
    "always_holds": "{input} {value} always meets {lim}: {of} of {of}.",
    "no_split": "No single input separates those that meet {lim} from those that do not.",
    "lim_one": "the limit",
    "lim_many": "the limits",
    "same_place": "The best of {table} is the same combination as {n}.",
    "same_place_own": "The best of {table} is at the same values as {n}, with a {columns} of its own.",
    "same_place_both": "The best of {table} is at the same values as {n}, as far as is known: it does not say {columns}, and has a {more} of its own.",
    "same_place_known": "The best of {table} is the same combination as {n}, as far as is known: it does not say {columns}.",
    "res_assumed": "{column} = {value} is assumed there.",
    "res_differs": "{column} differs by up to {pct} % in {count} of {of} shared runs.",
    "top_one": "All {k} were measured at {at} only.",
    "fail_again": "These will probably fail again the same way, unless the program or its settings change: every run at {column} {among} failed.",
    # ---- svcore/sweep/headline.py: the headline, its lines, the picture's title
    "h_set": "{set}",
    "h_val": "{goal} {then}",
    "h_over": "over {lim} if {column} is {among} ({goal} {then})",
    "h_out": "outside {lim} if {column} is {among} ({goal} {then})",
    "h_out_by": "{items} if {column} is {among}",
    "h_also": "also at {column} {among}: at worst {then}",
    "h_gives": "at {column} {among}: at worst {then}",
    "h_near": "{column} {then}, limit {limit}: only {left} left",
    "h_beside": "{hold} of {run} beside it meet {lim}",
    "h_unknown": "not known if solid: {run} of {all} beside it were run, {hold} of them meet {lim}",
    "h_unknown0": "not known if solid: none of the {all} beside it was run",
    "h_no_limit": "no limit is set",
    "h_is_best": "also the best",
    "h_no_goal": "No goal yet: there is nothing to rank the combinations by",
    "h_set_goal": "Nothing says which of them is best: set a goal",
    "h_meet": "{k} of {of} combinations meet {lim}",
    "h_meet_where": "{k} of {of} combinations meet {lim} where they were measured",
    "h_nothing": "Nothing was run yet",
    "h_nothing_of": "No run has a value of {goal}",
    "h_written": "Round {now} is written, not sent (runs: {k})",
    "h_so_far": "So far {k} of {of} runs came back",
    "h_missing": "{k} of {of} runs did not come back",
    "h_missing1": "1 of {of} runs did not come back",
    "h_not_back": "Not all the runs came back",
    "h_all_at": "All {k} at {column} {among}: \"{reason}\"",
    "r_exit": "{n} exited with an error",
    "r_exit_said": "{n} exited with an error: \"{reason}\"",
    "r_exit_like": "{n} exited with an error (e.g. \"{reason}\"; the numbers differ)",
    "r_no_file": "{n} ended and wrote no result file",
    "r_bad_file": "{n} wrote a file that could not be read",
    "r_time_limit": "{n} ran over the time limit",
    "r_marker": "{n} wrote the failure file",
    "r_not_back": "{n} gave no result",
    "r_not_started": "{n} never started: the round was stopped",
    "r_stopped": "{n} were stopped before they ended",
    "r_stopped_1": "1 was stopped before it ended",
    "r_far": "{n} came back with other inputs",
    "r_unmatched": "{n} came back with other inputs",
    "r_more": "{n} for other reasons",
    "h_table_of": "{name} is one of the {n} tables of this study: every number here is of it alone",
    "h_table_best": "{name}: best {goal} {then} at {set}, {k} of {of} runs came back",
    "h_table_none": "{name}: no best yet, {k} of {of} runs came back",
    "h_why": "{items}",
    "r_exit_1": "1 exited with an error",
    "r_exit_said_1": "1 exited with an error: \"{reason}\"",
    "r_no_file_1": "1 ended and wrote no result file",
    "r_bad_file_1": "1 wrote a file that could not be read",
    "r_time_limit_1": "1 ran over the time limit",
    "r_marker_1": "1 wrote the failure file",
    "r_not_back_1": "1 gave no result",
    "r_not_started_1": "1 never started: the round was stopped",
    "r_far_1": "1 came back with other inputs",
    "r_unmatched_1": "1 came back with other inputs",
    "r_more_1": "1 for another reason",
    "h_all_at_why": "All {k} at {column} {among}: {items}",
    "h_missing_of": "{k} of {of} runs of {name} did not come back",
    "h_missing1_of": "1 of {of} runs of {name} did not come back",
    "h_so_far_of": "So far {k} of {of} runs of {name} came back",
    "h_again": "run again, they will probably fail the same way",
    "h_and_unmatched": "{k} of them came back and did not match what was sent",
    "h_best_back": "Best of those that came back: {goal} {then} at {set}",
    "h_best_whole": "Best of the {k} with every run back: {goal} {then} at {set}",
    "h_first_back": "First of those that came back: {set}",
    "h_none_back": "Of the {k} with every run back, none meets {lim}",
    "h_none_whole": "No combination has every run back",
    "h_unmatched": "{k} of {of} runs came back and did not match what was sent",
    "h_unmatched_how": "Their inputs differ from the ones that were sent, so they are not counted",
    "h_unmatched_round": "The {k} runs of round {now} did not match what was sent: they are not counted",
    "h_incomplete_at": "No combination has a result at every {col}: {at} is missing",
    "h_incomplete": "No combination has a result at every {col}",
    "h_most": "The most any of them has is {k} of {of}",
    "h_never_at": "Nothing was run at {at} yet",
    "h_without_min": "Without {at}, the lowest {goal} that meets {lim} is {then}, at {set}",
    "h_without_max": "Without {at}, the highest {goal} that meets {lim} is {then}, at {set}",
    "h_without_min_all": "Without {at}, the lowest {goal} is {then}, at {set}",
    "h_without_max_all": "Without {at}, the highest {goal} is {then}, at {set}",
    "h_without_none": "Without {at} none of the {k} meets {lim} either",
    "h_never_some": "{k} of {of} combinations were also run at {at}",
    "h_ahead": "{k} of the others may still be better",
    "h_not_yet": "{k} more were not run at {at} yet",
    "h_only_one": "Each combination was measured at one {col} only: no one best for all",
    "h_not_all": "No combination was measured at every {col}: no one best for all",
    "h_whole_none": "Of the {k} measured at every {col}, none meets {lim}: no one best for all",
    "h_none_at": "at {k} of {of} values of {col} none meets {lim}",
    "h_each_min": "Lowest {goal} that meets {lim}: {items}",
    "h_each_max": "Highest {goal} that meets {lim}: {items}",
    "h_each_min_all": "Lowest {goal}: {items}",
    "h_each_max_all": "Highest {goal}: {items}",
    "h_at_first": "{then} at {col} {at}",
    "h_at": "{then} at {at}",
    "h_range_min": "Lowest {goal} that meets {lim}: {low} to {high}, by {col}",
    "h_range_max": "Highest {goal} that meets {lim}: {low} to {high}, by {col}",
    "h_range_min_all": "Lowest {goal}: {low} to {high}, by {col}",
    "h_range_max_all": "Highest {goal}: {low} to {high}, by {col}",
    "h_no_rank": "There is nothing to rank the combinations by",
    "h_only_below": "{goal} is only known to be below {then} in each: they cannot be ranked by it",
    "h_left_out_below": "{k} that meet {lim} are only known to have {goal} below {then}: they are not ranked",
    "h_only_below_free": "{goal} is only known to be below {then} in {k} combinations",
    "h_left_out_below_free": "{k} combinations are only known to have {goal} below {then}: they are not ranked",
    "h_only_above": "{goal} is only known to be above {then} in each: they cannot be ranked by it",
    "h_left_out_above": "{k} that meet {lim} are only known to have {goal} above {then}: they are not ranked",
    "h_only_above_free": "{goal} is only known to be above {then} in {k} combinations",
    "h_left_out_above_free": "{k} combinations are only known to have {goal} above {then}: they are not ranked",
    "h_none": "No combination meets {lim}",
    "h_none_of": "Of the {k} combinations with every run back, none meets {lim}",
    "h_not_known": "{k} more lack a result, so it is not known whether they meet {lim}",
    "h_lead_min_edge": "Lowest {goal}: {then}, but sensitive. Solid: {then2}",
    "h_lead_min_single": "Lowest {goal}: {then}, but on a single value. Solid: {then2}",
    "h_lead_min_unknown": "Lowest {goal}: {then}, not known if solid. Solid: {then2}",
    "h_lead_max_edge": "Highest {goal}: {then}, but sensitive. Solid: {then2}",
    "h_lead_max_single": "Highest {goal}: {then}, but on a single value. Solid: {then2}",
    "h_lead_max_unknown": "Highest {goal}: {then}, not known if solid. Solid: {then2}",
    "h_lead_free_edge": "Two give {goal} {then}: the first is sensitive, the second solid",
    "h_lead_free_single": "Two give {goal} {then}: the first is on a single value, the second solid",
    "h_lead_free_unknown": "Two give {goal} {then}: the second is solid, the first not known",
    "h_star_lower": "★ is lower: {then}, at {set}",
    "h_star_higher": "★ is higher: {then}, at {set}",
    "h_star_same": "★ gives the same, at {set}",
    "h_star_first": "★ is first in the ranking: {set}",
    "h_how_edge": "sensitive",
    "h_how_single": "on a single value",
    "h_how_unknown": "not known if solid",
    "h_other_open": "Another is first so far: {set}",
    "h_best_there": "The best at {at}",
    "h_there": "At {at} the best gives {then}: {set}",
    "h_there_lower": "At {at} another is lower: {then}, at {set}",
    "h_there_higher": "At {at} another is higher: {then}, at {set}",
    "h_program": "The program changed between round {was} and round {now}: the results are of two programs",
    "h_program_in": "The program changed inside round {now}: its results are of two programs",
    "h_no_result": "{k} of {of} rows have no result",
    "h_part_set": "{set} has no result at {at}: it is not compared with the best",
    "n_text": "{k} cells of {column} are not numbers: the first, \"{first}\", is in row {row} of the file. They are read as empty",
    "n_text_1": "A cell of {column} is not a number: \"{first}\", in row {row} of the file. It is read as empty",
    "n_names": "The names of the columns are in row {row} of the file{where}. What is above them is not read",
    "n_units": "Row {row} of the file{where} has the units: it is not a run",
    "n_total": "Rows {rows} of the file{where} sum up the others and are not runs: the first is \"{first}\"",
    "n_total_1": "Row {row} of the file{where}, \"{first}\", sums up the others and is not a run",
    "n_filled": "{k} blank cells of {columns}{where} are read as the value above them",
    "n_filled_1": "A blank cell of {columns}{where} is read as the value above it",
    "n_words_mark": "{column}{where} is not used: its numbers are written with other marks than the rest of the file, such as {cell}, so they are read as words",
    "n_words": "{column}{where} is read as words: only {n} of its {of} cells are numbers, so it can have no limit and no goal",
    "n_sheets": "The file{where} has {n} sheets: \"{name}\" is read, the others are not. Another can be chosen in How the file is read",
    "n_second": "Another table begins at row {row} of the file{where}: only the one above it is read",
    "n_again": "{k} rows of the file{where} are the names again, not runs: the first is row {row}",
    "n_again_1": "Row {row} of the file{where} is the names again, not a run",
    "n_nameless": "The file{where} has no line of names: its columns are called column 1, column 2 and so on",
    "n_percent": "{column}{where} is shown in percent in Excel: {shown} there is the number {read} here",
    "n_unit_cells": "{column}{where} has its unit in each cell (\"{cell}\"): its values are kept as labels. Read as numbers in How the file is read",
    "n_words_all": "No cell of {column}{where} is a number, so it can have no limit and no goal (cells: {of})",
    "n_sum": "Rows {rows} of the file{where} are the sums of the rows above them, not runs",
    "n_sum_1": "Row {row} of the file{where} is the sum of the rows above it, not a run",
    "n_mean": "Rows {rows} of the file{where} are the means of the rows above them, not runs",
    "n_mean_1": "Row {row} of the file{where} is the mean of the rows above it, not a run",
    "n_stat": "Rows {rows} of the file{where} are the smallest, the largest or the spread of the rows above them, not runs",
    "n_stat_1": "Row {row} of the file{where} is the smallest, the largest or the spread of the rows above it, not a run",
    "n_limit": "Rows {rows} of the file{where} are limits or targets, not runs: the first is \"{first}\"",
    "n_limit_1": "Row {row} of the file{where}, \"{first}\", is a limit or a target, not a run",
    "n_heading": "Rows {rows} of the file{where} are headings above a block of runs: the first is \"{first}\"",
    "n_heading_1": "Row {row} of the file{where}, \"{first}\", is a heading above a block of runs",
    "n_note": "Rows {rows} of the file{where} are lines of text and are left out: the first is \"{first}\"",
    "n_note_1": "Row {row} of the file{where}, \"{first}\", is a line of text and is left out",
    "n_noinputs": "Rows {rows} of the file{where} have results but no inputs, so they are left out",
    "n_noinputs_1": "Row {row} of the file{where} has results but no inputs, so it is left out",
    "n_chosen": "Rows {rows} of the file{where} are left out by hand",
    "n_chosen_1": "Row {row} of the file{where} is left out by hand",
    "n_joined": "In {column}{where}, spellings that differ by a space, a capital or a dot are read as one: \"{was}\" is \"{to}\"",
    "n_pm": "{column}{where} is read without its ±: \"{cell}\" is {read}",
    "n_paren": "A number in parentheses in {column}{where} is read as negative: \"{cell}\" is {read}",
    "n_unit_off": "{column}{where} is read without the unit in its cells: \"{cell}\" is {read}",
    "n_missing": "{k} cells of {column}{where} are {code_}, a sign that nothing was measured: they are read as empty (the first is row {row})",
    "n_missing_1": "A cell of {column}{where} is {code_}, a sign that nothing was measured: it is read as empty (row {row})",
    "n_blocks": "The lines above the blocks of rows{where} are read as a column, {column}",
    "n_asked": "Not answered yet: {reasons} Read for now as: {items}",
    "q_mark": "What do the numbers of {column} mean, such as {cells}?",
    "q_labels": "Are \"{a}\" and \"{b}\" in {column} the same?",
    "q_similar": "Are \"{a}\" and \"{b}\" in {column} the same? If they are, every combination was tested.",
    "q_code": "{value} stands in {column} (cells: {k}), far from all the others. Does it say that nothing was measured?",
    "q_blocks": "Every block of rows has the same combinations. Do the lines above them, such as \"{first}\", say what was tested?",
    "q_blanks": "{k} cells of {columns} are blank, a block at a time. Do they mean the value above them?",
    "o_values": "{cells}",
    "o_same": "The same",
    "o_two": "Two different ones",
    "o_missing": "Nothing was measured",
    "o_number": "A real result",
    "o_column": "Yes, a column of their own",
    "o_each": "Not the same in all: ask about each",
    "o_repeats": "No, the blocks repeat one another",
    "o_above": "Yes, the value above",
    "o_blank": "No, a value is missing",
    "r_runs": "{n} runs",
    "r_runs_1": "1 run",
    "r_sets": "{n} runs, {sets} combinations",
    "r_shape": "{n} runs = {sets} combinations × {k} values of {column}",
    "r_cases": "{n} runs = {sets} combinations × {k} cases",
    "r_part": "{n} runs, {sets} combinations, not every one at each {column}",
    "r_mark": "{cell} in {columns} is {read}",
    "r_comma": "decimal comma",
    "r_names": "names in row {row}",
    "r_units": "units in row {row}",
    "r_left_sum": "rows {rows} left out (sums)",
    "r_left_sum_1": "row {rows} left out (a sum)",
    "r_left_mean": "rows {rows} left out (means)",
    "r_left_mean_1": "row {rows} left out (a mean)",
    "r_left_limit": "rows {rows} left out (limits)",
    "r_left_limit_1": "row {rows} left out (a limit)",
    "r_left_text": "rows {rows} left out (text)",
    "r_left_text_1": "row {rows} left out (text)",
    "r_left": "rows {rows} left out",
    "r_left_1": "row {rows} left out",
    "r_filled": "blanks of {columns} as above",
    "r_joined": "spellings joined in {column}",
    "r_words": "{n} cells are words",
    "r_words_1": "1 cell is a word",
    "r_missing": "{code_} is a missing result",
    "r_asks": "{n} questions",
    "r_asks_1": "1 question",
    "r_times": "{n} runs = {sets} combinations × {k} values of {column} × {rep} repeats",
    "r_repeats": "{n} runs = {sets} combinations × {rep} repeats",
    "n_line": "How the file was read: {items}",
    "n_as_words": "{column}{where} is kept as words, as chosen",
    "edge_bad": "Sensitive: {k} of the {all} one step away do not meet {lim}.",
    "edge_bad_1": "Sensitive: 1 of the {all} one step away does not meet {lim}.",
    "h_bad": "{k} of {all} beside it do not meet {lim}",
    "h_bad_1": "1 of {all} beside it does not meet {lim}",
    "n_bound_goal": "{k} cells of {column} are bounds, such as \"{cell}\" in row {row} of the file: how much they are nobody knows, so nothing is ranked by them",
    "n_bound": "{k} cells of {column} are bounds, such as \"{cell}\" in row {row} of the file: whatever they are, it is sure whether they meet the limit, so each is judged by its bound",
    "n_bound_goal_1": "A cell of {column} is a bound, \"{cell}\" in row {row} of the file: how much it is nobody knows, so nothing is ranked by it",
    "n_bound_1": "A cell of {column} is a bound, \"{cell}\" in row {row} of the file: whatever it is, it is sure whether it meets the limit, so it is judged by its bound",
    "n_yesno": "{column}{where} is read as 1 for yes and 0 for no, as chosen",
    "n_run_names": "{column} has another value in every row, as the name of a run has. As an input it leaves no combination beside another; as an identifier, in Columns and goal, it would not count",
    "n_twice": "{k} rows of the file repeat an earlier one: the first is row {row}, the same as row {of}",
    "n_twice_1": "Row {row} of the file is the same as row {of}",
    "n_twice_in": "{k} rows of {table} repeat an earlier one: the first is row {row}, the same as row {of}",
    "n_twice_in_1": "Row {row} of {table} is the same as row {of}",
    "n_fixed_lost": "{k} values fixed by hand are not used: their runs are not in the table any more (the first: {set})",
    "n_fixed_lost_1": "A value fixed by hand is not used: its run is not in the table any more ({set})",
    "n_out_lost": "{k} runs that were left out are not in the table any more (the first: {set})",
    "n_out_lost_1": "A run that was left out is not in the table any more ({set})",
    "n_fixed_old": "{k} values fixed by hand were kept by row number only: if the table changed since, they may be of other runs (the first is now of {set}). Check them in Table tools",
    "n_fixed_old_1": "A value fixed by hand was kept by its row number only: if the table changed since, it may be of another run (it is now of {set}). Check it in Table tools",
    "n_out_old": "{k} runs are left out by row number only: if the table changed since, they may be other runs (the first is now {set})",
    "n_out_old_1": "A run is left out by its row number only: if the table changed since, it may be another run (it is now {set})",
    "h_part": "{k} of {of} combinations were not measured at every {col}: they are not compared with the best",
    "h_pic": "{goal} by {input}",
    "h_pic_scenario": "{goal} by {input}, a colour for each {col}",
    "h_pic_two": "{a} against {b}",
    "h_pic_many": "A line per goal; left is better",
    "h_pic_luck": "{input} shows no clear effect on {goal}",
    "h_pic_none_under": "None gets under the limit",
    "h_pic_none_over": "None gets over the limit",
    "h_pic_lost": "Nothing is known at {column} {among}",
    "the_best": "the best one",
    "h_near_goal": "only {left} left to the limit, {limit}",
    "h_on": "{column} is exactly at its limit, {limit}",
    "h_unknown_yes": "not known if solid: 1 of {all} beside it was run, and it meets {lim}",
    "h_unknown_no": "not known if solid: 1 of {all} beside it was run, and it does not meet {lim}",
    "h_unknown0_1": "not known if solid: the one beside it was not run",
    "h_beside_yes": "the one beside it meets {lim}",
    "h_beside_no": "the one beside it does not meet {lim}",
    "unknown_yes": "Not known whether it is solid: 1 of the {all} one step away was run, and it meets {lim}.",
    "unknown_no": "Not known whether it is solid: 1 of the {all} one step away was run, and it does not meet {lim}.",
    "solid_1": "Solid: the only one a step away meets {lim}, and gives {worst}.",
    "solid_plain_1": "Solid: the only one a step away meets {lim}.",
    "single_1": "On a single value: the only one a step away does not meet {lim}.",
    "beside_worst_1": "1 of the {all} one step away was run, and gives {worst}.",
    "beside_open_1": "{run} of the {all} one step away were run; one of them is known only as {then}.",
    "rival_sure_1": "a combination known only as {then} is better than {n}",
    "rival_maybe_1": "a combination known only as {then} may be better than {n}",
    "beside_none_1": "The only one a step away was not run.",
    "change_unrun_beside_1": "1 of the {all} one step away from ✓ was not run.",
    "prefer_none_1": "The only combination that was run with {column} = {value} does not meet {lim}.",
    "prefer_none_open_1": "The only combination that came back with {column} = {value} does not meet {lim}; {k} more gave no result.",
    "combinations_1": "1 combination was tried.",
    "h_only_below_1": "{goal} is only known to be below {then} there: how good it is nobody knows",
    "h_left_out_below_1": "1 that meets {lim} is only known to have {goal} below {then}: it is not ranked",
    "h_only_below_free_1": "{goal} is only known to be below {then} in 1 combination",
    "h_left_out_below_free_1": "1 combination is only known to have {goal} below {then}: it is not ranked",
    "h_only_above_1": "{goal} is only known to be above {then} there: how good it is nobody knows",
    "h_left_out_above_1": "1 that meets {lim} is only known to have {goal} above {then}: it is not ranked",
    "h_only_above_free_1": "{goal} is only known to be above {then} in 1 combination",
    "h_left_out_above_free_1": "1 combination is only known to have {goal} above {then}: it is not ranked",
    "h_none_of_1": "The only combination with every run back does not meet {lim}",
    "h_not_known_1": "1 more lacks a result, so it is not known whether it meets {lim}",
    "h_best_whole_1": "The only one with every run back: {goal} {then} at {set}",
    "h_none_back_1": "The only one with every run back does not meet {lim}",
    "h_whole_none_1": "The only one measured at every {col} does not meet {lim}: no one best for all",
    "h_not_yet_1": "1 more was not run at {at} yet",
    "h_never_some_1": "1 of {of} combinations was also run at {at}",
    "h_without_none_1": "Without {at} it does not meet {lim} either",
    "h_part_1": "1 of {of} combinations was not measured at every {col}: it is not compared with the best",
    "h_unmatched_round_1": "The run of round {now} did not match what was sent: it is not counted",
    "h_all_at_1": "The one at {column} {among}: \"{reason}\"",
    "h_no_result_1": "1 of {of} rows has no result",
    "h_meet_1": "1 of {of} combinations meets {lim}",
    "h_meet_where_1": "1 of {of} combinations meets {lim} where it was measured",
    "h_beside_1": "1 of {run} beside it meets {lim}",
    "edge_of_area_1": "Sensitive: 1 of the {run} beside it meets {lim}.",
    "h_only_at": "only {at}",
    "h_only_k": "only {k} of {of} scenarios",
    "h_only_none": "no result",
    "few_1": "Only {n} tried: the best of these, not yet the optimum.",
    "nearest_yes": "The only other one meets {lim}.",
    "nearest_no": "The only other one does not meet {lim}.",
    "change_none_1": "Nothing that was tried changes the decision: it meets {lim} at every other {columns}, and so does the only one a step away.",
    "change_none_many_1": "Nothing that was tried changes the decision: it meets {lim} at every other value of {columns}, each alone, and so does the only one a step away.",
    "change_none_beside_1": "Nothing that was tried changes the decision: the only one a step away meets {lim}.",
    "check_double_1": "1 double row",
    "check_empty_1": "1 empty cell",
    "tried_short_1": "1 of them did not run at {at}.",
    "tried_1": "1 of {of} combinations tried.",
    "beside_worst_only": "The only one a step away gives {worst}.",
    "unknown_blank": "Not known whether it is solid: {k} of the {all} one step away lack a result.",
    "beside_blank": "{k} of the {all} one step away lack a result.",
    "change_blank_beside": "{k} of the {all} one step away from ✓ lack a result: not known.",
    "unknown_blank_1": "Not known whether it is solid: one of the {all} one step away lacks a result.",
    "beside_blank_1": "One of the {all} one step away lacks a result.",
    "change_blank_beside_1": "One of the {all} one step away from ✓ lacks a result: not known.",
    "h_unknown_blank": "not known if solid: {k} of {all} beside it lack a result",
    "h_unknown_blank_1": "not known if solid: one of {all} beside it lacks a result",
    "h_same": "{set} gives the same",
    "h_same_k": "{k} others give the same",
    "h_was": "{goal} was {then} when it was chosen",
    "gone_round": "Its round, {among}, is not counted.",
    "gone_rounds": "Its rounds, {among}, are not counted.",
    "gone_table": "Its table, {list}, is not counted.",
    "gone_left": "Its runs are left out of the calculation.",
    "gone_result": "Its runs gave no result.",
    "gone_part": "It has a result in {k} of {of} scenarios.",
    "gone_table_any": "It is not in the table any more.",
    "gone_never": "It was not run.",
    "gone_inputs": "It was chosen before these inputs were there: {columns}.",
    "chip_again": "Its {then} at {set} was run again in round {round}, and that result, {now}, counts.",
    "chip_out": "Its {then} at {set} is not in the calculation.",
    "judged_some_1": "{goal} is {then} in the only one of {n} scenarios it ran.",
    "change_unrun_only": "The only one a step away from ✓ was not run.",
    "h_missing_in": "{k} of {of} runs did not come back, all of round {now}",
    "h_missing1_in": "1 of {of} runs did not come back, of round {now}",
    "h_all_at_2": "Both at {column} {among}: \"{reason}\"",
    "tried_all": "All {of} combinations typed were tried.",
    "tried_all_more": "All {of} combinations typed were tried, and {more} at other values.",
    "the_first": "the first so far",
    "unknown_blank_only": "Not known whether it is solid: the only one a step away lacks a result.",
    "beside_blank_only": "The only one a step away lacks a result.",
    "change_blank_beside_only": "The only one a step away from ✓ lacks a result: not known.",
    "h_unknown_blank_only": "not known if solid: the only one beside it lacks a result",
    "h_lim_most": "{column} {then} of at most {limit}",
    "h_lim_least": "{column} {then} of at least {limit}",
}


@dataclass
class Space:
    """The combinations a study has to run, and each input's values (none: a range with no step)."""
    sets: Optional[int]
    inside: int                              # of the sets tried, those that are among them
    values: Dict[str, List[float]]


# the count that has words of its own when it is one: <code>_1
ONE = {c: k for k, codes in (("all", "change_none change_none_many change_none_beside solid solid_plain single beside_none h_unknown0"), ("run", "beside_worst"), ("hold", "h_beside edge_of_area"), ("n", "r_stopped r_exit r_exit_said r_no_file r_bad_file r_time_limit r_marker r_not_back r_not_started r_far r_unmatched r_more r_runs r_words r_asks prefer_none_open change_unrun_beside prefer_none combinations tried"),
                            ("k", "n_fixed_lost n_out_lost n_fixed_old n_out_old n_text n_total n_again n_filled n_sum n_mean n_stat n_limit n_heading n_note n_noinputs n_chosen n_missing n_bound n_bound_goal beside_open rival_sure rival_maybe edge_bad h_bad r_left r_left_sum r_left_mean r_left_limit r_left_text n_twice n_twice_in judged_some unknown_blank beside_blank change_blank_beside h_unknown_blank few check_double check_empty h_none_of h_not_known h_best_whole h_none_back h_whole_none h_not_yet h_never_some h_without_none h_part h_unmatched_round "
                                  "h_all_at h_no_result h_meet h_meet_where h_only_below h_only_above h_left_out_below h_left_out_above h_only_below_free h_only_above_free h_left_out_below_free h_left_out_above_free")) for c in codes.split()}
ALONE = ("unknown_blank_1", "beside_blank_1", "change_blank_beside_1", "h_unknown_blank_1")          # ... of one there is: "the only one", not "one of the 1"
INPUT = ("value", "want", "limit", "lo", "hi", "a1", "b1", "a2", "b2")             # arguments that are an input's value: shown whole


def show(v: Any, digits: int = 4) -> str:
    return number(v, digits) if isinstance(v, (float, np.floating)) else str(v)


GOALS = ("then", "then2", "now", "worst", "limit", "low", "high")


def enough(values: Sequence[Any]) -> int:
    """The digits that tell these values apart: 20.00005 and 20.0001 are not both "20"."""
    v = sorted(float(x) for x in values if isinstance(x, (int, float, np.number)) and not isinstance(x, bool) and np.isfinite(x))
    v = [x for i, x in enumerate(v) if not i or x - v[i - 1] > 1e-9 * max(abs(x), abs(v[i - 1]))]
    return next((d for d in range(4, 10) if len({f"{x:.{d}g}" for x in v}) == len(v)), 10)


def known(v: Any) -> bool:
    """An input of another design choice has no value here (kp of an LQR): it is not named at all."""
    return v is not None and v == v


def exact(v: Any) -> str:
    return "–" if v is None or v != v else f"{v:.10g}" if isinstance(v, (float, np.floating)) else str(v)


def said(code: str, **args: Any) -> Dict[str, Any]:
    a = {k: _py(v) for k, v in args.items()}
    if code in ONE and a.get(ONE[code]) == 1:             # "all 1 of them" is said by nobody: words of its own for one
        code += "_1"
    if code in ALONE and a.get("all") == 1:
        code = code.removesuffix("_1") + "_only"
    if "{lim}" in TEXTS[code]:
        a.setdefault("lim", "many")
    d = enough([a.get(k) for k in GOALS])
    if d > 4:
        a["digits"] = d
    if "ends" in a:
        a["at"] = ", ".join(f"{e['input']} = {exact(e['value'])}" for e in a["ends"])
    return {"code": code, "args": a, "text": worded(code, a, TEXTS)}


def _among(v: Sequence[Any], both: str) -> str:
    """0 and 5; 0, 5 and 10"""
    w = [exact(x) for x in v]
    return both.format(a=", ".join(w[:-1]), b=w[-1]) if len(w) > 1 else "".join(w)


def worded(code: str, args: Dict[str, Any], texts: Dict[str, str], key: str = "") -> str:
    """The sentence in a language's words (`key`: what their names begin with)."""
    words = {k: texts[key + "score"] if k == "goal" and v == "#score" else texts[key + "judge_" + v] if k == "judge" else texts[key + "how_" + v] if k == "how" else texts[key + "lim_" + v] if k == "lim" else
             {"*": "★", "open": "○", "chosen": "✓", "it": texts[key + "it"]}[v] if k == "n" and v in ("*", "open", "chosen", "it") else _among(v, texts[key + "and"]) if k == "among" else "; ".join(worded(x["code"], x["args"], texts, key) for x in v) if k == "reasons" else ", ".join(worded(x["code"], x["args"], texts, key) for x in v) if k == "items" else ", ".join(map(str, v)) if isinstance(v, list) else exact(v) if k in INPUT else show(v, args.get("digits", 4) if k in GOALS else 4)
             for k, v in args.items() if k not in ("counts", "digits")}
    text = texts[key + code].format(**words)
    return text[:1].upper() + text[1:] if args.get("goal") == "#score" or args.get("n") == "it" else text


def with_limits(out: Any, n: int) -> Any:
    """One limit is "the limit", several "the limits": every sentence in an answer that names them, by how many the question has."""
    if isinstance(out, list):
        for x in out:
            with_limits(x, n)
    elif isinstance(out, dict):
        for x in out.values():
            if isinstance(x, (dict, list)):
                with_limits(x, n)
        if isinstance(out.get("args"), dict) and out.get("code") in TEXTS:
            if "lim" in out["args"]:
                out["args"]["lim"] = "one" if n == 1 else "many"
            if "lim" in out["args"] or "reasons" in out["args"]:
                out["text"] = worded(out["code"], out["args"], TEXTS)
    return out


# ------------------------------------------------------------------ the sentences

class _Lines:
    """The sets along each input, the others equal: in order, and where each line starts."""

    def __init__(self, g: Grid):
        dims = [max(1, len(lv)) for lv in g.levels]
        self.g, self.fits = g, float(np.prod([float(d) for d in dims])) < 2 ** 62
        self.kept: Dict[int, Tuple[np.ndarray, np.ndarray]] = {}
        if self.fits:
            self.stride = np.cumprod([1] + dims[::-1], dtype=np.int64)[::-1][1:]
            self.code = g.idx @ self.stride

    def along(self, j: int) -> Tuple[np.ndarray, np.ndarray]:
        """(the sets line after line, each line by the input's values; the number of each one's line)"""
        if j not in self.kept:
            rest = self.code - self.g.idx[:, j] * self.stride[j]
            order = np.lexsort((self.g.idx[:, j], rest))
            r = rest[order]
            self.kept[j] = order, np.concatenate([[0], np.cumsum(r[1:] != r[:-1])]) if len(r) else np.zeros(0, np.int64)
        return self.kept[j]

    def steps(self, ok: np.ndarray) -> np.ndarray:
        """Every step on a number between two sets of `ok`: (set, set)."""
        out = [np.zeros((0, 2), np.int64)]
        for j, num in enumerate(self.g.numeric):
            if num and len(self.g.levels[j]) > 1:
                order, line = self.along(j)
                e = np.column_stack([order[:-1], order[1:]])[line[1:] == line[:-1]]
                out.append(e[ok[e].all(axis=1)])
        return np.concatenate(out)


def lines_in(g: Grid) -> _Lines:
    """The lines of a grid, found once."""
    kept = g.__dict__.get("_along")
    if kept is None:
        kept = g.__dict__["_along"] = _Lines(g)
    return kept


def _alike(steps: np.ndarray, v: np.ndarray, ok: np.ndarray) -> float:
    r = np.full(len(v), np.nan)
    r[ok] = pd.Series(v[ok]).rank().to_numpy()
    sd = float(np.nanstd(r))
    if not sd or not len(steps):
        return 0.0
    r = (r - np.nanmean(r)) / sd
    return float(np.mean(r[steps[:, 0]] * r[steps[:, 1]]) * np.sqrt(len(steps)))


def _groups_differ(g: Grid, v: np.ndarray, ok: np.ndarray) -> bool:
    """Some input's values give different results (Kruskal-Wallis, p x the inputs < 0.05) - a choice of words has no steps."""
    k = len(g.levels)
    for j in range(k):
        n = np.bincount(g.idx[ok, j], minlength=len(g.levels[j]))
        use = ok & (n[g.idx[:, j]] >= 3)
        m = int((n >= 3).sum())
        if m < 2:
            continue
        s = pd.Series(v[use])
        r, N = s.rank().to_numpy(), int(use.sum())
        of = np.bincount(g.idx[use, j], minlength=len(n))
        total = np.bincount(g.idx[use, j], weights=r, minlength=len(n))
        ties = 1 - float((s.value_counts() ** 3 - s.value_counts()).sum()) / (float(N) ** 3 - N)
        if ties <= 0:
            continue
        h = (12.0 / (N * (N + 1.0)) * float((total[of > 0] ** 2 / of[of > 0]).sum()) - 3 * (N + 1.0)) / ties
        if gammaincc((m - 1) / 2, max(h, 0) / 2) * k < .05:
            return True
    return False


def read(values: pd.DataFrame, goal_min: np.ndarray, holds: np.ndarray, goal: str = "", many: bool = False,
         unnamed: Sequence[str] = (), grid: Optional[Grid] = None) -> List[Dict[str, Any]]:
    """The sentences. values: the inputs, a row per set tried; goal_min: the goal, smaller is better (nan: none); holds;
    many: Monte Carlo samples (its own verdict says what is luck); unnamed: columns that are no input (which table)."""
    g = grid if grid is not None else Grid(None, values.reset_index(drop=True))
    v = np.where(np.asarray(holds, bool), np.asarray(goal_min, float), np.nan)
    ok = np.isfinite(v)
    vary = [j for j, c in enumerate(g.params) if len(g.levels[j]) > 1]
    inputs = [j for j in vary if g.params[j] not in unnamed]
    n, k = len(v), len(inputs)
    if not ok.any() or not k:
        return []
    dims = float(np.prod([float(len(g.levels[j])) for j in inputs]))
    if n < 2 * k + 2 and (any(g.numeric[j] for j in inputs) or n < dims):          # (every one of a few choices tried is all there is)
        return [said("few", n=n, k=k)]
    lines = lines_in(g)
    if not lines.fits:
        return []
    b = int(np.nanargmin(v))
    steps = lines.steps(ok)
    z = _alike(steps, v, ok) if len(steps) >= STEPS else None
    if z is not None and abs(z) < CHANCE and not many and len(steps) >= (STEPS if ok.all() else STEPS_LEFT) and np.ptp(v[ok]) > 0 and not _groups_differ(g, v, ok):
        return [said("chance", goal=goal)]
    gap = float(np.median(v[ok]) - v[b])
    if z is None or z <= REAL or gap <= 0:
        return []
    out: List[Dict[str, Any]] = []
    ends = [e for e in (_end(g, lines, j, v, ok, b, gap) for j in inputs) if e]
    if len(ends) == 1:
        out.append(said("edge_high" if ends[0]["side"] == "high" else "edge_low", goal=goal, input=ends[0]["input"], value=ends[0]["value"]))
    elif ends:
        out.append(said("edges", goal=goal, ends=ends))
    idle = [(j, m) for j in inputs for m in [_most(g, lines, j, v, ok, holds, b)] if m is not None and m <= HARDLY * gap]
    if len(idle) == 1:
        j, most = idle[0]
        lv = g.levels[j]
        out.append(said("idle", input=g.params[j], goal=goal, most=most, lo=lv[0], hi=lv[-1]) if g.numeric[j]
                   else said("idle_words", input=g.params[j], goal=goal, most=most))
    elif idle:
        out.append(said("idles", inputs=[g.params[j] for j, _ in idle], goal=goal, most=max(m for _, m in idle)))
    both = _together(g, inputs, steps, v, ok, b, gap)
    if both:
        out.append(said("together", **both))
    return out[:SHOWN]


def _end(g: Grid, lines: _Lines, j: int, v: np.ndarray, ok: np.ndarray, b: int, gap: float) -> Optional[Dict[str, Any]]:
    """The best at the end of an input's values, and still improving there: on its own line (by something, and not about to
    turn: the last step gains most of what the one before it did), and on the lines beside it."""
    last = len(g.levels[j]) - 1
    at = int(g.idx[b, j])
    if not g.numeric[j] or last < 2 or at not in (0, last):
        return None
    order, line = lines.along(j)
    if at == last:
        order, line = order[::-1], line[::-1]
    i = np.flatnonzero((g.idx[order[:-2], j] == at) & (line[:-2] == line[2:]))
    three = np.column_stack([order[i], order[i + 1], order[i + 2]])                # from the end inwards
    three = three[ok[three].all(axis=1)]
    mine = three[three[:, 0] == b]
    if not len(mine) or len(three) < 3:
        return None
    s1, s2 = np.diff(v[mine[0]])
    if not (s1 > HARDLY * gap and s2 > 0 and s1 > KEEPS * s2):
        return None
    better = np.diff(v[three], axis=1) > 0
    if better.mean() < .8 or (better.sum() - better.size / 2) / np.sqrt(better.size / 4) < 2:
        return None
    return {"input": g.params[j], "side": "high" if at else "low", "value": _py(g.levels[j][at])}


def _most(g: Grid, lines: _Lines, j: int, v: np.ndarray, ok: np.ndarray, holds: np.ndarray, b: int) -> Optional[float]:
    """The most the goal changes along an input anywhere; None: not measured enough, or it decides what holds."""
    order, line = lines.along(j)
    h = np.asarray(holds, bool)[order]
    first = np.concatenate([[True], line[1:] != line[:-1]])
    at = np.flatnonzero(first)
    size = np.diff(np.append(at, len(order)))
    some = np.add.reduceat(h.astype(int), at)
    if ((some > 0) & (some < size)).any():
        return None
    use = np.add.reduceat(ok[order].astype(int), at) >= 2
    inside = ok[order] & use[line]
    if use.sum() < 5 or inside.sum() < .8 * ok.sum() or not inside[np.flatnonzero(order == b)[0]] \
            or len(np.unique(g.idx[order[inside], j])) < len(g.levels[j]):
        return None
    y = v[order]
    hi = np.maximum.reduceat(np.where(ok[order], y, -np.inf), at)[use]
    lo = np.minimum.reduceat(np.where(ok[order], y, np.inf), at)[use]
    return float((hi - lo).max())


def _together(g: Grid, inputs: List[int], steps: np.ndarray, v: np.ndarray, ok: np.ndarray, b: int, gap: float) -> Optional[Dict[str, Any]]:
    """What is left after each input's own effect is much and is no noise, and at the best the value to take of one input
    moves steadily with another - by two values at least, and the wrong one costs."""
    if len(inputs) < 2 or sum(len(g.levels[j]) - 1 for j in inputs) + 1 > ok.sum() / 2:
        return None
    left = np.where(ok, v - v[ok].mean(), 0.0)
    for _ in range(20):                                   # each input's own effect taken out, again until nothing moves (gaps in the grid)
        moved = 0.0
        for j in inputs:
            n = np.bincount(g.idx[ok, j], minlength=len(g.levels[j]))
            m = np.bincount(g.idx[ok, j], weights=left[ok], minlength=len(n)) / np.maximum(n, 1)
            left[ok] -= m[g.idx[ok, j]]
            moved = max(moved, float(np.abs(m).max()))
        if moved < 1e-6 * gap:
            break
    if left[ok].var() < .2 * v[ok].var() or _alike(steps, left, ok) <= REAL:
        return None
    found: Optional[Tuple[float, Dict[str, Any]]] = None
    able = [j for j in inputs if g.numeric[j] and 4 <= len(g.levels[j]) <= 500]
    for i in able:
        for j in able:
            if i == j:
                continue
            same = np.delete(g.idx, [i, j], axis=1)
            at = np.flatnonzero(ok & (same == same[b]).all(axis=1))
            m = np.full((len(g.levels[j]), len(g.levels[i])), np.nan)
            m[g.idx[at, j], g.idx[at, i]] = v[at]
            rows = np.flatnonzero(np.isfinite(m).all(axis=1))
            if len(rows) < 4:
                continue
            best = m[rows].argmin(axis=1)
            if abs(int(best[-1]) - int(best[0])) < 2 or abs(float(pd.Series(best).corr(pd.Series(rows), method="spearman"))) < .8:
                continue
            lo, hi = m[rows[0]], m[rows[-1]]
            cost = float(min(lo[best[-1]] - lo[best[0]], hi[best[0]] - hi[best[-1]]))
            if cost > 4 * HARDLY * gap and (found is None or cost > found[0]):
                found = cost, {"a": g.params[i], "b": g.params[j], "a1": g.levels[i][best[0]], "b1": g.levels[j][rows[0]],
                               "a2": g.levels[i][best[-1]], "b2": g.levels[j][rows[-1]]}
    return found[1] if found else None


# ------------------------------------------------------------------ what separates those that hold

def one_value(g: Grid, holds: np.ndarray, unnamed: Sequence[str] = ()) -> List[Dict[str, Any]]:
    """Beside *no single input separates them*: a value of an input at which none, or every one, of its combinations hold
    (at least three of them) - the two with the most, by their counts alone."""
    if holds.all() or not holds.any():
        return []
    found = []
    for j, c in enumerate(g.params):
        if c in unnamed or len(g.levels[j]) < 2:
            continue
        of = np.bincount(g.idx[:, j], minlength=len(g.levels[j]))
        yes = np.bincount(g.idx[:, j][holds], minlength=len(g.levels[j]))
        found += [(int(n), said("always_holds" if k else "never_holds", input=c, value=g.levels[j][i], of=int(n))) for i, (n, k) in enumerate(zip(of, yes)) if n >= 3 and k in (0, n)]
    return [x for _n, x in sorted(found, key=lambda x: -x[0])[:2]]


def split(g: Grid, holds: np.ndarray, unnamed: Sequence[str] = ()) -> Optional[Dict[str, Any]]:
    """The one cut on one input with nine in ten of the sets right each way. None separates: said too - but not when some
    values of one input do (a middle range, a choice), and nothing at all with few sets on a side."""
    h = np.asarray(holds, bool)
    yes, no = int(h.sum()), int((~h).sum())
    if min(yes, no) < SPLIT_EACH:
        return None

    def pure(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """a of those that hold and b of the others are on the side that should hold: the worst of the four shares."""
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.nan_to_num(np.min([a / yes, (no - b) / no, a / (a + b), (no - b) / (no - b + yes - a)], axis=0))
    best: Optional[Tuple[float, Dict[str, Any]]] = None
    by_values = False
    for j, c in enumerate(g.params):
        m = len(g.levels[j])
        if m < 2 or c in unnamed:
            continue
        code = g.idx[:, j]
        p, q = np.bincount(code[h], minlength=m), np.bincount(code[~h], minlength=m)
        if m > 20 and g.numeric[j]:                       # many values: in ten parts, or each value would be its own reason
            part = np.minimum(np.cumsum(p + q) * 10 // (len(h) + 1), 9)
            pp, qq = np.bincount(part, weights=p), np.bincount(part, weights=q)
        else:
            pp, qq = p.astype(float), q.astype(float)
        take = pp > qq
        by_values |= bool(pure(np.array([pp[take].sum()]), np.array([qq[take].sum()]))[0] >= SPLIT_PURE)
        if not g.numeric[j]:
            continue
        a, b = np.cumsum(p)[:-1], np.cumsum(q)[:-1]       # up to each value
        for side, s in (("low", pure(a, b)), ("high", pure(yes - a, no - b))):
            i = int(np.argmax(s))
            if s[i] >= SPLIT_PURE and (best is None or s[i] > best[0]):
                low, low_yes = int(a[i] + b[i]), int(a[i])
                here, there = (low_yes, low), (yes - low_yes, len(h) - low)
                if side == "high":
                    here, there = there, here
                best = float(s[i]), said(f"split_{side}", input=c, value=g.levels[j][i if side == "low" else i + 1], yes=here[0], of=here[1],
                                         yes2=there[0], of2=there[1])
    return best[1] if best else None if by_values else said("no_split")


# ------------------------------------------------------------------ the facts under the best

def facts(tried: np.ndarray, holds: np.ndarray, limits: bool, space: Optional[Space]) -> List[Dict[str, Any]]:
    n = int(tried.sum())
    out: List[Dict[str, Any]] = []
    if space is not None and space.sets and space.inside:
        whole = "tried_all" if space.inside == space.sets > 1 else "tried"
        out.append(said(whole, n=space.inside, of=space.sets) if space.inside >= n else
                   said("tried_all_more" if whole == "tried_all" else "tried_more", n=space.inside, of=space.sets, more=n - space.inside, all=n))
    elif n:
        out.append(said("combinations", n=n))
    if limits and n >= SPLIT_EACH and holds[tried].all():
        out.append(said("all_hold", n=n))
    return out


def same_text(col: pd.Series, v: Any) -> np.ndarray:
    from svcore.sweep.evaluate import same_value
    return np.asarray(same_value(col, v), bool)


def space_of(study: Any, values: pd.DataFrame) -> Optional[Space]:
    """The study's values to run, against the sets tried. None: no list of them, or its names are not the table's."""
    from svcore import branches, run_pool
    try:
        if branches.tree(study) is not None:             # design choices: each has its own inputs - their lists added, never multiplied
            per = []
            for path in branches.all_branches(study):
                of = np.logical_and.reduce([same_text(values[c], v) for c, v in path]) if all(c in values.columns for c, _ in path) else np.zeros(len(values), bool)
                one = space_of(branches.view(study, path), values[of].reset_index(drop=True))
                if one is None or one.sets is None:
                    return None
                per.append(one)
            both: Dict[str, List[float]] = {}
            for x in per:
                for c, vs in x.values.items():
                    both[c] = sorted({*both.get(c, []), *vs})
            return Space(sum(x.sets or 0 for x in per), sum(x.inside for x in per), both) if per else None
        pool = run_pool.of_study(study)
        if any(c not in values.columns for c in pool.names):
            return None
        raw = pool.raw
        pool.taken = {tuple(run_pool._k(_py(x)) for x in r) for r in values[pool.names].drop_duplicates().itertuples(index=False, name=None)}
        sets = pool.count()["sets"] if raw is not None and (not pool.constraints or raw <= MOST_SETS) else None
        # an input that is no longer of the list (one more column in the table) makes several sets of one: not counted against it
        inside = pool.taken_inside() if sets and len(pool.taken) == len(values) else 0
    except Exception:                        # noqa: BLE001 - a study half set up has no list yet: the count alone is said
        return None
    lists = {a.name: [float(x) for x in a.values] for a in pool.axes
             if a.values is not None and all(isinstance(x, (int, float, np.number)) and not isinstance(x, bool) for x in a.values)}
    return Space(sets, inside, lists)


# ------------------------------------------------------------------ an answer read

def _silent(why: str, facts_: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    return {"said": [], "facts": facts_ or [], "split": None, "one_value": [], "silent": why}


def first_whole(d: Dict[str, Any]) -> Optional[int]:
    """The best set: the first of the ranking when it was measured in every scenario; None: there is no best over all (C4)."""
    rank = np.asarray(d["#rank"], float)
    i = int(np.nanargmin(rank)) if np.isfinite(rank).any() else None
    return i if i is not None and d["#complete"][i] == 1 else None


def conclude(p: Prepared, a: Dict[str, Any], q: Dict[str, Any], space: Optional[Space] = None) -> Dict[str, Any]:
    """{said: at most three sentences, facts, split, silent: why nothing was looked for ("" - it was)} of an answer
    (svcore/sweep/evaluate.py), on what it counts."""
    from svcore.sweep.evaluate import grid_of, source_of
    d = a["data"]
    if p.n_sets > MOST_SETS:
        return _silent("too_many")
    holds, covered = d["#holds"] == 1, tried_sets(d)
    own = p.params
    if q.get("options") or p.df[own].iloc[p.first_row].isna().any(axis=None):
        f = facts(covered, holds, bool(q.get("conditions")), space)                   # (how many were tried is known all the same)
        return _silent("options", [x for x in f if x["code"] != "all_hold"])           # a set of one design choice is no neighbour of another's
    src = source_of(p.asked[0] if p.asked else p.df)
    unnamed = [src] if src else []
    g = grid_of(p)
    best = first_whole(d)
    limits = bool(q.get("conditions"))
    values = pd.DataFrame({c: d[c] for c in own})
    f = facts(covered, holds, limits, space)
    if no_star(a.get("warnings")):
        return _silent("runs_missing", [x for x in f if x["code"] != "all_hold"])
    if (np.asarray(d["#covered"]) < p.n_combos).any():
        return _silent("scenarios_missing", [x for x in f if x["code"] != "all_hold"])
    apart = split(g, holds, unnamed) if limits else None
    out = {"said": [], "facts": f, "split": apart, "one_value": one_value(g, holds, unnamed) if apart and apart["code"] == "no_split" else [], "silent": ""}
    objs = q.get("objectives") or []
    many = len(objs) >= 2 and "#score" in d
    if best is None:
        return {**out, "silent": "none_hold" if limits and not holds.any() else "no_goal"}
    if q.get("rankBy") == "pareto" and len(objs) >= 2:
        return {**out, "silent": "pareto"}
    if q.get("robust"):                                   # ranked by the worst around each set: its own rule
        return {**out, "silent": "robust"}
    goal = q.get("goal") or {}
    y = -np.asarray(d["#score"], float) if many else np.asarray(d["#goal"], float) * (1 if goal.get("direction", "max") == "min" else -1)
    out["said"] = read(values, y, holds, "#score" if many else str(goal.get("column")), p.mc is not None and not p.mc.silent, unnamed, g)
    return out


def _tried_of(study: Any, r: Dict[str, Any]) -> np.ndarray:
    """Per row of a study's ranking: run, whatever came of it (as evaluate.tried_sets)."""
    from svcore import run_pool
    from svcore import study as studies
    ran = run_pool.taken_sets(study, r["shared"], sorted(studies.round_choice(study, "not_counted")), ran=True)
    return np.array([any(t["covered"] for t in x["tables"]) or tuple(run_pool._k(x["values"].get(c)) for c in r["shared"]) in ran for x in r["rows"]], bool)


def of_rank(study: Any, r: Dict[str, Any]) -> Dict[str, Any]:
    """The same of a study's ranking (svcore/sweeps_common.rank): its rows as sets, their score as the goal."""
    rows = r["rows"]
    values = pd.DataFrame([x["values"] for x in rows], columns=r["shared"])
    if not len(rows) or len(rows) > MOST_SETS or not r["shared"]:
        return _silent("too_many" if rows else "no_goal")
    if r.get("options") or values.isna().any(axis=None) or any(t["local"] for x in rows for t in x["tables"]):
        tried = _tried_of(study, r)
        return _silent("options", facts(tried, np.zeros(len(rows), bool), False, space_of(study, values[tried])))
    g = Grid(None, values)
    holds = np.array([bool(x["feasible"]) for x in rows])
    tried = _tried_of(study, r)
    best = next((i for i, x in enumerate(rows) if x["rank"] == 1), None)
    limits = any(t.constraints for t in study.tables)
    f = facts(tried, holds, limits, space_of(study, values[tried]))
    if no_star(r.get("warnings")):
        return _silent("runs_missing", [x for x in f if x["code"] != "all_hold"])
    if r["incomplete"] or any(t["status"] == "not_run" for x in rows for t in x["tables"]):
        return _silent("scenarios_missing", [x for x in f if x["code"] != "all_hold"])
    apart = split(g, holds) if limits else None
    out = {"said": [], "facts": f, "split": apart, "one_value": one_value(g, holds) if apart and apart["code"] == "no_split" else [], "silent": ""}
    obj = study.tables[0].objective
    if best is None or not obj.expr.strip():
        return {**out, "silent": "none_hold" if best is None else "no_goal"}
    if r["mode"] == "pareto":
        return {**out, "silent": "pareto"}
    from svcore.objective import terms
    y = np.array([np.nan if x["score"] is None else x["score"] for x in rows], float) * (1 if obj.sense == "min" else -1)
    name = "#score" if terms(obj) else column_of(obj.expr) or readable(obj.expr.strip())
    out["said"] = read(values, y, holds, name, bool(r.get("monteCarlo")), (), g)
    return out
