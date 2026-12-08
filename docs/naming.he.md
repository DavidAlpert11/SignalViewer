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
| **פקודה ותגובה** - גרף לכל זוג, הפקודה מקווקוות לצד מה שהתקבל; מדדי המעקב בבדיקות; `[[tracking]]` בדוח | אותו שם עם מילת פקודה לפניו או אחריו (אחרי `_` `-` `.` או ב-CamelCase), באותו קובץ: commanded, reference, setpoint, command, desired, demand, target, des, dem, cmd, tgt, ref, set, sp | `ctrl.roll_cmd` / `ctrl.roll`, `DesRoll` / `Roll` |
| **אובייקטים במפה** | קבוצה עם קו רוחב וקו אורך (`lat`, `latitude` / `lon`, `lng`, `long`, `longitude`), עם `alt` ו-`roll` / `pitch` / `yaw` (או קווטרניון) אם יש; או צפון / מזרח / מטה במטרים עם ראשית | `uav.lat`, `uav.lon`, `uav.alt` |
| **שגיאות אמת מול ניווט** - שניהם במפה וחלון *השוואת אובייקטים* נפתח עליהם: שגיאות מיקום, מהירות וזווית עם הסטטיסטיקה; `[[navigation]]` בדוח | שתי קבוצות כאלה של אותה פלטפורמה: אחת בשם של אמת (`truth`, `true`, `6dof`, `physics`, `phys`, `groundtruth`, `sim`, `model`, `plant`, `dyn`), אחת בשם של מערכת ניווט (`nav`, `navigation`, `ins`, `ekf`, `ahrs`, `est`, `kf`, `filter`, `fusion`). אותה פלטפורמה: אותו שם אחרי שמוציאים את המילים האלה (`uav1.truth` / `uav1.nav`), או אמת אחת בקובץ. הוסיפו `vel.n` / `vel.e` / `vel.d` ו-`att.roll` / `pitch` / `yaw` לשתיהן לשגיאות מהירות וזווית | `6dof.lat` / `ins.lat`, `physics.lat` / `nav.lat` |
| **זוויות מקווטרניון** - roll / pitch / yaw מחושבים כנוסחאות שאפשר לערוך | קבוצה עם ארבעת החלקים של קווטרניון (`qw` / `q0` / `q[0]` / `q_w` …) בלי roll / pitch / yaw משלה | `ahrs.qw`, `ahrs.qx`, `ahrs.qy`, `ahrs.qz` |
| **מצבים כפסים** מעל גרפי הזמן | עמודה של ערכי טקסט (או סיגנל שלערכיו יש שמות) | `mode` = TAKEOFF, CLIMB |
| **חיישנים בכמה עותקים** - גרף לכל שדה עם כל העותקים, כך שעותק שלא מסכים בולט | אותם שדות תחת קבוצה עם מספר: `[0]` / `[1]`, או `1` / `2` כשרוב השדות זהים | `imu[0].ax` / `imu[1].ax` |
| **מפעילים ורוויה** | `u`, `effort`, `actuator`, `motor`, `servo`, `valve`, `throttle`, `pwm`, `duty`, `torque`, `output` | `act.throttle` |
| **עמודות בתים ← הודעות** | עמודות `byte_0` … `byte_N` (הודעה אחת בכל שורה) | `byte_0`, `byte_1` |
| **ריצות רבות כמעטפת** | שלושה קבצים פתוחים או יותר עם אותם שמות סיגנלים | `run_001.csv` … |

הקלטה שנבנתה בשמות מקצה לקצה, עם שלוש תקלות שהאירועים מוצאים: **עזרה ← דוגמאות ← הנחיה, בקרה וניווט - מקצה
לקצה** (`examples/gnc_end_to_end/mission_run.csv`).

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
- `gdn.*` - הנחיה: נקודת הציון, המרחק אליה, מה היא מבקשת מהבקרה (`gdn.course_cmd` ליד `gdn.course`)
- `ctrl.*` - בקרה: כל פקודה ליד התגובה שלה (`ctrl.roll_cmd` / `ctrl.roll`, `ctrl.alt_cmd` / `ctrl.alt`)
- `act.*` - מפעילים: סרוואים, מנועים, מצערת, שסתומים (הרוויה שלהם נראית)
- `nav.*` (או `ins.*`, `ekf.*`) - פתרון הניווט: lat / lon / alt, ‏`vel.n` / `vel.e` / `vel.d`, ‏`att.roll` / `pitch` / `yaw` (או קווטרניון)
- `6dof.*` (או `truth.*`, `sim.*`) - בסימולציה, האמת עם אותם שדות: שגיאת הניווט נמדדת מולה
- `imu.*` - ה־IMU בגוף: `acc_x` / `acc_y` / `acc_z` (מ׳/שנ׳²) ו־`gyro_x` / `gyro_y` / `gyro_z` (ראד׳/שנ׳): הניווט נבדק מולו

הכותרת שלה (עזרה ▸ תנו שמות לסיגנלים ▸ *הקלטה מקצה לקצה* ▸ *בנה הקלטה כזו* בונה אחת לניסיון):

```
time,mode,gdn.wp,gdn.dist_wp,gdn.course_cmd,gdn.course,wp.lat,wp.lon,target.lat,target.lon,target.alt,6dof.lat,6dof.lon,6dof.alt,6dof.att.roll,6dof.att.pitch,6dof.att.yaw,6dof.vel.n,6dof.vel.e,6dof.vel.d,ins.lat,ins.lon,ins.alt,ins.att.roll,ins.att.pitch,ins.att.yaw,ins.vel.n,ins.vel.e,ins.vel.d,ctrl.roll_cmd,ctrl.roll,ctrl.alt_cmd,ctrl.alt,ctrl.speed_cmd,ctrl.speed,imu.acc_x,imu.acc_y,imu.acc_z,imu.gyro_x,imu.gyro_y,imu.gyro_z,act.servo_elevator,act.throttle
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

- **אמת / סימולציה**: `phys`, `physics`, `6dof`, `groundtruth`, `truth`, `true`, `sim`, `model`, `plant`, `dyn`
- **פתרון ניווט**: `nav`, `navigation`, `ins`, `ekf`, `ahrs`, `est`, `kf`, `filter`, `fusion`
- **מקלט**: `gps`, `gnss`, `rcv`, `rx`, `pvt`, `ublox`, `novatel`

### יחידות

בסוגריים בסוף (`alt [m]`, `roll (deg)`) או כמילה האחרונה: `deg`, `degs`, `degrees`, `rad`, `rads`, `radians`, `m`, `ft`, `meters`, `metres`, `feet`, `cm`, `mm`, `km`. מיקום במטרים שנכתב ב־cm, mm, km או ft לא נוסף בלי המרה.

### פקודה מול ביצוע

אותו שם עם מילת פקודה לפניו או אחריו - אחרי `_` `-` `.` או ב־camel case - באותו קובץ: `commanded`, `reference`, `setpoint`, `command`, `desired`, `demand`, `target`, `des`, `dem`, `cmd`, `tgt`, `ref`, `set`, `sp`. למשל `roll_cmd` / `roll`, `cmd.roll` / `roll`, `DesRoll` / `Roll`, `RollCmd` / `Roll`, `alt.target` / `alt`. כל זוג הוא גרף (הפקודה מקווקוות); איפה שהתגובה לא עוקבת - אירוע.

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

הקלטת הדוגמה שנבנתה כך: **עזרה ← דוגמאות ← מה האפליקציה מוצאת בעצמה** (או *לפתוח את הקלטת הדוגמה* בחלון *תנו
שמות לסיגנלים*) - `examples/automations/platform_run.csv`: אמת 6-DOF ומערכת ניווט של אותה פלטפורמה (הניווט נסחף),
שלוש פקודות והתגובות שלהן, שלב הטיסה כעמודת טקסט, מד תאוצה בשני עותקים (השני נסחף אחרי 150 ש׳) ושני מפעילים
(המצערת ברוויה בטיפוס).
