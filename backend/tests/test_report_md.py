"""AG13: the report as Markdown - the same parts, values and plots as the other formats, the plots as pictures."""
import json
import os

from signalviewer.cli import main

CSV = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "report_demo", "mission_ref.csv"))


def test_the_automatic_report_as_markdown(tmp_path, capsys):
    out = tmp_path / "auto.md"
    assert main(["report", "--auto", CSV, "--out", str(out), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["format"] == "md"
    md = out.read_text(encoding="utf-8")
    assert md.startswith("# ") and "## Results" in md and "| Criterion |" in md and "Bank angle at most 25 deg" in md
    assert "⟦" not in md and "](#h-" not in md                       # every marker filled, Markdown anchors
    pics = [ln.split("](")[1].rstrip(")") for ln in md.splitlines() if ln.startswith("![")]
    assert pics and all((tmp_path / p).is_file() and (tmp_path / p).stat().st_size > 5000 for p in pics)


def test_a_written_report_as_markdown_says_what_it_could_not_fill(tmp_path):
    doc = tmp_path / "doc.md"
    doc.write_text("# Climb\n\nHighest: {{ max(ctrl.alt) :.1f }} m; {{ max(nope) }}.\n\n[[plot ctrl.alt | 0..60]]\n\n[[plot ctrl.alt_cmd | table]]\n",
                   encoding="utf-8")
    out = tmp_path / "climb.md"
    main(["report", "--doc", str(doc), CSV, "--out", str(out)])
    md = out.read_text(encoding="utf-8")
    assert "Highest: 121.1 m" in md and "*[ max(nope)" in md
    assert "![ctrl.alt (m)](climb_files/plot-1.png)" in md and "| ctrl.alt_cmd [m] |" in md and "plot-2" not in md


def test_a_parts_own_picture_is_a_file_not_base64(tmp_path):
    # [[parted]] writes its heat map into its Markdown as a data URL: the .md keeps it as a file beside the text
    ex = os.path.join(os.path.dirname(CSV), "..", "param_change")
    doc = tmp_path / "doc.md"
    doc.write_text("# Two runs\n\n[[parted]]\n", encoding="utf-8")
    out = tmp_path / "two.md"
    main(["report", "--doc", str(doc), os.path.join(ex, "pump_kt050.csv"), os.path.join(ex, "pump_kt055.csv"), "--out", str(out)])
    md = out.read_text(encoding="utf-8")
    assert "data:image" not in md
    pics = [ln.split("](")[1].split(")")[0].split(" ")[0] for ln in md.splitlines() if ln.startswith("![")]
    assert pics and all((tmp_path / p).is_file() and (tmp_path / p).read_bytes()[:4] == b"\x89PNG" for p in pics)
