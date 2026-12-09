"""The examples' recordings, written by code (owner, 2026-11-18: no heavy example files in the packages).

Every recording of `examples/` that is made by one of the generators here is listed in GENERATED. The repository
keeps the files (tests, the docs and running from source use them as they are); the packages leave them out
(tools/make_pypi.py, SignalViewer.spec, tools/make_windows_portable.py) and the app writes them on first use
(app/routes/fs.py: /api/examples/{id}/prepare). The generators are deterministic: they write the recordings in git - the CSV files byte for byte, the binary
ones (.bin, .parquet, .mat) with the same signals and values (another system's math library can differ in the last
bit, so their bytes can) - backend/tests/test_example_data.py checks it.
`tools/make_*.py` run the same modules from the command line.
"""
import contextlib
import importlib.util
import io
import os
from typing import Callable, Dict, List, Sequence, Tuple

# the repository's examples folder: the default of the command-line tools (meaningless inside a package)
REPO_EXAMPLES = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "examples"))


def _csv_examples(root: str) -> None:
    from . import make_demo_data
    make_demo_data.csv_examples(root)


def _copter(root: str) -> None:
    from . import make_example_bin
    make_example_bin.main(os.path.join(root, "copter_flight.bin"))


def _bench(root: str) -> None:
    from . import make_bench_example
    make_bench_example.main(os.path.join(root, "bench"))


def _sim_vs_flight(root: str) -> None:
    from . import make_sim_vs_flight
    make_sim_vs_flight.main(os.path.join(root, "sim_vs_flight"))


def _investigate(root: str) -> None:
    from . import make_investigation_demo
    make_investigation_demo.main(os.path.join(root, "investigate"))


def _folder(root: str) -> None:
    from . import make_folder_example
    make_folder_example.main(os.path.join(root, "folder_of_flights"))


def _local_frames(root: str) -> None:
    from . import make_local_objects_fixture
    make_local_objects_fixture.main(root)


def _three_objects(root: str) -> None:
    from . import make_objects_fixture
    make_objects_fixture.main(root)


def _report_demo(root: str) -> None:
    from . import make_report_demo
    make_report_demo.main(os.path.join(root, "report_demo"))


def _serial_link(root: str) -> None:
    from . import make_serial_link
    make_serial_link.main(os.path.join(root, "serial_link"))


def _channel(root: str) -> None:
    from . import make_channel
    make_channel.main(os.path.join(root, "channel"))


def _gps_nmea(root: str) -> None:
    from . import make_gps_nmea
    make_gps_nmea.main(os.path.join(root, "gps_nmea"))


def _simulation(root: str) -> None:
    from . import make_simulation_examples
    make_simulation_examples.main(os.path.join(root, "simulation"))


def _engine_dyno(root: str) -> None:
    from . import make_engine_dyno
    make_engine_dyno.main(os.path.join(root, "engine_dyno"))


def _mission_assumptions(root: str) -> None:
    from . import make_mission_assumptions
    make_mission_assumptions.main(os.path.join(root, "sweeps"))


def _payload_transfer(root: str) -> None:
    from . import make_payload_transfer
    make_payload_transfer.main(os.path.join(root, "sweeps"))


def _automations(root: str) -> None:
    from . import make_automations_example
    make_automations_example.main(root)


def _gnc(root: str) -> None:
    from . import make_automations_example
    make_automations_example.gnc_example(root)


def _bridge(root: str) -> None:
    from . import make_bridge_inspection
    make_bridge_inspection.main(os.path.join(root, "bridge_inspection"))


def _ballistics(root: str) -> None:
    from . import make_ballistics
    make_ballistics.main(os.path.join(root, "ballistics"))


_MC = [f"simulation/montecarlo/mc_m{m}_f{f}_s{s}.csv" for m in ("0.8", "1", "1.3") for f in ("0.6", "1") for s in range(1, 5)]

_FOLDER = [f"folder_of_flights/X8-{v}_2026-{d}.bin" for v, d in (
    ("A", "09-02"), ("A", "09-09"), ("A", "09-16"), ("A", "09-23"), ("A", "09-30"), ("A", "10-07"),
    ("B", "09-05"), ("B", "09-19"), ("B", "10-03"), ("B", "10-17"))]

# (the files it writes, relative to the examples folder; the Python packages it needs; the writer)
GENERATORS: List[Tuple[Sequence[str], Sequence[str], Callable[[str], None]]] = [
    (["uav_flight.csv", "uav_flight_windy.csv", "run_012.csv", "run_013.csv", "run_014.csv"], [], _csv_examples),
    (["copter_flight.bin"], [], _copter),
    (["bench/pump_run_07.parquet"], ["pandas", "pyarrow"], _bench),
    (["sim_vs_flight/sim_attitude_doublets.mat", "sim_vs_flight/flight_attitude_doublets.bin"], ["scipy"], _sim_vs_flight),
    (["investigate/heavy_payload.csv", "investigate/light_payload.csv"], [], _investigate),
    (_FOLDER, [], _folder),
    (["ardupilot_lanes.csv", "local_frames.csv"], [], _local_frames),
    (["three_objects.csv"], [], _three_objects),
    (["report_demo/mission_ref.csv", "report_demo/mission_gust.csv"], [], _report_demo),
    (["serial_link/link_tx_rx.csv", "serial_link/link_mixed.csv", "serial_link/link_columns.csv",
      "serial_link/link_tx.svmsg.json", "serial_link/link_rx.svmsg.json", "serial_link/sensor_uart.csv",
      "serial_link/sensor.svmsg.json"], [], _serial_link),
    (["gps_nmea/receiver.nmea", "gps_nmea/receiver_uart.csv"], [], _gps_nmea),
    # CH5: one link recorded twice, every anomaly kind injected - the channel's anomalies compared across files
    (["channel/link_run1.csv", "channel/link_run2.csv"], [], _channel),
    # CC16: simulations of any kind - a Simulink servo, an HDF5 process, a Monte-Carlo folder, a model against its test
    (["simulation/servo_step.mat", "simulation/process_plant.h5", "simulation/cruise_sim.csv", "simulation/cruise_test.csv",
      *_MC], ["scipy", "h5py"], _simulation),
    # AU4: one platform named the way the app recognises by itself - every *Found in this file* find
    (["automations/platform_run.csv"], [], _automations),
    # N13 / N16: the chain end to end - 6-DOF, its model file, sensors, navigation, guidance, control, servos, mixer - a fault in each
    (["gnc_end_to_end/mission_run.csv", "gnc_end_to_end/mission_run.model.json"], [], _gnc),
    # TB6: an engine swept over speed and load - the contour map and the histogram's example
    (["engine_dyno/dyno_sweep.csv"], [], _engine_dyno),
    # TR1: a tuning chosen for one payload, run at the others - Sweeps' Across a column
    (["sweeps/payload_transfer.csv", "sweeps/payload_transfer.svsweep"], [], _payload_transfer),
    # TR9: a tuning chosen for a planned mission - three working assumptions, every combination of them
    (["sweeps/mission_assumptions.csv", "sweeps/mission_assumptions.svsweep"], [], _mission_assumptions),
    # IN3: a multirotor inspects a bridge - a simulation, 12 Monte-Carlo runs and the field test, all judged by one site file
    (["bridge_inspection/site.json", "bridge_inspection/bridge.obj", "bridge_inspection/sim_run.csv", "bridge_inspection/field_test.csv",
      *[f"bridge_inspection/montecarlo/mc_{k:02d}.csv" for k in range(1, 13)]], [], _bridge),
    # a lecture in exterior ballistics: a point-mass model in vacuum, as tested, as fired (a radar's track) and with the
    # met message; a firing table for Sweeps; the lecture's layout and written report (the model's source beside them is
    # a file of its own, examples/ballistics/ballistic_model.py - a test keeps it equal to svcore's)
    ([f"ballistics/{n}" for n in ("vacuum.csv", "model_nominal.csv", "radar_track.csv", "model_with_met.csv", "firing_table.csv",
                                  "firing_table.svsweep", "lecture.template.json", "lecture.template.he.json", "lecture_report.md",
                                  "lecture_report.he.md")], [], _ballistics),
]
GENERATED: Dict[str, int] = {f: i for i, (files, _, _) in enumerate(GENERATORS) for f in files}


def can_write(rel: str) -> bool:
    """Whether this file is made here and everything its generator needs is installed (signalviewer-lite has
    no pyarrow: no Parquet example there)."""
    i = GENERATED.get(rel.replace("\\", "/"))
    return i is not None and all(importlib.util.find_spec(m) is not None for m in GENERATORS[i][1])


def write(rels: Sequence[str], root: str) -> None:
    """Write these files (and their generators' other files) under `root`, each generator once."""
    for i in sorted({GENERATED[r.replace("\\", "/")] for r in rels}):
        with contextlib.redirect_stdout(io.StringIO()):            # the tools' progress lines: not the app's
            GENERATORS[i][2](root)


def ignore_generated(root: str, *patterns: str) -> Callable[[str, List[str]], List[str]]:
    """`shutil.copytree(root, ..., ignore=...)` for a package's copy of the examples folder: the generated files
    left out (and names matching `patterns`, as shutil.ignore_patterns)."""
    import shutil
    others = shutil.ignore_patterns(*patterns)

    def ignore(folder: str, names: List[str]) -> List[str]:
        rel = os.path.relpath(folder, root)
        made = [n for n in names if os.path.normpath(os.path.join(rel, n)).replace(os.sep, "/") in GENERATED]
        return sorted(set(made) | set(others(folder, names)))
    return ignore
