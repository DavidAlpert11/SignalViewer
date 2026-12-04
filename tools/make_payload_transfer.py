#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_payload_transfer.py - writes examples/sweeps/payload_transfer.csv and .svsweep;
with --report also the example's report beside them, payload_transfer_report.html and payload_transfer_report_he.html
(what `sweep-across` writes)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_payload_transfer  # noqa: E402

if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples", "sweeps")
    make_payload_transfer.main(out)
    if "--report" in sys.argv:
        from signalviewer.cli import main as cli
        for lang, name in (("en", "payload_transfer_report.html"), ("he", "payload_transfer_report_he.html")):
            if cli(["sweep-across", os.path.join(out, "payload_transfer.csv"), "--question", os.path.join(out, "payload_transfer.svsweep"),
                    "--lang", lang, "--out", os.path.join(out, name)]) != 0:
                sys.exit(1)
