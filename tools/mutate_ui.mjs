/* The UI built once with many small faults in it, all asleep: tools/mutation_check.py wakes one at a time.

     node tools/mutate_ui.mjs OUT src/components/WhereParted.tsx src/parted.ts ...        (paths under frontend/)

   OUT/dist: the built UI (SV_DIST shows it to run.py). OUT/faults.json: the faults - { file, line, what, was }. Every place that can be
   changed becomes `(globalThis.__svm?.(k) ? changed : as it is)`: __svm hears that the place was reached, and says whether k is awake.
   With nobody there (__svm not defined) the UI is the UI. */
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { createRequire } from "node:module";

const FRONT = join(dirname(dirname(fileURLToPath(import.meta.url))), "frontend");
const need = createRequire(join(FRONT, "package.json"));
const ts = need("typescript");
const [out, ...files] = process.argv.slice(2);
if (!out || !files.length) { console.error("node tools/mutate_ui.mjs OUT FILE..."); process.exit(2); }
const wanted = new Set(files.map((f) => resolve(FRONT, f)));
for (const f of wanted) if (!existsSync(f)) { console.error(`no such file: ${f}`); process.exit(2); }
const faults = [];
const K = ts.SyntaxKind;
const SWAP = {
  [K.EqualsEqualsEqualsToken]: "!==", [K.ExclamationEqualsEqualsToken]: "===", [K.LessThanToken]: "<=", [K.LessThanEqualsToken]: "<",
  [K.GreaterThanToken]: ">=", [K.GreaterThanEqualsToken]: ">", [K.AmpersandAmpersandToken]: "||", [K.BarBarToken]: "&&",
  [K.MinusToken]: "+", [K.AsteriskToken]: "/", [K.SlashToken]: "*",
};

export function sow(code, file) {
  const src = ts.createSourceFile(file, code, ts.ScriptTarget.Latest, true, file.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  const name = relative(FRONT, file).replaceAll("\\", "/");
  const raw = (n) => code.slice(n.getStart(src), n.end);
  const fault = (n, what) => { faults.push({ file: name, line: src.getLineAndCharacterOfPosition(n.getStart(src)).line + 1, what, was: raw(n).replace(/\s+/g, " ").slice(0, 110) }); return faults.length - 1; };
  const either = (k, changed, asIs) => `(globalThis.__svm?.(${k}) ? ${changed} : ${asIs})`;
  /* the text of a node, its children sown; the changed side of a choice is the plain text: one fault is awake at a time */
  const kids = (n) => {
    let at = n.getStart(src), text = "";
    const each = [];
    ts.forEachChild(n, (c) => { each.push(c); });
    each.sort((a, b) => a.pos - b.pos);
    for (const c of each) { const s = c.getStart(src); if (s < at) continue; text += code.slice(at, s) + emit(c); at = c.end; }
    return text + code.slice(at, n.end);
  };
  const emit = (n) => {
    if (ts.isTypeNode(n) || ts.isInterfaceDeclaration(n) || ts.isTypeAliasDeclaration(n) || ts.isImportDeclaration(n) || ts.isExportDeclaration(n) || ts.isEnumDeclaration(n)) return raw(n);
    if (ts.isBinaryExpression(n) && SWAP[n.operatorToken.kind]) {
      const inJsx = n.parent && ts.isJsxExpression(n.parent) && !ts.isJsxAttribute(n.parent.parent) && n.operatorToken.kind === K.AmpersandAmpersandToken;
      const to = SWAP[n.operatorToken.kind];
      const k = fault(n, inJsx ? "never shown" : `${n.operatorToken.getText(src)} is ${to}`);
      return either(k, inJsx ? "null" : `(${raw(n.left)}) ${to} (${raw(n.right)})`, kids(n));
    }
    if (ts.isConditionalExpression(n)) return either(fault(n, "the other of the two"), `((${raw(n.condition)}) ? (${raw(n.whenFalse)}) : (${raw(n.whenTrue)}))`, kids(n));
    if (ts.isIfStatement(n)) {
      const k = fault(n.expression, "if not");
      const rest = `${emit(n.thenStatement)}${n.elseStatement ? ` else ${emit(n.elseStatement)}` : ""}`;
      return `if (${either(k, `!(${raw(n.expression)})`, emit(n.expression))}) ${rest}`;
    }
    if (ts.isExpressionStatement(n) && ts.isCallExpression(n.expression) && n.expression.expression.kind !== K.SuperKeyword)
      return `(${either(fault(n, "not called"), "undefined", emit(n.expression))});`;
    if (ts.isJsxAttribute(n) && n.initializer && ts.isJsxExpression(n.initializer) && n.initializer.expression) {
      const attr = n.name.getText(src), inner = emit(n.initializer.expression);
      if (/^(on[A-Z]\w*|disabled|aria-disabled|checked|title)$/.test(attr)) return `${attr}={${either(fault(n, "without it"), "undefined", inner)}}`;
      return `${attr}={${inner}}`;
    }
    return kids(n);
  };
  return code.slice(0, src.getStart(src)) + kids(src);
}

process.chdir(FRONT);                                                          // vite.config.ts reads from there
const { build, loadConfigFromFile } = await import(pathToFileURL(need.resolve("vite")).href);
const { config } = await loadConfigFromFile({ command: "build", mode: "production" }, join(FRONT, "vite.config.ts"));
const seen = new Set();
await build({
  ...config, configFile: false, root: FRONT, logLevel: "error", build: { ...config.build, outDir: resolve(out, "dist"), emptyOutDir: true },
  plugins: [{ name: "sv-faults", enforce: "pre", transform(code, id) { const f = resolve(id.split("?")[0]); if (!wanted.has(f)) return null; seen.add(f); return { code: sow(code, f), map: null }; } }, ...config.plugins],
});
const unread = [...wanted].filter((f) => !seen.has(f));
if (unread.length) { console.error(`not in the built UI: ${unread.map((f) => relative(FRONT, f)).join(", ")}`); process.exit(2); }
writeFileSync(join(out, "faults.json"), JSON.stringify(faults, null, 1));
console.log(`${faults.length} places in ${seen.size} files`);
