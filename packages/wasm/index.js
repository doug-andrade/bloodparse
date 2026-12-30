// The JavaScript side of bloodparse's WebAssembly module, with the names of LiteParse's package
// @llamaindex/liteparse-wasm (crates/liteparse-wasm/src/lib.rs there).
import { readConfig, showConfig } from "./config.js";
import { Instance, loadModule, request } from "./module.js";
import { toBatchResult, toComplexity, toPage, toResult } from "./results.js";
import { runOcr } from "./ocr.js";

export { initSync } from "./module.js";
export { searchItems } from "./search.js";
export default loadModule;

/** Pages per batch when the caller doesn't say. */
const DEFAULT_PAGE_BATCH_SIZE = 25;
const NO_ENGINE =
  "OCR enabled but no `ocrEngine` callback was provided (WASM builds have no built-in OCR engine)";

/** Runs `work`, and puts what failed before the message of an error. */
async function named(what, work) {
  try {
    return await work();
  } catch (e) {
    throw new Error(`${what} failed: ${e?.message ?? e}`, { cause: e });
  }
}

function bytesOf(data) {
  if (data instanceof Uint8Array) return data;
  if (data == null) throw new TypeError("expected the document as a Uint8Array");
  return new Uint8Array(data);
}

/** The document as a PDF: one of one page if it is a picture. */
async function pdfOf(bytes) {
  // PDF readers look for the start in the first KB
  if (new TextDecoder("latin1").decode(bytes.subarray(0, 1024)).includes("%PDF-")) return bytes;
  try {
    const { result, files } = await request({ op: "picture_pdf", config: {} }, bytes);
    return result ? files : bytes;
  } catch (e) {
    throw new Error(`could not read the image: ${e.message}`, { cause: e });
  }
}

export class BloodParse {
  #config;
  #engine;
  #onOcrPage;

  constructor(init) {
    const isObject = typeof init === "object" && init !== null;
    const callback = isObject ? init.onOcrPage : undefined;
    if (callback != null && typeof callback !== "function") {
      throw new Error("onOcrPage must be a function");
    }
    this.#onOcrPage = callback ?? undefined;
    this.#engine = isObject ? (init.ocrEngine ?? undefined) : undefined;
    this.#config = readConfig(init);
  }

  /** The options in effect, with the defaults filled in. */
  get config() {
    return showConfig(this.#config);
  }

  async parse(data) {
    // the caller may change or give away its bytes while this waits
    const bytes = await pdfOf(bytesOf(data).slice());
    return named("parse", async () => {
      const { result, files } = await parseWith(this.#config, this.#engine, bytes, undefined, this.#onOcrPage);
      return toResult(result, files);
    });
  }

  async isComplex(data) {
    const bytes = await pdfOf(bytesOf(data).slice());
    return named("is_complex", async () => {
      const { result } = await request({ op: "is_complex", config: this.#config }, bytes);
      return toComplexity(result);
    });
  }

  async openBatchSession(data, batchSize) {
    // the caller may change or give away its bytes between batches
    const bytes = await pdfOf(bytesOf(data).slice());
    const size = batchSize == null ? DEFAULT_PAGE_BATCH_SIZE : Number(batchSize) >>> 0;
    return named("open", async () => {
      const { result } = await request({ op: "open", config: this.#config, batch_size: size }, bytes);
      return new ParseSession(SESSION, this.#config, this.#engine, bytes, size, result);
    });
  }

  /** There is nothing to free; it is here for code written for LiteParse. */
  free() {}
}

/** The name in LiteParse's package, for code that comes from there. */
export { BloodParse as LiteParse };

const SESSION = Symbol("made by openBatchSession");

/** A document that is parsed a few pages at a time. */
export class ParseSession {
  #config;
  #engine;
  #data;
  #size;
  #overview;
  #next = 1;
  #running = Promise.resolve();

  constructor(key, config, engine, data, size, overview) {
    if (key !== SESSION) throw new Error("use BloodParse.openBatchSession");
    this.#config = config;
    this.#engine = engine;
    this.#data = data;
    this.#size = size;
    this.#overview = overview;
  }

  #open() {
    if (!this.#data) throw new Error("the session was freed");
    return this.#overview;
  }

  get totalPages() {
    return this.#open().total_pages;
  }

  /** One batch at a time, also when the caller doesn't wait for the one before. */
  nextBatch() {
    const batch = this.#running.then(() => this.#parseNext());
    this.#running = batch.catch(() => {});
    return batch;
  }

  async #parseNext() {
    const { total_pages, bookmarks, is_damaged } = this.#open();
    const limit = Math.min(total_pages, this.#config.max_pages);
    const first = this.#next;
    if (first > limit) return undefined;
    const last = Math.min(first + this.#size - 1, limit);
    return named("batch parse", async () => {
      const range = { first, last, bookmarks, is_damaged };
      const { result, files } = await parseWith(this.#config, this.#engine, this.#data, range);
      // a batch that failed is tried again by the next call
      this.#next = last + 1;
      return toBatchResult(first, last, result, files);
    });
  }

  /** Lets go of the document. */
  free() {
    this.#data = undefined;
  }
}

if (Symbol.dispose) {
  for (const type of [BloodParse, ParseSession]) {
    Object.defineProperty(type.prototype, Symbol.dispose, { value: type.prototype.free });
  }
}

/** Parses the document, and has `engine` read the pages that need OCR in between. */
async function parseWith(config, engine, data, range, onOcrPage) {
  if (config.ocr_enabled && !engine) throw new Error(NO_ENGINE);
  const instance = await Instance.start();
  const first = instance.request({ op: "parse", config, range }, data);
  if (!first.waiting) return first;
  const onPage = onOcrPage && ((page) => onOcrPage.call(null, toPage(page)));
  const outcomes = await runOcr({ instance, config, engine, data, waiting: first.waiting, onPage });
  return request({ op: "parse", config, range, outcomes }, data);
}
