"""One angle: made continuous, wrapped into a range, degrees and radians. A new signal of each is its formula in x."""
from svcore.operations.card import Card, Option, Place
from svcore.units import kind

UNIT = Option("angle_unit", {"en": "Angles in", "he": "יחידת זווית"}, kind="choice", default="deg", choices=(("deg", {"en": "degrees", "he": "מעלות"}), ("rad", {"en": "radians", "he": "רדיאנים"})))


def _of(deg: str, rad: str):
    """The formula by the unit the angle is in, and the same as a step."""
    def formula(p):
        return rad if p.get("angle_unit") == "rad" else deg
    return dict(formula=formula, step=lambda p: {"expr": formula(p)})


def _to(to: str, scale: float):
    """Of a rate when the signal is one (rad/s -> deg/s), of an angle else."""
    return dict(formula=f"{to}(x)", step=lambda p: {"scale": scale, "unit": f"{to}/s" if kind(p.get("unit")) == "rate" else to})


CARDS = (
    Card(id="unwrap", label={"en": "Unwrap an angle", "he": "פתיחת זווית (unwrap)"}, takes="one", order=130, options=(UNIT,), hint={"en": "Jumps of more than half a turn (179 → −179) removed, so the angle is continuous.", "he": "קפיצות של יותר מחצי סיבוב (179 ← \u200e−179) מוסרות, כך שהזווית רציפה."},
         **_of("unwrap(x)", "unwrap(x, 2*pi)")),
    Card(id="wrap360", label={"en": "Wrap an angle to 0 … 360°", "he": "גלגול זווית ל־0 … 360°"}, takes="one", order=140, options=(UNIT,), hint={"en": "A heading as 0 … 360 (−90 becomes 270).", "he": "כיוון כ־0 … 360 (\u200e−90 נעשה 270)."},
         **_of("wrap360(x)", "x - 2*pi*floor(x/(2*pi))")),
    Card(id="wrap180", label={"en": "Wrap an angle to ±180°", "he": "גלגול זווית ל־\u200e±180°"}, takes="one", order=150, options=(UNIT,), hint={"en": "An angle as −180 … 180 (270 becomes −90).", "he": "זווית כ־\u200e−180 … 180 (270 נעשה \u200e−90)."},
         **_of("wrap180(x)", "x - 2*pi*floor((x + pi)/(2*pi))")),
    # (14 digits, as the UI's table of units has them: a change made before and after reads the same)
    Card(id="todeg", label={"en": "Radians → degrees", "he": "רדיאנים ← מעלות"}, takes="one", order=160, hint={"en": "The angle, or the rate, times 180/π.", "he": "הזווית, או הקצב, כפול 180/π."},
         offered={"quick": Place(30, fits=("rad", "rad/s"), find={"en": "to degrees", "he": "למעלות"})}, **_to("deg", 57.295779513082)),
    Card(id="torad", label={"en": "Degrees → radians", "he": "מעלות ← רדיאנים"}, takes="one", order=170, hint={"en": "The angle, or the rate, times π/180.", "he": "הזווית, או הקצב, כפול π/180."},
         offered={"quick": Place(30, fits=("deg", "deg/s"), find={"en": "to radians", "he": "לרדיאנים"})}, **_to("rad", 0.017453292519943)),
)
