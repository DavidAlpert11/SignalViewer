1 proved pure: 6378137 m base, gap 3, noise 1, no seed col: 720/925 answers name wrong input; tol=1e-6*|value| (which_input investigate tol)
2 proved: gate function -> "x did it: 100%" though A with only x = A, z needed & shown 0%
3 proved: _same abs_tol=1e-12: 1pF vs 1.5pF treated as same -> "Only R differs" / "No input differs"
4 OR -> "did it together" though each enough alone
5 cancel -> "x did it: 10000%" nothing about z -9900%
6 read: runs don't take jobs slot
7 proved /tmp/rvw/noise.py: wrong (extra innocent) name, 1500 searches each: K14 noise 10%:1.7% of all, 15%: 6.2% (24.5% of answers), 20%: 5.9% (55% of answers); K24 15% 9.1%. ACCURACY 5% holds (0). comment line NAMED_* false claim
8 proved real CLI (/tmp/rvw/real.py): NaN output -> "The study has no recording '4dd33c63a6'." exit 1
9 proved: goal "miss*2+fuel*3" -> silently judged on first column miss: kt 100% (true goal: kt 57 kp 43); _default uses tables[0] too
10 proved: big base real CLI: kt and kp did it (kp 0 effect), "same values gave same result" false; values print 6.37814e+06
11 1.65.1 round trip OK. Read: said()/report/Answer never say date nor run numbers nor input values of A,B
12 proved (scen2.py): --output nosuch -> silently runs on miss, exit 0. scenario wind=10 picked silently: kp did it 100%; at wind 0/5 it's kt. program changed since: kept answer unmarked. One input + program changed between rounds: "Only kt differs" 10 -> 110.1 though kt moves 0.1. pF real CLI same.
13 stop/kill/twice OK. folders recorded_N x2-3 per question never removed (7 after 4 asks)
14 BLOCKER proved cache.py: program that keeps results by {{run_index}} (cache/skip if exists): mixtures reuse numbers 1..N of study's runs (and restart at 1 each batch) -> "kp and q did it together", kt 0% ; truth kt 95%
15 mutations (copy /tmp/rvw/mut) surviving all 15 tests: B's repeat not checked; 10-scatter gate->3; floor 3*sigma removed; tol sigma; 'same' state removed; pair() picks min instead of max; recording of proofs off; KEPT; default goal; abs_tol; unexplained_noise; over line; exact line
16 suspect UI: pair 1 running, tick others, press Why -> gets pair 1's progress and answer unlabeled (WhyDifferent.tsx fresh/done ignores asked.sets). to prove
16 PROVED UI (/tmp/rvw/ui test_rv): second pair (48/9/7, true: mass 65%) got first pair's "angle did it 93%"
17 proved misc.py: two searches with cores setting=1, local_workers 6 -> 12 processes at once, 0 entries in running list
18 docs/command-line.md:654 paragraph of study-why splits study-record's text
