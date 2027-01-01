// What the class LiteParse gives for documents of which fixtures has LiteParse's output. The tests of the outline and of
// punctuation are ported from LiteParse packages/node/tests/outline.test.mjs and punctuation.test.mjs.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { inspect } from "node:util";
import { LiteParse } from "bloodparse";
import { expected, FIXTURES, noProgramLeft, pdf, programs, PUNCTUATION, QUIET } from "./support/shared.mjs";

const NAMES = readdirSync(join(FIXTURES, "pdf")).filter((f) => f.endsWith(".pdf")).map((f) => f.slice(0, -4));
const f32 = (value) => (typeof value === "number" ? Math.fround(value) : value);
const PNG = Buffer.from("\x89PNG\r\n\x1a\n", "latin1");

for (const name of NAMES) {
  test(`${name}: pages are those of LiteParse`, async () => {
    const theirs = JSON.parse(expected("expected", `${name}.json`));
    const result = await new LiteParse(QUIET).parse(pdf(name));
    assert.equal(result.totalPages, theirs.total_pages);
    assert.deepEqual(
      result.pages.map(({ pageNum, width, height, text }) => [pageNum, width, height, text]),
      theirs.pages.map(({ page, width, height, text }) => [page, f32(width), f32(height), text]),
    );
    for (const [i, page] of result.pages.entries()) {
      assert.deepEqual(
        page.textItems.map((t) => [t.text, t.x, t.y, t.width, t.height, t.fontName, t.fontSize]),
        theirs.pages[i].text_items.map((t) =>
          [t.text, t.x, t.y, t.width, t.height, t.font_name, t.font_size].map((v) => f32(v ?? undefined))),
      );
    }
  });

  test(`${name}: Markdown is that of LiteParse`, async () => {
    for (const outputFormat of ["markdown", "md"]) {
      const { text } = await new LiteParse({ ...QUIET, outputFormat, oldParagraphs: true }).parse(pdf(name));
      assert.equal(text.trimEnd(), expected("expected", `${name}.md`).trimEnd());
    }
  });

  test(`${name}: complexity is that of LiteParse`, async () => {
    const pages = await new LiteParse({ quiet: true }).isComplex(pdf(name));
    assert.deepEqual(
      pages.map((p) => [p.pageNumber, p.needsOcr, p.reasons, p.textCoverage, p.layout.columnCount]),
      JSON.parse(expected("complexity", `${name}.json`)).map((p) =>
        [p.page_number, p.needs_ocr, p.reasons, f32(p.text_coverage), p.layout.column_count]),
    );
  });
}

test("the old way to find tables", async () => {
  const file = join(FIXTURES, "text_tables/borderless_tables.pdf");
  const read = async (options) => (await new LiteParse({ ...QUIET, outputFormat: "markdown", ...options }).parse(file)).text;
  assert.equal(await read({}), await read({ oldTables: false }));
  assert.notEqual(await read({}), await read({ oldTables: true }));
});

test("the old way to cut text into paragraphs", async () => {
  const count = async (options) => {
    const { text } = await new LiteParse({ ...QUIET, outputFormat: "markdown", ...options }).parse(join(FIXTURES, "pdf/sample.pdf"));
    return text.split("\n\n").length;
  };
  assert.equal(await count({}), await count({ oldParagraphs: false }));
  assert.ok(await count({ oldParagraphs: true }) < await count({}));
});

test("text items are read when somebody asks for them", async () => {
  const parser = new LiteParse({ ...QUIET, outputFormat: "markdown" });
  const unread = async () => (await parser.parse(pdf("sample"))).pages[0];
  const { textItems, ...rest } = await unread();
  const page = { ...rest, textItems };
  assert.ok(textItems[0].words.length > 0);
  assert.deepEqual(await unread(), page);
  assert.deepEqual(page, await unread());
  assert.deepEqual(Object.keys(await unread()), Object.keys(await unread().then((p) => ({ ...p }))));
  assert.deepEqual(JSON.parse(JSON.stringify(await unread())), JSON.parse(JSON.stringify(page)));
  assert.deepEqual(structuredClone(await unread()), page);
  assert.ok(!inspect(await unread(), { depth: 9 }).includes("Getter"));
  const changed = await unread();
  changed.textItems.pop();
  assert.equal(changed.textItems.length, textItems.length - 1);
  assert.deepEqual(Reflect.ownKeys(changed).filter((key) => typeof key === "symbol"), []);
  const replaced = await unread();
  replaced.textItems = [];
  assert.deepEqual(Object.getOwnPropertyDescriptor(replaced, "textItems").value, []);
  const frozen = Object.freeze(await unread());
  assert.throws(() => (frozen.textItems = []), TypeError);
  assert.deepEqual(frozen.textItems, textItems);
  assert.equal(frozen.textItems, frozen.textItems);
});

test("returns the document outline for paths, bytes and selected pages", async () => {
  const fixture = pdf("outline");
  const parser = new LiteParse(QUIET);
  const result = await parser.parse(fixture);
  assert.deepEqual(result.outline.map(({ level, title, pageIndex }) => [level, title, pageIndex]), [
    [1, "Chapter 1", 0],
    [2, "Section 1.1", 0],
    [1, "Chapter 2", 1],
  ]);
  for (const item of result.outline) assert.ok(item.yPdf == null || typeof item.yPdf === "number");
  const data = readFileSync(fixture);
  assert.deepEqual(await parser.parse(data), result);
  assert.deepEqual(await parser.parse(new Uint8Array(data)), result);
  const selected = await new LiteParse({ ...QUIET, targetPages: "1" }).parse(fixture);
  assert.equal(selected.pages.length, 1);
  assert.deepEqual(selected.outline, result.outline);
  assert.deepEqual((await parser.parse(pdf("no_outline"))).outline, []);
});

for (const [normalizePunctuation, text] of [
  [undefined, "quote 'word' and \"word\"; range 1-2 - done"],
  [false, "quote ‘word’ and “word”; range 1–2 — done"],
]) {
  test(`native punctuation: normalizePunctuation=${normalizePunctuation}`, async () => {
    const parser = new LiteParse({ ...QUIET, normalizePunctuation });
    assert.equal(parser.getConfig().normalizePunctuation, normalizePunctuation ?? true);
    assert.equal((await parser.parse(PUNCTUATION)).pages[0].text.trim(), text);
  });
}

test("batches have the pages and the outline of the whole", async () => {
  const parser = new LiteParse(QUIET);
  const whole = await parser.parse(pdf("outline"));
  const batches = [];
  for await (const batch of parser.parseBatches(readFileSync(pdf("outline")), { batchSize: 1 })) batches.push(batch);
  assert.deepEqual(batches.map((b) => [b.startPage, b.endPage, b.totalPages]), [[1, 1, 2], [2, 2, 2]]);
  assert.deepEqual(batches.flatMap((b) => b.result.pages), whole.pages);
  for (const batch of batches) assert.deepEqual(batch.result.outline, whole.outline);
  await noProgramLeft();
});

test("batches that are left early leave no program", async () => {
  const parser = new LiteParse(QUIET);
  for await (const batch of parser.parseBatches(pdf("outline"), { batchSize: 1 })) {
    assert.equal(batch.startPage, 1);
    assert.equal(programs().length, 1);
    break;
  }
  await noProgramLeft();
});

test("a damaged file has warnings", async () => {
  const whole = readFileSync(pdf("outline"));
  const parser = new LiteParse(QUIET);
  assert.deepEqual((await parser.parse(whole)).warnings, []);
  const cut = whole.subarray(0, whole.indexOf("9 0 obj"));
  const result = await parser.parse(cut);
  assert.deepEqual(result.pages.map((p) => p.text.trim()), ["First page", ""]);
  assert.deepEqual(result.warnings, [{ pageNum: 2, message: "the file is damaged, so text may be missing or wrong" }]);
  const warnings = [];
  for await (const batch of parser.parseBatches(cut, { batchSize: 1 })) warnings.push(batch.result.warnings);
  assert.deepEqual(warnings, [[], result.warnings]);
});

test("a document longer than the limit has a warning", async () => {
  const count = 1002;
  const kids = Array.from({ length: count }, (_, n) => `${n + 3} 0 R`).join(" ");
  const objects = ["<< /Type /Catalog /Pages 2 0 R >>", `<< /Type /Pages /Kids [${kids}] /Count ${count} >>`];
  for (let n = 0; n < count; n++) objects.push("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 99 99] >>");
  let data = "%PDF-1.7\n";
  let table = "0000000000 65535 f \n";
  objects.forEach((text, n) => {
    table += `${String(data.length).padStart(10, "0")} 00000 n \n`;
    data += `${n + 1} 0 obj\n${text}\nendobj\n`;
  });
  const size = objects.length + 1;
  data += `xref\n0 ${size}\n${table}trailer\n<< /Root 1 0 R /Size ${size} >>\nstartxref\n${data.length}\n%%EOF\n`;
  const result = await new LiteParse(QUIET).parse(Buffer.from(data));
  assert.deepEqual([result.pages.length, result.totalPages, result.warnings.length], [1000, count, 1]);
  assert.match(result.warnings[0].message, /^only the first 1000 of 1002 pages were read\. --max-pages 1002 /);
  assert.deepEqual((await new LiteParse({ ...QUIET, maxPages: count }).parse(Buffer.from(data))).warnings, []);
});

test("wrong batches are refused", async () => {
  const first = (options, batches) => new LiteParse({ ...QUIET, ...options }).parseBatches(pdf("outline"), batches).next();
  await assert.rejects(first({ targetPages: "1" }), /cannot be combined with target_pages/);
  await assert.rejects(first({}, { batchSize: 0 }), /batch size must be at least 1/);
  await noProgramLeft();
});

test("images and screenshots come as bytes", async () => {
  const options = { ...QUIET, extractImages: true, extractScreenshots: true, dpi: 50 };
  const result = await new LiteParse(options).parse(join(FIXTURES, "extras", "mixed_1.pdf"));
  assert.deepEqual(result.images.map((image) => image.duplicateOf), [undefined, "p1_1"]);
  assert.deepEqual(result.images[0].bytes, result.images[1].bytes); // of a duplicate too
  assert.equal(result.screenshots.length, result.pages.length);
  for (const file of [...result.images.map((i) => i.bytes), ...result.screenshots.map((s) => s.imageBuffer)]) {
    assert.ok(Buffer.isBuffer(file));
    assert.deepEqual(file.subarray(0, 8), PNG);
    assert.equal(file.toString("latin1", file.length - 8, file.length - 4), "IEND");
  }
});

test("screenshots of all pages or some", async () => {
  const parser = new LiteParse({ quiet: true, dpi: 72 });
  const all = await parser.screenshot(pdf("outline"));
  assert.deepEqual(all.map((shot) => shot.pageNum), [1, 2]);
  assert.deepEqual(await parser.screenshot(readFileSync(pdf("outline")), [2]), all.slice(1));
});

test("pages of the caller are laid out", () => {
  const item = { x: 72, y: 72, width: 60, height: 24.1, fontSize: 24, rotation: 0, words: [], text: "Title" };
  const page = { pageNumber: 3, pageWidth: 612, pageHeight: 792, textItems: [item, { ...item, y: 120, text: "Text" }] };
  const graphics = [{ kind: "rect", x: 0, y: 0, width: 5, height: 5, hasFill: true }, { kind: "unknown" }];
  const result = new LiteParse({ quiet: true, outputFormat: "markdown" }).parsePages([{ ...page, graphics }]);
  assert.equal(result.pages[0].pageNum, 3);
  assert.equal(result.pages[0].textItems[0].height, Math.fround(24.1));
  assert.match(result.text, /Title[^]*Text/);
  assert.deepEqual(new LiteParse({ quiet: true }).parsePages([]).pages, []);
});

test("bytes are taken as they are when the call is made", async () => {
  const data = readFileSync(pdf("sample"));
  const parser = new LiteParse(QUIET);
  const parse = parser.parse(data);
  const batches = parser.parseBatches(data);
  const first = batches.next();
  data.fill(0);
  assert.equal((await parse).text, (await parser.parse(pdf("sample"))).text);
  assert.equal((await first).value.totalPages, 1);
  await batches.return();
});

test("what goes wrong with a document rejects", async () => {
  const parser = new LiteParse(QUIET);
  for (const call of ["parse", "isComplex", "screenshot"]) {
    await assert.rejects(parser[call]("missing.pdf"), /file not found/);
    await assert.rejects(parser[call](Buffer.from("%PDF-1.4 not actually a pdf")), /invalid PDF format/);
    await assert.rejects(parser[call](5), TypeError);
  }
  await noProgramLeft();
});

test("blocks of the layout only when asked for", async () => {
  assert.equal("blocks" in (await new LiteParse(QUIET).parse(pdf("sample"))).pages[0], false);
  const parser = new LiteParse({ ...QUIET, extractBlocks: true });
  const { blocks, textItems } = (await parser.parse(pdf("sample"))).pages[0];
  assert.equal(blocks[1].kind, "heading");
  assert.equal(blocks[1].level, 1);
  assert.equal(blocks[1].bold, false);
  for (const block of blocks) {
    assert.ok(block.bbox.width > 0);
    assert.ok(block.textItemIndices.every((i) => i < textItems.length));
  }
  const { pages } = await parser.parse(join(FIXTURES, "ruled_tables/made_up_tables.pdf"));
  const tables = pages.flatMap((page) => page.blocks).filter((block) => block.kind === "merged_table");
  assert.ok(tables.some((table) => table.headerRows > 0 && table.rows.flat().some((cell) => cell.colspan > 1)));
});

test("SVG files show other files only when allowed", async (t) => {
  const folder = mkdtempSync(join(tmpdir(), "svg-"));
  t.after(() => rmSync(folder, { recursive: true }));
  const start = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30">';
  const file = join(folder, "linked.svg");
  writeFileSync(file, `${start}<image href="${join(FIXTURES, "pictures/jpeg_color.jpg")}" width="40" height="30"/></svg>`);
  const drawn = async (document, options) =>
    (await new LiteParse({ quiet: true, ...options }).screenshot(document))[0].imageBuffer;
  const blank = await drawn(Buffer.from(`${start}</svg>`));
  const shown = await drawn(file, { svgLinkedPictures: true });
  assert.notDeepEqual(shown, blank);
  assert.deepEqual(await drawn(file), blank);
  for (const svgLinkedPictures of [false, true]) {
    const parser = new LiteParse({ ...QUIET, extractScreenshots: true, svgLinkedPictures });
    assert.equal(parser.getConfig().svgLinkedPictures, svgLinkedPictures);
    for (const document of [file, readFileSync(file)]) {
      const results = [await parser.parse(document)];
      for await (const batch of parser.parseBatches(document)) results.push(batch.result);
      assert.equal(results.length, 2);
      for (const { screenshots } of results) {
        assert.deepEqual(screenshots[0].imageBuffer, svgLinkedPictures ? shown : blank);
      }
    }
  }
});

for (const name of ["jpeg_color.jpg", "gif_plain.gif", "svg_shapes.svg"]) {
  test(`a picture file, ${name}`, async () => {
    const picture = join(dirname(pdf("sample")), "../pictures", name);
    const parser = new LiteParse(QUIET);
    for (const document of [picture, readFileSync(picture)]) {
      assert.equal((await parser.parse(document)).pages.length, 1);
      assert.equal((await parser.screenshot(document)).length, 1);
    }
  });
}

test("Office files read directly", async (t) => {
  const file = join(dirname(PUNCTUATION), "two_sheets.xlsx");
  const texts = ["Costs\n\n1.5\ta|b\n", "Notes\n\npaid\n"];
  const options = { ...QUIET, officeReader: "direct" };
  // no LibreOffice to be found
  const path = process.env.PATH;
  t.after(() => void (process.env.PATH = path));
  process.env.PATH = dirname(file);
  // JSON, the default, has the text of a page without places
  const parser = new LiteParse(QUIET);
  for (const document of [file, readFileSync(file)]) {
    const result = await parser.parse(document);
    assert.equal(result.text, texts.join("\n\n"));
    assert.equal(result.totalPages, 2);
    assert.deepEqual(
      result.pages.map((p) => [p.pageNum, p.pageLabel, p.width, p.height, p.text, p.markdown, p.textItems]),
      [[1, "Costs", 0, 0, texts[0], "", []], [2, "Notes", 0, 0, texts[1], "", []]],
    );
    const batches = [];
    for await (const batch of parser.parseBatches(document, { batchSize: 1 })) batches.push(batch);
    assert.deepEqual(batches.map((b) => [b.startPage, b.endPage, b.totalPages, b.result.text]), [[1, 1, 2, texts[0]], [2, 2, 2, texts[1]]]);
    assert.deepEqual(batches.map((b) => b.result.pages[0]), result.pages);
  }
  const markdown = await new LiteParse({ ...options, outputFormat: "markdown" }).parse(file);
  // who looks for places is told once that there are none, and who only takes the text isn't
  const code = `import { LiteParse } from ${JSON.stringify(import.meta.resolve("bloodparse"))};
    const [file, officeReader, look] = process.argv.slice(1);
    const result = await new LiteParse({ quiet: true, officeReader }).parse(file);
    let n = result.hasPlaces === false ? result.text.length : NaN;
    if (look) for (const page of result.pages) for (const item of page.textItems) n += item.x;
    if (look) result.pages[0].textItems = [1];
    console.log(n, look ? JSON.stringify(result.pages[0].textItems) : "");`;
  const said = (...args) => spawnSync(process.execPath, ["--input-type=module", "-e", code, file, ...args], { encoding: "utf8" });
  const [looked, text, chosen] = [said("auto", "yes"), said("auto"), said("direct", "yes")];
  assert.equal(looked.stderr.match(/BLOODPARSE_NO_PLACES/g)?.length, 1, looked.stderr);
  assert.match(looked.stderr, /officeReader: "libreoffice"/);
  assert.equal(looked.stdout, "29 [1]\n");
  assert.deepEqual([text.stderr, text.stdout, chosen.stderr, chosen.stdout], ["", "29 \n", "", "29 [1]\n"]);
  assert.equal(markdown.text, "## Costs\n\n| 1.5 | a\\|b |\n|---|---|\n\n## Notes\n\npaid\n");
  await assert.rejects(new LiteParse({ ...options, extractBlocks: true }).parse(file), /needs LibreOffice, so office_reader can't be direct/);
});

test("the language data for OCR", () => {
  assert.equal(new LiteParse().getConfig().ocrData, "best");
  assert.equal(new LiteParse({ ocrData: "fast" }).getConfig().ocrData, "fast");
  assert.throws(() => new LiteParse({ ocrData: "small" }), /^Error: invalid ocrData: small \(expected 'best' or 'fast'\)$/);
});

test("a folder that keeps what OCR read", async () => {
  assert.equal(new LiteParse().getConfig().ocrCache, undefined);
  const folder = join(mkdtempSync(join(tmpdir(), "bloodparse-")), "read");
  const parser = new LiteParse({ quiet: true, ocrEnabled: false, ocrCache: folder });
  assert.equal(parser.getConfig().ocrCache, folder);
  await parser.parse(pdf("sample"));
  // without OCR there is nothing to keep
  assert.equal(existsSync(folder), false);
});

test("the reader of PDFs", async () => {
  assert.equal(new LiteParse().getConfig().pdfReader, "auto");
  assert.throws(() => new LiteParse({ pdfReader: "mupdf" }), /^Error: invalid pdfReader: mupdf \(expected 'pdfium', 'auto', or 'blood'\)$/);
  const read = (pdfReader, name, options) => new LiteParse({ ...QUIET, includeComplexity: true, pdfReader, ...options }).parse(pdf(name));
  // our own reader reads the files in `alone` without PDFium. On a Mac it leaves slanted text to it, and everywhere the form
  const alone = process.platform === "darwin" ? ["sample"] : ["sample", "diagonal_column"];
  for (const name of ["sample", "diagonal_column", "filled_acroform"]) assert.deepEqual(await read("auto", name), await read("pdfium", name), name);
  for (const name of alone) assert.deepEqual(await read("blood", name), await read("pdfium", name), name);
  await assert.rejects(read("blood", "filled_acroform"), /own PDF reader can't read page 1/);
  await assert.rejects(read("blood", "diagonal_column", { extractAnnotations: true }), /needs PDFium, so pdf_reader can't be blood/);
});
