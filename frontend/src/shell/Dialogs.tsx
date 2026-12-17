/* Every dialog of the Recordings area that opens from the ui state, in one place (moved out of App.tsx).
   Each one's code loads on demand (lazyPreload) and is mounted only while its state says it is open. */
import { Suspense } from "react";
import { lazyPreload } from "../lazyPreload";
import { loadWords } from "../i18n";
import { useApp } from "../store";

const ImportDialog = lazyPreload(() => import("../components/ImportDialog"));
const Help = lazyPreload(() => import("../components/Help"));
const GuideDialog = lazyPreload(() => import("../components/GuideDialog"));
const AboutDialog = lazyPreload(() => import("../components/AboutDialog"));       // UG: Help ▸ About
const NamingDialog = lazyPreload(() => import("../components/NamingDialog"));
const CapabilitiesDialog = lazyPreload(async () => { await loadWords(); return import("../components/CapabilitiesDialog"); });   // FINB: How do I… / What's new words
const SettingsDialog = lazyPreload(() => import("../components/SettingsDialog"));
const CompareTable = lazyPreload(() => import("../components/CompareTable"));
const TemplateLibrary = lazyPreload(() => import("../components/TemplateLibrary"));
const ObjectDialog = lazyPreload(() => import("../components/ObjectDialog"));
const CompareObjectsDialog = lazyPreload(() => import("../components/CompareObjectsDialog"));
const PlaceDialog = lazyPreload(() => import("../components/PlaceDialog"));
const CompareSimilarDialog = lazyPreload(() => import("../components/CompareSimilarDialog"));
const PlaceOnMapDialog = lazyPreload(() => import("../components/PlaceOnMapDialog"));
const SyncDialog = lazyPreload(() => import("../components/SyncDialog"));
const JoinDialog = lazyPreload(() => import("../components/JoinDialog"));
const TransformDialog = lazyPreload(() => import("../components/TransformDialog"));
const RetargetDialog = lazyPreload(() => import("../components/RetargetDialog"));
const SameWorkDialog = lazyPreload(() => import("../components/SameWorkDialog"));
const PickFilesDialog = lazyPreload(() => import("../components/PickFilesDialog"));      // IV3
const TimeAxisDialog = lazyPreload(() => import("../components/TimeAxisDialog"));
const StyleLinesDialog = lazyPreload(() => import("../components/StyleLinesDialog"));
const AttDefineDialog = lazyPreload(() => import("../components/AttDefineDialog"));      // ANC C3a
const ExportRecordingDialog = lazyPreload(() => import("../components/ExportRecordingDialog"));
const QualityDialog = lazyPreload(() => import("../components/QualityDialog"));
const RunsMatrix = lazyPreload(() => import("../components/RunsMatrix"));
const WhichRecordingsDialog = lazyPreload(() => import("../components/WhichRecordingsDialog"));   // MR8 (W7)
const StripPicker = lazyPreload(() => import("../components/StripPicker"));     // W5 (MR5)
// W3 (UP): the first-start question and the notice of a newer version (updates.ts)
const UpdatesAskDialog = lazyPreload(() => import("../components/UpdatesAskDialog"));
const UpdateNotice = lazyPreload(() => import("../components/UpdateNotice"));

export default function Dialogs() {
  const importPaths = useApp((s) => s.importPaths);
  const helpOpen = useApp((s) => s.helpOpen);
  const guideOpen = useApp((s) => s.guideOpen);
  const aboutOpen = useApp((s) => s.aboutOpen);
  const namingOpen = useApp((s) => s.namingOpen);
  const capsOpen = useApp((s) => s.capsOpen);
  const settingsOpen = useApp((s) => s.settingsOpen);
  const compareTable = useApp((s) => !!s.compareTable);
  const templatesOpen = useApp((s) => s.templatesOpen);
  const objectDialog = useApp((s) => s.objectDialog);
  const compareDialog = useApp((s) => s.compareDialog);
  const placeEdit = useApp((s) => s.placeEdit);
  const similarDialog = useApp((s) => s.similarDialog);
  const placeDialog = useApp((s) => s.placeDialog);
  const syncFor = useApp((s) => s.syncFor);
  const joinFor = useApp((s) => s.joinFor);
  const transformOpen = useApp((s) => !!s.transformTargets);
  const retargetOpen = useApp((s) => !!s.retarget);
  const sameWorkOpen = useApp((s) => !!s.sameWorkFor);
  const timeAxisOpen = useApp((s) => !!s.timeAxisFor);
  const pickFilesOpen = useApp((s) => !!s.pickFiles);
  const styleOpen = useApp((s) => !!s.styleDialog);
  const exportRecOpen = useApp((s) => s.exportRecOpen);
  const attDefine = useApp((s) => !!s.attDefine);
  const qualityOpen = useApp((s) => !!s.qualityFor);
  const matrixOpen = useApp((s) => s.matrixOpen);
  const whichRec = useApp((s) => s.whichRec);
  const stripPick = useApp((s) => s.stripPick);                                  // W5 (MR5)
  const upgAsk = useApp((s) => s.upgAsk);
  const upgNotice = useApp((s) => !!s.upgNotice);
  return (
    <Suspense fallback={null}>
      {importPaths && <ImportDialog />}
      {helpOpen && <Help />}
      {guideOpen && <GuideDialog />}
      {aboutOpen && <AboutDialog />}
      {namingOpen && <NamingDialog />}
      {capsOpen && <CapabilitiesDialog />}
      {settingsOpen && <SettingsDialog />}
      {compareTable && <CompareTable />}
      {templatesOpen && <TemplateLibrary />}
      {objectDialog && <ObjectDialog key={`${objectDialog.plotId}/${objectDialog.objectId ?? "new"}`} />}
      {compareDialog && <CompareObjectsDialog key={compareDialog.plotId} />}
      {placeEdit && <PlaceDialog key={placeEdit.id ?? "new"} />}
      {similarDialog && <CompareSimilarDialog key={`${similarDialog.runId}/${similarDialog.ids.join(",")}`} />}
      {placeDialog && <PlaceOnMapDialog key={placeDialog} />}
      {syncFor && <SyncDialog />}
      {transformOpen && <TransformDialog />}
      {retargetOpen && <RetargetDialog />}
      {sameWorkOpen && <SameWorkDialog />}
      {timeAxisOpen && <TimeAxisDialog />}
      {pickFilesOpen && <PickFilesDialog />}
      {styleOpen && <StyleLinesDialog />}
      {exportRecOpen && <ExportRecordingDialog />}
      {attDefine && <AttDefineDialog />}
      {qualityOpen && <QualityDialog />}
      {matrixOpen && <RunsMatrix />}
      {whichRec && <WhichRecordingsDialog />}
      {/* IV4: after Which recordings - the Join offer there opens it on top */}
      {joinFor !== null && <JoinDialog />}
      {stripPick && <StripPicker key={stripPick} />}
      {upgAsk && <UpdatesAskDialog />}
      {upgNotice && <UpdateNotice />}
    </Suspense>
  );
}
