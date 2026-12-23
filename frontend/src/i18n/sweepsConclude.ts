/* What the table says (SF-8): the server's sentences (backend/svcore/sweep/conclude.py) by their code - cc_<code> with
   its arguments. The same English as the server's; the automatic report takes both from here (tools/report_words.py). */
export const en = {
  cc_few: "Only {n} combinations for {k} inputs: the best of these, not yet the optimum.",
  cc_chance: "No input shows a clear effect on {goal}: this best may be luck. Run it again, and the ones beside it.",
  cc_edge_high: "{goal} is still improving at {input} = {value}, the highest tried. If it can go higher, try.",
  cc_edge_low: "{goal} is still improving at {input} = {value}, the lowest tried. If it can go lower, try.",
  cc_edges: "{goal} is still improving where the values tried end: {at}. If they can go further, try.",
  cc_idle: "{input} hardly changes {goal} (at most {most}) between {lo} and {hi}: keep one value and save runs.",
  cc_idle_words: "{input} hardly changes {goal} (at most {most}) in any of its values: keep one and save runs.",
  cc_idles: "{inputs} hardly change {goal} (each at most {most}): keep one value of each and save runs.",
  cc_together: "The best {a} depends on {b}: {a1} at {b} = {b1}, {a2} at {b} = {b2}. Change them together.",
  cc_score: "the score",
  cc_tried: "{n} of {of} possible combinations were tried.",
  cc_tried_more: "{n} of {of} possible combinations were tried, and {more} outside the values to run.",
  cc_combinations: "{n} combinations were tried.",
  cc_beside: "{n} of the {of} combinations one step from the best were run.",
  cc_all_hold: "All {n} hold: the limits rule nothing out.",
  cc_split_low: "{input} separates them: up to {value}, {yes} of {of} hold; above it, {yes2} of {of2}.",
  cc_split_high: "{input} separates them: from {value}, {yes} of {of} hold; below it, {yes2} of {of2}.",
  cc_no_split: "No single input separates those that hold from those that do not.",
};
