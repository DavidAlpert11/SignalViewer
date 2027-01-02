/* Made by tools/make_api_types.py from the server's declared types (backend/app/routes: objects.py, maps.py, heights.py, sweeps_far.py). Do not edit by hand. */

export interface AfterEnd {
  /** m */
  d: number;
  t: number;
  /** first | last: which end of the recording holds the number alone */
  side: string;
}

/** A name that almost gave a role, and why it did not. */
export interface AlmostRole {
  id: string;
  name: string;
  role: string;
  /** spelling, suffix, glued or noframe */
  why: string;
  detail: string;
}

export interface AreaRemoved {
  removed: number;
  /** bytes */
  freed: number;
}

export interface ClassReason {
  word?: string;
  known?: string;
  names?: boolean;
}

export interface ClockShift {
  /** s the solution's clock would be late (below 0: early) */
  s: number;
  /** m: the largest gap then */
  left: number;
}

export interface CompareAnswer {
  reference: string;
  frame: string;
  stats: ErrorStats[];
  /** by quantity: why the reference cannot be compared in it */
  reasons: Record<string, string>;
  /** by quantity */
  left_out: Record<string, LeftOut[]>;
  /** by quantity, object and component; absent for points = 0 */
  values?: Record<string, Record<string, Record<string, TimedValues>>>;
  /** by quantity, object and component; absent for points = 0 */
  errors?: Record<string, Record<string, Record<string, TimedValues>>>;
  /** the file written, when one was asked for */
  csv?: string;
}

export interface CompareRequest {
  /** The files the objects are in (several: an object named "file:name" where two files share a name); absent: every open file. */
  runs?: string[] | null;
  /** The reference object's name (as /api/objects/detect gives it), e.g. "POS". */
  reference: string;
  /** The objects compared with it; absent: every other object. */
  objects?: string[] | null;
  /** Any of position, velocity, attitude. */
  what?: string[];
  /** ned, enu, ecef, lla (north / east / up) or track (along / cross / up). */
  frame?: string;
  /** Values and errors decimated to about this many points each for display (0: none returned); the statistics are always on the full data. */
  points?: number;
  /** Also write the errors (full resolution, one time base) to this .csv file. */
  csv?: string | null;
}

export interface CrossingAt {
  lat: number;
  lon: number;
  /** the two, the upper one first */
  of: HeightAt[];
  step: number | null;
}

export interface DetectAnswer {
  files: FileObjects[];
}

export interface DetectRequest {
  /** Open files (run ids) to look in; absent: every open file except the derived one. */
  runs?: string[] | null;
  /** Also the objects *Add all* would not add (a local position with no origin, one in cm...). */
  all?: boolean;
}

export interface DragAnswer {
  found: boolean;
  /** kg / m2 */
  bc: number;
  r2: number;
  /** the samples it was fitted on */
  n: number;
}

export interface DragRequest {
  /** Latitude, longitude, altitude signal ids (and the velocity north, east, down). */
  sources: string[];
}

/** One error of one object against the reference, on the full data. */
export interface ErrorStats {
  object: string;
  qty: string;
  comp: string;
  rms: number | null;
  mean: number | null;
  max_abs: number | null;
  p95_abs: number | null;
  t_max_abs: number | null;
  samples: number | null;
}

/** One value for each moment `t`, null where there is none. */
export interface EstimateAnswer {
  t: number[];
  /** falls: nothing carries it; sinks: carried, coming down steadily; holds: carried, not coming down; hovered: it stood in the air before - no wing */
  state: ("ground" | "falls" | "sinks" | "holds" | "hovered" | "unknown")[];
  /** what the point rests on: its sinking now, its own earlier one, a typical glide; for a fall the drag it shows, none seen yet, or a motor still on */
  how: ("none" | "now" | "own" | "typical" | "drag" | "noDrag" | "pushed")[];
  /** m over the ground */
  agl: (number | null)[];
  /** what carries it across its path, over its weight */
  load: (number | null)[];
  glide: EstimateGlide;
  wind: EstimateWind;
  /** it goes on as now, without a motor's help where it is not coming down */
  point: EstimatePlace;
  band: EstimateBand;
  /** how far (m) it can glide, every 15 degrees from north; no thrust, and no height lost in the turn */
  area: (number[] | null)[];
  /** nothing carries it from now */
  cross: EstimatePlace;
  ground: EstimateGround;
  landing: EstimateLanding | null;
}

/** The point's band, seen from the vehicle: between two distances, to both sides of a bearing. */
export interface EstimateBand {
  /** m */
  near: (number | null)[];
  /** m */
  far: (number | null)[];
  /** degrees from north */
  bearing: (number | null)[];
  /** degrees to each side; 180: all round */
  half: (number | null)[];
}

/** Metres flown for each metre of height lost, and its band. */
export interface EstimateGlide {
  low: (number | null)[];
  mid: (number | null)[];
  high: (number | null)[];
}

/** What the ground is taken to be. */
export interface EstimateGround {
  /** first: the altitude the track started from - no heights here, or its altitudes cannot be put against them */
  by: "terrain" | "first";
  /** how far apart (m) the terrain's heights are */
  step: number | null;
  /** too far apart to show a hill */
  coarse: boolean;
}

/** Where the recording really came to the ground, and how the estimate did against it. */
export interface EstimateLanding {
  kind: "landed" | "impact";
  t: number;
  lat: number;
  lon: number;
  /** m: from each moment's point to it */
  off: (number | null)[];
  /** the share of the moments with a point whose band held it */
  inBand: number | null;
  /** the share of the moments with an area that held it */
  inArea: number | null;
}

export interface EstimatePlace {
  lat: (number | null)[];
  lon: (number | null)[];
  /** the ground there, in the track's own altitudes */
  alt: (number | null)[];
}

/** An object as the map holds it. */
export interface EstimateRequest {
  lat: string;
  lon: string;
  alt: string;
  /** The recorded velocity north, east, down, for *nothing carries it from now*. */
  velocity?: string[] | null;
  /** The heading (or the quaternion): only the wind needs it. */
  yaw?: string | null;
  qw?: string | null;
  qx?: string | null;
  qy?: string | null;
  qz?: string | null;
  angleUnit?: "deg" | "rad" | null;
  /** As set on the map. drone: no glide is offered; vehicle, ship: no answer. Any other changes nothing. */
  kind?: string;
  /** About so many moments, evenly in time; beside them the last two minutes each second and each change of state. */
  points?: number;
}

/** Where the air goes, m/s; null until the vehicle has turned enough to show it. */
export interface EstimateWind {
  north: (number | null)[];
  east: (number | null)[];
  /** one standard deviation, in its worse direction */
  sd: (number | null)[];
}

export interface FamilyMember {
  id: string;
  name: string;
  /** the segment that differs */
  seg: string;
  unit: string;
  cls: string | null;
}

export interface FarChecked {
  steps: FarStep[];
  ok: boolean;
}

export interface FarComputer {
  name: string;
  ssh: string;
  command: string;
  folders: FarFolder[];
  checked: Record<string, unknown>;
}

/** One folder both computers see: its path here, and there. */
export interface FarFolder {
  here: string;
  there: string;
}

export interface FarList {
  computers: FarComputer[];
}

export interface FarName {
  name: string;
}

export interface FarReq {
  name?: string;
  ssh: string;
  command: string;
  here: string;
  there: string;
  study_path?: string | null;
}

export interface FarStep {
  key: string;
  ok: boolean;
  code: string;
  values: Record<string, unknown>;
  text: string;
}

export interface FarStudy {
  study_path: string;
}

export interface FarTaken {
  taken: boolean;
}

export interface FileObjects {
  run: string;
  name: string;
  objects: FoundObject[];
  incomplete: PartOfObject[];
  nearMisses: AlmostRole[];
}

export interface FilterLane {
  ekf: string;
  n: number;
}

export interface FoundObject {
  key: string;
  runId: string;
  prefix: string;
  name: string;
  /** truth, navigation, receiver or other */
  cls: string;
  clsWhy: ClassReason;
  pos: "lla" | "ned" | "enu" | "ecef";
  /** the signal of each role */
  picks: Record<string, RoleSignal>;
  attitude: "angles" | "quaternion" | "none";
  /** a position with its altitude, and an attitude */
  full: boolean;
  missing: string[];
  nearMisses: AlmostRole[];
  /** the names do not say the frame */
  frameGuess?: boolean;
  /** a point aimed at: target, impact, waypoint or command */
  aim?: string;
  /** a position in metres written in another unit */
  badUnit?: string;
  lane?: FilterLane;
  origin?: ObjectOrigin;
  /** what then said the frame: values or site */
  frameBy?: string;
  /** names: the recording's names file says this object */
  by?: string;
  /** *Add all* would add it */
  addable: boolean;
}

export interface FramesAnswer {
  /** null: its values cannot be read */
  frames: ("ecef" | "enu" | "ned" | null)[];
  /** what said it */
  by: ("values" | "site")[];
}

export interface FramesRequest {
  /** Each: the x, y, z signal ids of a position whose names give no frame. */
  objects: string[][];
  /** Per object: its origin is the site file's beside its recording. */
  site?: boolean[] | null;
}

/** An object of a map, as far as its place goes. */
export interface GapObject {
  id: string;
  lat: string;
  lon: string;
  alt?: string | null;
  altRef?: string | null;
  kind?: string | null;
  cls?: string | null;
  aim?: string | null;
  /** the recording it is from */
  run: string;
  name?: string | null;
}

export interface GapRequest {
  objects: GapObject[];
  /** the map's pair: the id of the reference */
  reference?: string | null;
  /** ... and of the one compared with it */
  compared?: string | null;
  /** a plain ground a person made: a few metres apart is two objects */
  paper?: boolean;
  /** the thresholds set in Settings (navErr: a person's own limit), as /api/chain is asked with them */
  limits?: Record<string, number> | null;
}

export interface GapsAnswer {
  /** of each solution, the farthest first */
  gaps: TrackGap[];
  /** by solution: from when to when it went on with no receiver, as the recording says */
  lost: Record<string, number[][]>;
}

export interface GroundAt {
  ground: number | null;
  step: number | null;
}

export interface GroundOnline {
  on?: boolean;
}

export interface HeightAt {
  id: string;
  /** m above the sea */
  h: number;
  /** m over the ground there; null: not known */
  over: number | null;
}

export interface HeightGap {
  /** m, the solution's height from the reference's */
  max: number;
  t: number;
  /** m, where it is about the same all along */
  all: number | null;
}

export interface HeightProfile {
  t: number[];
  /** the distance along the track, m */
  d: number[];
  alt: (number | null)[] | null;
  ground: (number | null)[] | null;
  agl: (number | null)[] | null;
  length_m: number;
  /** how far apart the ground's heights are */
  step_m: number | null;
  /** why the ground is coarse or missing, and what to do */
  why: string;
}

export interface HeightsAnswer {
  /** by object: was it off the ground */
  aloft: Record<string, boolean>;
  /** by object: where it does not fit the ground that is known */
  under: Record<string, UnderGround>;
  /** of the reference; null: it kept to the ground, or its height is not known */
  peak: HighestPoint | null;
  /** where two tracks cross seen from above */
  crossings: CrossingAt[];
  /** how many more crossings there are than these */
  left: number;
}

export interface HeightsRequest {
  objects: SeenObject[];
  /** the id of the object whose highest point is asked for */
  reference?: string | null;
  /** no place is known: the ground is the level 0 */
  plain?: boolean;
  /** a plain ground a person made: a few metres apart is two objects */
  paper?: boolean;
}

export interface HeldAnswer {
  objects: (HeldCount | null)[];
}

export interface HeldCount {
  n: number;
  changes: number;
}

export interface HeldRequest {
  /** Each: the latitude and longitude signal ids of a position. */
  objects: string[][];
}

export interface HighestPoint {
  id: string;
  t: number;
  lat: number;
  lon: number;
  /** m above the sea */
  h: number;
  /** m over the ground there */
  over: number;
  /** how far apart (m) the ground heights there are */
  step: number | null;
}

export interface KeepBody {
  src: string;
  bounds: number[];
  zmin?: number;
  zmax?: number;
  name?: string;
}

export interface KeepEstimate {
  src: string;
  bounds: number[];
  zmin: number;
  zmax: number;
  maxZoom: number;
  tiles: number;
  have: number;
  bytes: number;
  allowed: boolean;
  reason: string;
  tooMany: boolean;
  limit: number;
  network: boolean;
}

/** The download of an area; none was started: `running` alone. */
export interface KeepProgress {
  running: boolean;
  id?: string;
  name?: string;
  src?: string;
  total?: number;
  done?: number;
  failed?: number;
  stopped?: boolean;
  error?: string;
}

export interface KeepStarted {
  id: string;
  name: string;
  src: string;
  bounds: number[];
  zmin: number;
  zmax: number;
  tiles: number;
  created: string;
  estimate: KeepEstimate;
}

export interface KeptArea {
  id: string;
  name: string;
  src: string;
  bounds: number[];
  zmin: number;
  zmax: number;
  tiles: number;
  created: string;
  /** its tiles on the disk now */
  present: number;
  bytes: number;
}

export interface KeptAreas {
  areas: KeptArea[];
}

export interface LayerReach {
  down: boolean;
}

export interface LeftOut {
  object: string;
  why: string;
  code: string;
}

/** A place or an airport the offline map names. */
export interface MapName {
  /** longitude */
  x: number;
  /** latitude */
  y: number;
  /** in English */
  n: string;
  /** in Hebrew */
  h: string;
  /** its rank; 1: the most important */
  r: number;
  /** 1: an airport */
  a?: number;
}

export interface MapNames {
  places: MapName[];
  attribution: string;
}

export interface MyMap {
  id: string;
  kind: "mbtiles" | "xyz" | "tms";
  path?: string;
  url?: string;
  name: string;
  /** of a file's tiles */
  format?: string;
  minzoom: number;
  maxzoom: number;
  /** south, west, north, east */
  bounds: [number, number, number, number] | null;
  attribution: string;
  /** its layer: my:<id> */
  src: string;
  ok: boolean;
  problem: string;
  localOnly: boolean;
}

export interface MyMapAdded {
  id: string;
  kind: "mbtiles" | "xyz" | "tms";
  path?: string;
  url?: string;
  name: string;
  /** of a file's tiles */
  format?: string;
  minzoom: number;
  maxzoom: number;
  /** south, west, north, east */
  bounds: [number, number, number, number] | null;
  attribution: string;
  /** its layer: my:<id> */
  src: string;
  ok: boolean;
  problem: string;
  localOnly: boolean;
  /** a server's answer; null: not asked */
  reachable?: boolean | null;
}

export interface MyMapBody {
  kind: string;
  path?: string;
  url?: string;
  name?: string;
  maxzoom?: number | null;
  attribution?: string;
}

export interface MyMaps {
  maps: MyMap[];
}

export interface MyPlaces {
  places: Place[];
  path: string;
}

export interface NamedUnit {
  unit: string;
  /** suffix or brackets: where the name says it */
  from: string;
}

/** Where local metres start on the Earth: three signals (`ids`), or the place the site file says (`at`). */
export interface ObjectOrigin {
  ids?: string[];
  at?: number[];
  via: string;
  /** own, known, sibling or site */
  rule: string;
  /** the site stands above its origin */
  above?: boolean;
  frame?: string;
  /** the log may reset it */
  moves?: boolean;
}

/** A prefix with some position, not enough for an object. */
export interface PartOfObject {
  runId: string;
  prefix: string;
  has: string[];
  missing: string[];
}

export interface PhotoHere {
  src: string | null;
  name: string;
}

/** A named point, line or area on every Map (the airfield, the range, the ground station), or a saved camera view (svcore/places.py `clean`). */
export interface Place {
  id: string;
  name: string;
  kind: "point" | "line" | "area" | "view";
  /** a point's position; a line's / area's first point; a view's camera */
  lat: number;
  lon: number;
  /** metres above sea level (a point: the ground there when made; a view: the camera's) */
  alt?: number;
  /** an area only: metres above sea level of its top - a BODY (a building, a bridge deck); `alt` is then its base (none: from the ground up) */
  top?: number;
  /** line / area: [lat, lon] each */
  points?: [number, number][];
  icon?: "pin" | "airfield" | "target" | "antenna" | "flag" | "home" | "camera";
  color?: string;
  /** a point only: a 3D model standing at the point */
  model?: PlaceModel;
  note?: string;
  /** a saved view */
  view?: PlaceView;
  /** not drawn (its eye in the Places panel) */
  hidden?: boolean;
}

/** A 3D mesh model (OBJ / STL file on this machine) standing at a point place: the place's lat / lon / alt are the file's point (0, 0, 0). */
export interface PlaceModel {
  file: string;
  /** degrees clockwise seen from above (0) */
  heading?: number;
  /** file units to metres (1) */
  scale?: number;
  /** the file's up axis (z) */
  up?: "z" | "y";
  /** a structure to keep away from: every recording's distance from it is judged, as a site file's model (siteModels.ts) */
  site?: boolean;
  /** the distance to keep from it, metres (none: 3) */
  clearance?: number;
}

export interface PlaceParsed {
  ok: boolean;
  lat?: number;
  lon?: number;
}

export interface PlaceView {
  /** degrees */
  heading: number;
  /** degrees (down < 0) */
  pitch: number;
  /** metres */
  range: number;
}

export interface PlacesBody {
  places?: Record<string, unknown>[];
}

export interface PlacesFile {
  path: string;
  places?: Record<string, unknown>[];
  title?: string;
}

export interface PlacesKept {
  places: Place[];
}

export interface PlacesRead {
  places: Place[];
  /** left out: no valid position, or too many */
  skipped: number;
  /** from a site file */
  site?: boolean;
}

export interface PlacesWritten {
  path: string;
  places: number;
}

export interface ProfileBody {
  lat: string;
  lon: string;
  alt?: string | null;
  units?: string;
  altRef?: string;
  n?: number;
}

/** Four signals of a recording that are a quaternion (svcore/quats.py). */
export interface QuatFound {
  /** as written */
  names: string[];
  stem: string;
  scalarBy: "names" | "data" | null;
  /** the scalar is the last of the four */
  qlast: boolean | null;
  /** given reference -> body; null: nothing in the recording shows it */
  rev: boolean | null;
  /** what showed it */
  by: "gyro" | "velocity" | null;
  fit?: number;
  /** the velocity in body axes in this sense */
  forward?: number[];
  /** ... and in the other */
  other?: number[];
  /** how often all four turn their sign over (the same attitude) */
  flips: number;
}

export interface QuaternionsAnswer {
  quaternions: QuatFound[];
}

/** The signal chosen for a role of an object, and why. */
export interface RoleSignal {
  role: string;
  id: string;
  name: string;
  /** prefix, subgroup, known (a flight-log group paired with this one) or names (the recording's names file) */
  rule: string;
  word: string;
  /** the role's own word, not another one for it */
  exact: boolean;
  /** the sub-group or the paired group */
  via?: string;
  unit?: NamedUnit;
}

/** A tile of the landscape's things, and the tracks' places near it (one every 8 m or so; null: a hole, or between two tracks). */
export interface SceneryBody {
  /** the tile, of the web-Mercator plane at level 15 */
  x: number;
  y: number;
  lat: (number | null)[];
  lon: (number | null)[];
  /** metres above the sea as drawn; null: not known, as if on the ground */
  alt: (number | null)[];
  /** metres: no place of a track is further than this from one that is sent */
  apart?: number;
  /** no graphics card: fewer, and only near the track */
  light?: boolean;
  /** a share of them: more would stand at once than the page may hold */
  thin?: number;
  dark?: boolean;
  /** the sun is in the east */
  east?: boolean;
}

/** An object of a map, as far as its height goes. */
export interface SeenObject {
  id: string;
  lat: string;
  lon: string;
  alt?: string | null;
  altRef?: string | null;
  kind?: string | null;
  cls?: string | null;
  aim?: string | null;
}

export interface SignalFamily {
  key: string;
  /** what is compared, with * for the segment that differs */
  leaf: string;
  how: "instance" | "number" | "class" | "edit" | "leaf";
  members: FamilyMember[];
  unitsDiffer: boolean;
}

export interface SimilarAnswer {
  families: SignalFamily[];
}

export interface SimilarRequest {
  /** The open file (run id). */
  run: string;
  /** Also a segment 1-2 letters apart, or the same last name under different parents. */
  loose?: boolean;
}

export interface TerrainVersion {
  version: number;
}

export interface TimedValues {
  t: (number | null)[];
  y: (number | null)[];
}

/** The largest gap between a solution and what it is compared with, sideways, as app/run_nav.py has it. */
export interface TrackGap {
  id: string;
  /** what it is compared with; null: the other solutions together */
  of: string | null;
  d: number;
  t: number;
  lat: number;
  lon: number;
  /** s: its own delay, taken out */
  lag: number;
  /** m of it that are the receiver's own it is measured from */
  scatter: number | null;
  /** farther out, in a sample or two alone */
  far: WildPlace[];
  /** whose of those come again and again: said before the gap */
  often: string | null;
  /** the largest without the first or the last sample or two, where those alone hold the number */
  then: AfterEnd | null;
  /** the moment of what is said first */
  go: number;
  shift: ClockShift | null;
  /** 0 - 1, how much of its time the two share; null: nearly all */
  shared: number | null;
  /** ... for the reference's samples being too far apart in the rest */
  sparse: boolean;
  /** the two heights are above one zero and were compared too */
  upright: boolean;
  /** where it is the larger gap, and the two heights are above one zero */
  height: HeightGap | null;
}

export interface TrackVectors {
  t: number[];
  lat: number[];
  lon: number[];
  alt: (number | null)[] | null;
  vn: number[];
  ve: number[];
  max: number;
}

/** A track that does not fit the ground: under it by more than the two can be wrong by. */
export interface UnderGround {
  /** how much of its time, 0 - 1 */
  share: number;
  /** m under the ground at the worst */
  by: number;
  t: number;
  lat: number;
  lon: number;
  /** m above the sea, at the worst */
  h: number;
  /** m: what the ground's and the track's heights are known to there */
  doubt: number;
  /** how far apart (m) the ground heights there are */
  step: number;
  /** from when to when */
  spans: number[][];
}

export interface VectorsBody {
  lat: string;
  lon: string;
  vn: string;
  ve: string;
  alt?: string | null;
  units?: string;
  altRef?: string;
  n?: number;
}

/** A place off the track in a sample or two. */
export interface WildPlace {
  /** whose */
  of: string;
  /** m off its own track */
  d: number;
  t: number;
  /** samples */
  n: number;
}

/** What each route answers. */
export interface Answers {
  "DELETE /api/mymaps/{mid}": MyMaps;
  "DELETE /api/sweeps/computers": FarList;
  "DELETE /api/tiles/areas/{area_id}": AreaRemoved;
  "GET /api/basemap/places": MapNames;
  "GET /api/ground": GroundAt;
  "GET /api/mymaps": MyMaps;
  "GET /api/photo/here": PhotoHere;
  "GET /api/places": MyPlaces;
  "GET /api/places/parse": PlaceParsed;
  "GET /api/runs/{run_id}/quaternions": QuaternionsAnswer;
  "GET /api/sweeps/computers": FarList;
  "GET /api/terrain/version": TerrainVersion;
  "GET /api/tiles/areas": KeptAreas;
  "GET /api/tiles/keep/progress": KeepProgress;
  "GET /api/tiles/reach": LayerReach;
  "POST /api/mymaps": MyMapAdded;
  "POST /api/objects/compare": CompareAnswer;
  "POST /api/objects/detect": DetectAnswer;
  "POST /api/objects/drag": DragAnswer;
  "POST /api/objects/estimate": EstimateAnswer;
  "POST /api/objects/frames": FramesAnswer;
  "POST /api/objects/held": HeldAnswer;
  "POST /api/objects/similar": SimilarAnswer;
  "POST /api/places/export": PlacesWritten;
  "POST /api/places/import": PlacesRead;
  "POST /api/profile": HeightProfile;
  "POST /api/sweeps/computers": FarList;
  "POST /api/sweeps/computers/check": FarChecked;
  "POST /api/sweeps/computers/take-back": FarTaken;
  "POST /api/tiles/keep": KeepStarted;
  "POST /api/tiles/keep/estimate": KeepEstimate;
  "POST /api/tiles/keep/stop": KeepProgress;
  "POST /api/track_gaps": GapsAnswer;
  "POST /api/track_heights": HeightsAnswer;
  "POST /api/vectors": TrackVectors;
  "PUT /api/places": PlacesKept;
  "PUT /api/terrain/online": GroundOnline;
}
