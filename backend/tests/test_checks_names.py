"""FI 13: a checks file may name a requirement per language (`names`): the Hebrew report and the app in Hebrew
show it, CI and JUnit keep `name`; a wrong `names` is a clear error."""
import json

import pytest

from app.checks import ChecksError, in_language, load_checks

CHECKS = [{"name": "Pressure below 25 bar", "names": {"he": "לחץ מתחת ל-25 בר"}, "signal": "Pressure", "hi": 25},
          {"name": "Flow at least 115 l/min", "signal": "Flow", "lo": 115}]


def test_the_name_in_the_language_asked_else_as_written(tmp_path):
    p = tmp_path / "x.checks.json"
    p.write_text(json.dumps({"checks": CHECKS}, ensure_ascii=False), encoding="utf-8")
    checks = load_checks(str(p))
    assert [c["name"] for c in in_language(checks, "he")] == ["לחץ מתחת ל-25 בר", "Flow at least 115 l/min"]
    assert [c["name"] for c in in_language(checks, "en")] == ["Pressure below 25 bar", "Flow at least 115 l/min"]
    assert [c["name"] for c in in_language(checks, None)] == ["Pressure below 25 bar", "Flow at least 115 l/min"]
    assert checks[0]["name"] == "Pressure below 25 bar"                        # the file's own list untouched


def test_names_that_are_not_a_map_of_texts_are_an_error(tmp_path):
    p = tmp_path / "x.checks.json"
    p.write_text(json.dumps({"checks": [{**CHECKS[0], "names": "לחץ"}]}, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ChecksError, match="names"):
        load_checks(str(p))


def test_every_examples_checks_file_has_a_hebrew_name_for_each_requirement():
    """The examples with a Hebrew report: their requirements read in Hebrew there."""
    import glob
    import os
    from svcore.example_data import REPO_EXAMPLES
    files = [f for f in glob.glob(os.path.join(REPO_EXAMPLES, "**", "*checks.json"), recursive=True)
             if os.path.basename(os.path.dirname(f)) in ("bench", "can_bus", "gps_nmea", "report_demo", "simulation") and "pump_run_08" in f or
             os.path.basename(f) in ("vehicle.checks.json", "city_drive.checks.json", "mission_ref.checks.json", "servo_step.checks.json")]
    assert len(files) == 5, files
    for f in files:
        for c in load_checks(f):
            assert (c.get("names") or {}).get("he"), (f, c["name"])
