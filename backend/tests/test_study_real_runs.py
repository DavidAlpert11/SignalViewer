"""The runs of a study that stay real, of each kind one: programs that are processes, with the clock of the wall. All the others run on the tests' own
computer (study_clock.py), which cannot show that a process is started, ended with its children, or killed. SV_REAL_RUNS=1 runs every one that way."""
import glob
import json
import os
import re

import pytest
from study_clock import no_waiting, real  # noqa: F401
from study_recorder import PER_RUN, differ, read, run_case, study

from svcore import loop
from svcore import study as S

HERE = os.path.dirname(os.path.abspath(__file__))
REAL = {
    "test_study_real_runs.py": {
        "test_a_real_run_leaves_what_it_left_in_1_64": "an own program, one run at a time, a failed one sent again; a farm's queue, asked; a wrapper",
        "test_the_studys_own_command_line_in_real_processes": "the pool of processes of {{study_cli}}, to its end"},
    "test_launcher_run.py": {"test_a_time_limit_per_run_stops_it_and_says_so": "a run ended at its time limit, two at a time"},
    "test_round_end.py": {"test_a_round_stopped_halfway_then_merged": "merged while two of four runs still work"},
    "test_rb1_wrap_timeout.py": {"test_a_hung_wrap_run_is_ended_at_its_limit_and_said": "a run of {{study_cli}} wrap ended at its own limit, with its child"},
    "test_launcher_ends.py": {
        "test_the_queue_check_turns_a_run_gone_from_the_queue_into_missing": "a farm: results that come later, a run that waits in the queue and leaves it",
        "test_stop_now_ends_a_wrapper_and_the_runs_it_started": "Stop now: a wrapper ended with its children",
        "test_study_cli_wrap_is_a_process_with_the_round_time_limit": "{{study_cli}} wrap as a process of its own, ended at the round's limit"},
    "test_stop_continue.py": {
        "test_stop_now_ends_the_study_command_line_pool_at_once": "Stop now: the pool's processes ended",
        "test_after_a_stopped_round_the_loop_sends_what_did_not_run_then_goes_on": "stopped in the middle, then continued"},
    "test_night.py": {
        "test_killed_in_a_round_goes_on_with_exactly_the_missing": "the program that ran the round is killed; the missing are run",
        "test_died_after_the_last_run_and_before_the_rounds_end": "... killed before the round's end is written",
        "test_a_file_cut_by_the_power_is_no_result": "... with a result half written"},
    "test_late_results.py": {"test_the_app_closed_while_it_waited_for_the_last_results": "... while it waited for results that come late"},
    "test_results_kept.py": {"test_a_run_that_ended_after_the_app_was_killed_is_read": "... and its runs went on without it"},
    "test_study_commands.py": {"test_stop_a_loop_of_another_program": "stopped from another program"},
}


def test_the_list_is_the_tests_that_are_marked():
    found = {}
    for f in glob.glob(os.path.join(HERE, "test_*.py")):
        with open(f, encoding="utf-8") as h:
            names = re.findall(r"(?m)^@real\n(?:@[^\n]*\n)*def (\w+)\(", h.read())
        if names:
            found[os.path.basename(f)] = set(names)
    assert found == {f: set(x) for f, x in REAL.items()}


@real
@pytest.mark.parametrize("case", ["a run's own command", "a farm's command per run", "a wrapper"])
def test_a_real_run_leaves_what_it_left_in_1_64(tmp_path, case):
    d = differ(read(os.path.join(HERE, "data", "studies_1_64.json.gz"))[case], run_case(case, str(tmp_path)))
    assert not d, "\n".join(map(str, d[:12]))


@real
def test_the_studys_own_command_line_in_real_processes(tmp_path):
    path = study(str(tmp_path), {**PER_RUN, "local_workers": 2, "submit": ["{{study_cli}}", "wrap", "{{study_dir}}/one.py", "{{params_file}}"]}, {})
    out = loop.run_round(S.load(path))
    assert out["status"]["counts"] == {"submitted": 0, "done": 4, "failed": 1, "missing": 0}             # (a = 5 fails the first time)
    rec = json.loads((tmp_path / "next" / "round_1" / "submit.json").read_text(encoding="utf-8"))
    assert sorted(rec["exit_codes"].values()) == [0, 0, 0, 0, 1] and rec["ended"]["reason"] == "runs_ended"
    assert sorted(x.split(",")[:2] for x in (tmp_path / "next" / "collected_T1.csv").read_text().splitlines()[1:]) == [["1", str(i)] for i in range(1, 6)]
