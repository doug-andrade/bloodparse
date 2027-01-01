// Run after scripts/build_wasm.sh: node --test packages/wasm/package.test.mjs
// That the results equal LiteParse's is checked by scripts/compare_wasm.mjs.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import init, { BloodParse, initSync, LiteParse, ParseSession, searchItems } from "bloodparse-wasm";
import { request, trapReason } from "./module.js";

const fixture = (name) => new Uint8Array(readFileSync(new URL(`../../fixtures/${name}.pdf`, import.meta.url)));
const sample = fixture("pdf/sample");
/** Three pages that all need OCR. */
const scans = fixture("complexity/ocr_signals_1");
/** On the second page, text of its own is in the way. */
const READ = [true, false, true];
const read = [{ text: "Read by an engine", bbox: [100, 100, 500, 130], confidence: 0.9 }];

test("needs init first", async () => {
  await assert.rejects(new LiteParse().parse(sample), /await init\(\) first/);
  await init();
  assert.equal((await new LiteParse().parse(sample)).pages[0].pageNum, 1);
  assert.ok(initSync(new Uint8Array(0)) instanceof WebAssembly.Module, "a second time does nothing");
});

test("LiteParse is the same class as BloodParse", () => {
  assert.equal(LiteParse, BloodParse);
  assert.equal(BloodParse.name, "BloodParse");
});

test("options", () => {
  const { config } = new LiteParse({ dpi: 0.1, outputFormat: "md", numWorkers: 0, ocrServerHeaders: { a: "b" }, maxPages: null });
  assert.equal(config.dpi, Math.fround(0.1));
  assert.equal(config.outputFormat, "markdown");
  assert.equal(config.numWorkers, 1);
  assert.equal(config.maxPages, 1000);
  assert.deepEqual(config.ocrServerHeaders, new Map([["a", "b"]]));
  assert.throws(() => new LiteParse({ outputFormat: "x" }), /^Error: invalid outputFormat: x \(expected 'json', 'text', or 'markdown'\)$/);
  assert.throws(() => new LiteParse({ maxPages: "x" }), /^Error: invalid config: Error: invalid type: string "x", expected usize$/);
  assert.throws(() => new LiteParse({ onOcrPage: 3 }), /onOcrPage must be a function/);
});

test("the old way to find tables", async () => {
  const read = async (options) => (await new LiteParse({ quiet: true, outputFormat: "markdown", ...options }).parse(fixture("text_tables/borderless_tables"))).text;
  assert.equal(await read({}), await read({ oldTables: false }));
  assert.notEqual(await read({}), await read({ oldTables: true }));
});

test("the old way to cut text into paragraphs", async () => {
  const count = async (options) =>
    (await new LiteParse({ quiet: true, outputFormat: "markdown", ...options }).parse(fixture("pdf/sample"))).text.split("\n\n").length;
  assert.equal(await count({}), await count({ oldParagraphs: false }));
  assert.ok(await count({ oldParagraphs: true }) < await count({}));
});

test("the reader of PDFs", async () => {
  assert.equal(new LiteParse().config.pdfReader, "auto");
  assert.throws(() => new LiteParse({ pdfReader: "mupdf" }), /^Error: invalid pdfReader: mupdf \(expected 'pdfium', 'auto', or 'blood'\)$/);
  const read = (pdfReader, name, options) => new LiteParse({ quiet: true, includeComplexity: true, pdfReader, ...options }).parse(fixture(name));
  // our own reader reads the first without PDFium, and leaves the page of the second to it
  for (const name of ["pdf/diagonal_column", "pdf/filled_acroform"]) assert.deepEqual(await read("auto", name), await read("pdfium", name), name);
  assert.deepEqual(await read("blood", "pdf/diagonal_column"), await read("pdfium", "pdf/diagonal_column"));
  assert.deepEqual(await new LiteParse({ pdfReader: "blood" }).isComplex(scans), await new LiteParse({ pdfReader: "pdfium" }).isComplex(scans));
  await assert.rejects(read("blood", "pdf/filled_acroform"), /own PDF reader can't read page 1: /);
  await assert.rejects(read("blood", "pdf/diagonal_column", { extractAnnotations: true }), /needs PDFium, so pdf_reader can't be blood$/);
});

test("options that are infinite or no number", async () => {
  // as in LiteParse, whose results these are
  const words = async (options) => (await new LiteParse({ quiet: true, ...options }).parse(sample)).pages[0].textItems.length > 0;
  assert.equal(await words({ cropBox: { top: NaN } }), false);
  assert.equal(await words({ cropBox: { left: Infinity } }), false);
  assert.equal(await words({ cropBox: { left: -Infinity, top: -1 } }), true);
  assert.equal(await words({ dpi: NaN }), true);
  // the resolution is used: its picture can't be made
  await assert.rejects(new LiteParse({ quiet: true, dpi: -Infinity, extractScreenshots: true }).parse(sample), /operation failed$/);
});

test("a crash says why", async () => {
  // pages count from 1
  const page = { page_number: 0, page_width: 1, page_height: 1, text_items: [] };
  const wrong = { op: "picture", config: { quiet: true }, waiting: { page, flattened: false } };
  await assert.rejects(request(wrong, sample), (e) => e.message === "the module crashed: integer overflow" && e.cause instanceof WebAssembly.RuntimeError);
  assert.equal(trapReason(7), "out of memory");
  assert.equal(trapReason(99), "trap 99");
  assert.equal(trapReason(0), undefined);
});

test("pictures are read as documents of one page", async () => {
  const name = new URL("../../fixtures/pictures/jpeg_color.jpg", import.meta.url);
  const picture = new Uint8Array(readFileSync(name));
  const asked = [];
  const ocrEngine = { recognize: async (png, width, height) => (asked.push([width, height]), [{ text: "Sign", bbox: [1, 1, 40, 20], confidence: 0.9 }]) };
  const { pages } = await new LiteParse({ ocrEnabled: true, ocrEngine }).parse(picture);
  assert.equal(asked.length, 1);
  assert.equal(pages.length, 1);
  assert.equal(pages[0].text.trim(), "Sign");
  assert.equal((await new LiteParse().openBatchSession(picture)).totalPages, 1);
  assert.equal((await new LiteParse().isComplex(picture))[0].needsOcr, true);
  await assert.rejects(new LiteParse().parse(picture.subarray(0, 100)), /^Error: could not read the image: /);
  const svg = new TextEncoder().encode("<svg xmlns='http://www.w3.org/2000/svg'/>");
  await assert.rejects(new LiteParse().parse(svg), /SVG files aren't supported in WebAssembly$/);
});

test("errors name what failed", async () => {
  const garbage = new Uint8Array(30);
  const parser = new LiteParse();
  await assert.rejects(parser.parse(garbage), /^Error: parse failed: PDF error: invalid PDF format$/);
  await assert.rejects(parser.isComplex(garbage), /^Error: is_complex failed: PDF error/);
  await assert.rejects(parser.openBatchSession(garbage), /^Error: open failed: PDF error/);
  await assert.rejects(parser.openBatchSession(sample, 0), /batch size must be at least 1/);
  await assert.rejects(new LiteParse({ ocrEnabled: true }).parse(scans), /no `ocrEngine` callback was provided/);
});

test("blocks of the layout only when asked for", async () => {
  assert.equal("blocks" in (await new LiteParse().parse(sample)).pages[0], false);
  const { blocks, textItems } = (await new LiteParse({ extractBlocks: true }).parse(sample)).pages[0];
  assert.equal(blocks[1].kind, "heading");
  assert.equal(blocks[1].level, 1);
  assert.equal("bold" in blocks[1], false);
  assert.ok(blocks.every((block) => block.bbox.width > 0 && block.textItemIndices.every((i) => i < textItems.length)));
});

test("the same document gives the same result, also after pages were drawn", async () => {
  const parser = new LiteParse({ outputFormat: "markdown" });
  const before = await parser.parse(scans);
  await new LiteParse({ extractScreenshots: true }).parse(scans);
  assert.deepEqual(await parser.parse(scans), before);
});

test("the engine reads at most numWorkers pages at once, from bytes that the caller may change", async () => {
  for (const numWorkers of [1, 2, 5]) {
    const data = scans.slice();
    let [running, most] = [0, 0];
    const seen = [];
    const ocrEngine = {
      async recognize(png, width, height, language) {
        most = Math.max(most, ++running);
        data.fill(0);
        assert.deepEqual([...png.subarray(0, 4)], [0x89, 0x50, 0x4e, 0x47]);
        assert.ok(width > 0 && height > 0 && language === "deu");
        await new Promise((done) => setTimeout(done, 5));
        running--;
        return read;
      },
    };
    const onOcrPage = (page) => seen.push(page);
    const { pages } = await new LiteParse({ ocrEnabled: true, ocrEngine, onOcrPage, numWorkers, ocrLanguage: "deu" }).parse(data);
    assert.equal(most, Math.min(numWorkers, 3));
    assert.deepEqual(seen.map((p) => p.pageNum).sort(), [1, 2, 3]);
    for (const page of seen) assert.equal(page.text, pages[page.pageNum - 1].text);
    assert.deepEqual(pages.map((p) => p.text.includes("Read by an engine")), READ);
  }
});

test("without a language, the engine is asked for English", async () => {
  for (const ocrLanguage of [undefined, "auto"]) {
    const asked = new Set();
    const ocrEngine = { recognize: async (_png, _width, _height, language) => { asked.add(language); return read; } };
    await new LiteParse({ ocrEnabled: true, ocrEngine, ocrLanguage }).parse(scans);
    assert.deepEqual([...asked], ["eng"]);
  }
});

test("an engine that fails", async () => {
  let calls = 0;
  const once = { recognize: async () => (++calls === 1 ? Promise.reject(new Error("no luck")) : read) };
  const { pages } = await new LiteParse({ ocrEnabled: true, ocrEngine: once }).parse(scans);
  assert.deepEqual(pages.map((p) => p.text.includes("Read by")), [false, false, true]);

  const wrong = [
    [{ recognize: async () => { throw new Error("no luck"); } }, /all 3 page\(s\): ocrEngine.recognize rejected: Error: no luck$/],
    [{ recognize: () => { throw "no luck"; } }, /threw: "no luck"$/],
    [{ recognize: () => read }, /did not return a Promise$/],
    [{}, /is not a function$/],
    [{ recognize: async () => [{ text: "a", bbox: [1, 2, 3], confidence: 1 }] }, /decode failed: Error: `bbox` must have 4 numbers$/],
    [{ recognize: async () => [{ text: "a", bbox: [1, 2, NaN, 4], confidence: 1 }] }, /`bbox` must be a number$/],
  ];
  for (const [ocrEngine, message] of wrong) {
    await assert.rejects(new LiteParse({ ocrEnabled: true, ocrEngine }).parse(scans), message);
    const { totalPages } = await new LiteParse({ ocrEnabled: true, ocrEngine, ocrFailureFatal: false }).parse(scans);
    assert.equal(totalPages, 3);
  }
  const onOcrPage = () => { throw new Error("stop"); };
  await assert.rejects(new LiteParse({ ocrEnabled: true, ocrEngine: { recognize: async () => read }, onOcrPage }).parse(scans), /^Error: parse failed: onOcrPage failed: Error: stop$/);
});

test("text with half a surrogate pair", async () => {
  const ocrEngine = { recognize: async () => [{ ...read[0], text: "a\ud800b" }] };
  const { pages } = await new LiteParse({ ocrEnabled: true, ocrEngine }).parse(scans);
  assert.ok(pages[0].text.includes("a\ufffdb"));
});

test("batches", async () => {
  const data = scans.slice();
  const session = await new LiteParse().openBatchSession(data, 2);
  data.fill(0);
  assert.ok(session instanceof ParseSession);
  assert.equal(session.totalPages, 3);
  // without waiting for each
  const batches = await Promise.all([session.nextBatch(), session.nextBatch(), session.nextBatch()]);
  assert.deepEqual(batches.map((b) => b && [b.startPage, b.endPage, b.result.pages.length]), [[1, 2, 2], [3, 3, 1], undefined]);
  session.free();
  assert.throws(() => session.totalPages, /freed/);
  await assert.rejects(session.nextBatch(), /freed/);
  assert.throws(() => new ParseSession(), /openBatchSession/);
});

test("a damaged file has warnings", async () => {
  const whole = fixture("pdf/outline");
  const parser = new LiteParse({ ocrEnabled: false });
  assert.deepEqual((await parser.parse(whole)).warnings, []);
  const cut = whole.subarray(0, Buffer.from(whole).indexOf("9 0 obj"));
  const result = await parser.parse(cut);
  assert.deepEqual(result.pages.map((p) => p.text.trim()), ["First page", ""]);
  assert.deepEqual(result.warnings, [{ pageNum: 2, message: "the file is damaged, so text may be missing or wrong" }]);
  const session = await parser.openBatchSession(cut, 1);
  const batches = [await session.nextBatch(), await session.nextBatch()];
  assert.deepEqual(batches.map((b) => b.result.warnings), [[], result.warnings]);
  session.free();
  // the pictures for OCR come from the file as it was rebuilt
  const scan = Buffer.from(scans);
  const end = scan.indexOf("xref\n");
  const lost = scan.subarray(0, end);
  lost.write("/Typo", lost.indexOf("/Type /Pages"));
  const seen = await new LiteParse({ ocrEnabled: true, ocrEngine: { recognize: async () => read } }).parse(lost);
  assert.equal(seen.pages.length, 3);
  assert.ok(seen.warnings.length > 0 && seen.pages[0].text.includes("Read by an engine"));
});

test("search", () => {
  const item = (text, x, y) => ({ text, x, y, width: 40, height: 10, fontSize: 10, fontName: "F" });
  const items = [item("Total", 0, 0), item("amount", 50, 0), item("du", 100, 0), item("e", 141, 0), item("Total", 0, 20)];
  assert.deepEqual(searchItems(items, { phrase: "AMOUNT due" }), [{ text: "AMOUNT due", x: 50, y: 0, width: 131, height: 10, rotation: 0, fontName: "F", fontSize: 10 }]);
  assert.equal(searchItems(items, { phrase: "total" }).length, 2);
  assert.equal(searchItems(items, { phrase: "total", caseSensitive: true }).length, 0);
  assert.deepEqual(searchItems(items, { phrase: "" }), []);
});

// from LiteParse's search.rs
test("search: LiteParse's own tests", () => {
  const item = (text, x, y, width) => ({ text, x, y, width, height: 12, fontName: "Arial", fontSize: 12 });
  const find = (items, phrase, caseSensitive) => searchItems(items, { phrase, caseSensitive });
  assert.equal(find([item("hello world", 0, 0, 80)], "hello world")[0].text, "hello world");
  const spaced = find([item("0°C", 0, 0, 20), item("to", 30, 0, 12), item("70°C", 52, 0, 24)], "0°C to 70°C");
  assert.deepEqual(spaced.map((r) => [r.text, r.x, r.width]), [["0°C to 70°C", 0, 76]]);
  assert.equal(find([item("Hello World", 0, 0, 80)], "hello world", false).length, 1);
  assert.equal(find([item("Hello World", 0, 0, 80)], "hello world", true).length, 0);
  assert.equal(find([item("foo bar", 0, 0, 40)], "baz").length, 0);
  assert.equal(find([item("alpha", 0, 0, 30), item("beta", 0, 20, 30), item("gamma", 0, 40, 30)], "").length, 0);
  assert.equal(find([item("hello", 0, 0, 30), item("world", 0, 20, 30), item("hello", 0, 40, 30)], "hello").length, 2);
});
