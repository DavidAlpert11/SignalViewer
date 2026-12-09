# Investigate demo

Three runs of the same quadcopter mission through three wind gusts: `heavy_payload.csv` (2.4 kg - motor 3
saturates, the roll leaves its set point), `light_payload.csv` (1.2 kg - it holds) and `heavy_payload_new_props.csv`
(2.4 kg with larger propellers - the fix, flown: motor 3 keeps its headroom, the roll holds).
Made by `tools/make_investigation_demo.py` with a known chain: wind → vibration (+0.1 s) → motor 3
saturation (+0.1 s, heavy only) → roll error (+0.15 s).

The walkthrough: docs/investigate-tutorial.md (Hebrew: docs/investigate-tutorial.he.md).

The example opens on its layout: `investigate.template.json` / `.he.json` (tabs, two conditions, the written
report); the same report for the command line: `investigate_report.md` / `.he.md`. Page: docs/examples/investigate.md.
