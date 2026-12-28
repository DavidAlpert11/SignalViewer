"""One signal over a window of time around each sample: the mean, the RMS, the standard deviation."""
import numpy as np

from svcore.operations.card import Card, OpError, Option, Place, same_unit
from svcore.ops import moving_average, time_moving_average

# 26.A3: a window in seconds is the same at any rate, and never across a gap. Shared by every operation with one
WINDOW = Option("seconds", {"en": "Window (s)", "he": "חלון (ש׳)"}, default=0.1, auto="window", unit="s", min=0, hint={"en": "A centred average over this many seconds: the same at any sample rate, and never across a gap in the data.", "he": "ממוצע ממורכז על פני מספר השניות הזה: אותו דבר בכל קצב דגימה, ואף פעם לא על פני פער בנתונים."})


def _mean(t, y, p):
    """In samples only as saved before 1.23 (or given so)."""
    sec = p.get("seconds")
    if sec is not None and p.get("sampling") != "samples":
        if not float(sec) > 0:
            raise OpError("Enter a window above 0 s.")
        return time_moving_average(t, y, float(sec))
    return moving_average(y, int(p.get("window", 10)))


def _smooth(signals, g):
    t, y = signals[0]
    return t, _mean(t, y, g.params)


def _rms(signals, g):
    t, y = signals[0]
    return t, np.sqrt(np.maximum(_mean(t, y * y, g.params), 0))


def _said(p):
    """A smooth / RMS window as it reads: "0.5 s" (26.A3), or a count of samples (saved before 1.23)."""
    if p.get("seconds") is not None and p.get("sampling") != "samples":
        return f"{float(p['seconds']):g} s"
    return str(p.get("window", 10))


CARDS = (
    Card(id="smooth", label={"en": "Smooth (moving average)", "he": "החלקה (ממוצע נע)"}, takes="one", order=70,
         compute=_smooth, name=lambda n, p: f"smooth({n[0]}, {_said(p)})", unit=same_unit, options=(WINDOW,), step="smooth_s(x, {seconds})",
         offered={"change": Place(50)}, rules=frozenset({"sampling", "angle", "wrapback"})),
    Card(id="rms", label={"en": "Moving RMS", "he": "RMS נע"}, takes="one", order=80,
         compute=_rms, name=lambda n, p: f"rms({n[0]}, {_said(p)})", unit=same_unit, options=(WINDOW,), step="sqrt(smooth_s(x*x, {seconds}))",
         rules=frozenset({"sampling"})),
    Card(id="movstd", label={"en": "Moving standard deviation (noise)", "he": "סטיית תקן נעה (רעש)"}, takes="one", order=210,
         options=(WINDOW,), hint={"en": "The standard deviation within the window around each sample - where the noise grows.", "he": "סטיית התקן בחלון סביב כל דגימה - איפה הרעש גדל."}, step="movstd(x, {seconds})", formula="movstd(x, {seconds})"),
)
