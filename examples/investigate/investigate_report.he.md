# למצוא מה השתבש: הגלגול במשבים

[[toc]]

## השאלה

משימת רחפן אחת - המראה, AUTO דרך שלושה משבי רוח, ריחוף, נחיתה - טסה שלוש פעמים:

| טיסה | מטען | שגיאת הגלגול הגדולה [°] | מנוע 3, הכי גבוה |
|---|---|---|---|
| `heavy_payload.csv` - השתבשה | 2.4 ק"ג | {{ absmax({heavy_payload.csv:Roll} - {heavy_payload.csv:DesRoll}) :.1f }} | {{ max({heavy_payload.csv:Motor3}) :.0f }} |
| `light_payload.csv` - תקינה | 1.2 ק"ג | {{ absmax({light_payload.csv:Roll} - {light_payload.csv:DesRoll}) :.1f }} | {{ max({light_payload.csv:Motor3}) :.0f }} |
| `heavy_payload_new_props.csv` - התיקון, בטיסה | 2.4 ק"ג, מדחפים גדולים | {{ absmax({heavy_payload_new_props.csv:Roll} - {heavy_payload_new_props.csv:DesRoll}) :.1f }} | {{ max({heavy_payload_new_props.csv:Motor3}) :.0f }} |

בטיסה הכבדה הגלגול עוזב את הפקודה שלוש פעמים, בשלושת המשבים - כל פעם לשנייה בערך. למה דווקא שם, ולמה לא בטיסות
האחרות?

## הפקודה והתגובה

[[tracking roll]]

## הטיסות זו מול זו, ההבדלים מדורגים

הטיסה התקינה היא הבסיס; כל סיגנל שמשותף לטיסות מושווה אליה בכל דגימה, ומדורג לפי כמה הוא שונה ביחס לכמה שהוא זז.

[[differences | base light_payload.csv]]

שני סוגי הבדלים: המנועים שונים לאורך כל הטיסה - הרמה שלהם הולכת אחרי המשקל והמדחפים; הגלגול שונה רק באזורים קצרים,
הראשון ב-38.4 שנ'. הקצרים הם האירוע.

## מה מייחד את הטיסה שהשתבשה

מנוע 3 בגבול שלו (מעל 1990) מסמן את הטיסה שהשתבשה; המטען לבדו לא - התיקון נושא אותם 2.4 ק"ג.

[[runs max Motor3 > 1990]]

## סדר האירועים

סביב המשב הראשון, בטיסה הכבדה: קודם עולה הרוח, הרעידות כ-0.1 שנ' אחריה, מנוע 3 מגיע לגבול 0.1 שנ' אחר כך, והגלגול
עוזב את הפקודה כ-0.15 שנ' אחרי המנוע (באפליקציה: שני סמנים על הקפיצה הראשונה, ואז **מה השתנה?**).

[[plot {heavy_payload.csv:Wind}, {heavy_payload.csv:Vibe_Z} | 36..42]]

[[plot {heavy_payload.csv:Motor3}, {heavy_payload.csv:Motor1} | 36..42]]

[[plot {heavy_payload.csv:Roll}, {heavy_payload.csv:DesRoll} | 36..42]]

## התשובה

- **הסיבה.** משב מבקש ממנוע 3 עוד דחף. עם 2.4 ק"ג הוא כבר מרחף קרוב לגבול שלו: הוא נתקע על 2000 במשך
  {{ integral({heavy_payload.csv:Motor3} > 1990) :.1f }} שנ' בשלושת המשבים, והגלגול לא מוחזק - השגיאה מגיעה ל-{{ absmax({heavy_payload.csv:Roll} - {heavy_payload.csv:DesRoll}) :.1f }}°.
- **לא המטען לבדו.** הטיסה הקלה (1.2 ק"ג) פוגשת אותם משבים עם מרווח (מנוע 3 לכל היותר
  {{ max({light_payload.csv:Motor3}) :.0f }}); הגלגול שלה מוחזק.
- **התיקון מחזיק.** מדחפים גדולים נותנים אותו דחף ביציאה נמוכה יותר: עם אותם 2.4 ק"ג מנוע 3 מגיע לכל היותר ל-
  {{ max({heavy_payload_new_props.csv:Motor3}) :.0f }} ושגיאת הגלגול נשארת {{ absmax({heavy_payload_new_props.csv:Roll} - {heavy_payload_new_props.csv:DesRoll}) :.1f }}°. המרווח הוא {{ 2000 - max({heavy_payload_new_props.csv:Motor3}) :.0f }} -
  מספיק למשבים האלה; משב חזק יותר ימצא את הגבול שוב.
