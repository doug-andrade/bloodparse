#!/usr/bin/env node
/* Compare packages/wasm (made by scripts/build_wasm.sh) with LiteParse's own WebAssembly package.

fixtures/wasm/results.json holds the SHA-256 of what LiteParse's package gives for each PDF and picture in fixtures: parses with
several options, complexity, batches of pages, search, and OCR by an engine that makes its answers up. Where a bug that
is fixed here changes a result, fixtures/fixed/wasm.json has ours. Usage:

  node scripts/compare_wasm.mjs                       compare with the saved results
  node scripts/compare_wasm.mjs --with DIR [PDF...]   compare with LiteParse's package in DIR, and show the differences
  node scripts/compare_wasm.mjs --save DIR            save the results of LiteParse's package in DIR
  node scripts/compare_wasm.mjs --save-fixed CASE...  save ours, for a fix that is listed in DIFFERENCES.md

DIR is packages/wasm/pkg of a LiteParse build, made in its directory with
  PDFIUM_LIB_PATH=.../vendor/wasm/lib PDFIUM_INCLUDE_PATH=.../vendor/wasm/include \
    cargo build --release -p liteparse-wasm --target wasm32-unknown-unknown --no-default-features
  wasm-bindgen --target web --out-name liteparse_wasm --out-dir packages/wasm/pkg \
    target/wasm32-unknown-unknown/release/liteparse_wasm.wasm
  node packages/wasm/scripts/patch-wasi-imports.js */
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { once } from "node:events";
import { availableParallelism } from "node:os";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { isMainThread, parentPort, Worker } from "node:worker_threads";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const SAVED = join(ROOT, "fixtures/wasm/results.json");
const FIXED = join(ROOT, "fixtures/fixed/wasm.json");
/** PDFs with form fields that are missing from the document's list of them. LiteParse finds these but not in its
WebAssembly package; ours does, so the parses here leave form fields out, and with
NO_FORM_FIELDS=1 those of any PDF. compare_extras.py checks them. */
const REPAIRED = ["mixed_1", "mixed_3", "mixed_6", "mixed_7", "encrypted_1", "encrypted_2", "encrypted_3", "encrypted_4"];
/** JPEG pictures inside TIFF files, some of whose pixels differ by 1, as compare_pictures.py knows. What shows them isn't
compared. SVG files are left out, as ours can't read them. */
const PIXELS_DIFFER = ["tiff_jpeg.tif", "tiff_jpeg_as_rgb.tif", "tiff_jpeg_grey.tif", "tiff_jpeg_grey_whole.tif"];
const digest = (data) => createHash("sha256").update(data).digest("hex");

let copies = 0;

/** A new copy of the package each time. PDFium measures some text slightly differently after it drew a page, so what
LiteParse's package gives depends on what it did before. */
async function load(directory, name) {
  const package_ = await import(`${pathToFileURL(join(directory, `${name}.js`))}?copy=${copies++}`);
  const file = name === "index" ? "bloodparse.wasm" : "liteparse_wasm_bg.wasm";
  package_.initSync({ module: readFileSync(join(directory, file)) });
  if (name !== "index") return package_;
  // LiteParse's way to cut paragraphs, as compare.py does
  const LiteParse = class extends package_.LiteParse {
    constructor(options) { super({ ...options, oldParagraphs: true }); }
  };
  return { ...package_, LiteParse };
}

/** Everything about a value that a caller can see, but for the order of its fields and the kind of a list of bytes. */
function plain(value, name) {
  if (value === undefined) return "undefined";
  if (name === "bytes" || name === "imageBytes") return `${value.length} bytes ${digest(Uint8Array.from(value))}`;
  if (typeof value === "number" && Object.is(value, -0)) return "-0";
  if (typeof value !== "object" || value === null) return value;
  if (Array.isArray(value)) return value.map((v) => plain(v));
  const entries = value instanceof Map ? [["is", "Map"], ...value] : Object.entries(value);
  // LiteParse's package can't read a document's XMP, and ours can. Only ours has warnings, and none for these documents
  const kept = entries.filter(([key, v]) => key !== "xmp" && key !== "xmpTruncated" && !(key === "warnings" && v.length === 0));
  return Object.fromEntries(kept.sort(([a], [b]) => (a < b ? -1 : 1)).map(([key, v]) => [key, plain(v, key)]));
}

const EVERYTHING = {
  outputFormat: "markdown", extractImages: true, extractScreenshots: true, detectScreenshotRects: true, dpi: 72.5,
  extractAnnotations: true, extractStructureTree: true, extractXfaPackets: true,
  extractDocumentMetadata: true, extractContentBounds: true, extractVectorGraphics: true, extractTextMetadata: true,
  includeComplexity: true, emitWordBoxes: true, continueOnPageError: true,
};
const OTHERS = {
  outputFormat: "text", imageMode: "embed", extractLinks: false, keepHeadersFooters: true, keepClippedText: true,
  normalizePunctuation: false, preserveVerySmallText: true, skipDiagonalText: true, maxPages: 3,
  cropBox: { top: 0.05, right: 0.1, bottom: 0.05, left: 0.1 }, pageOrientationCorrections: [{ page: 1, angle: 90 }],
  renderFormFields: true, extractScreenshots: true,
};

/** An engine whose readings depend on nothing but the size of the picture. It keeps what it is asked. */
function engine(asked, workers) {
  let running = 0;
  return {
    async recognize(png, width, height, language) {
      running++;
      asked.push({ png: digest(png), width, height, language, tooMany: running > workers });
      await new Promise((done) => setTimeout(done, 1));
      running--;
      if (asked.length === 2) throw new Error("no luck");
      const line = (text, n, confidence) => {
        const [x, y, right, bottom] = [width * 0.1, height * n, width * (0.1 + text.length * 0.012), height * (n + 0.02)];
        return { text, bbox: [x, y, right, bottom], confidence };
      };
      return [
        line("Read by an engine", 0.1, 0.97), line("in two lines, or three", 0.13, 0.5), line("12.50", 0.9, 0.1),
        { ...line("turned", 0.5, 0.9), polygon: [[50, 200], [50, 100], [70, 100], [70, 200]] },
      ];
    },
  };
}

/** What can be asked about a PDF. */
function cases(data, extractFormFields) {
  const parse = (options) => ({ LiteParse }) => new LiteParse(options).parse(data);
  const ocr = (options, workers) => async ({ LiteParse }) => {
    const [asked, pages] = [[], []];
    const onOcrPage = options.outputFormat === "markdown" ? undefined : (page) => pages.push(plain(page));
    const parser = new LiteParse({ ocrEnabled: true, ocrEngine: engine(asked, workers), onOcrPage, numWorkers: workers, ...options });
    return { result: plain(await parser.parse(data)), asked, pages };
  };
  return {
    default: parse(undefined),
    markdown: parse({ outputFormat: "markdown" }),
    everything: parse({ ...EVERYTHING, extractFormFields }),
    others: parse(OTHERS),
    blocks: parse({ extractBlocks: true }),
    "ocr-blocks": ocr({ extractBlocks: true, imageMode: "off" }, 1),
    complexity: ({ LiteParse }) => new LiteParse().isComplex(data),
    ocr: ocr({}, 1),
    "ocr-markdown": ocr({ outputFormat: "markdown", emitWordBoxes: true, extractFormFields }, 3),
    batches: (package_) => batches(package_, data, { outputFormat: "markdown", maxPages: 5 }, 2),
    // one batch, as LiteParse reads the next after it drew this one's pages
    "ocr-batches": (package_) => batches(package_, data, { ocrEnabled: true, ocrEngine: engine([], 1), maxPages: 7 }),
    search: async ({ LiteParse, searchItems }) => {
      const { pages } = await new LiteParse().parse(data);
      const items = pages.flatMap((p) => p.textItems);
      const words = items.map((i) => i.text).join(" ").split(/\s+/);
      const phrases = [...new Set(words.flatMap((w, i) => [w.slice(0, 5), words.slice(i, i + 3).join(" ")]))].slice(0, 60);
      return phrases.map((phrase, i) => [phrase, searchItems(items, { phrase: i % 2 ? phrase.toUpperCase() : phrase, caseSensitive: i % 3 === 0 })]);
    },
  };
}

/** What can be asked about a picture. */
function pictureCases(data, name) {
  const { default: _, batches, others, complexity, ocr } = cases(data, false);
  const everything = async ({ LiteParse }) => {
    const result = await new LiteParse({ ...EVERYTHING, renderFormFields: true }).parse(data);
    // of the PDF that the picture was put into, whose pixels are packed a little differently here
    delete result.docMeta.rawFileSize;
    return result;
  };
  if (PIXELS_DIFFER.includes(name)) return { batches, complexity };
  return { batches, everything, others, complexity, ocr };
}

async function batches({ LiteParse }, data, options, size) {
  const session = await new LiteParse(options).openBatchSession(data, size);
  const out = [session.totalPages];
  for (let batch; (batch = await session.nextBatch()); ) out.push(batch);
  return out;
}

async function outcome(run, directory, name) {
  try {
    return plain(await run(await load(directory, name)));
  } catch (e) {
    // LiteParse's messages about an error in JavaScript end with its stack
    const error = String(e.message).split("\n")[0].replace("JsValue(", "");
    // why a picture can't be read is worded differently
    return { error: error.replace(/^(could not read the image: image error: ).*/, "$1") };
  }
}

/** Where two results differ, as a path into them. */
function difference(want, got, path = "") {
  if (Object.is(want, got)) return undefined;
  const nested = (v) => typeof v === "object" && v !== null;
  if (!nested(want) || !nested(got)) return `${path}: ${JSON.stringify(want)?.slice(0, 150)} here ${JSON.stringify(got)?.slice(0, 150)}`;
  for (const key of new Set([...Object.keys(want), ...Object.keys(got)])) {
    const found = difference(want[key], got[key], `${path}.${key}`);
    if (found) return found;
  }
}

const [mode, ...rest] = process.argv.slice(2);
const theirs = mode === "--with" || mode === "--save" ? resolve(rest[0]) : undefined;
const given = mode === "--with" ? rest.slice(1) : [];
const pdfs = given.length
  ? given
  : readdirSync(join(ROOT, "fixtures"), { recursive: true }).filter((f) => f.endsWith(".pdf") || /^pictures\/.*\.(?!svg$|json$)/i.test(f)).sort().map((f) => join(ROOT, "fixtures", f));
const saved = existsSync(SAVED) ? JSON.parse(readFileSync(SAVED)) : {};
const fixed = existsSync(FIXED) ? JSON.parse(readFileSync(FIXED)) : {};
let [equal, failed] = [0, 0];

/** Copies of LiteParse's package stay in memory, so each worker takes a few PDFs. */
async function check(pdf) {
  const data = new Uint8Array(readFileSync(pdf));
  const stem = basename(pdf, ".pdf");
  const out = [];
  const isPicture = !data.subarray(0, 1024).toString().includes("37,80,68,70,45");
  const asked = isPicture ? pictureCases(data, stem) : cases(data, !REPAIRED.includes(stem) && !process.env.NO_FORM_FIELDS);
  for (const [name, run] of Object.entries(asked)) {
    const id = `${stem}/${name}`;
    const want = theirs && (await outcome(run, theirs, "liteparse_wasm"));
    const got = mode === "--save" ? undefined : await outcome(run, join(ROOT, "packages/wasm"), "index");
    const digestOf = (v) => v && digest(JSON.stringify(v));
    out.push({ id, want: digestOf(want), got: digestOf(got), why: want && got && difference(want, got) });
  }
  return out;
}

if (!isMainThread) {
  parentPort.on("message", async (pdf) => parentPort.postMessage(await check(pdf)));
} else {
  const left = [...pdfs];
  const all = [];
  const work = async () => {
    while (left.length) {
      const worker = new Worker(fileURLToPath(import.meta.url), { argv: process.argv.slice(2) });
      for (let n = 0; n < 4 && left.length; n++) {
        worker.postMessage(left.shift());
        all.push(...(await once(worker, "message"))[0]);
      }
      await worker.terminate();
    }
  };
  await Promise.all(Array.from({ length: Math.min(availableParallelism(), 4) }, work));
  all.sort((a, b) => (a.id < b.id ? -1 : 1));
  for (const { id, want, got, why } of all) {
    if (mode === "--save") saved[id] = want;
    else if (mode === "--save-fixed") {
      if (rest.includes(id)) fixed[id] = got;
    } else if (got === (want ?? fixed[id] ?? saved[id])) equal++;
    else {
      failed++;
      console.log(`DIFFERENT ${id}${why ? `\n  ${why}` : ""}`);
    }
  }
  if (mode === "--save") writeFileSync(SAVED, `${JSON.stringify(saved, null, 1)}\n`);
  else if (mode === "--save-fixed") writeFileSync(FIXED, `${JSON.stringify(fixed, null, 1)}\n`);
  else console.log(`${equal} of ${equal + failed} results equal, of ${pdfs.length} files`);
  process.exitCode = failed ? 1 : 0;
}
