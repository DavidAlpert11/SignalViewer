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
SHIPPED_ENV = "SV_EXAMPLES"


def shipped_dir() -> str:
    """The folder this installation keeps the examples' own files in (the recordings written here are not there).
    SV_EXAMPLES when it names a folder (run.py sets it in the PyInstaller packages, the pip launcher in a pip install);
    else found beside the code, never from the working folder: PyInstaller <bundle>/svcore -> <bundle>/examples, pip
    signalviewer/_core/svcore -> _core/examples, the source and the Windows portable <root>/backend/svcore ->
    <root>/examples. A SV_EXAMPLES that names no folder (one inherited from another copy of the app) is passed over."""
    env = os.environ.get(SHIPPED_ENV, "").strip()
    beside = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "examples"))
    for d in (env, beside, REPO_EXAMPLES):
        if d and os.path.isdir(d):
            return os.path.abspath(d)
    return REPO_EXAMPLES            # none: the place a message names (fs.py says what is missing and what to do)


def _csv_examples(root: str) -> None:
    from . import make_demo_data
    make_demo_data.csv_examples(root)


def _copter(root: str) -> None:
    from . import make_example_bin
    make_example_bin.main(os.path.join(root, "copter_flight.bin"))


def _ardupilot(root: str) -> None:
    from . import make_ardupilot_example
    make_ardupilot_example.main(root)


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


def _serial_link_example(root: str) -> None:
    from . import make_serial_link_example
    make_serial_link_example.main(os.path.join(root, "serial_link"))


def _channel(root: str) -> None:
    from . import make_channel
    make_channel.main(os.path.join(root, "channel"))


def _gps_nmea(root: str) -> None:
    from . import make_gps_nmea
    make_gps_nmea.main(os.path.join(root, "gps_nmea"))


def _gps_drive(root: str) -> None:
    from . import make_gps_drive
    make_gps_drive.main(os.path.join(root, "gps_nmea"))


def _can_bus(root: str) -> None:
    from . import make_can_bus
    make_can_bus.main(os.path.join(root, "can_bus"))


def _simulation(root: str) -> None:
    from . import make_simulation_examples
    make_simulation_examples.main(os.path.join(root, "simulation"))


def _servo_layout(root: str) -> None:
    from . import make_servo_layout
    make_servo_layout.main(os.path.join(root, "simulation"))


def _param_change(root: str) -> None:
    from . import make_param_change
    make_param_change.main(os.path.join(root, "param_change"))


def _nav_fault(root: str) -> None:
    from . import make_nav_fault
    make_nav_fault.main(os.path.join(root, "nav_fault"))


def _engine_dyno(root: str) -> None:
    from . import make_engine_dyno
    make_engine_dyno.main(os.path.join(root, "engine_dyno"))


def _drone_tuning(root: str) -> None:
    from . import make_drone_tuning
    make_drone_tuning.main(os.path.join(root, "sweeps"))


def _drones(root: str) -> None:
    from . import make_drones
    make_drones.main(os.path.join(root, "drones"))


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


def _gnc_split(root: str) -> None:
    from . import make_gnc_split
    make_gnc_split.main(root)


_GNC_SPLIT = ["%s_%s.csv" % (s, p) for s in ("nominal", "gusty", "faults") for p in ("6dof", "sensors", "nav", "guidance", "control")] + \
    ["%s.model.json" % s for s in ("nominal", "gusty", "faults")]


def _gnc_layout(root: str) -> None:
    from . import make_gnc_layout
    make_gnc_layout.main(os.path.join(root, "gnc_end_to_end"))


def _bridge(root: str) -> None:
    from . import make_bridge_inspection
    make_bridge_inspection.main(os.path.join(root, "bridge_inspection"))


def _bridge_layout(root: str) -> None:
    from . import make_bridge_layout
    make_bridge_layout.main(os.path.join(root, "bridge_inspection"))


def _inspection_local(root: str) -> None:
    from . import make_inspection_local
    make_inspection_local.main(os.path.join(root, "inspection_local"))


def _multirate(root: str) -> None:
    from . import make_multirate
    make_multirate.main(os.path.join(root, "multirate"))


def _homework(root: str) -> None:
    from . import make_homework
    make_homework.main(os.path.join(root, "homework"))


def _ballistics(root: str) -> None:
    from . import make_ballistics
    make_ballistics.main(os.path.join(root, "ballistics"))


_MC = [f"simulation/montecarlo/mc_m{m}_f{f}_s{s}.csv" for m in ("0.8", "1", "1.3") for f in ("0.6", "1") for s in range(1, 5)]

_FOLDER = [f"folder_of_flights/X8-{v}_2026-{d}.bin" for v, d in (
    ("A", "09-02"), ("A", "09-09"), ("A", "09-16"), ("A", "09-23"), ("A", "09-30"), ("A", "10-07"),
    ("B", "09-05"), ("B", "09-19"), ("B", "10-03"), ("B", "10-17"))] + ["folder_of_flights/measures.json", "folder_of_flights/README.md"]

# (the files it writes, relative to the examples folder; the Python packages it needs; the writer)
GENERATORS: List[Tuple[Sequence[str], Sequence[str], Callable[[str], None]]] = [
    (["uav_flight.csv", "uav_flight_windy.csv", "run_012.csv", "run_013.csv", "run_014.csv"], [], _csv_examples),
    (["copter_flight.bin"], [], _copter),
    # EX: the flight log's layout (tabs and map objects) and written report, one per language, for the first-look example
    (["ardupilot/flight.template.json", "ardupilot/flight.template.he.json", "ardupilot/flight_report.md",
      "ardupilot/flight_report.he.md"], [], _ardupilot),
    (["bench/pump_run_07.parquet", "bench/pump_run_08.parquet", "bench/pump_run_08.checks.json", "bench/pump_run_08.template.json",
      "bench/pump_run_08.template.he.json", "bench/pump_run_08_report.md", "bench/pump_run_08_report.he.md"], ["pandas", "pyarrow"], _bench),
    (["sim_vs_flight/sim_attitude_doublets.mat", "sim_vs_flight/flight_attitude_doublets.bin",
      "sim_vs_flight/sim_vs_flight.template.json", "sim_vs_flight/sim_vs_flight.template.he.json",
      "sim_vs_flight/sim_vs_flight_report.md", "sim_vs_flight/sim_vs_flight_report.he.md"], ["scipy"], _sim_vs_flight),
    # EX: three runs (the first two fixtures of many tests), the layout and its report
    ([f"investigate/{n}" for n in ("heavy_payload.csv", "light_payload.csv", "heavy_payload_new_props.csv", "investigate.template.json",
                                   "investigate.template.he.json", "investigate_report.md", "investigate_report.he.md")], [], _investigate),
    (_FOLDER, [], _folder),
    (["ardupilot_lanes.csv", "local_frames.csv"], [], _local_frames),
    (["three_objects.csv"], [], _three_objects),
    # a test mission flown twice, a requirements file beside each run, the layout (en + he) and the written report
    ([f"report_demo/{n}" for n in ("mission_ref.csv", "mission_gust.csv", "mission_ref.checks.json", "mission_gust.checks.json",
                                   "mission.template.json", "mission.template.he.json", "mission_report.md", "mission_report.he.md")],
     [], _report_demo),
    (["serial_link/link_tx_rx.csv", "serial_link/link_mixed.csv", "serial_link/link_columns.csv",
      "serial_link/link_tx.svmsg.json", "serial_link/link_rx.svmsg.json", "serial_link/sensor_uart.csv",
      "serial_link/sensor.svmsg.json"], [], _serial_link),
    # EX: the serial-link example's own files - a battery controller to repair, the next day's recording, the decoding
    # template, the layout and its report (en / he)
    ([f"serial_link/{n}" for n in ("power_uart.csv", "power.svmsg.json", "link_tx_rx_day2.csv", "link.svdecode.json",
                                   "link.template.json", "link.template.he.json", "link_report.md", "link_report.he.md")],
     [], _serial_link_example),
    (["gps_nmea/receiver.nmea", "gps_nmea/receiver_uart.csv"], [], _gps_nmea),
    # EX: the GPS example - a city drive under a bridge (NMEA), its serial port for the minute around it, its checks,
    # the layout and its report (en / he)
    ([f"gps_nmea/{n}" for n in ("city_drive.nmea", "city_drive_uart.csv", "city_drive.checks.json", "city_drive.template.json",
                                "city_drive.template.he.json", "city_drive_report.md", "city_drive_report.he.md")], [], _gps_drive),
    # EX: a car's CAN bus (candump .log) with its DBC and checks - a wheel-speed sensor drops out; the layout, its report
    ([f"can_bus/{n}" for n in ("vehicle.log", "vehicle.dbc", "vehicle.checks.json", "vehicle.template.json", "vehicle.template.he.json",
                               "vehicle_report.md", "vehicle_report.he.md")], [], _can_bus),
    # CH5: one link recorded twice, every anomaly kind injected - the channel's anomalies compared across files
    (["channel/link_run1.csv", "channel/link_run2.csv"], [], _channel),
    # CC16: simulations of any kind - a Simulink servo, an HDF5 process, a Monte-Carlo folder, a model against its test
    (["simulation/servo_step.mat", "simulation/process_plant.h5", "simulation/cruise_sim.csv", "simulation/cruise_test.csv",
      *_MC, "simulation/montecarlo/measures.json", "simulation/montecarlo/checks.json"], ["scipy", "h5py"], _simulation),
    # EX: the servo example's layout (en + he) and written report; opens on servo_step.mat + process_plant.h5
    (["simulation/servo_step.template.json", "simulation/servo_step.template.he.json", "simulation/servo_step_report.md",
      "simulation/servo_step_report.he.md"], [], _servo_layout),
    # AU4: one platform named the way the app recognises by itself - every *Found in this file* find
    (["automations/platform_run.csv"], [], _automations),
    # N13 / N16: the chain end to end - 6-DOF, its model file, sensors, navigation, guidance, control, servos, mixer - a fault in each
    (["gnc_end_to_end/mission_run.csv", "gnc_end_to_end/mission_run.model.json"], [], _gnc),
    # RG4: one simulation in five files (6-DOF, sensors, navigation, guidance, control), three scenarios, each its model file
    ([f"gnc_split/{n}" for n in _GNC_SPLIT], [], _gnc_split),
    # EX: the end-to-end example's layout (en + he) and written report; opens on mission_run.csv
    ([f"gnc_end_to_end/{n}" for n in ("mission_run.template.json", "mission_run.template.he.json", "mission_run_report.md",
                                      "mission_run_report.he.md")], [], _gnc_layout),
    # TB6: an engine swept over speed and load - the contour map and the histogram's example; EX: its run-up's vibration
    # at 2 kHz (spectra, envelope), the layout and its report
    ([f"engine_dyno/{n}" for n in ("dyno_sweep.csv", "runup_vibration.csv", "engine_dyno.template.json", "engine_dyno.template.he.json",
                                   "engine_dyno_report.md", "engine_dyno_report.he.md")], [], _engine_dyno),
    # EX: "which settings hold" - a drone's roll controller, 45 parameter sets x 18 scenarios; its study (opens on Results)
    # and the finer second sweep (the Merge example)
    (["sweeps/drone_tuning.csv", "sweeps/drone_tuning_refine.csv", "sweeps/drone_tuning.svsweep"], ["pandas"], _drone_tuning),
    # W14: one gain set for three drones (the smart-sweep demo's second study)
    ([f"drones/{n}" for n in ("drone_a.csv", "drone_b.csv", "drone_c.csv", "drones.svstudy.json")], [], _drones),
    # TR1: a tuning chosen for one payload, run at the others - Sweeps' Across a column
    (["sweeps/payload_transfer.csv", "sweeps/payload_transfer.svsweep"], [], _payload_transfer),
    # TR9: a tuning chosen for a planned mission - three working assumptions, every combination of them
    (["sweeps/mission_assumptions.csv", "sweeps/mission_assumptions.svsweep"], [], _mission_assumptions),
    # IN3: a multirotor inspects a bridge - a simulation, 12 Monte-Carlo runs and the field test, all judged by one site file
    (["bridge_inspection/site.json", "bridge_inspection/bridge.obj", "bridge_inspection/sim_run.csv", "bridge_inspection/field_test.csv",
      *[f"bridge_inspection/montecarlo/mc_{k:02d}.csv" for k in range(1, 13)]], [], _bridge),
    # EX: the bridge example's layout (en + he) and written report; opens on sim_run.csv + field_test.csv
    ([f"bridge_inspection/{n}" for n in ("bridge_inspection.template.json", "bridge_inspection.template.he.json",
                                         "bridge_inspection_report.md", "bridge_inspection_report.he.md")], [], _bridge_layout),
    # INS-L4: an inspection simulator's runs in local metres, their origin in the site file beside them
    ([f"inspection_local/{n}" for n in ("location_error_run1.csv", "location_error_run2.csv", "location_error_run3.csv", "site.json")], [], _inspection_local),
    # a lecture in exterior ballistics: a point-mass model in vacuum, as tested, as fired (a radar's track) and with the
    # met message; a firing table for Sweeps; the lecture's layout and written report (the model's source beside them is
    # a file of its own, examples/ballistics/ballistic_model.py - a test keeps it equal to svcore's)
    ([f"ballistics/{n}" for n in ("vacuum.csv", "model_nominal.csv", "radar_track.csv", "model_with_met.csv", "firing_table.csv",
                                  "firing_table.svsweep", "lecture.template.json", "lecture.template.he.json", "lecture_report.md",
                                  "lecture_report.he.md")], [], _ballistics),
    # one recorder, signals at different rates, written three ways: HDF5 and own time columns (recommended), empty cells
    # RL / student review N2: a homework - a second-order step simulated (.mat) and measured (CSV), the assignment's
    # requirements, the layout (en + he) and the two-page report
    ([f"homework/{n}" for n in ("step_sim.mat", "step_measured.csv", "checks.json", "homework.template.json",
                                "homework.template.he.json", "homework_report.md", "homework_report.he.md")], ["scipy"], _homework),
    # IV5: one simulation run twice, one parameter changed - where the runs part
    (["param_change/pump_kt050.csv", "param_change/pump_kt055.csv", "param_change/param_change_report.md",
      "param_change/param_change_report.he.md"], [], _param_change),
    # IV9: one vehicle flown twice, a fault in the navigation model of the second - the story of a divergence
    (["nav_fault/ref.csv", "nav_fault/fault.csv", "nav_fault/nav_fault_report.md", "nav_fault/nav_fault_report.he.md"], [], _nav_fault),
    (["multirate/recorder.h5", "multirate/recorder_own_time.csv", "multirate/recorder_empty_cells.csv"], ["h5py"], _multirate),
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
