"""One signal by its whole record: moved in time, its mean or its trend taken out, its envelope. A new signal of each is
its formula in x (svcore/sigfuncs.py)."""
from svcore.operations.card import Card, Option, num

SHIFT = Option("shift", {"en": "Shift by (s)", "he": "הזזה ב־(s)"}, default=0.1, unit="s", hint={"en": "Positive: later (the curve moves right); negative: earlier.", "he": "חיובי: מאוחר יותר (העקומה זזה ימינה); שלילי: מוקדם יותר."})

CARDS = (
    # (as a change on the signal: its own time shift; a new signal: the values moved later on the same samples)
    Card(id="shift", label={"en": "Shift in time (s)", "he": "הזזה בזמן (s)"}, takes="one", order=120, options=(SHIFT,), hint={"en": "The values moved later by the shift (negative: earlier). As a change on the signal it is its time shift.", "he": "הערכים מוזזים מאוחר יותר בהזזה (שלילי: מוקדם יותר). כשינוי על הסיגנל זו הזזת הזמן שלו."},
         step=lambda p: {"dt": p["shift"]} if p.get("shift") else None,
         formula=lambda p: f"shift(x, {num(p['shift'])})" if p.get("shift") else None),
    Card(id="demean", label={"en": "Remove the mean", "he": "הורדת הממוצע"}, takes="one", order=180, hint={"en": "The signal minus its mean over the whole record.", "he": "הסיגנל פחות הממוצע שלו על כל ההקלטה."}, step="demean(x)", formula="demean(x)"),
    Card(id="detrend", label={"en": "Remove the trend (straight line)", "he": "הורדת המגמה (קו ישר)"}, takes="one", order=190, hint={"en": "The signal minus its straight-line fit against time (a drift taken out).", "he": "הסיגנל פחות הקו הישר המותאם לו לאורך הזמן (סחיפה מוסרת)."}, step="detrend(x)", formula="detrend(x)"),
    Card(id="envelope", label={"en": "Envelope (Hilbert)", "he": "מעטפת (הילברט)"}, takes="one", order=220, hint={"en": "The envelope of an oscillation around 0 - remove the mean first if it is not.", "he": "המעטפת של תנודה סביב 0 - קודם להוריד את הממוצע אם היא לא כזו."}, step="envelope(x)", formula="envelope(x)"),
)
