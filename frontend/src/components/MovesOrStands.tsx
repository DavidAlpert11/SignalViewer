import { useApp, type Place } from "../store";
import { useT } from "../i18n";
import { addModelPlace, placeStart } from "../placeModel";

/** What is put on a map either moves - its position comes from signals (ObjectDialog) - or stands still: a place, a 3D file of a
 *  building (PlaceDialog). The two windows were apart, and a person with a building's file met only the first one; now each says both,
 *  side by side. `carry`: what was filled in already goes along. */
export default function MovesOrStands({ on, plotId, carry }: { on: "moves" | "stands"; plotId: string; carry?: () => Partial<Place> }) {
  const t = useT();
  const place = () => {
    const was = carry?.() ?? {};
    useApp.setState({ objectDialog: null, placeEdit: { plotId, place: { kind: "point", ...(was.lat === undefined && was.lon === undefined ? placeStart(plotId) : {}), ...was } } });
  };
  const model = () => void addModelPlace(plotId, () => useApp.setState({ objectDialog: null }), carry?.());
  const card = (k: "moves" | "stands", act: () => void) => (
    <button type="button" role="radio" aria-checked={on === k} className={`mos-card mos-${k}${on === k ? " on" : ""}`} onClick={() => { if (on !== k) act(); }}>
      <b>{t(k === "moves" ? "mosMoves" : "mosStands")}</b><small>{t(k === "moves" ? "mosMovesHint" : "mosStandsHint")}</small></button>);
  return (
    <div className="mos" role="radiogroup" aria-label={t("mosWhat")}>
      {card("moves", () => useApp.setState({ placeEdit: null, objectDialog: { plotId } }))}
      <div className="mos-side">
        {card("stands", place)}
        {on === "moves" && <button type="button" className="btn sm outline mos-model" title={t("plModelAddHint")} onClick={model}>{t("plModelAdd")}</button>}
      </div>
    </div>
  );
}
