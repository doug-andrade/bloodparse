// The entry points for `import` and `require`. Ported from LiteParse packages/node/tests/exports.test.mjs and
// pack.test.mjs.
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";
import * as esm from "bloodparse";
import { expected, pdf, QUIET } from "./support/shared.mjs";

const require = createRequire(import.meta.url);
const cjs = require("bloodparse");
const packageDir = dirname(require.resolve("bloodparse/package.json"));
const pkg = require("bloodparse/package.json");
/** Where the program is: in the package for this system, or here in the source tree. */
const programDir = existsSync(join(packageDir, "engine"))
  ? packageDir
  : dirname(require.resolve(`@bloodparse/${process.platform}-${process.arch}/package.json`));

/** Every file path referenced by a nested exports condition tree. */
function collectPaths(node) {
  return typeof node === "string" ? [node] : Object.values(node).flatMap(collectPaths);
}

test("every path referenced by package.json exists in the build", () => {
  const paths = [pkg.main, pkg.module, pkg.types, ...Object.values(pkg.bin), ...collectPaths(pkg.exports)];
  for (const path of paths) assert.ok(existsSync(join(packageDir, path)), path);
});

test("import and require have a types file each", () => {
  // With one for both, TypeScript refuses `require()` with TS1479.
  const { import: forImport, require: forRequire } = pkg.exports["."];
  assert.ok(forImport.types && forRequire.types);
  assert.notEqual(forImport.types, forRequire.types);
});

test("import and require give the same", async () => {
  assert.deepEqual(Object.keys(cjs).sort(), Object.keys(esm).filter((name) => name !== "module.exports").sort());
  for (const lib of [esm, cjs]) assert.equal(lib.LiteParse, lib.BloodParse);
  assert.equal(esm.default, esm.BloodParse);
  assert.equal(esm.BloodParse.name, "BloodParse");
  const results = [];
  for (const { BloodParse } of [esm, cjs]) results.push(await new BloodParse(QUIET).parse(pdf("sample")));
  assert.ok(results[0].text.length > 0);
  assert.deepEqual(results[0], results[1]);
});

for (const [label, load] of [
  ["ESM", `import(${JSON.stringify(pathToFileURL(join(packageDir, "dist", "lib.js")).href)})`],
  ["CJS", `Promise.resolve(require(${JSON.stringify(join(packageDir, "dist", "lib.cjs"))}))`],
]) {
  // the program is found by the place of the built file, not by the working directory or the script
  test(`${label}: loads by absolute path from an unrelated working directory`, () => {
    const cwd = mkdtempSync(join(tmpdir(), "bloodparse-"));
    try {
      const script = join(cwd, "entry.cjs");
      writeFileSync(script, `${load}.then(async ({ LiteParse }) => {
        const result = await new LiteParse(${JSON.stringify(QUIET)}).parse(${JSON.stringify(pdf("sample"))});
        console.log(result.pages.length);
      });`);
      assert.equal(execFileSync(process.execPath, [script], { cwd, encoding: "utf8" }), "1\n");
    } finally {
      rmSync(cwd, { recursive: true });
    }
  });
}

test("the packages have the licenses of what is in it", () => {
  const gcc = process.platform === "linux" ? ["engine/licenses/gcc-runtime.txt"] : [];
  for (const name of ["LICENSE", "NOTICE", "engine/licenses/tesseract.txt", "engine/licenses/leptonica.txt",
    "engine/licenses/blood.txt", "engine/licenses/pdfium/LICENSE", ...gcc]) {
    assert.ok(readFileSync(join(name.startsWith("engine") ? programDir : packageDir, name)).length > 0, name);
  }
});

test("the command is the program", () => {
  const command = [join(packageDir, pkg.bin.bloodparse)];
  const run = (...args) => spawnSync(process.execPath, [...command, ...args], { encoding: "utf8" });
  const done = run("parse", pdf("outline"), "--format", "json", "--no-ocr", "--quiet");
  assert.equal(done.status, 0);
  assert.equal(done.stdout, expected("expected", "outline.json"));
  assert.equal(run("parse", "missing.pdf").status, 1);
});
