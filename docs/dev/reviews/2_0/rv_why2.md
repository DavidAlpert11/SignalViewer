R2 466f4ae. suspects: next round run numbers vs numbers_used; flaky unseeded program; stale() ignores files program reads; status poll cost
old ones all fixed except: majority of 3 w/ a 4th innocent -> "no single input"; x and (y or z): only x named "with others"(ok). misc: 6 at once with cores=1 -> check
noise: wrong <=0.5% of answers at all levels; silent K14: 5% 14, 10% 72, 15% 96
NEW BLOCKER proved new1.py: caching prog: search uses numbers 3..10, next round gets 3,4,5 -> kt=7 miss 15 (true 71), 8->36 (81), 9->35 (91). round numbering ignores numbers_used.
cores ok: 2 studies 6 at once total (was 12), listed
flaky.py: unseeded, 1 run in 100 off by gap: 254/979 answers wrong; 1 in 50: 426/966. extra seeds fail (A one, B another): 10% noise 324/1008 answers wrong, 15% 371/598.
better.py: MAD of all mixtures + 4 fresh seeds for suspects: K14 10% noise one/together/either 100% right 52-60 runs (0 wrong); 20% 80-90% right; worst wrong .9% (K24, outliers)
mutations: 15 of 17 now caught; "floor random" .22->.1 and "default goal" (equivalent: goal is listed first) survive
stale.py: model file the program reads changed -> stale False. status: 100k rows 10 answers 5-8 s, polled
builder's rule 10%: 28% right, 34 runs mean
status linear: 0:0.01s 1:0.7 10:6.1 (100k rows)
UI two-pair fixed (proved)
