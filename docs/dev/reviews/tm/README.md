# TM - the five reviewers (2026-12-14)

The owner asked five reviewers - an academic, an engineer, a manager, a marketing person and a quality engineer - how
reports should look, and had them agree (three rounds). `consensus_final.md` is the signed agreement (copied into
`docs/dev/SPEC_TEST_METHOD.md` ★); the other files are each reviewer's round-1 view, to brief them again.

**Owner, 2026-12-14: before the release the same five reviewers must agree with what was built.** Give each one its
own file, `consensus_final.md`, and real reports made by the current code (the automatic report of
`examples/copter_flight.bin` with and without `--profile drone`, `examples/homework/step_measured.csv`,
`examples/bench/pump_run_08.parquet`, the sim_vs_flight pair, a folder of runs, a `--against` report). Each one answers:
does the build meet the agreement - yes, or what must change. Fix what they ask, show them again, until all five sign.
Record the verdicts in `signoff.md` here.
