/* What the formula language offers, for suggestions and help while typing. The list must match
   the server (backend/svcore/formula.py, FUNCTION_NAMES) - a backend test checks that. */

interface FuncInfo { args: string[]; en: string; he: string }

export const FUNC_INFO: Record<string, FuncInfo> = {
  abs: { args: ["x"], en: "absolute value", he: "ערך מוחלט" },
  sqrt: { args: ["x"], en: "square root", he: "שורש ריבועי" },
  exp: { args: ["x"], en: "e to the power x", he: "e בחזקת x" },
  log: { args: ["x"], en: "natural logarithm", he: "לוגריתם טבעי" },
  log10: { args: ["x"], en: "base-10 logarithm", he: "לוגריתם בבסיס 10" },
  sin: { args: ["x"], en: "sine (radians)", he: "סינוס (רדיאנים)" },
  cos: { args: ["x"], en: "cosine (radians)", he: "קוסינוס (רדיאנים)" },
  tan: { args: ["x"], en: "tangent (radians)", he: "טנגנס (רדיאנים)" },
  asin: { args: ["x"], en: "arc sine, in radians", he: "ארקסינוס, ברדיאנים" },
  acos: { args: ["x"], en: "arc cosine, in radians", he: "ארקקוסינוס, ברדיאנים" },
  atan: { args: ["x"], en: "arc tangent, in radians", he: "ארקטנגנס, ברדיאנים" },
  atan2: { args: ["y", "x"], en: "angle of the point (x, y), in radians", he: "הזווית של הנקודה (x, y), ברדיאנים" },
  sign: { args: ["x"], en: "−1, 0 or 1", he: "‎−1, 0 או 1" },
  floor: { args: ["x"], en: "round down", he: "עיגול כלפי מטה" },
  ceil: { args: ["x"], en: "round up", he: "עיגול כלפי מעלה" },
  round: { args: ["x"], en: "round to the nearest whole number", he: "עיגול למספר השלם הקרוב" },
  min: { args: ["a", "b"], en: "the smaller of the two, sample by sample", he: "הקטן מבין השניים, דגימה אחר דגימה" },
  max: { args: ["a", "b"], en: "the larger of the two, sample by sample", he: "הגדול מבין השניים, דגימה אחר דגימה" },
  clip: { args: ["x", "lo", "hi"], en: "limit x to the range lo … hi", he: "הגבלת x לטווח lo … hi" },
  where: { args: ["condition", "a", "b"], en: "a where the condition holds, else b  (e.g. where(x > 0, x, 0))", he: "a כשהתנאי מתקיים, אחרת b  (למשל where(x > 0, x, 0))" },
  deriv: { args: ["x", "updates?"], en: "derivative over time (per second); deriv(x, 10): of x's updates at 10 Hz, deriv(x, {Flag}): where Flag is 1",
    he: "נגזרת לפי הזמן (לשנייה); deriv(x, 10): של העדכונים של x ב-10 הרץ, deriv(x, {Flag}): איפה ש-Flag הוא 1" },
  integ: { args: ["x", "updates?"], en: "integral over time; integ(x, 10) / integ(x, {Flag}): of x's updates only",
    he: "אינטגרל לפי הזמן; integ(x, 10) / integ(x, {Flag}): של העדכונים של x בלבד" },
  smooth: { args: ["x", "n=10"], en: "moving average over n samples", he: "ממוצע נע על n דגימות" },
  smooth_s: { args: ["x", "s"], en: "moving average over s seconds (the same at any sample rate; never across a gap)",
    he: "ממוצע נע על s שניות (אותו דבר בכל קצב דגימה; אף פעם לא על פני פער)" },
  lowpass: { args: ["x", "fc"], en: "low-pass filter, cut-off fc in Hz", he: "מסנן מעביר נמוכים, תדר קטעון fc ב־Hz" },
  highpass: { args: ["x", "fc"], en: "high-pass filter, cut-off fc in Hz", he: "מסנן מעביר גבוהים, תדר קטעון fc ב־Hz" },
  deg: { args: ["x"], en: "radians to degrees", he: "רדיאנים למעלות" },
  rad: { args: ["x"], en: "degrees to radians", he: "מעלות לרדיאנים" },
  wrap180: { args: ["deg"], en: "angle wrapped to −180 … 180", he: "זווית מגולגלת לטווח ‎−180 … 180" },
  wrap360: { args: ["deg"], en: "angle wrapped to 0 … 360 (heading)", he: "זווית מגולגלת לטווח 0 … 360 (כיוון)" },
  q2roll: { args: ["qw", "qx", "qy", "qz"], en: "roll from a quaternion, in degrees", he: "גלגול מקווטרניון, במעלות" },
  q2pitch: { args: ["qw", "qx", "qy", "qz"], en: "pitch from a quaternion, in degrees", he: "עלרוד מקווטרניון, במעלות" },
  q2yaw: { args: ["qw", "qx", "qy", "qz"], en: "yaw (heading) from a quaternion, in degrees, −180 … 180", he: "סבסוב (כיוון) מקווטרניון, במעלות, ‎−180 … 180" },
  norm01: { args: ["x"], en: "scaled to 0 … 1 (min → 0, max → 1)", he: "מנורמל ל־0 … 1 (מינימום ← 0, מקסימום ← 1)" },
  rises: { args: ["x", "band"], en: "1 while x rises (swings larger than band; default 5 % of its range), else 0", he: "1 כל עוד x עולה (תנודות גדולות מ־band; ברירת מחדל 5% מהטווח שלו), אחרת 0" },
  falls: { args: ["x", "band"], en: "1 while x falls (swings larger than band; default 5 % of its range), else 0", he: "1 כל עוד x יורד (תנודות גדולות מ־band; ברירת מחדל 5% מהטווח שלו), אחרת 0" },
  changes: { args: ["x"], en: "1 at each sample where x changed value, else 0", he: "1 בכל דגימה שבה הערך של x השתנה, אחרת 0" },
  like: { args: ["x", "\"name\""], en: "1 on the places shaped like a kept shape (in a condition: Where else does it look like this? ▸ Keep as a check)",
    he: "1 במקומות שצורתם כמו צורה שמורה (בתנאי: איפה עוד זה נראה ככה? ▸ לשמור כבדיקה)" },
  missing: { args: ["x"], en: "1 where x has no value (NaN) or a gap in its samples follows, else 0", he: "1 היכן שאין ל־x ערך (NaN) או שבא אחריו פער בדגימות, אחרת 0" },
  // ANC C2 (svcore/sigfuncs.py, svcore/vectors.py): windows in seconds, never across a gap
  shift: { args: ["x", "s"], en: "x moved later by s seconds (negative: earlier) - shift(x, 0.2) at t is x at t − 0.2",
    he: "x מוזז מאוחר יותר ב־s שניות (שלילי: מוקדם יותר) - shift(x, 0.2) בזמן t הוא x בזמן t − 0.2" },
  unwrap: { args: ["x", "period=360"], en: "an angle made continuous (no jump at ±180); unwrap(x, 2*pi) for radians",
    he: "זווית רציפה (בלי קפיצה ב־±180); unwrap(x, 2*pi) לרדיאנים" },
  demean: { args: ["x"], en: "x minus its mean", he: "x פחות הממוצע שלו" },
  detrend: { args: ["x"], en: "x minus its straight-line fit against time", he: "x פחות הקו הישר המותאם לו לאורך הזמן" },
  bandpass: { args: ["x", "f1", "f2"], en: "band-pass filter, f1 … f2 Hz (e.g. bandpass(x, 2, 20))", he: "מסנן מעביר פס, f1 … f2 ב־Hz (למשל bandpass(x, 2, 20))" },
  movmin: { args: ["x", "s"], en: "the lowest value within s seconds around each sample", he: "הערך הנמוך ביותר בטווח s שניות סביב כל דגימה" },
  movmax: { args: ["x", "s"], en: "the highest value within s seconds around each sample", he: "הערך הגבוה ביותר בטווח s שניות סביב כל דגימה" },
  movstd: { args: ["x", "s"], en: "standard deviation within s seconds around each sample (noise level)", he: "סטיית תקן בטווח s שניות סביב כל דגימה (רמת רעש)" },
  deadband: { args: ["x", "w"], en: "0 inside ±w, else x moved towards 0 by w (deadband(5, 2) = 3)", he: "0 בתוך ±w, אחרת x מוזז לכיוון 0 ב־w (deadband(5, 2) = 3)" },
  ratelimit: { args: ["x", "r"], en: "x followed at most r units per second (a slew-rate limit)", he: "x נעקב בקצב של לכל היותר r יחידות לשנייה (הגבלת קצב)" },
  hyst: { args: ["x", "lo", "hi"], en: "0 / 1 state: 1 once x rises above hi, 0 once it falls below lo", he: "מצב 0 / 1: ‏1 כש־x עולה מעל hi, ‏0 כשהוא יורד מתחת ל־lo" },
  zcr: { args: ["x", "s"], en: "zero crossings per second within s seconds around each sample", he: "חציות אפס לשנייה בטווח s שניות סביב כל דגימה" },
  envelope: { args: ["x"], en: "the envelope of an oscillation around 0 (Hilbert); demean(x) first if needed", he: "המעטפת של תנודה סביב 0 (הילברט); קודם demean(x) אם צריך" },
  hypot: { args: ["x", "y"], en: "√(x² + y²)", he: "√(x² + y²)" },
  norm3: { args: ["x", "y", "z"], en: "the length of a vector, √(x² + y² + z²)", he: "האורך של וקטור, √(x² + y² + z²)" },
  dot: { args: ["ax", "ay", "az", "bx", "by", "bz"], en: "dot product of two vectors A · B", he: "מכפלה סקלרית של שני וקטורים A · B" },
  angle3: { args: ["ax", "ay", "az", "bx", "by", "bz"], en: "the angle between two vectors, 0 … 180 degrees", he: "הזווית בין שני וקטורים, 0 … 180 מעלות" },
  cross_x: { args: ["ax", "ay", "az", "bx", "by", "bz"], en: "x of the cross product A × B (cross_y, cross_z: the others)", he: "רכיב x של המכפלה הווקטורית A × B ‏(cross_y, cross_z: האחרים)" },
  cross_y: { args: ["ax", "ay", "az", "bx", "by", "bz"], en: "y of the cross product A × B", he: "רכיב y של המכפלה הווקטורית A × B" },
  quat_norm: { args: ["qw", "qx", "qy", "qz"], en: "the length of a quaternion (1 when valid)", he: "האורך של קווטרניון (1 כשהוא תקין)" },
  quat_angle: { args: ["aw", "ax", "ay", "az", "bw", "bx", "by", "bz"], en: "the angle between two attitudes, 0 … 180 degrees (q and −q: 0; right at any pitch)",
    he: "הזווית בין שני יחסי מצב, 0 … 180 מעלות (q ו־−q: ‏0; נכון בכל עלרוד)" },
  cross_z: { args: ["ax", "ay", "az", "bx", "by", "bz"], en: "z of the cross product A × B", he: "רכיב z של המכפלה הווקטורית A × B" },
};
export const FUNC_NAMES = Object.keys(FUNC_INFO);
/** Not a server function: replaced by the value before the formula is sent (flight logs only). */
export const PARAM_INFO: FuncInfo = { args: ['"NAME"'], en: "a parameter's value from the flight log", he: "ערך של פרמטר מלוג הטיסה" };

export interface VarInfo { name: string; en: string; he: string }
export const VAR_T: VarInfo = { name: "t", en: "time [s]", he: "זמן [s]" };
export const VAR_PI: VarInfo = { name: "pi", en: "π = 3.14159…", he: "π = 3.14159…" };
export const VAR_E: VarInfo = { name: "e", en: "e = 2.71828…", he: "e = 2.71828…" };
export const VAR_X: VarInfo = { name: "x", en: "the signal itself", he: "הסיגנל עצמו" };

/** The function call the caret is in, and which argument: "smooth(x, |" -> { smooth, 1 }. */
export function callAt(text: string, caret: number): { name: string; arg: number } | null {
  let depth = 0, arg = 0, braces = 0;
  for (let i = caret - 1; i >= 0; i--) {
    const c = text[i];
    if (c === "}") braces++;
    else if (c === "{") braces = Math.max(0, braces - 1);
    if (braces) continue;
    if (c === ")") depth++;
    else if (c === "(") {
      if (depth === 0) {
        const m = /([A-Za-z_]\w*)\s*$/.exec(text.slice(0, i));
        return m && (FUNC_INFO[m[1]] || m[1] === "param") ? { name: m[1], arg } : null;
      }
      depth--;
    } else if (c === "," && depth === 0) arg++;
  }
  return null;
}

/** Unbalanced parentheses: a message key, or null when fine. */
export function parenProblem(text: string): "fxParenOpen" | "fxParenClose" | null {
  let d = 0;
  for (const c of text) {
    if (c === "(") d++;
    else if (c === ")" && --d < 0) return "fxParenClose";
  }
  return d > 0 ? "fxParenOpen" : null;
}
