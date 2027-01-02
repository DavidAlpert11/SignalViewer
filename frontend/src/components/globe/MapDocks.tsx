/* B6: the corners - the data box and the track keys bottom-start (an instrument: muted labels, mono values), the relation box and the
   attitude indicator bottom-end; each dock stacks what it holds, so nothing overlaps */
import { useState } from "react";
import { useT } from "../../i18n";
import { fmtDistance, type TrackColors } from "../../mapObjects";
import { pairOf } from "../../relation";
import { useApp, type MapObject } from "../../store";
import FlightDisplay from "../FlightDisplay";
import type { Readout } from "../globe3dParts";
import { DockCard } from "../MapDock";
import MapScale from "../MapScale";
import RelationPanel from "../RelationPanel";
import TrackKeys from "../TrackKeys";
import type { Shown } from "./comesDown";
import { ComesDownBox } from "./ComesDownBox";
import { DataBox, PointerBox } from "./MapBoxes";
import PlainNote from "./PlainNote";
import type { usePointer } from "./pointer";
import type { ChipAt, GlobeView } from "./view";

interface Props { view: GlobeView; small: boolean; readout: Readout | null; colors: Record<string, TrackColors>; kindOf: (o: MapObject) => string; arrived: boolean; onAbove: (down: boolean, flat: boolean) => void;
  /** a square of the plain ground (m); 0: a real one */ gridStep: number; chipAt: ChipAt | null; pointer: ReturnType<typeof usePointer>; dispState: Parameters<typeof FlightDisplay>[0]["s"] | null; down: Shown[]; places: number }

export default function MapDocks({ view, small, readout, colors, kindOf, arrived, onAbove, gridStep, chipAt, pointer: { mouseAt, groundSeen }, dispState, down, places }: Props) {
  const t = useT(), lang = useApp((s) => s.lang), { cz, widgetRef, plot, objects, allObjs, tracks, clean } = view, plain = plot.ground === "grid";
  const [dockOpen, setDockOpen] = useState<string | null>(null);   // R48-E1: the one card open on a small pane
  const card = { small, openId: dockOpen, setOpenId: setDockOpen };
  const showBox = plot.showReadout !== false;
  const primaryObj = readout ? objects.find((x) => x.id === readout.primary.id) : undefined;
  const secondaryName = plot.relHidden ? null : objects.find((o) => o.id === pairOf(plot).secondary)?.name;
  const secondObj = readout?.second ? objects.find((x) => x.id === readout.second!.id) : undefined;
  const pairNow = readout?.second && primaryObj && secondObj ? { p: readout.primary, s: readout.second, kindP: kindOf(primaryObj), kindS: kindOf(secondObj), t: readout.at } : null;
  const pairRange = pairNow && cz ? cz.Cartesian3.distance(pairNow.p.pos, pairNow.s.pos) : undefined;
  // the two side by side in the relation box: the reference's own box would say the same again
  const sideBySide = !!pairNow && !plot.relPlace && !plot.relHidden && !plot.relFolded && plot.relView !== "list"
    && !readout!.rel.some((r) => r.name !== secondaryName);              // (a third object has its line there)
  const relation = !clean && (allObjs.length > 1 || (allObjs.length > 0 && places > 0)) && <DockCard id="rel" label={pairNow && pairRange !== undefined ? <>{pairNow.p.name} · <bdi dir="ltr">{fmtDistance(pairRange, lang)}</bdi> · {pairNow.s.name}</> : t("relPanel")} {...card}>
    <RelationPanel plot={plot} objects={allObjs} tracks={tracks} now={pairNow} /></DockCard>;
  const away = small && !!chipAt && !!relation;
  return <>
    <div className={`map-dock map-dock-start${small ? " small" : ""}`}>
      {!clean && objects.some((o) => colors[o.id]) && <DockCard id="keys" label={t("mapKeysCard")} {...card}><TrackKeys objects={objects} colors={colors} /></DockCard>}
      {down.length > 0 && <DockCard id="down" label={t("downTitle")} {...card}><ComesDownBox plotId={plot.id} shown={down} /></DockCard>}
      {readout && showBox && !clean && !(sideBySide && !small) && <DockCard id="data" label={readout.primary.name} {...card}>
        <DataBox view={view} readout={readout} secondaryName={secondaryName} kindOf={kindOf} /></DockCard>}
      {cz && arrived && widgetRef.current && <MapScale cz={cz} widget={widgetRef.current} onAbove={onAbove} />}
    </div>
    <div className={`map-dock map-dock-end${small ? " small" : ""}`}>
      {plain && gridStep > 0 && !clean && <PlainNote plot={plot} step={gridStep} />}
      {mouseAt && !clean && !plain && <PointerBox mouseAt={mouseAt} groundSeen={groundSeen} />}
      {dispState && !clean && <DockCard id="fd" label={t("g3Display")} {...card}><div className="g3-fd"><FlightDisplay s={dispState} /></div></DockCard>}
      {!away && relation}
    </div>
    {/* moved out of the track's way (the fit): a dock of its own, by the map's edges, so that what is opened grows away from them */}
    {away && <div className="map-dock map-dock-away small" style={{ top: "auto", bottom: "auto", ...chipAt }}>{relation}</div>}
  </>;
}
