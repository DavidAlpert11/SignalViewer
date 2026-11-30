<p align="center">
  <img src="assets/png/icon-128.png" width="88" alt="Signal Viewer icon">
</p>

<h1 align="center">Signal Viewer</h1>

<p align="center">
  <b>Find what went wrong. Prove what is right. Send the answer.</b><br>
  An offline workbench for engineers who analyse and validate time-series and measurement data –<br>
  test runs, simulation output, logs and parameter sweeps – on their own machine.
</p>

<p align="center">
  <a href="https://pypi.org/project/signalviewer/"><img alt="PyPI" src="https://img.shields.io/pypi/v/signalviewer?label=PyPI"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-3776AB">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <a href="https://davidalpert11.github.io/SignalViewer/"><img alt="Documentation" src="https://img.shields.io/badge/docs-site-0A7BBB"></a>
</p>

<p align="center">
  <a href="https://github.com/DavidAlpert11/SignalViewer/releases/latest"><b>Download</b></a> (Windows, Linux, macOS)
  &nbsp;·&nbsp; <a href="https://davidalpert11.github.io/SignalViewer/"><b>Documentation</b></a>
  &nbsp;·&nbsp; <a href="https://davidalpert11.github.io/SignalViewer/GUIDE.he/"><b>מדריך בעברית</b></a>
  &nbsp;·&nbsp; 🎬 <a href="docs/media/demo_simulation.mp4">90-second demo</a>
</p>

```bash
pip install signalviewer && signalviewer        # the app, with its examples - nothing else to prepare
```

<p align="center">
  <img src="docs/images/00_hero.png" alt="A flight judged against its simulation: roll and pitch overlaid, the differences within a ±3° tolerance, the cursor on the worst moment, and Compare's verdict" width="100%">
</p>

## Why Signal Viewer

**From one run to a whole sweep, in one place, offline:** **1. a run** - open it, look, find what went wrong;
**2. runs** - a folder of recordings or simulations becomes one table, a row each, a click back to the recording;
**3. a sweep** - which parameters hold in every scenario, and what to run next.

Open a recording or a simulation's output and see every signal on one time axis. Compare it with the run it
should match, find what changed and why, check it against your limits, choose parameters from a sweep of
runs – and send a report anyone can open. It is made for test engineers (flight, vehicle, bench) and
simulation engineers, and it runs entirely on your machine: no account, no cloud, no telemetry, no internet.

- **Any time-series data** – CSV, Parquet, HDF5, MATLAB `.mat`, CAN + `.dbc`, ROS 2 `.mcap`, flight logs, or your
  own format through a short Python reader ([formats](#supported-formats)).
- **Bytes to signals** – a serial link, a radio or a bus recorded byte by byte, or a receiver's raw NMEA: the
  messages found by themselves (the byte patterns that repeat: header, footer; length, type, checksum), the template
  proposed – 16-bit LSB or MSB first, signed, 32-bit, floats – or defined by clicking the bytes in four guided steps,
  and the values become a recording you can save as CSV; or listen live to a serial port, UDP or TCP.
- **A communication channel checked** – TX and RX, in one file or two, made one channel of requests and replies;
  every anomaly counted on every message (bad checksums, lost and broken frames, missing or late replies, counter
  skips, silences, reconnects) and whether it is the link's or likely the sniffer's; similar recordings compared by
  themselves, the one that stands out marked.
- **Found in this file** – what the app can do by itself with a file, found from its signal names (command and
  response, objects on a map, truth vs navigation, modes, sensors in copies), said in one line as it opens.
- **Always answering** – zoom, the cursor and the report never wait behind an analysis: the heavy ones run in processes
  of their own, and a request for a view that moved on is dropped, not queued. The app starts empty and offers the last
  work in one click, behind a splash that shows at once (in your language and theme).
- **Decoding templates** – a stream's whole set-up kept as a file; the next recording with the same signal names is
  decoded in one click.
- **Runs side by side** – different clocks and rates aligned; every shared signal ranked by how much it differs.
- **What changed?** – the signals that left their usual range, in time order, and which one led which.
- **Pass / fail you can defend** – limits and requirements (settling, overshoot, rise time, tracking a reference,
  rate, order of events), a golden run with tolerances, data quality; a verification report with a verdict per
  requirement and run, a verdict column per run for a Monte-Carlo folder; the same checks headless in CI.
- **It looks by itself** – every file is searched for numbers that are not numbers, oscillations and every
  commanded / measured pair (how far it stays from its command, how its steps settle); a flight log adds its health
  check; your own rules apply to every file they match.
- **Sweeps** – the parameter sets that hold in every scenario, and a loop that runs your simulation until the best
  stops changing; a folder of runs measured file by file - with the built-in measures or your own Python.
- **No point left out** – numbers always use all the data; plots are reduced only so that every spike is still drawn.
- **One file to send** – one click writes a ready report made of parts (the requirements' verdict, commanded vs actual, navigation errors between objects, the scenario and its special moments, and the main differences between files with the central region of the change), or write it like Markdown, with `[[tab.plot]]` for a plot and `{{ max(Roll) }}` for a value of every sample, a live preview beside it; an offline HTML page that opens with how the conclusion was reached, PDF and Word from the same text - or **in LaTeX, as in Overleaf, offline** (a PDF preview from your own TeX, a project for Overleaf); a plot or a tab sent live onto a Confluence page (every sample, one click).
- **English and Hebrew** (right to left), light and dark themes.

## Quick start

| | |
|---|---|
| **Windows** | `SignalViewer-Setup-X.Y.Z.exe` or the portable `.zip` from the [latest release](https://github.com/DavidAlpert11/SignalViewer/releases/latest) – no administrator rights |
| **Linux / macOS** | the portable `.7z` from the [latest release](https://github.com/DavidAlpert11/SignalViewer/releases/latest) (macOS: Apple silicon), or Python below |
| **Python 3.9+** (64-bit) | `pip install signalviewer`, then `signalviewer` (the app) or `signalviewer-cli` (the command line) – [which Python](docs/install.md) |
| **From source** | `git clone`, `pip install -r requirements.txt`, `python run.py` – the first start builds the UI (Node.js LTS, about half a minute) |

Then pick an example on the welcome screen – a Simulink model judged by its requirements, a model against its
test, many runs of a simulation, a fault to find, a smart sweep, an ArduPilot flight on the map beside its plots. Each has a known answer and is
built in front of you in two or three steps – each step says what is on screen and its button does the next one
(*Show the result* does the rest); every example (a process simulation in HDF5, a pump on a test bench, byte
streams, flight logs, sweeps…) is in *Help → Examples*, by task.
The packages are not code-signed yet – [what to do the first time](docs/install.md#first-start-windows-and-macos-warnings).

## A tour

<table>
<tr>
<td width="50%" valign="top">
<b>Find what went wrong</b><br>
Two cursors around the moment, then <i>What changed?</i> – who moved first and who led whom.
<a href="https://davidalpert11.github.io/SignalViewer/investigate-tutorial/">Tutorial</a><br><br>
<a href="docs/images/47_what_changed.gif"><img src="docs/images/47_what_changed.gif" alt="What changed? as it happens: two cursors pulled around the roll's first jump, the question asked, and the answer - five signals changed, the first is Wind at -0.44 s, who leads whom as arrows"></a>
</td>
<td width="50%" valign="top">
<b>One verdict per file</b><br>
Your requirements and limits per phase or mode, the data's quality and what the app finds by itself – each a click from its moment.
<a href="https://davidalpert11.github.io/SignalViewer/sim-vs-flight/">Sim vs. flight</a><br><br>
<a href="docs/images/09_health_check.png"><img src="docs/images/09_health_check.png" alt="Checks: one verdict for the file, the data quality and the log's health findings as tinted cards, each a click from its moment"></a>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<b>Plots that read like instruments</b><br>
Values at the cursor with their units, statistics of what is on screen, modes as a band.
<a href="https://davidalpert11.github.io/SignalViewer/GUIDE/">User guide</a><br><br>
<a href="docs/images/01_overview.png"><img src="docs/images/01_overview.png" alt="Several plots on one time axis: the legend with values at the cursor and their units, the modes as a band inside the plot"></a>
</td>
<td width="50%" valign="top">
<b>Choose parameters that hold everywhere</b><br>
Filter on any axis – the count and the table follow; which sets hold in every scenario, the next runs to make.
<a href="https://davidalpert11.github.io/SignalViewer/smart-sweep-demo/">Smart-sweep demo</a><br><br>
<a href="docs/images/45_sweeps_filter.gif"><img src="docs/images/45_sweeps_filter.gif" alt="Sweeps, All runs: a filter on energy and then on roll error narrows the 810 runs step by step; the count above the plot follows each step"></a>
</td>
</tr>
</table>

**See it in space.** Any recording with positions, on satellite photos or an offline map, in 3D over the real
terrain – the cursor's moment on the track and in every plot at once. Online maps are opt-in; offline is the
default. [Map and 3D](https://davidalpert11.github.io/SignalViewer/maps-and-3d/)

<p align="center"><a href="docs/images/46_satellite_replay.gif"><img src="docs/images/46_satellite_replay.gif" alt="A flight in 3D over satellite photos and the terrain, played through: the vehicle moves along its track, coloured by flight mode, while the cursor moves in the altitude and roll plots under it" width="100%"></a></p>

**Send the answer.** One HTML file that opens with the process in brief – the data, what was checked, what it
shows, the conclusion – then the plots, map and 3D on one time bar, the time plots zooming together. Any browser, no
install. Or a plot or a tab **sent straight onto a Confluence page** – paste the page's link, done; it goes where the
page says `[[signalviewer]]` or under the heading you pick – still live: zoom to every sample, the cursor, the
statistics and the notes. Or drag it out of the window: a folder gets the interactive page, Word a sharp picture.
*Automatic report* looks at what the files have and writes a report of ready-made parts you then edit - with
several files, the signals that differ most and the central region of the change, zoomed. Write it in Markdown or
in **LaTeX**, in an editor with its own undo and comments – your preamble, `align`, `tabular`, with the app's plots, parts and values still in it – previewed as a
PDF, offline, with nothing to install (the app carries its own LaTeX), or sent as a project to Overleaf.
[Writing a report](https://davidalpert11.github.io/SignalViewer/reports/)

<p align="center"><a href="docs/images/57_report_latex.png"><img src="docs/images/57_report_latex.png" alt="The automatic report written in LaTeX: the source with the ready-made parts as references, beside the PDF the computer's own XeLaTeX made" width="80%"></a></p>
A folder of recordings becomes one table too: the same numbers measured in each, one row per recording.

**Bytes to signals.** A link recorded byte by byte – or heard live on a serial port, UDP or TCP – is decoded by
itself: the messages, their types and order, the checksum errors, which message answers which and how fast. Four
steps take you from the raw signal to its variables: what it carries (TX, RX, both with a direction signal), the
byte patterns that repeat and the first messages byte by byte – as hex, numbers or ASCII; click a byte to say what it
is – each message's values as you define them (16-bit LSB / MSB first, a double, text, a conversion formula), every
message counted and in its order, and a recording of its own, saved as CSV like any input; a raw NMEA file opens as a track on the map at once. One *Messages* panel holds it all: the byte streams,
the message types of the logs (MAVLink included), the links running now and a library of structures.
[Messages: from bytes to signals](https://davidalpert11.github.io/SignalViewer/messages/)

**A communication channel.** Beyond each message's content the app finds what repeats - the header, the checksum,
which reply answers which request, the handshake - and what breaks it, on every message: bad checksums, broken or
lost frames, wrong lengths, unknown types, counter skips, silences, missing and late replies, retries, reconnects, a
handshake out of order. Each is drawn on a time strip and said whose it most likely is: the link's, or the sniffer's
(the link shows the bytes were fine). TX and RX may come from two files, even with two clocks apart; the same channel
in similar recordings is compared by itself, the one that stands out marked.

<p align="center"><a href="docs/images/58_channel.png"><img src="docs/images/58_channel.png" alt="The channel on the Messages page: every anomaly by kind and whose it is on a time strip, and the second recording of the same link compared by itself - what stands out" width="80%"></a></p>

<table>
<tr>
<td width="50%" valign="top"><a href="docs/images/53_messages_structure.png"><img src="docs/images/53_messages_structure.png" alt="The Messages panel: the structure proposed - header A5 5A, the type byte, xor8, the footer 0D 0A, and each message's fields with their type and byte order"></a></td>
<td width="50%" valign="top"><a href="docs/images/52_messages_recording.png"><img src="docs/images/52_messages_recording.png" alt="Both directions of a serial link decoded into recordings of their own: attitude, status with its mode as a band, acknowledgements - one plot per message"></a></td>
</tr>
</table>

<p align="center"><a href="docs/images/56_messages_steps.png"><img src="docs/images/56_messages_steps.png" alt="The Messages panel's steps: the byte patterns that repeat with the header first, the first messages byte by byte coloured by role - header, length, type, values, checksum" width="80%"></a></p>

<p align="center"><a href="docs/images/55_messages_panel.png"><img src="docs/images/55_messages_panel.png" alt="The Messages panel: a serial link's byte streams with their message types and rates, a flight log's message types with fields, count and rate - and a message's fields plotted" width="80%"></a></p>

<p align="center"><a href="docs/images/42_report_process.png"><img src="docs/images/42_report_process.png" alt="A report opening with 'The process in brief', then the plots with their statistics" width="80%"></a></p>

## Supported formats

| Data | Files | Notes |
|---|---|---|
| Tables | `.csv` / text, `.parquet`, `.h5` / `.hdf5` | the time column found by itself; in CSV and Parquet you can choose another |
| MATLAB / Simulink | `.mat` (v5 and v7.3) | Simulink's *Structure with time* by its signals' names, each on its own rate |
| CAN | candump, Vector `.asc`, CAN tables in CSV + `.dbc` | |
| Flight logs | ArduPilot `.bin`, MAVLink `.tlog`, PX4 `.ulg` | ready views and a health check; live MAVLink |
| Robotics | ROS 2 / Foxglove `.mcap` | no ROS installation needed |
| Binary packets | a layout (ICD) you describe | |
| Byte streams | a signal of bytes, byte columns, `.svraw` link recordings, raw NMEA `.nmea` | messages found by themselves; a structure (proposed or yours, `.svmsg.json`) makes them signals; live from serial / UDP / TCP |
| Anything else | a Python reader of a few lines | `signalviewer-cli readers --example` writes one to start from |

`pip install signalviewer` reads all of them; `signalviewer-lite` is the core, with extras for the rest
([install](docs/install.md)).

## In scripts and CI

```python
import signalviewer as sv
rec = sv.load("examples/bench/pump_run_07.parquet")   # any supported format
t, p = rec.signal("Pressure")                          # numpy arrays; the unit may be left out of the name
df = rec.to_dataframe(["Pressure", "MotorTemp"], t0=100, t1=500)
```

In the app, a plot's *Save / export ▸ Copy as pandas code* writes these lines for its own signals and span.

```bash
signalviewer-cli check   runs/*.parquet --checks checks.json --junit results.xml   # limits and requirements
signalviewer-cli check   runs/*.mat                                                 # each file's own <name>.checks.json
signalviewer-cli compare golden.csv runs/*.csv --tol-pct 2                          # against a golden run
signalviewer-cli validate                                                           # 29 passed, 0 failed
```

Exit codes and JUnit XML for CI; also export, a Sweeps table from a folder of recordings and a sweep's answer.
[Command line and Python](https://davidalpert11.github.io/SignalViewer/command-line/)

## Numbers you can trust

- Every computation is checked against an independent reference – [29 validation cases](docs/validation.md)
  with expected and measured values; run them yourself with `signalviewer-cli validate`.
- Numbers – counts, statistics, checks, exports – are always computed on all the data, never on what is drawn.
- Raw data is never changed: derived signals, offsets and alignments are recorded and undoable.
- Formulas run through a whitelist, never `eval`. The app listens on `127.0.0.1` only.
- What it does not do yet is written down: [known limitations](docs/limitations.md).

## Where it fits

| You mostly… | Also used | What Signal Viewer adds |
|---|---|---|
| stream ROS topics live | PlotJuggler, Foxglove | recorded runs compared and judged, pass / fail in CI, offline reports |
| work in MATLAB / Simulink | Simulation Data Inspector | no licence; test data, logs and CAN beside the `.mat`; sweeps of runs |
| review one flight log online | UAV Log Viewer, PX4 Flight Review | offline, many runs side by side, a folder of logs at once, your own limits |

## Documentation

[User guide](https://davidalpert11.github.io/SignalViewer/GUIDE/) ·
[Everything it does](docs/features.md) ·
[Install and build](docs/install.md) ·
[Command line and Python](docs/command-line.md) ·
[Validation](docs/validation.md) ·
[Known limitations](docs/limitations.md) ·
[What's new](CHANGELOG.md) ·
🎓 [Training film with narration, ten short chapters](docs/media/training.mp4)

## בעברית בקצרה

<div dir="rtl">

**מריצה אחת ועד סריקה שלמה, במקום אחד, בלי רשת:** **1. ריצה** – פותחים, מסתכלים, מוצאים מה השתבש; **2. ריצות** – תיקייה של הקלטות או סימולציות הופכת לטבלה אחת, שורה לכל ריצה, קליק בחזרה להקלטה; **3. סריקה** – אילו פרמטרים עומדים בכל תרחיש, ומה להריץ אחר כך.

**Signal Viewer** – סביבת עבודה הנדסית לניתוח ואימות של נתוני מדידה וסדרות זמן מכל מקור: ניסויי טיסה, רכב וספסל, פלט סימולציות, ROS 2 ו־CAN, וסריקות פרמטרים. הכול על המחשב שלכם, בלי חשבון ובלי אינטרנט.

- **מוצאים מה השתבש:** שני סמנים סביב הרגע ו*מה השתנה?* – מה זז ראשון ומי הוביל את מי.
- **שופטים ריצה:** מגבלות ודרישות (התייצבות, חריגה, זמן עלייה, מעקב אחרי ייחוס, קצב, סדר אירועים), טולרנסים מול ריצת ייחוס ואיכות נתונים – פסיקה אחת לכל קובץ, דוח אימות עם פסק דין לכל דרישה ולכל ריצה, עמודת פסק דין לכל ריצה בתיקיית מונטה־קרלו, ואותן בדיקות גם ב־CI.
- **מסתכלת בעצמה:** בכל קובץ האפליקציה מחפשת ערכים שאינם מספרים, תנודות וכל זוג של פקודה ומדידה (כמה רחוק מהפקודה, איך המדרגות מתייצבות); ללוג טיסה יש גם בדיקת תקינות; כללים משלכם חלים על כל קובץ שמתאים להם.
- **בוחרים פרמטרים (Sweeps):** אילו סטים עומדים בכל תרחיש, סט אחד לכמה מערכות, ולולאה שמריצה את הקוד שלכם עד התכנסות.
- **תמיד מגיבה:** זום, סמן ודוח לא מחכים לאנליזה – הכבדות רצות בתהליכים נפרדים, ובקשה למבט שכבר השתנה מבוטלת ולא נכנסת לתור. האפליקציה עולה ריקה ומציעה את העבודה האחרונה בקליק.
- **נוחה ביום־יום:** חיפוש הגדרה לפי מילה, Ctrl+K עם הקיצור בצד, סרגל הדוח במילים (*הוספה ▾*), טעינה של שפה אחת בלבד בהפעלה, והעתקת גרף כקוד pandas.
- **תבניות פענוח:** ההגדרה המלאה של זרם הודעות נשמרת כקובץ; הקלטה הבאה עם אותם שמות סיגנלים מפוענחת בקליק.
- **תיקייה של ריצות:** כל קובץ נמדד בתורו – במדדים המובנים או בפייתון משלכם – בלי לטעון את כל הריצות.
- **אף נקודה לא נעלמת:** המספרים תמיד על כל הנתונים, והגרף מוקטן רק כך שכל קפיצה עדיין מצוירת.
- **מבתים לסיגנלים:** קו תקשורת שהוקלט בית אחר בית, או NMEA גולמי של מקלט: ההודעות נמצאות לבד (כותרת, אורך, סוג, checksum, סיומת), האפליקציה מציעה מבנה – 16 ביט LSB או MSB קודם, עם סימן, 32 ביט, float, double, טקסט – או שמגדירים אותו בארבעה שלבים מודרכים – הבתים כ־hex, מספרים או ASCII, ולחיצה על בית אומרת מה הוא (כותרת, אורך, סוג, ערך), עם נוסחת המרה – כל הודעה נספרת ומוצגת לפי הסדר, והערכים הופכים להקלטה שנשמרת גם ל־CSV. אפשר גם להאזין חי לפורט טורי, UDP או TCP. חלונית *הודעות* אחת מרכזת הכול: זרמי הבתים, סוגי ההודעות של הלוגים (גם MAVLink), הקווים הפעילים וספריית מבנים.
- **ערוץ תקשורת:** TX ו-RX, בקובץ אחד או בשניים, מוגדרים כערוץ אחד של בקשות ותשובות; כל חריגה נספרת על כל הודעה (checksum שגוי, הודעות שאבדו ונשברו, תשובות חסרות או מאוחרות, דילוג במונה, שקט, התחברות מחדש) – ולכל אחת אם היא של הקו או כנראה של הסניפר; הקלטות דומות מושוות מעצמן, וזו שבולטת מסומנת.
- **נמצא בקובץ:** מה שהאפליקציה יכולה לעשות לבד עם קובץ, לפי שמות הסיגנלים (פקודה מול ביצוע, אובייקטים על מפה, אמת מול ניווט, מצבים, חיישנים בכמה עותקים) – בשורה אחת כשהוא נפתח.
- **אפליקציה אחת:** חקירה, הודעות, בדיקות והדוח נפתחים כעמודים באותה מסגרת (ראש, עמודת תוכן, ומה שעובדים עליו), וחוזרים לצד הגרפים כשפעולה צריכה אותם; הדוגמאות נבנות מולכם בשניים־שלושה שלבים.
- **מפה ותלת־ממד:** תצלומי לוויין או מפה לא מקוונת, מעל פני השטח האמיתיים, לצד הגרפים – הרגע של הסמן על המסלול ובכל הגרפים יחד.
- **שולחים את התשובה:** לחיצה אחת כותבת דוח מוכן מחלקים (פסק הדין של הדרישות, פקודה מול ביצוע, שגיאות ניווט בין אובייקטים, התרחיש והרגעים המיוחדים, וההבדלים העיקריים בין קבצים עם האזור המרכזי של השינוי), או כותבים את הדוח כמו Markdown, או ב־LaTeX כמו ב־Overleaf – בלי אינטרנט ובלי להתקין דבר, בעורך עם ביטול והערות משלו – עם גרפים וערכים מהנתונים ותצוגה חיה; דוח HTML אחד שנפתח ב"התהליך בקצרה", וגם PDF ו־Word, או גרף ולשונית שנשלחים חיים ישר לדף Confluence – מדביקים את הקישור לדף וזהו (למקום שבו כתוב בדף <code dir="ltr">[[signalviewer]]</code> או מתחת לכותרת שבוחרים); או גוררים אותם אל מחוץ לחלון – לתיקייה דף אינטראקטיבי, ל־Word תמונה חדה. תיקייה של הקלטות – טבלה אחת, שורה לכל הקלטה.

**התקנה:** מ־[השחרור האחרון](https://github.com/DavidAlpert11/SignalViewer/releases/latest) (Windows, Linux, macOS), או <code dir="ltr">pip install signalviewer</code> (Python 3.9 עד 3.15, 64 ביט). **מדריך:** [docs/GUIDE.he.md](docs/GUIDE.he.md).

</div>

## Contributing

Bug reports with a file that shows the problem, readers for new formats and pull requests are welcome – see
[CONTRIBUTING.md](CONTRIBUTING.md). Security issues: [SECURITY.md](SECURITY.md).

## Citation

If you use Signal Viewer in published work, please cite it – GitHub's *Cite this repository* reads
[CITATION.cff](CITATION.cff).

## License

[MIT](LICENSE) – free to use, change and ship, also commercially. Third-party parts keep their own licences:
uPlot (MIT), three.js (MIT), the report fonts (SIL OFL), CesiumJS (Apache-2.0), map data from OpenStreetMap
(ODbL), Natural Earth and the AWS Terrain Tiles; the satellite photos are Esri's, fetched only when you choose
them ([details](docs/maps-and-3d.md#offline-map-data)).
