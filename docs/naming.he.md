---
description: "איך לתת שמות לסיגנלים בלוג כך שהאפליקציה תמצא לבד זוגות פקודה ותגובה, עצמים למפה, שגיאות ניווט ואת שרשרת ההנחיה, הבקרה והניווט."
---

# תנו שמות לסיגנלים

Signal Viewer מוצא בהקלטה כמה דברים **לפי שמות הסיגנלים בלבד** ומציע כל אחד בלחיצה אחת: בשורה **נמצא בקובץ**
שבפאנל הקבצים (הקובץ החדש ביותר קודם), בקליק-ימני על הקובץ (*נמצא בקובץ הזה ◂*) ובלוח הפקודות (Ctrl+K, קבוצת
*נמצא*). *למה?* בשורה מציג את הסיגנלים שכל ממצא זיהה.

הקליטו (או ייצאו) את הסיגנלים עם שמות כאלה, והאפליקציה עושה את השאר. אותה טבלה נמצאת באפליקציה:
**עזרה ← תנו שמות לסיגנלים**.

| מה האפליקציה עושה | שמות שהיא מזהה | לדוגמה |
|---|---|---|
| **פקודה ותגובה** - גרף לכל זוג, הפקודה מקווקוות לצד מה שהתקבל; מדדי המעקב בבדיקות; `[[tracking]]` בדוח | אותו שם עם מילת פקודה לפניו או אחריו (אחרי `_` `-` `.` או ב-CamelCase), באותו קובץ: commanded, reference, setpoint, command, desired, demand, target, des, dem, cmd, tgt, ref, set, sp; קבוצת פקודות (`cmd.`, `ref.`...) מתאימה לסיגנל היחיד בשם הזה בקבוצה אחרת; ה-`D` של ArduPilot בתוך ההודעה שלו | `ctrl.roll_cmd` / `ctrl.roll`, `DesRoll` / `Roll`, `cmd.pos_cmd` / `plant.pos`, `CTUN.DAlt` / `CTUN.Alt` |
| **אובייקטים במפה** | קבוצה עם קו רוחב וקו אורך (`lat`, `latitude` / `lon`, `lng`, `long`, `longitude`), עם `alt` ו-`roll` / `pitch` / `yaw` (או קווטרניון) אם יש; או צפון / מזרח / מטה במטרים עם ראשית | `uav.lat`, `uav.lon`, `uav.alt` |
| **שגיאות אמת מול ניווט** - שניהם במפה וחלון *השוואת אובייקטים* נפתח עליהם: שגיאות מיקום, מהירות וזווית עם הסטטיסטיקה; `[[navigation]]` בדוח | שתי קבוצות כאלה של אותה פלטפורמה: אחת בשם של אמת (`truth`, `true`, `6dof`, `physics`, `phys`, `groundtruth`, `sim`, `model`, `plant`, `dyn`), אחת בשם של מערכת ניווט (`nav`, `navigation`, `ins`, `ekf`, `ahrs`, `est`, `kf`, `filter`, `fusion`). אותה פלטפורמה: אותו שם אחרי שמוציאים את המילים האלה (`uav1.truth` / `uav1.nav`), או אמת אחת בקובץ. הוסיפו `vel.n` / `vel.e` / `vel.d` ו-`att.roll` / `pitch` / `yaw` לשתיהן לשגיאות מהירות וזווית | `6dof.lat` / `ins.lat`, `physics.lat` / `nav.lat` |
| **זוויות מקווטרניון** - roll / pitch / yaw מחושבים כנוסחאות שאפשר לערוך | קבוצה עם ארבעת החלקים של קווטרניון (`qw` / `q0` / `q[0]` / `q_w` …) בלי roll / pitch / yaw משלה | `ahrs.qw`, `ahrs.qx`, `ahrs.qy`, `ahrs.qz` |
| **מצבים כפסים** מעל גרפי הזמן | עמודה של ערכי טקסט (או סיגנל שלערכיו יש שמות) | `mode` = TAKEOFF, CLIMB |
| **חיישנים בכמה עותקים** - גרף לכל שדה עם כל העותקים, כך שעותק שלא מסכים בולט | אותם שדות תחת קבוצה עם מספר: `[0]` / `[1]`, או `1` / `2` כשרוב השדות זהים | `imu[0].ax` / `imu[1].ax` |
| **מפעילים ורוויה** | `u`, `effort`, `actuator`, `motor`, `servo`, `valve`, `throttle`, `pwm`, `duty`, `torque`, `output` | `act.throttle` |
| **עמודות בתים ← הודעות** | עמודות `byte_0` … `byte_N` (הודעה אחת בכל שורה) | `byte_0`, `byte_1` |
| **ריצות רבות כמעטפת** | שלושה קבצים פתוחים או יותר עם אותם שמות סיגנלים | `run_001.csv` … |

הקלטה שנבנתה בשמות מקצה לקצה, עם כל שלבי השרשרת ותקלה שתולה בכל אחד (ולצידה קובץ הפרמטרים של המודל
`mission_run.model.json`): **עזרה ← דוגמאות ← הנחיה, בקרה וניווט - מקצה לקצה** (`examples/gnc_end_to_end/mission_run.csv`).

**נתוני המודל בלי להתחיל מדף ריק.** *בדיקות ← קבצים שנשמרים ליד ההקלטה ← נתוני המודל ← ליצור קובץ למילוי* כותב את `<recording>.model.json` עם כל
השמות שבתבנית למטה. המספרים שההקלטה עצמה מכילה (`aero.*`, `inertia.*`, `mass`…) כבר כתובים בו; האחרים הם `null` ולא נבדקים עד שכותבים אותם.
*להשתמש בקובץ…* שם קובץ `.json`, `.csv` או `.m` שלך ליד ההקלטה.

**למה משווים את הניווט**, לפי הסדר: האמת; אם אין - המקלט המדויק יותר, לפי השם (`rtk`, `ppk`, `ppp`, `dgps`, `novatel`, `septentrio`), לפי
הדיוק ששניהם הקליטו (`hacc`, `eph`) או לפי רעש קטן פי שלושה; אם אין - ה־GNSS של הכלי עצמו (`gps`, `gnss`...), ונאמר שהוא לא האמת: ההשהיה
שלו מנוכה, ונאמר רק פער שמעבר למה שרגיל בין השניים; ואם אין כלום - האפליקציה אומרת שהשגיאה לא נבדקה. השורה מעל המפה והדוח אומרים למה
הושווה. אפשר לבחור אחר ברשימה שליד השורה, והבחירה נשמרת בקובץ השמות של ההקלטה (`"reference": "gps"`). **כמה פתרונות של כלי אחד**
(`ekf1` / `ekf2` / `ins`, ‏`nav_a` / `nav_b`, ‏`ekf[0]` / `ekf[1]`) - כל אחד מושווה; בלי ייחוס ועם שלושה ומעלה, נאמר מי מהם התרחק מהאחרים.

<!-- names-guide: written by the app (frontend/src/namingGuide.ts, SV_WRITE_NAMING=1 npx vitest run src/namingGuide.test.ts) - do not edit by hand -->
## איך לבנות את הלוג

1. עמודת זמן ראשונה (`time`, בשניות - או תאריך ושעה).
2. קבוצה אחת לכל דבר, כקידומת: `uav.lat`, `uav.att.roll`, `ins.vel.n` - החלקים מופרדים ב־`.`, `/` או `_`.
3. התפקיד כחלק האחרון של השם, באחת המילים שלמטה; היחידה בסוגריים או כמילה אחרונה: `alt [m]`, `roll_deg`.
4. מיקום במטרים: כתבו את מערכת הצירים (`ned.x`, `pos_ned_x`, `ecefX`) ותנו למיקום מקומי קבוצת ראשית (`origin.lat` / `lon` / `alt`). גם `posx` / `posy` / `posz` עובדים - הערכים קובעים ECEF, ENU או NED.
5. תנו שם שאומר מה כל קבוצה: אמת / סימולציה, פתרון ניווט או מקלט (מילות הסוג שלמטה) - שתי קבוצות של אותה פלטפורמה יושוו מעצמן.
6. פקודה ליד התגובה שלה: אותו שם עם מילת פקודה (`roll_cmd` / `roll`, `DesRoll` / `Roll`).
7. מצבים כטקסט (TAKEOFF, CRUISE) או כמספרים שלערכים שלהם יש שמות; חיישנים בכמה עותקים תחת קבוצות ממוספרות (`imu[0]`, `imu[1]`).

## הקלטה מקצה לקצה (הנחיה, ניווט, בקרה)

הקליטו כל שכבה תחת קבוצה משלה, עם המילים שלמטה; אז לחיצה אחת - *מקצה לקצה* בשורת *נמצא בקובץ* - פותחת לשונית לכל שכבה, את האובייקטים על מפה, את בדיקות הניווט, וכל מקום שבו תגובה לא עוקבת אחרי הפקודה (צבוע, באירועים).

- `mode` - מצב / שלב הטיסה כטקסט (או מספרים עם שמות): איזו לולאה שולטת מתי; לולאה שלא שולטת מובחנת אז משגיאה
- `gdn.*` - הנחיה: החוגים שלה, כל פקודה ליד התגובה שלה (`gdn.acc_y_cmd` / `gdn.acc_y`, `gdn.alt_cmd` / `gdn.alt`, `gdn.speed_cmd` / `gdn.speed`, `gdn.course_cmd` / `gdn.course`), משקל המהירות `gdn.spd_weight`, נקודת הציון והמרחק אליה; `wp.*` / `target.*` הנקודות שאליהן היא טסה
- `ctrl.*` - בקרה: חוגי זווית וקצב, כל פקודה ליד התגובה שלה (`ctrl.roll_cmd` / `ctrl.roll`, `ctrl.p_cmd` / `ctrl.p`)
- `act.*` - מפעילים: הפקודה של כל סרוו ליד המשוב שלו (`act.aileron_l_cmd` / `act.aileron_l`), מנועים, מצערת (הרוויה וגבול הקצב שלהם נראים); `mix.*` - הכניסות של המיקסר (roll, pitch, yaw, thrust)
- `nav.*` (או `ins.*`, `ekf.*`) - פתרון הניווט: lat / lon / alt, ‏`vel.n` / `vel.e` / `vel.d`, ‏`att.roll` / `pitch` / `yaw` (או קווטרניון)
- `6dof.*` (או `truth.*`, `sim.*`) - בסימולציה, האמת עם אותם שדות: שגיאת הניווט נמדדת מולה
- `imu.*` - ה־IMU בגוף: `acc_x` / `acc_y` / `acc_z` (מ׳/שנ׳²) ו־`gyro_x` / `gyro_y` / `gyro_z` (ראד׳/שנ׳): הניווט נבדק מולו

הכותרת שלה (עזרה ◂ תנו שמות לסיגנלים ◂ *הקלטה מקצה לקצה* ◂ *בנה הקלטה כזו* בונה אחת לניסיון):

```
time,mode,gdn.wp,gdn.dist_wp,gdn.course_cmd,gdn.course,wp.lat,wp.lon,target.lat,target.lon,target.alt,6dof.lat,6dof.lon,6dof.alt,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.lat,ins.lon,ins.alt,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,imu.acc_x,imu.acc_y,imu.acc_z,imu.gyro_x,imu.gyro_y,imu.gyro_z,6dof.alpha,6dof.beta,6dof.nz,6dof.p,6dof.q,6dof.r,6dof.mass,6dof.thrust,6dof.Ixx,6dof.Iyy,6dof.Izz,6dof.cg_x,gps.lat,gps.lon,gps.alt,baro.alt,mag.heading,airspeed.ias,gdn.acc_y_cmd,gdn.acc_y,gdn.alt_cmd,gdn.alt,gdn.speed_cmd,gdn.speed,gdn.spd_weight,ctrl.roll_cmd,ctrl.roll,ctrl.pitch_cmd,ctrl.pitch,ctrl.p_cmd,ctrl.p,ctrl.q_cmd,ctrl.q,act.aileron_l_cmd,act.aileron_l,act.aileron_r_cmd,act.aileron_r,act.vtail_l_cmd,act.vtail_l,act.vtail_r_cmd,act.vtail_r,mix.roll,mix.pitch,mix.yaw,mix.thrust,act.motor
```

## מה להקליט בכל שלב, ומה האפליקציה בודקת

כל שלב נבדק לבדו, על כל דגימה. הממצא *מקצה לקצה* של הקובץ פותח לשונית לכל שלב; הדוח המוכן *מקצה לקצה* כותב פרק לכל שלב וטבלה מסכמת - באיזה חלק יש שגיאות או מגבלות. חוג שאינו בשליטה במוד (ערוץ אחר מטיס, או שמשקל המהירות מעביר אותו לחוג אחר) אינו נספר שם. עזרה ◂ דוגמאות ◂ *הנחיה, בקרה וניווט - מקצה לקצה* כוללת כל שלב, עם תקלה שתולה בכל אחד.

| שלב | להקליט | האפליקציה בודקת |
|---|---|---|
| המודל הפיזיקלי | `6dof.lat / lon / alt`, `6dof.att.*`, `6dof.vel.*`; וגם `alpha`, `beta`, `nz`, `p / q / r`, ותכונות המסה לאורך הזמן: `mass`, `thrust` (ניוטון), `Ixx` / `Iyy` / `Izz` (ק״ג·מ׳²), `cg_x` (מ׳) | בלי ערכים חסרים, פערי זמן או קפיצות; גלגול, עלרוד, alpha, beta, מקדם עומס, קצבים זוויתיים ומהירות בגבולות סבירים (הגדרות ◂ אירועים שנמצאים מעצמם); לא מתחת לנקודת ההתחלה; בלי אנרגיה שנצברת כשהמצערת בסרק; המסה לא גדלה; הדחף לא שלילי, האינרציה פיזיקלית בכל רגע, מרכז הכובד בגבולות המודל; המיקום מתיישב עם המהירות; הקלטה שנגמרת באוויר (התרסקות, נפילת מתח) מושלמת עד הקרקע בבליסטיקה - איפה ומתי היא נוחתת |
| נתוני המודל | קובץ פרמטרים לצד ההקלטה: `<name>.model.json` (או `.csv` שורות name,value, או `.m`) - התבנית למטה | מסה ומומנטי התמד > 0, כל מומנט לכל היותר סכום שני האחרים, Ixz קטן; CLα 2…7 לרדיאן, CD0 > 0, Cmα < 0, Cmq < 0, Clp < 0, Cnr < 0, Cnβ > 0, Clβ < 0; שולי היציבות הסטטית; מרכז הכובד בין הגבולות ולפני הנקודה הנייטרלית; דחף עולה עם המצערת ויורד עם המהירות - כל אחד תקין, מפוקפק או שגוי, עם הכלל |
| חיישנים | `gps.*`, `baro.alt`, `mag.heading`, `airspeed.ias`, `radalt.agl`, `imu.acc_* / gyro_*` | כל אחד מול האמת: הטיה, רעש, השהיה, קצב ופערים |
| ניווט | `ins.*` / `ekf.*` / `nav.*` (פתרון אחד או כמה) | כל אחד מול האמת (מיקום, מהירות, כיוון), מול הפתרונות האחרים, מול עצמו וה־IMU שלו (מיקום ↔ מהירות ↔ מדי־תאוצה, כיוון ↔ ג׳ירו), ומול ה־IMU שמשולב למסלול עם ה־GPS |
| הנחיה | `gdn.acc_y_cmd / gdn.acc_y`, `gdn.alt_cmd / gdn.alt`, `gdn.speed_cmd / gdn.speed`, `gdn.course_cmd / gdn.course`, `gdn.spd_weight`; `wp.lat / lon`, `target.lat / lon / alt` | כל חוג לפי סוגו (תאוצה לכל ציר, גובה, טיפוס, מהירות, כיוון, מסלול): איך הוא עוקב, השהיה, חריגה, תגובה בגבול הקצב שלה; מי מחזיק גובה ומי מהירות בכל מוד (משקל המהירות); המסלול: מרחק המעבר בכל נקודת ציון, הסטייה מהקו בין נקודות, מרחק ההחטאה מהמטרה |
| בקרה | `ctrl.roll_cmd / ctrl.roll`, `ctrl.p_cmd / ctrl.p` … | חוגי זווית וקצב: אותן בדיקות, בכל מוד |
| מפעילים (סרווים) | `act.<surface>_cmd / act.<surface>` | פקודה מול משוב: השהיה, גבול קצב, רוויה |
| מיקסר | `mix.roll / pitch / yaw / thrust` והיציאות `act.*` | מטריצת הערבוב מותאמת מהנתונים, הסוג שלה (quad X / +, hexa, octo, V-tail, elevon, רגיל), ההתאמה (R²) והרוויה של כל יציאה |
| משימה | קובץ אתר ליד ההקלטה: `<name>.site.json` או `site.json` אחד לתיקייה (מבנים, נקודות לבדיקה, החיישן, הגבולות); המצלמה: `gimbal.pitch`, `gimbal.yaw`, `cam.shutter` | הנקודות לבדיקה שנראו באמת (טווח, שדה ראייה, חזית המשטח, שום דבר באמצע, תמונה), הקרוב ביותר לכל גוף, ומה שהכלי מאמין שכיסה מול מה שכיסה |

קובץ הפרמטרים של המודל (התבנית - לרדיאן, מטרים, ק״ג, ק״ג·מ׳²):

```json
{
  "mass": 13.5,
  "inertia": {
    "Ixx": 1.25,
    "Iyy": 1.65,
    "Izz": 2.7,
    "Ixz": 0.06
  },
  "cg": {
    "x": 0.42,
    "y": 0,
    "z": 0.02,
    "x_min": 0.38,
    "x_max": 0.46,
    "x_np": 0.48
  },
  "aero": {
    "S": 0.95,
    "b": 3.1,
    "c": 0.31,
    "CL0": 0.28,
    "CLa": 5.1,
    "CD0": 0.032,
    "k": 0.045,
    "Cma": -0.95,
    "Cmq": -12.5,
    "Clp": -0.46,
    "Cnr": -0.11,
    "Cnb": 0.075,
    "Clb": -0.055,
    "CYb": -0.32
  },
  "thrust": {
    "speed": [
      0,
      10,
      20,
      30
    ],
    "throttle": [
      0,
      0.5,
      1
    ],
    "table": [
      [
        0,
        18,
        42
      ],
      [
        0,
        14,
        36
      ],
      [
        0,
        10,
        29
      ],
      [
        0,
        6,
        22
      ]
    ]
  }
}
```

## כל השמות שהאפליקציה מזהה

### אובייקטים על המפה - איפה הם

- **קו רוחב**: `lat`, `latitude`
- **קו אורך**: `lon`, `lng`, `long`, `longitude`
- **גובה**: `alt`, `altitude`, `height`, `hgt`, `alt_msl`, `altmsl`
- **מיקום במטרים**: x / y / z עם מילת מערכת צירים `ecef`, `ned`, `enu` (`ned.x`, `pos_ned_x`, `nedX`); north / east / down (NED) או east / north / up (ENU) תחת קבוצת מיקום `pos`, `position`, `lla`, `geo`; `posx`, `pos_y`, `positionx`, `position_y`… בלי מערכת צירים - ECEF, ENU או NED לפי הערכים
- **איפה מעגנים מיקום מקומי**: קבוצה בשם `origin`, `ref`, `home`, `datum` עם lat / lon / alt, ליד המיקום או מעליו; ראשית של לוג `ORGN`, `HOME_POSITION`, `GPS_GLOBAL_ORIGIN`, `home_position`, `HOME`
- **קבוצות לוג טיסה שמוכרות בשמן**: `POS`, `GPS`, `GPS2`, `XKF1`, `NKF1`, `AHR2`, `SIM`, `SIM2`, `vehicle_global_position`, `vehicle_local_position`, `vehicle_gps_position`, `sensor_gps`, `GLOBAL_POSITION_INT`, `LOCAL_POSITION_NED`, `GPS_RAW_INT`, `GPS2_RAW`, `SIM_STATE`
- **נקודות שמכוונים אליהן (לא מסלול)**: מטרה `target`, `tgt`, `aim`, `goal`, `aimpoint`; נקודת פגיעה `impact`, `poi`, `impact_point`, `ip`; נקודת ציון `wp`, `wpt`, `waypoint`, `dest`, `destination`, `next_wp`, `nextwp`; מיקום מפוקד `cmd`, `cmd_pos`, `pos_cmd`, `setpoint`, `sp`, `des`, `desired`, `pos_sp`, `pos_des` - כקבוצה (`wp.lat`, `target.lon`) או אחרי lat / lon / alt (`lat_cmd`); אם הם קבועים בין קפיצות הם מצוירים כנקודות, אם הם זזים - כמסלול

### אובייקטים על המפה - לאן הם מכוונים

- **גלגול (Roll)**: `roll`, `phi`
- **עלרוד (Pitch)**: `pitch`, `theta`
- **כיוון (Yaw)**: `yaw`, `heading`, `hdg`, `psi`
- **קווטרניון (w, x, y, z)**: w `qw`, `q0`, `q[0]`, `q_w`; x `qx`, `q1`, `q[1]`, `q_x`; y `qy`, `q2`, `q[2]`, `q_y`; z `qz`, `q3`, `q[3]`, `q_z` - בלי זוויות משלו, roll / pitch / yaw מחושבים ממנו (*זוויות מהקווטרניון*)
- **קבוצות כיוון**: `att`, `attitude`, `euler`, `angles`, `ori`, `orientation`, `q`, `quat`, `quaternion`
- **בלי כיוון בכלל**: האובייקט מכוון לאן שהוא נע (כיוון התנועה, זווית הטיפוס), או שואל זוויות מאובייקט אחר

### מהירות (מושווית בין אובייקטים)

- **תחת קבוצת מהירות**: north / east / down (או n / e / d) תחת `vel`, `velocity`, `v_ned`, `velned`
- **ישירות תחת האובייקט**: `vn`, `ve`, `vd` · `veln`, `vele`, `veld` · `vel_n`, `vel_e`, `vel_d` · `vel_n_m_s`, `vel_e_m_s`, `vel_d_m_s`

### מה כל קבוצה (חלק שלם מהשם שלה)

- **אמת / סימולציה**: `phys`, `phy`, `physics`, `6dof`, `sixdof`, `six_dof`, `groundtruth`, `ground_truth`, `gt`, `truth`, `true`, `reference`, `sim`, `model`, `plant`, `dyn`
- **פתרון ניווט**: `nav`, `navigation`, `ins`, `ekf`, `ahrs`, `est`, `kf`, `filter`, `fusion`
- **מקלט**: `gps`, `gnss`, `gns`, `rtk`, `rcv`, `rx`, `pvt`, `ublox`, `novatel`, `septentrio`, `ppk`, `dgps`

### יחידות

בסוגריים בסוף (`alt [m]`, `roll (deg)`) או כמילה האחרונה: `deg`, `degs`, `degrees`, `rad`, `rads`, `radians`, `m`, `ft`, `meters`, `metres`, `feet`, `cm`, `mm`, `km`. מיקום במטרים שנכתב ב־cm, mm, km או ft לא נוסף בלי המרה.

### פקודה מול ביצוע

אותו שם עם מילת פקודה לפניו או אחריו - אחרי `_` `-` `.` או ב־camel case - באותו קובץ: `commanded`, `reference`, `setpoint`, `command`, `desired`, `demand`, `target`, `des`, `dem`, `cmd`, `tgt`, `ref`, `set`, `sp`. למשל `roll_cmd` / `roll`, `cmd.roll` / `roll`, `DesRoll` / `Roll`, `RollCmd` / `Roll`, `alt.target` / `alt`. קבוצה של פקודות (`cmd.`, `ref.`, `setpoint.`, `desired.`...) מתאימה בין קבוצות לסיגנל היחיד שנקרא בשם הגזע שלה - `cmd.pos_cmd` / `plant.pos` (אפיקים של Simulink) - אף פעם לא כשיש שני סיגנלים בשם הזה; ה-`D` של ArduPilot מתאים בתוך ההודעה שלו: `CTUN.DAlt` / `CTUN.Alt`, `CTUN.DCRt` / `CTUN.CRt`. כל זוג הוא גרף (הפקודה מקווקוות); איפה שהתגובה לא עוקבת - אירוע.

### שמות שנכתבו אחרת

שם שלא אומר כלום כפי שנכתב נקרא במילים פשוטות, גם לאובייקטים, גם לזוגות וגם לשלבים: camelCase נחתך למילים (`truthLat`, `insVelN`, `guidanceHeadingCmdDeg` / `guidanceHeadingDeg`); תגובה יכולה לומר שהיא כזו (`actual`, `response`, `resp`, `measured`, `meas`, `feedback`, `fb`, `out`): `motor1_cmd` / `motor1_out`, `Position_Command` / `Position_Response`; מילים בשפות אחרות: `rollwinkel` roll, `nickwinkel` pitch, `gierwinkel` yaw, `rollrate` rollrate, `nickrate` pitchrate, `gierrate` yawrate, `querruder` aileron, `hoehenruder` elevator, `höhenruder` elevator, `seitenruder` rudder, `hoehe` alt, `höhe` alt, `geschwindigkeit` speed, `breitengrad` lat, `laengengrad` lon, `längengrad` lon, `kurs` course, `schub` thrust, `drehzahl` rpm, `beschleunigung` acc, `soll` setpoint, `sollwert` setpoint, `ist` actual, `istwert` actual, `wahrheit` truth, `regelung` ctrl, `ziel` target, `wegpunkt` waypoint, `roulis` roll, `tangage` pitch, `lacet` yaw, `vitesse` speed, `consigne` setpoint, `mesure` measured, `poussee` thrust, `poussée` thrust, `verite` truth, `vérité` truth, `alabeo` roll, `cabeceo` pitch, `guinada` yaw, `guiñada` yaw, `altura` alt, `velocidad` speed, `rumbo` course, `consigna` setpoint, `latitud` lat, `longitud` lon, `aleron` aileron, `alerón` aileron, `empuje` thrust, `verdad` truth, `קו_רוחב` lat, `קו_אורך` lon, `גובה` alt, `גלגול` roll, `עלרוד` pitch, `סבסוב` yaw, `כיוון` heading, `קצב_גלגול` rollrate, `קצב_עלרוד` pitchrate, `קצב_סבסוב` yawrate, `מהירות` speed, `תאוצה` acc, `פקודה` cmd, `רצוי` setpoint, `תגובה` response, `נמדד` measured, `אמת` truth, `ניווט` nav, `בקרה` ctrl, `הנחיה` guidance, `הגאים` servo, `מפעילים` actuators, `מאזנות` aileron, `הגה_גובה` elevator, `הגה_כיוון` rudder, `מצערת` throttle, `דחף` thrust, `מנוע` motor, `נקודת_ציון` waypoint, `מטרה` target, `מודל` model, `צפון` north, `מזרח` east. מקור שנשלח בכמה מסגרות (`phys`, `phys_1`, `phys_2` בקובץ CAN) הוא מקור אחד, כשאין שדה שמופיע בשתיים מהן. השמות על המסך נשארים כמו שכתבת.

### האם הניווט תקין? (IMU)

פתרון ניווט עם lat / lon / alt, ‏vel.n / vel.e / vel.d והכיוון שלו, ו־IMU בגוף: מדי־תאוצה (acc_x / AccX / xacc / ax, מ׳/שנ׳² או [g]) וג׳ירו (gyro_x / GyrX / xgyro / gx, ראד׳/שנ׳ או [deg/s]) - המיקום נבדק מול המהירות, המהירות מול מדי־התאוצה, הכיוון מול הג׳ירו

### הנחיה (מקצה לקצה)

קבוצה עם מילת הנחיה (gdn, guid, guidance, wp, waypoint, mission, traj, path, route) למה שההנחיה מבקשת מהבקרה - הפקודות שלה מזווגות עם התגובה כמו למעלה; יחד עם בקרה, מפעילים וניווט, מקצה לקצה פותח אותם שכבה אחרי שכבה

### ועוד

- **מצבים כפסים**: עמודה של ערכי טקסט (או סיגנל שלערכיו יש שמות)
- **חיישנים בכמה עותקים**: אותם שדות תחת קבוצה עם מספר: [0] / [1], או 1 / 2 כשרוב השדות זהים
- **מפעילים ורוויה**: u, effort, actuator, motor, servo, valve, throttle, pwm, duty, torque, output
- **עמודות בתים ← הודעות**: עמודות byte_0 … byte_N (הודעה אחת בכל שורה)
- **ריצות רבות כמעטפת**: שלושה קבצים פתוחים או יותר עם אותם שמות סיגנלים

## כותרת CSV שיש בה את כולם

```
time,mode,6dof.lat,6dof.lon,6dof.alt,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.lat,ins.lon,ins.alt,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,ctrl.roll_cmd,ctrl.roll,ctrl.alt_cmd,ctrl.alt,ctrl.speed_cmd,ctrl.speed,imu[0].ax,imu[0].ay,imu[0].az,imu[1].ax,imu[1].ay,imu[1].az,act.servo_elevator,act.throttle
```
<!-- /names-guide -->

הקלטת הדוגמה שנבנתה כך: *לפתוח את הקלטת הדוגמה* בחלון *תנו
שמות לסיגנלים* - `examples/automations/platform_run.csv`: אמת 6-DOF ומערכת ניווט של אותה פלטפורמה (הניווט נסחף),
שלוש פקודות והתגובות שלהן, שלב הטיסה כעמודת טקסט, מד תאוצה בשני עותקים (השני נסחף אחרי 150 ש׳) ושני מפעילים
(המצערת ברוויה בטיפוס). היכולות שלה נמצאות גם בדוגמה *הנחיה, בקרה וניווט - מקצה לקצה* (עזרה ← דוגמאות).
