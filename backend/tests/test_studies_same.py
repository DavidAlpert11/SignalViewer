"""ARCH-2: a study run by each engine in each way of running leaves what it left in 1.64 - its file, the folders, the commands, the tables, the report
(study_recorder.py wrote them down before the engine was cut in parts). On the tests' own computer (study_clock.py): what a program does and what
is made of it is the same; that it is a process is shown by the tests marked `@real` (the list: test_study_real_runs.py).
The engines with the app's own examples: test_study_cases.py, test_every_engine_with_every_run_mode."""
import os

import pytest
from study_clock import no_waiting  # noqa: F401
from study_recorder import CASES, WAYS, differ, read, record

WAS = read(os.path.join(os.path.dirname(__file__), "data", "studies_1_64.json.gz"))


def test_every_case_was_written_down():
    assert set(CASES) <= set(WAS)


@pytest.mark.parametrize("case", list(WAYS))
def test_a_study_leaves_what_it_left_in_1_64(case):
    d = differ(WAS[case], record(case))
    assert not d, "\n".join(map(str, d[:12]))
