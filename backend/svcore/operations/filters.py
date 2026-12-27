"""The Butterworth filters, run forward and backward (svcore/ops.apply_filter)."""
from typing import Any, Dict, List

from svcore.operations.card import Card, Given, OpError, Option, Place, Series, same_unit
from svcore.ops import FilterError, apply_filter

CUTOFF = Option("cutoff", {"en": "Cut-off (Hz)", "he": "תדר קטעון (Hz)"}, default=10, auto="cutoff", unit="Hz", min=0, hint={"en": "The -3 dB (half-power) point of the filtered signal. 4th-order Butterworth, run forward and backward (no delay); it is designed for the two passes, so the result is at -3 dB here, not -6 dB.", "he": "נקודת \u200e-3 dB (חצי הספק) של הסיגנל המסונן. Butterworth מסדר 4, מורץ קדימה ואחורה (ללא השהיה); הוא מתוכנן לשני המעברים, כך שהתוצאה כאן ב־\u200e-3 dB ולא ב־\u200e-6 dB."})


def _filter(kind: str):
    def compute(signals: List[Series], g: Given) -> Series:
        t, y = signals[0]
        cutoff = float(g.params.get("cutoff") or 0)
        if cutoff <= 0:
            raise OpError("Enter a cut-off frequency above 0 Hz.")
        how: Dict[str, Any] = {}
        try:
            r = apply_filter(t, y, kind, cutoff, sampling="samples" if g.params.get("sampling") == "samples" else "time", info=how)
        except FilterError as e:
            raise OpError(str(e)) from None
        if how.get("gaps") or how.get("resampled"):
            g.report["filter"] = how                         # what a trust badge can say (26.U6)
        return t, r
    return compute


CARDS = (
    Card(id="lowpass", label={"en": "Low-pass filter", "he": "מסנן מעביר נמוכים"}, takes="one", order=90,
         compute=_filter("lowpass"), name=lambda n, p: f"lowpass({n[0]}, {p.get('cutoff')} Hz)", unit=same_unit, options=(CUTOFF,), step="lowpass(x, {cutoff})",
         offered={"change": Place(60)}, rules=frozenset({"sampling", "angle", "wrapback", "timed"})),
    Card(id="highpass", label={"en": "High-pass filter", "he": "מסנן מעביר גבוהים"}, takes="one", order=100,
         compute=_filter("highpass"), name=lambda n, p: f"highpass({n[0]}, {p.get('cutoff')} Hz)", unit=same_unit, options=(CUTOFF,), step="highpass(x, {cutoff})",
         offered={"change": Place(70)}, rules=frozenset({"sampling", "angle", "timed"})),
    Card(id="bandpass", label={"en": "Band-pass filter", "he": "מסנן מעביר פס"}, takes="one", order=200,
         options=(Option("f1", {"en": "f1", "he": "f1"}, default=1, unit="Hz", min=0), Option("f2", {"en": "f2", "he": "f2"}, default=10, unit="Hz", min=0)),
         hint={"en": "Keeps f1 … f2 Hz (Butterworth, zero phase, never across a gap).", "he": "שומר על f1 … f2 הרץ (באטרוורת', בלי השהיה, אף פעם לא על פני פער)."}, step="bandpass(x, {f1}, {f2})", formula="bandpass(x, {f1}, {f2})"),
)
