# The map: rules, and what is done (a researcher, 2026-12-31; adopted by the manager)

The owner asked whether to build a map of the level of a video he saw (it cannot be opened from a cloud session; nobody here has seen it), and to let an agent set the rules first.
**In part.** Near an object our map is strong. **The first look at the whole track is what fails, and that is where he starts.** No megabytes, no network: it is drawing work. A film map (photographed cities, animated flights) helps nobody to analyse, and its pictures may not be kept offline.

| | Rule, by worth | Ours today |
|---|---|---|
| 1 | Height over the ground is read in the opening view, without a press | no: a flight of 40 m looks painted on the ground (from the side: yes) |
| 2 | The gap between navigation and truth is seen or said at the zoom of the whole track | near yes, far no: a gap of 6 m is under a pixel |
| 3 | A track never disappears without a word | no: it ends at a hillside as if the recording did (18 % of the samples were under our ground) |
| 4 | What is not known is drawn as not known | half: a hole is not bridged; the filter's own sigma is never drawn |
| 5 | Where two tracks cross one sees which is higher | no |
| 6 | The background never beats the data | half: a new session opens on an invented landscape, against his word |
| 7 | A useful picture in 1 s, all of it in 10 s | not here: 18 - 43 s on a loaded machine; the landscape costs about 15 times the drawing |
| 8 | Panels and labels never cover the track | no: the relation's box hides the end of the flight |
| 9 | Scale and north from above, exaggeration said | yes |
| 10 | A colour scale for everybody | no: the error is green to red |
| 11 | Offline, without a graphics card | yes, slowly |

**M1 and M2 are on main (2027-01-01).** The first picture 5.5 - 6.2 s -> 4.5 - 4.8, the whole 11 - 13 -> 6 (software drawing, a busy machine).

## The changes, in order (M1 and M2 are one task)
- **M1. Height at a glance:** the curtain by itself in the free view when the vehicle is off the ground (the reference alone), the height written at its highest point and at crossings; *Alt* means one thing on the map and on the plot (the GNC example: -174.5 on one, 41 on the other).
- **M2. Calm ground first:** the drawing opens, the landscape is one press away, and whoever chose a ground keeps it; the error from blue to orange. (The manager's decision, 2026-12-31: his word is *a made-up ground is a choice, never the default*. Undo: `geoBase` in `store/slices`.)
- **M3. Never vanish:** the hidden part faint and dashed, one line *18 % of this track is under the ground we know (a grid of 139 m)*: *does not fit*, never *fault*. A trial of half a day first: can the line type do it; how often is it said falsely over the examples.
- **M4. The gap from far:** *largest gap 59 m, at 110 s*, a press goes there; the stretch without a receiver on the solution's track; the filter's own sigma as a soft band, named as its own.
- **M5. Room for the track:** the fit into the part free of panels; labels keep off each other.
Later: Copernicus 30 m heights (free, with its name said; about 26 MB for a square of one degree).

## M6. What really stands there (the owner, 2027-01-01)
He asked whether a more realistic offline map should get rules for the ground's textures, buildings, trees, bridges, as games do (GTA 6), if it is light on memory: *decide, and develop*.

**Decided: real things, yes; invented things near the track, no.** A game invents a city, and there it does no harm. Here an engineer asks how far the drone was from the roof: a building that is not there is a wrong answer, and one that is there and not drawn is a missing one.
So what a game does by rules we do with the SHAPE alone; the PLACE and the height come from data (OpenStreetMap / Overture, ODbL). What a real height is not known for is drawn at a usual one and looks it (paler, and said).
The ground itself stays calm; the landscape by choice has its textures already (`natural.py`), and they are not what is missing.

| | What | From | How it is light |
|---|---|---|---|
| 1 | Buildings | footprint, height or floors | a box of its footprint with a roof by rule; only within some 2 km of the track; those far away as plain boxes |
| 2 | What a flight can hit: masts, chimneys, power lines, wind turbines, towers, cranes | points and lines with heights | one small shape each, drawn many times (instances: 32 bytes each) |
| 3 | Bridges | the road's own tag | the road lifted on its deck, piers by rule |
| 4 | Woods | the wood's outline | two or three tree shapes drawn many times inside the real outline; few from far, never one alone said to be real |

**The budget, before the build:** at most 60 MB of memory in the page for all of it and 20,000 things at once; the first picture not later than today; nothing of it in the light mode (no graphics card) but what a flight can hit and the buildings nearest to the track; at most 15 MB more in the package for Israel, and a pack for any other area (`make_basemap.py --pack`). A file without a track loads none of it.
**What it gives an engineer, and the reason to do it:** *closest to a building: 12 m, at 94 s*, with a press that goes there. Said only where the data is, with how well heights are known.
**The trial that can stop it:** one square of 5 x 5 km with the copter's track: pictures before and after, memory, pictures a second with and without a graphics card. If the flight is no longer the first thing one sees, or the budget breaks: only row 2 stays.

### The trial (2027-01-01, `agent/map-stands` 00f04938d, not merged)
Two squares, Ein Gev and central Tel Aviv, from Overture (ODbL). Software drawing; no graphics card was measured.

| Limit, written before | Measured | |
|---|---|---|
| 60 MB in the page, 20,000 things | +16 MB, 15,558 (Tel Aviv); +4 MB, 587 (Ein Gev) | holds |
| the first picture not later | no later beyond noise; the whole one up to 1 s later | holds |
| the flight is the first thing one sees | free and above: yes; **from the side in Tel Aviv the towers compete with the track** | **missed in one view** |
| 15 MB more in the package for Israel | about 22 MB (2.2 M buildings, 10 bytes each) | **missed** |
| *closest to a building: 12 m* | **a height is known for 1.1 % of 3.45 M buildings**, none at Ein Gev; of 19,824 power towers, for 1 | **cannot be said** |

Pictures a second: 5.1 -> 3.3 full, 13.6 -> 11.7 light (Tel Aviv).

**Decided by the manager:** the limits stay, so it does not land as it is. It goes on, because the place is recognised at once and that is what the owner asked for; it lands only when all of these hold:
1. The side view: the flight first also in Tel Aviv (what stands between the eye and the track, or behind it above the horizon, goes quieter or lower).
2. **Any place in the world, none of them special** (the owner, 2027-01-01: *general, not for one area; an app anyone can use*; he has no heights to give). This replaces "15 MB for Israel": no country's buildings are in the package, only the examples' squares (under 1 MB).
   An area comes as one small file, by one press on the map (*Buildings for this area*: round this recording, or the rectangle on the screen), from Overture, which covers the world.
   It says before the press how big it is, that it comes from the internet, and that the server learns which area was asked for. Never by itself. Kept on this computer, works offline from then on; the same file can be carried to a computer without internet (*My maps*) or made there by the tool. A long way or a large area: cut to what lies near the track, with a limit that is said.
   Measured in at least six unlike places (a dense European city, a North American suburb, an East Asian city, an African or South American town, farm land, a coast): what share has a height, the file's size, the time to fetch.
3. An off switch, kept with the other choices of the map; the line says how many heights are not known.
4. **No clearance to a building, in numbers or in words,** unless the six places show somewhere that heights are really known; then only for a building whose own height is recorded, as a decision of its own. A site file with heights can already give one. Row 2 (masts, lines) waits for a source with heights: a mast drawn at a guessed height is the invented thing this plan refuses.
5. A check with a graphics card (the owner's computer), and the whole suite.

## M7. A world by rules, wholly offline (the owner, 2027-01-01: *support an app that is entirely offline, and propose generic rules*)
This comes BEFORE M6 and does not need it. M6's press for an area is an addition for who has the internet. "Nothing invented" of M6 is replaced by: **what is invented is drawn as a landscape, says so, keeps off the track, and is never measured.**

**No data is added.** What is known everywhere already (in the package): heights, shore, lakes, rivers, main roads, outlines of towns, trees / dryness / ice / red desert every 5 km. The rules read only these, by the place's own coordinates: the same place looks the same every time, on every computer.

| What | The rule |
|---|---|
| Bridges | a known road over a known river or inlet: a deck and piers. The crossing is real, its shape is not |
| Towns | only inside a known outline; denser and taller to the middle, by the town's size; blocks along the known roads, then the quarter's own grid (the one `natural.py` draws, so that roofs stand on their blocks); no house on water, on a road or on a steep slope |
| Roofs | flat where dry, pitched where wet or snowy; pale local tones, never a track's or a finding's hue |
| Trees | as many as the cover says; palm / broad leaf / conifer by latitude, height and dryness; none above their line, in a desert, on a road; rows at fields and rivers |
| Ground | rock on steep slopes, sand, snow above its line, fields on flat wet land, wet sand at a shore |
| Far away | plain colour, as now: nothing stands beyond some 2 km |

**What keeps it honest and the flight first:**
1. It is the *Landscape* choice (*Map*), one press, remembered; the calm ground stays what opens. The line *Illustrated ground: houses, trees are not real* is always on the picture, also a saved one and a report's.
2. Nothing invented stands within 30 m sideways of a track, and nothing within 150 m is higher than half the track's height above the ground there; over a takeoff, a landing and a drive the ground is clear. So no picture can show a hit or a near miss that did not happen.
3. No number, finding, height above the ground or report reads an invented thing.
4. Where real buildings are on this computer (M6), they replace the invented ones of that place, and the line says which is which.

**The budget, before the build:** 0 MB more in the package; 60 MB in the page; 20,000 things; the calm map not touched at all (first picture, memory); in the landscape the first picture as today and the things within 2 s after it; pictures a second in the light mode at least 80 % of today's there; nothing asked of the network.
**What can stop it:** in the pictures of eight unlike places (a dense city, a small town, a desert, a wet forest, high mountains, farm land, a coast, snow) it looks like a toy or hides the flight: then only the bridges, the trees and the ground stay.

