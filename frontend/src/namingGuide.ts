/* N2 (owner, 2026-12-08: "a guide file - how to build the log, which names the app tries to find"): the whole guide, as
   Markdown, written from the SAME tables the finders read (object_names.json, desired.ts, objectDetect.ts) so it cannot
   drift from them. Help ▸ Name your signals ▸ *Save the guide…* writes it; docs/naming.md and naming.he.md carry it
   between their markers (found.test.ts checks; SV_WRITE_NAMING=1 rewrites them). */
import NAMES from "../../backend/svcore/object_names.json";
import MODEL from "../../backend/svcore/chain_model_template.json";
import { translate, type TKey } from "./i18n";
import { SETPOINT_WORDS } from "./desired";
import { CLASS_WORDS } from "./objectDetect";
import { DEFAULT_PARTS, END_TO_END, namingHeader } from "./naming";

type Lang = "en" | "he";
/** N16: the chain's stages in order (svcore/chain.py STAGES) */
const CHAIN_STAGES = ["sixdof", "model", "sensors", "navigation", "guidance", "control", "actuators", "mixer", "mission"] as const;
const code = (ws: readonly string[]) => ws.map((w) => `\`${w}\``).join(", ");

export function namingGuide(lang: Lang): string {
  const t = (k: TKey, v?: Record<string, string | number>) => translate(lang, k, v);
  const A = NAMES.aliases as Record<string, string[]>;
  const line = (label: TKey, text: string) => `- **${t(label)}**: ${text}`;
  const out: string[] = [
    `## ${t("gdLayoutTitle")}`, "",
    ...(["gdTip1", "gdTip2", "gdTip3", "gdTip4", "gdTip5", "gdTip6", "gdTip7"] as TKey[]).map((k, i) => `${i + 1}. ${t(k)}`), "",
    `## ${t("gdE2eTitle")}`, "", t("gdE2eIntro"), "",
    ...(["gdE2eMode", "gdE2eGuidance", "gdE2eControl", "gdE2eAct", "gdE2eNav", "gdE2eTruth", "gdE2eImu"] as TKey[]).map((k) => `- ${t(k)}`), "",
    t("gdE2eAfter"), "", "```", namingHeader(END_TO_END), "```", "",
    // N16: what each stage is recorded as, and what the app checks there
    `## ${t("gdChainTitle")}`, "", t("gdChainIntro"), "",
    `| ${t("gdChainHead")} |`, "|---|---|---|",
    ...CHAIN_STAGES.map((s) => `| ${t(`gncStage_${s}`)} | ${t(`gdChainRec_${s}`)} | ${t(`gdChainChk_${s}`)} |`), "",
    t("gdChainModel"), "", "```json", JSON.stringify(Object.fromEntries(Object.entries(MODEL).filter(([k]) => !k.startsWith("_"))), null, 2), "```", "",
    `## ${t("gdNamesTitle")}`, "",
    `### ${t("gdPosTitle")}`, "",
    line("gdLat", code(A.lat)), line("gdLon", code(A.lon)), line("gdAlt", code(A.alt)),
    line("gdLocal", t("gdLocalText", { frames: code(NAMES.frame_words), sub: code(NAMES.pos_sub), xyz: code(NAMES.frameless_pos.flatMap((w) => [`${w}x`, `${w}_y`])) })),
    line("gdOrigin", t("gdOriginText", { words: code(NAMES.origin_words), groups: code(NAMES.origin_groups) })),
    line("gdKnown", code(Object.keys(NAMES.known_groups))),
    line("gdAim", t("gdAimText", { target: code(NAMES.aim_words.target), impact: code(NAMES.aim_words.impact), wp: code(NAMES.aim_words.waypoint), cmd: code(NAMES.aim_words.command) })), "",
    `### ${t("gdAttTitle")}`, "",
    line("gdRoll", code(A.roll)), line("gdPitch", code(A.pitch)), line("gdYaw", code(A.yaw)),
    line("gdQuat", t("gdQuatText", { w: code(A.qw), x: code(A.qx), y: code(A.qy), z: code(A.qz) })),
    line("gdAttSub", code(NAMES.att_sub)), line("gdNoAtt", t("gdNoAttText")), "",
    `### ${t("gdVelTitle")}`, "",
    line("gdVelSub", t("gdVelSubText", { sub: code(NAMES.vel_sub) })), line("gdVelFlat", NAMES.ned_vel.map((x) => code(x)).join(" · ")), "",
    `### ${t("gdClassTitle")}`, "",
    line("gdTruth", code(CLASS_WORDS.truth)), line("gdNav", code(CLASS_WORDS.navigation)), line("gdRcv", code(CLASS_WORDS.receiver)), "",
    `### ${t("gdUnitsTitle")}`, "", t("gdUnitsText", { words: code(NAMES.unit_words) }), "",
    `### ${t("gdCmdTitle")}`, "", t("gdCmdText", { words: code(SETPOINT_WORDS) }), "",
    `### ${t("gdPlain")}`, "", t("gdPlainText", { resp: code(NAMES.response_words), words: Object.entries(NAMES.plain_words).map(([w, p]) => `\`${w}\` ${p}`).join(", ") }), "",
    `### ${t("nmName_imu")}`, "", t("nmImuRule"), "",
    `### ${t("nmName_guidance")}`, "", t("nmGuidanceRule").replace(/\*/g, ""), "",
    `### ${t("gdOtherTitle")}`, "",
    line("nmName_states", t("nmStatesRule")), line("nmName_copies", t("nmCopiesRule")), line("nmName_effort", t("nmEffortRule")),
    line("nmName_bytes", t("nmBytesRule")), line("nmName_envelope", t("nmEnvelopeRule")), "",
    `## ${t("gdHeaderTitle")}`, "", "```", namingHeader(DEFAULT_PARTS), "```", "",
  ];
  return out.join("\n");
}

/** The guide as a file of its own (Save the guide…): a title and the intro first */
export const namingGuideFile = (lang: Lang) => `# ${translate(lang, "nmTitle")}\n\n${translate(lang, "nmIntro").replace(/\*/g, "")}\n\n${namingGuide(lang)}`;
