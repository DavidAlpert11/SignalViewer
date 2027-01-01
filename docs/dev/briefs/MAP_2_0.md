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

