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
