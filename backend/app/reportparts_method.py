"""[[chain method]] (IN8, owner 2026-12-09: "maybe the report should start from what is going to be checked and by
which methods, and be generic"): the opening of an end-to-end report - the principle, then per stage what is checked,
how, against which bounds (the ones in force for this recording), whether the recording has it and what to record
when it does not. The same for any vehicle: nothing here is read from the recording but which stages it has."""
from __future__ import annotations

from typing import Any, Dict, List

from app.reportparts_base import Part, table
from svcore import chain as ch
from svcore import nav_judge as nj

W: Dict[str, Dict[str, Any]] = {
    "en": {
        "principle": "**The method.** The chain from the physical model to the mission is cut into stages, and each stage is judged **on its own, against "
                     "the stage before it**, on every sample of the recording: the 6-DOF's output against physics; each sensor and each navigation "
                     "solution against the truth; each loop's response against its own command; each actuator against its command; the mixer's "
                     "outputs against its inputs. So an error is found in the stage that made it, not in the one where it shows. A loop is not "
                     "judged in a mode where it is not in control. Between the stages, every quantity carried at two of them (a roll in the truth, the "
                     "navigation and a loop; a command and its measured value) is compared for its unit (57.3, 100, 3.6... apart), its sense (up "
                     "against down - NED / ENU), the origin of a height, the wrapping of an angle (±180 / 0-360), its clock and the delay - one "
                     "finding per mismatch, naming both signals. Numbers are computed on all the data; a plot may draw fewer points, never fewer extremes.",
        "status": "**The verdicts.** ✔ sound: inside every bound. ◐ limitation: works, with a limit reached (a rate limit, a stop, a delay) - a property "
                  "to know, not a fault. ? doubtful: unusual but possible - look. ✖ error: outside a bound, or physically wrong. – not active / not "
                  "checked: not in control in the recording, or not recorded.",
        "head": ["Stage", "In the recording", "What is checked, and how", "Judged against", "To record"],
        "yes": "✔ {n} checked", "no": "– not recorded", "some": "in {k} of {n}",
        "bounds": "The bounds are yours: Settings ▸ Events found by themselves, or a thresholds file beside the recording (the Checks panel). "
                  "What to record, with a template to fill: Help ▸ Name your signals ▸ What to record at each stage.",
        "files": "Recordings: {list}.",
        "how": {
            "sixdof": "The truth the simulation flies (or a reference system in a test). No missing values, time gaps or jumps; angles, incidence, load factor, "
                      "rates and speed inside bounds; not below the ground it started from; no energy gained with no thrust; mass, thrust, inertia and the "
                      "centre of gravity physical at every moment; its position the integral of its velocity. A recording that ends in the air is "
                      "continued to the ground as a fall (with drag when it is known or can be fitted): where and when it lands.",
            "model": "The parameters the 6-DOF flies with, each judged by physics: mass and inertia positive, the inertia triangle, the signs and usual "
                     "sizes of the stability derivatives, the static margin, the centre of gravity between its limits, thrust rising with throttle.",
            "sensors": "Each sensor against the truth, on the sensor's own samples: bias, scale factor, noise, delay (the shift that fits best), rate and the longest gap; "
                       "each gyro against the truth's body rate, each accelerometer against the specific force its motion makes, a three-axis magnetometer as a levelled heading; "
                       "two signals a unit's factor apart (57.3, 9.81) said, then compared.",
            "navigation": "Each solution against the truth (position, velocity, attitude), against the other solutions, against itself "
                          "(position ↔ velocity ↔ accelerometers, attitude ↔ gyros), against its own IMU integrated with the GPS, and against that IMU integrated alone from its start (how fast dead reckoning leaves it, and the accelerometer bias that drift is worth - more than any accelerometer's bias says the attitude or the axes are off) - any solution found, "
                          "a position in metres placed on Earth from its origin first: horizontal and height apart, the heading wrapped, the drift per minute, "
                          "its resets; together: their spread and which one the vehicle flew on (nearest its published output) and when it switched; "
                          "a filter's recorded innovations and test ratios.",
            "guidance": "Each loop's response against its command, by its kind: how closely it follows, delay, overshoot, a response held at its rate limit; "
                        "who holds height and who speed; the path - every waypoint of the mission (a list sent, or the one in force) reached or skipped in its order, "
                        "how near and when, the altitude at it against the planned, each leg's cross-track, a circle against its own centre and radius, the mission's own sanity "
                        "(two points at one place, a turn sharper than the vehicle flies, a point below the start; non-navigation commands listed), the miss at the target "
                        "(a moving one: range, closing speed, line-of-sight rate). Per mode segment, the command chain - which command kinds are in control there, outermost "
                        "first - and at each mode change what entered and left it, each command's jump, settling, a start inside its band, chattering; the acceleration "
                        "loop in every segment against the acceleration achieved (the truth's, else the IMU's; the body's axis or the path's, whichever the command fits); "
                        "each command against its own limit.",
            "control": "The attitude and rate loops, the same way: response against command, per mode. Which loops are closed in each mode (attitude → rate → surfaces, energy → throttle...); a controller whose P/I/D/FF terms are recorded: each term's share, the integrator winding up at a stop, its reset at each mode change; the throttle against the pitch (coupling). A frequency sweep (a chirp in a loop's command or a mixer input, or ArduPilot's System ID): the response gain, phase and coherence, judged only where coherent; the bandwidth, the delay, the resonances; the margins from the closed loop (L = T / (1 - T)); for a sweep into the mixer, whether the loop above was closed around it (its command coherent with the sweep); the plan against what was swept; two sweeps alike. Its tracking is judged outside the sweep.",
            "actuators": "Each actuator's feedback against its command: delay, the fastest rate against a rate limit, time at a stop.",
            "mixer": "The mixing matrix fitted from the recording (inputs → outputs): its type, how well each output is explained, time at a stop. Its round trip: the fitted matrix through its own pseudo-inverse (can each axis be commanded alone?) and through the model file's mixer (given as a matrix, or as the motors' places and spins): which output is which, each axis' sign; each axis' sign against the body rates; the axis given up while outputs sit at a stop.",
            "mission": "Against a site file (structures, points to inspect, the sensor): which points the sensor really saw - in range, in the field of view, "
                       "from the surface's front, nothing in between, a photograph - the nearest to each body, and what the vehicle believes it covered "
                       "(its navigation) against what it did (the truth).",
        },
        "judge": {
            "sixdof": "roll ≤ {rollMax}°, pitch ≤ {pitchMax}°, alpha {alphaMin}…{alphaMax}°, beta ≤ {betaMax}°, load factor {nzMin}…{nzMax}, rates ≤ {rateMax} °/s, "
                      "speed ≤ {speedMax} m/s; ends in the air above {endHeight} m",
            "model": "the rules of physics; {signs}",
            "signs1": "the signs and sizes usual for a stable airframe", "signs0": "signs not judged (an airframe unstable by design)",
            "sensors": "bias: altitude {biasAlt} m, heading {biasHeading}°, speed {biasSpeed} m/s, range {biasRange} m, position {biasPos} m; "
                       "delay {sensorLag} s; gap {sensorGap} s; IMU bias: gyro {biasGyro}, accelerometer {biasAcc} m/s²; scale factor within {scaleErr} %",
            "navigation": "in doubt when the median of the position's error over {win} s, its delay taken out, is over {times} × the median error of the vehicle's GNSS while it had a fix, over {sig} × the uncertainty the filter logs of itself, or did not come back {ret} s after a lost GNSS did (or as long as it was lost); while it is lost the error is told, not judged; velocity, height and attitude the same way where the GNSS or the filter gives a measure, with none the number alone; measured: {measured}; a jump against the way flown in that step and 7 × its usual scatter; position, velocity, IMU and gyros against each other by what is usual in the recording{own}; a test ratio over its gate ≤ {innovShare} % of the time",
            "guidance": "not following: off by more than {trkFrac} % of the command's range for {trkMin} s or more (an error from {trkErr} s; a steady delay up to {trkDelay} s is taken out first); overshoot ≤ {overshoot} %; "
                        "waypoint within {wpRadius} m, in order; altitude at it within {wpAltErr} m; cross-track ≤ {xtrack} m; a circle within {orbitErr} m of its own; "
                        "a turn the vehicle can fly at {rollMax}° of roll; miss ≤ {miss} m; an acceleration command within {accErr} % of its span of the acceleration achieved; "
                        "a command at its own limit ≤ {satShare} % of the time",
            "control": "not following: off by more than {trkFrac} % of the command's range for {trkMin} s or more (an error from {trkErr} s; a steady delay up to {trkDelay} s is taken out first); overshoot ≤ {overshoot} %; wind-up: the integrator carries 80 % or more of an output held at its stop for 1 s or more (a doubt, not a failure); a sweep: judged where the coherence ≥ {cohMin}; gain margin ≥ {gmMin} dB, phase margin ≥ {pmMin}°; a resonance {resDb} dB up; two sweeps within {repDb} dB",
            "actuators": "the same following bound; at a stop ≤ {satShare} % of the time",
            "mixer": "R² ≥ {r2}; at a stop ≤ {satShare} % of the time; an axis leaking into another ≤ {mixLeak} %; a swapped channel or an axis reversed against the model is off; an axis that cannot be told apart is off",
            "mission": "the site file's limits: coverage ≥ {coverage} %, keep {clearance} m from a body, nearer than {collision} m is a collision",
            "mission0": "the site file's limits (coverage, the distance to keep, the size that is a collision)",
        }},
    "he": {
        "principle": "**השיטה.** השרשרת מהמודל הפיזיקלי ועד המשימה נחתכת לשלבים, וכל שלב נשפט **לבדו, מול השלב שלפניו**, על כל דגימה בהקלטה: "
                     "הפלט של ה-6-DOF מול הפיזיקה; כל חיישן וכל פתרון ניווט מול האמת; התגובה של כל חוג מול הפקודה שלו; כל מפעיל מול הפקודה שלו; "
                     "יציאות המיקסר מול הכניסות שלו. כך שגיאה נמצאת בשלב שיצר אותה, ולא בשלב שבו היא נראית. חוג אינו נשפט במוד שבו הוא לא בשליטה. "
                     "בין השלבים, כל גודל שעובר בשניים מהם (גלגול באמת, בניווט ובחוג; פקודה והערך הנמדד שלה) מושווה ביחידה (פי 57.3, 100, 3.6...), "
                     "בכיוון (מעלה מול מטה - NED / ENU), בראשית של גובה, בעטיפה של זווית (±180 / 0-360), בשעון ובהשהיה - ממצא לכל אי-התאמה, עם שני הסיגנלים. "
                     "המספרים מחושבים על כל הנתונים; גרף יכול לצייר פחות נקודות, אף פעם לא פחות קיצונים.",
        "status": "**ההכרעות.** ✔ תקין: בתוך כל גבול. ◐ מגבלה: עובד, והגיע לגבול (גבול קצב, קצה מהלך, השהיה) - תכונה שצריך להכיר, לא תקלה. "
                  "? מפוקפק: חריג אך אפשרי - להסתכל. ✖ שגיאה: מחוץ לגבול, או שגוי פיזיקלית. – לא פעיל / לא נבדק: לא בשליטה בהקלטה, או לא הוקלט.",
        "head": ["שלב", "בהקלטה", "מה נבדק, ואיך", "נשפט מול", "מה להקליט"],
        "yes": "✔ {n} נבדקו", "no": "– לא הוקלט", "some": "ב-{k} מתוך {n}",
        "bounds": "הגבולות שלך: הגדרות ▸ אירועים שנמצאים מעצמם, או קובץ ספים ליד ההקלטה (חלונית הבדיקות). "
                  "מה להקליט, עם תבנית למילוי: עזרה ▸ תנו שמות לסיגנלים ▸ מה להקליט בכל שלב.",
        "files": "הקלטות: {list}.",
        "how": {
            "sixdof": "האמת שהסימולציה טסה (או מערכת ייחוס בניסוי). בלי ערכים חסרים, פערי זמן או קפיצות; זוויות, זוויות התקפה, מקדם עומס, קצבים "
                      "ומהירות בתוך גבולות; לא מתחת לקרקע שממנה התחיל; בלי אנרגיה שנצברת ללא דחף; מסה, דחף, אינרציה ומרכז כובד פיזיקליים בכל רגע; "
                      "המיקום הוא האינטגרל של המהירות. הקלטה שנגמרת באוויר מושלמת עד הקרקע כנפילה (עם גרר כשהוא ידוע או ניתן להתאמה): איפה ומתי היא נוחתת.",
            "model": "הפרמטרים שה-6-DOF טס איתם, כל אחד נשפט לפי הפיזיקה: מסה ואינרציה חיוביות, משולש האינרציה, הסימנים והגדלים הרגילים של "
                     "נגזרות היציבות, שולי היציבות הסטטית, מרכז הכובד בין גבולותיו, דחף שעולה עם המצערת.",
            "sensors": "כל חיישן מול האמת, על הדגימות של החיישן עצמו: הטיה, קנה מידה, רעש, השהיה (ההזזה שמתאימה הכי טוב), קצב והפער הארוך ביותר; "
                       "כל ג'ירו מול קצב הגוף של האמת, כל מד תאוצה מול הכוח הסגולי שהתנועה שלה יוצרת, מגנטומטר תלת-צירי ככיוון מאוזן; "
                       "שני סיגנלים שביניהם פקטור של יחידה (57.3, 9.81) - נאמר, ואז מושווים.",
            "navigation": "כל פתרון מול האמת (מיקום, מהירות, כיוון), מול הפתרונות האחרים, מול עצמו (מיקום ↔ מהירות ↔ מדי תאוצה, כיוון ↔ ג'ירו), "
                          "מול ה-IMU שלו כשהוא משולב עם ה-GPS, ומול אותו IMU מוכלל לבדו מנקודת ההתחלה שלו (כמה מהר ניווט עיוור מתרחק ממנו, ולאיזו הטיה של מד תאוצה הסחיפה הזו שקולה - יותר מהטיה של כל מד תאוצה אומר שהזווית או הצירים שגויים) - כל פתרון שנמצא, ומיקום במטרים מוצב קודם על כדור הארץ מנקודת הייחוס שלו: אופקי וגובה בנפרד, "
                          "הכיוון עם גלישה, הסחיפה לדקה, האיפוסים; יחד: הפיזור שלהם ולפי איזה מהם הכלי טס (הקרוב לפלט שהוא מפרסם) ומתי החליף; "
                          "החידושים ויחסי הבדיקה שהמסנן הקליט.",
            "guidance": "התגובה של כל חוג מול הפקודה שלו, לפי סוגו: עד כמה הוא עוקב, השהיה, חריגה, תגובה שנתקעת בגבול הקצב; מי מחזיק גובה ומי מהירות; "
                        "המסלול - כל נקודת ציון במשימה (רשימה שנשלחה, או הנקודה שבתוקף) הושגה או דולגה לפי הסדר, כמה קרוב ומתי, הגובה בה מול המתוכנן, הסטייה מהקו בכל רגל, "
                        "הקפה מול המרכז והרדיוס שלה, והמשימה עצמה (שתי נקודות במקום אחד, פנייה חדה ממה שהכלי טס, נקודה מתחת לנקודת ההתחלה; פקודות שאינן ניווט מפורטות), ההחטאה במטרה "
                        "(מטרה נעה: טווח, מהירות התקרבות, קצב קו ראייה). בכל קטע מוד - שרשרת הפקודות: אילו סוגי פקודה בשליטה, החיצוני קודם; בכל מעבר מוד מה נכנס ומה יצא, "
                        "הקפיצה של כל פקודה, התייצבות, התחלה בתוך הפס, ריצוד; חוג התאוצה בכל קטע מול התאוצה שהושגה (של האמת, אחרת של ה-IMU; ציר הגוף או ציר המסלול - מה שהפקודה מתאימה לו); "
                        "כל פקודה מול הגבול שלה.",
            "control": "חוגי הזווית והקצב, באותה דרך: תגובה מול פקודה, בכל מוד. אילו חוגים סגורים בכל מוד (זווית → קצב → משטחים, אנרגיה → מצערת...); בקר שאיברי ה-P/I/D/FF שלו מוקלטים: החלק של כל איבר, צבירת האינטגרטור כשהיציאה בקצה, איפוסו בכל מעבר מוד; המצערת מול העלרוד (צימוד). סריקת תדר (chirp בפקודה של חוג או בכניסת מיקסר, או System ID של ArduPilot): הגבר, מופע וקוהרנטיות של התגובה, נשפטים רק היכן שקוהרנטי; רוחב הסרט, ההשהיה, התהודות; השוליים מהחוג הסגור (L = T / (1 - T)); בסריקה לתוך המיקסר - האם החוג שמעליה סגור סביבה (הפקודה שלו קוהרנטית עם הסריקה); התוכנית מול מה שנסרק; שתי סריקות זהות. העקיבה שלו נשפטת מחוץ לסריקה.",
            "actuators": "המשוב של כל מפעיל מול הפקודה שלו: השהיה, הקצב המהיר ביותר מול גבול קצב, הזמן בקצה המהלך.",
            "mixer": "מטריצת הערבוב מותאמת מההקלטה (כניסות ← יציאות): הסוג שלה, עד כמה כל יציאה מוסברת, הזמן בקצה המהלך. הלוך-חזור: המטריצה המותאמת דרך ההופכי המדומה שלה (האם אפשר לפקד כל ציר לבדו?) ודרך המיקסר שבקובץ המודל (כמטריצה, או כמקומות וכיווני הסיבוב של המנועים): איזו יציאה היא איזו, הסימן של כל ציר; הסימן של כל ציר מול קצבי הגוף; הציר שמוותרים עליו כשיציאות בקצה.",
            "mission": "מול קובץ אתר (מבנים, נקודות לבדיקה, החיישן): אילו נקודות החיישן ראה באמת - בטווח, בשדה הראייה, מחזית המשטח, בלי שום דבר באמצע, "
                       "עם תמונה - הקרוב ביותר לכל גוף, ומה שהכלי מאמין שכיסה (הניווט שלו) מול מה שכיסה (האמת).",
        },
        "judge": {
            "sixdof": "גלגול ≤ {rollMax}°, עלרוד ≤ {pitchMax}°, alpha {alphaMin}…{alphaMax}°, beta ≤ {betaMax}°, מקדם עומס {nzMin}…{nzMax}, קצבים ≤ {rateMax} °/ש', "
                      "מהירות ≤ {speedMax} מ'/ש'; נגמרת באוויר מעל {endHeight} מ'",
            "model": "כללי הפיזיקה; {signs}",
            "signs1": "הסימנים והגדלים הרגילים לכלי יציב", "signs0": "הסימנים אינם נשפטים (כלי לא יציב בתכנון)",
            "sensors": "הטיה: גובה {biasAlt} מ', כיוון {biasHeading}°, מהירות {biasSpeed} מ'/ש', טווח {biasRange} מ', מיקום {biasPos} מ'; "
                       "השהיה {sensorLag} ש'; פער {sensorGap} ש'; הטיית IMU: ג'ירו {biasGyro}, מד תאוצה {biasAcc} מ'/ש'²; קנה מידה בתוך {scaleErr} %",
            "navigation": "בספק כשהחציון של שגיאת המיקום על פני {win} ש', בלי ההשהיה, גדול מפי {times} מהשגיאה החציונית של ה-GNSS של הכלי כשהיה לו מיקום, מפי {sig} מאי הוודאות שהמסנן רושם על עצמו, או כשלא חזר {ret} ש' אחרי ש-GNSS שאבד חזר (או כמשך האובדן); בזמן האובדן השגיאה נאמרת ולא נשפטת; מהירות, גובה וזוויות באותה דרך כשה-GNSS או המסנן נותנים מידה, ובלעדיהם המספר לבדו; נמדד: {measured}; קפיצה מול הדרך שעברה באותו צעד ופי 7 מהפיזור הרגיל שלה; מיקום, מהירות, IMU וג'ירו זה מול זה לפי מה שרגיל בהקלטה{own}; יחס בדיקה מעל השער ≤ {innovShare} % מהזמן",
            "guidance": "לא עוקב: סטייה של יותר מ-{trkFrac} % מטווח הפקודה למשך {trkMin} ש' ומעלה (שגיאה מ-{trkErr} ש'; השהיה קבועה עד {trkDelay} ש' מנוכה קודם); חריגה ≤ {overshoot} %; "
                        "נקודת ציון בתוך {wpRadius} מ', לפי הסדר; הגובה בה בתוך {wpAltErr} מ'; סטייה מהקו ≤ {xtrack} מ'; הקפה בתוך {orbitErr} מ' מהמעגל שלה; "
                        "פנייה שהכלי יכול לטוס בגלגול של {rollMax}°; החטאה ≤ {miss} מ'; פקודת תאוצה בתוך {accErr} % מהטווח שלה מהתאוצה שהושגה; "
                        "פקודה בגבול שלה ≤ {satShare} % מהזמן",
            "control": "לא עוקב: סטייה של יותר מ-{trkFrac} % מטווח הפקודה למשך {trkMin} ש' ומעלה (שגיאה מ-{trkErr} ש'; השהיה קבועה עד {trkDelay} ש' מנוכה קודם); חריגה ≤ {overshoot} %; צבירה: האינטגרטור נושא 80 % ומעלה מיציאה שמוחזקת בקצה שנייה ומעלה (ספק, לא כשל); סריקה: נשפטת היכן שהקוהרנטיות ≥ {cohMin}; שולי הגבר ≥ {gmMin} dB, שולי מופע ≥ {pmMin}°; תהודה {resDb} dB מעל; שתי סריקות בתוך {repDb} dB",
            "actuators": "אותו גבול עקיבה; בקצה המהלך ≤ {satShare} % מהזמן",
            "mixer": "R² ≥ {r2}; בקצה המהלך ≤ {satShare} % מהזמן; ציר שדולף לאחר ≤ {mixLeak} %; ערוץ מוחלף או ציר הפוך ביחס למודל - חורג; ציר שאי אפשר להבחין בו - חורג",
            "mission": "גבולות קובץ האתר: כיסוי ≥ {coverage} %, לשמור {clearance} מ' מגוף, קרוב מ-{collision} מ' הוא התנגשות",
            "mission0": "גבולות קובץ האתר (כיסוי, המרחק שיש לשמור, הגודל שהוא התנגשות)",
        }},
}


def _n(x: Any) -> str:
    return "%g" % x if isinstance(x, (int, float)) else str(x)


# what the rule was measured at (backend/tests/test_nav_judge.py makes the numbers again)
MEASURED = {"en": "of 600 healthy receivers judged by their own other half 1.7 % in doubt; an error of 3 × that median lasting a minute found 98 times in 100, of 3.5 × always; one shorter than 2 s never",
            "he": "מ-600 מקלטים תקינים שנשפטו לפי החצי השני של עצמם 1.7 % בספק; שגיאה של פי 3 מאותו חציון במשך דקה נמצאה 98 פעמים מ-100, של פי 3.5 תמיד; קצרה מ-2 ש' אף פעם"}


def _own_nav(o: Dict[str, Any], lang: str) -> str:
    """The navigation limits a person set (none: nothing to say - the recording's own measure decides)."""
    from app.thresholds import _num, label
    mine = ["%s %s" % (label(k, lang), _num(k, float(o[k]), lang)) for k in ch.BY_ITSELF if k in o and ch.own_limit(o, k) is not None]
    return ("; your own limits: " if lang == "en" else "; הגבולות שלך: ") + ", ".join(mine) if mine else ""


def method(p: Part, files: List[str], L: str):
    from app.reportparts_chain import STAGE, doc_chain, record_words
    V = W[L]
    runs = [doc_chain(p, rid, L) for rid in files[:12]]
    o = {k: _n(v) for k, v in runs[0]["options"].items()}
    site = next((r["site"] for r in runs if r.get("site") and r["site"].get("limits")), None)
    p.say(V["principle"])
    rows = []
    for s in ch.STAGES:
        have = [r for r in runs if s in r["stages"] and r["stages"][s]["elements"]]
        if s == "mission" and not any(r.get("site") for r in runs):
            continue                                     # no site file anywhere: the mission is not part of this report
        if len(runs) == 1 or len(have) in (0, len(runs)):
            got = V["yes"].format(n=len(have[0]["stages"][s]["elements"])) if have else V["no"]
        else:
            got = V["some"].format(k=len(have), n=len(runs))
        if s == "model":
            judge = V["judge"]["model"].format(signs=V["judge"]["signs1" if float(runs[0]["options"].get("modelSigns", 1)) else "signs0"])
        elif s == "mission":
            judge = V["judge"]["mission"].format(**{k: _n(v) for k, v in site["limits"].items()}) if site else V["judge"]["mission0"]
        else:
            judge = V["judge"][s].format(**{**o, "own": _own_nav(runs[0]["options"], L),
                                              "win": _n(nj.WINDOW), "times": _n(nj.TIMES), "sig": _n(nj.SIGMAS), "ret": _n(nj.RETURN), "measured": MEASURED[L]})
        rows.append([STAGE[L][s], got, V["how"][s], judge, "" if have and len(have) == len(runs) else record_words(ch.RECORD[s], L)])
    p.say(table(V["head"], rows))
    p.say(V["status"])
    p.say("*%s*" % V["bounds"])
    if len(runs) > 1:
        p.say(V["files"].format(list=", ".join(r["file"] for r in runs)))
