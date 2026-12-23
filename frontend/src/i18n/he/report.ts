/* UR23: the Hebrew words of the Report screen (RP-1) - a part of the Hebrew chunk (i18n/he/index.ts) */
import type { en } from "../report";

export const he: typeof en = {
  rdStartAuto: "עדיין לא נכתב דבר. הדוח האוטומטי מסתכל על {name} וכותב מה שהוא מוצא - ההכרעה, מה בולט, ואחר כך כל חלק שיש לו מה לומר. עורכים אותו כמו כל טקסט.",
  rdStartAutoGo: "הפקת הדוח האוטומטי של {name}",
  rdStartAutoFiles: "{n} הקבצים הפתוחים",
  rdStartEmpty: "התחלה מדף ריק",
  rdSaveAs: "שמירה בשם…",
  rdSaveAsHint: "הדוח כקובץ: עמוד HTML (כל גרף חי, נפתח בכל מקום), PDF, Word, מצגת, Markdown; או שליחה לעמוד Confluence",
  rdSaveMd: "Markdown (‎.md, הגרפים כתמונות לידו)",
  rdReportLangHint: "השפה שבה הדוח כתוב (החלקים, הכותרות והמספרים שלו) - לא שפת האפליקציה",
  rdSource: "מקור",
  rdOptionsCog: "אפשרויות הדוח: מקור Markdown או LaTeX, ערכת הצבעים, התבניות שלי; ריקון או התחלה מחדש",
  rdMyLibrary: "התבניות שלי",
  rpNotHere: "אין בקבצים האלה: {list}.",
  rpNotHereHint: "קטגוריה מופיעה כשיש לקבצים הפתוחים משהו בשבילה",
  rpCatVerify: "פתיחה ואימות",
  rpCatSession: "מהסשן הזה",
  rpPartNotes: "ההערות", rpPartNotesHint: "ההערות שנכתבו על הגרפים, לפי סדר הזמן",
  rpPartFindings: "הממצאים שסומנו", rpPartFindingsHint: "מה שסומן כממצא בזמן החקירה",
  rpPartInvestigation: "החקירה", rpPartInvestigationHint: "שלבי החקירה: התנאים, ההערות לפי סטטוס, היומן",
  rpPartProcess: "מה נעשה (הנתונים והשלבים)", rpPartProcessHint: "הקבצים, מה נעשה בהם, המסקנה",
  rpPartVerdict: "ההכרעה שנכתבה בסשן", rpPartVerdictHint: "ההכרעה שנקבעה בהשוואה / בבדיקות, עם הנימוק שלה",
  rpJudgeAs: "שיפוט לפי סוג הכלי", rpJudgeNone: "לא נבחר", rpJudgeGuess: "לא נבחר - נראה כמו: {k}",
  rpJudgeHint: "סוג הכלי שהגבולות שלו שופטים את ההקלטה (גלגול, קצב נסיקה, מקדם עומס…). לא נבחר: הגבולות של הסוג המוצע רצים כתצפיות בלבד. הדוחות המוכנים נכתבים עם הבחירה.",
  rpProfilePart: "הפרופיל והגבולות שלו",
  rdHelpMore: "אפשרויות וחלקים שמקלידים, ואינם ברשימה שבספרייה:\n[[tracking | table]] הטבלה בלבד · [[tracking | tol 2, outside 1%]] סבולת · [[navigation | position]] / velocity / attitude / table · [[differences | table]] · [[parted A B | table]] · [[runs max SIGNAL]] הריצות מדורגות לפי מספר אחד · [[changed FILE | from 2, to 8]] · [[regression earlier.results.json]] מה השתנה מאז דוח קודם\n[[chain strip]] השלבים בשורה אחת · [[chain method]] · [[chain response]] · [[chain imu]] · [[chain identify]] · [[chain fidelity]] (הם מגיעים עם הדוח המוכן *טיסה מקצה לקצה*)\n[[health | table]] כמה ריצות בטבלה אחת · [[moments | flags]] רק מה שההקלטה מסמנת · [[verdicts | observations]] · [[quality | quiet]] כלום כשכל הקלטה שמישה\n[[answer]] ו-[[summary]] הן פתיחות ישנות - [[bottomline]] אומר את שתיהן.",
};
