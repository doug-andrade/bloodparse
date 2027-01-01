import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { LiteParse } from "bloodparse";
import { pdf } from "./support/shared.mjs";

test("wrong options are refused", () => {
  for (const [options, message] of [
    [{ outputFormat: "yaml" }, /invalid outputFormat: yaml/],
    [{ ocrBackend: "x" }, /unknown OCR backend "x"/],
    [{ ocrPageRequestFields: { first: {} } }, /invalid ocrPageRequestFields key: first \(expected a page number\)/],
    [{ maxPages: "3" }, /maxPages: expected a number, not string/],
    [{ maxPages: -1 }, /maxPages: -1 is not a whole number/],
    [{ dpi: Infinity }, /dpi: Infinity is not a finite number/],
    [{ cropBox: { top: 0, right: NaN, bottom: 0, left: 0 } }, /cropBox: NaN is not a finite number/],
    [{ quiet: 1 }, /quiet: expected a boolean/],
    [{ cropBox: { top: 0 } }, /cropBox: expected a number, not undefined/],
  ]) assert.throws(() => new LiteParse(options), message);
});

test("getConfig has the defaults and what was given", () => {
  const plain = new LiteParse().getConfig();
  assert.deepEqual(
    [plain.ocrLanguage, plain.ocrBackend, plain.dpi, plain.maxPages, plain.outputFormat, plain.imageMode],
    ["auto", "tesseract", 150, 1000, "json", "placeholder"],
  );
  assert.ok(plain.numWorkers >= 1);
  const cropBox = { top: 0.1, right: 0, bottom: 0, left: 0.5 };
  const parser = new LiteParse({
    outputFormat: "md", imageMode: "none", dpi: 100.1, cropBox, password: undefined,
    pageOrientationCorrections: [{ page: 1, angle: 90 }], ocrPageRequestFields: { 2: { a: "b" } },
  });
  const config = parser.getConfig();
  assert.equal(config.outputFormat, "markdown");
  assert.equal(config.imageMode, "off");
  assert.equal(config.dpi, Math.fround(100.1));
  assert.deepEqual(config.cropBox, { ...cropBox, top: Math.fround(0.1) });
  assert.deepEqual(config.pageOrientationCorrections, [{ page: 1, angle: 90 }]);
  assert.deepEqual(config.ocrPageRequestFields, { 2: { a: "b" } });
  config.cropBox.top = 1; // a copy
  assert.equal(parser.getConfig().cropBox.top, Math.fround(0.1));
});

test("an installed ocria-nano is the default", async (t) => {
  const folder = mkdtempSync(join(tmpdir(), "models-"));
  t.after(() => {
    rmSync(folder, { recursive: true });
    delete process.env.LITEPARSE_MODEL_DIR;
    delete process.env.ORT_DYLIB_PATH;
  });
  process.env.LITEPARSE_MODEL_DIR = folder;
  process.env.ORT_DYLIB_PATH = join(folder, "missing.so");
  const height = async () => (await new LiteParse({ quiet: true }).screenshot(pdf("sample")))[0].height;
  await assert.rejects(
    new LiteParse({ ocrBackend: "ocria-nano", ocrEnabled: true, quiet: true }).parse(pdf("sample")),
    /ocria-nano models not found/,
  );
  const before = await height();
  // looking into this one is an error, as it is for a folder of another user
  symlinkSync("loop", join(folder, "loop"));
  process.env.LITEPARSE_MODEL_DIR = join(folder, "loop");
  assert.equal(new LiteParse().getConfig().ocrBackend, "tesseract");
  process.env.LITEPARSE_MODEL_DIR = folder;
  mkdirSync(join(folder, "ocria-nano"));
  writeFileSync(join(folder, "ocria-nano/det.onnx"), "");
  const config = new LiteParse().getConfig();
  assert.deepEqual([config.ocrBackend, config.dpi], ["ocria-nano", 250]);
  assert.ok(Math.abs((await height()) - (before * 250) / 150) <= 1); // the program goes by the same
  assert.equal(new LiteParse({ ocrBackend: "tesseract" }).getConfig().dpi, 150);
});
