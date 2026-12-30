// The class `BloodParse`. Ported from LiteParse packages/node/src/lib.ts, with the program `bloodparse` in place of its
// native addon.

import { existsSync } from "node:fs";
import { availableParallelism } from "node:os";
import { join } from "node:path";
import { engineConfig, resolveConfig, type EngineConfig } from "./config.js";
import { fromPages, toComplexity, toParseResult, toScreenshots } from "./convert.js";
import { Engine, requestSync, type Answer, type EngineRequest } from "./engine.js";
import { ParseTimeoutError, WorkerPool } from "./pool.js";
import type {
  LiteParseConfig,
  LiteParseInput,
  PageComplexityStats,
  PageInput,
  ParseBatch,
  ParseBatchOptions,
  ParseResult,
  PoolOptions,
  ScreenshotResult,
} from "./types.js";

export * from "./types.js";
export { searchItems, type SearchItemsOptions } from "./search.js";
export { ParseTimeoutError };

/** The request for a document, with its bytes unless it is a file. */
function forInput(op: string, input: LiteParseInput): [EngineRequest, Uint8Array | undefined] {
  if (typeof input === "string") return [{ op, path: input }, undefined];
  // a copy, as the caller may change the bytes before the program has them
  if (input instanceof Uint8Array) return [{ op }, new Uint8Array(input)];
  throw new TypeError("expected a file path, a Buffer or a Uint8Array");
}

/** The OCR engine of a parse that names none: `is_nano_installed` of ocr_nano.blood. */
function defaultBackend(): "tesseract" | "ocria-nano" {
  const { HOME, LITEPARSE_MODEL_DIR, ORT_DYLIB_PATH } = process.env;
  const folder = LITEPARSE_MODEL_DIR ?? (HOME === undefined ? undefined : join(HOME, ".cache/liteparse/models"));
  if (folder === undefined) return "tesseract";
  // also false for a folder that this user may not look into
  const has = (file: string) => existsSync(join(folder, "ocria-nano", file));
  const library = process.platform === "darwin" ? "libonnxruntime.dylib" : "libonnxruntime.so";
  const runs = has("det.onnx") && (ORT_DYLIB_PATH !== undefined || has(`runtime/${library}`));
  return runs ? "ocria-nano" : "tesseract";
}

let hasWarned = false;

/** Said once in a program, as whoever counts on places would only see empty lists. */
function warnOfNoPlaces(): void {
  if (hasWarned) return;
  hasWarned = true;
  process.emitWarning("An Office file was read without LibreOffice, so its pages have text but no textItems", {
    code: "BLOODPARSE_NO_PLACES",
    detail: 'If you need the place of each word, use new LiteParse({ officeReader: "libreoffice" }). With officeReader: "direct" this warning doesn\'t come.',
  });
}

/**
 * A document parser with the options and results of LiteParse's own class.
 *
 * Each call starts the program `bloodparse` that comes with this package, and
 * ends it again. `poolSize` keeps some running for `parse()` instead.
 */
export class BloodParse {
  private readonly config: LiteParseConfig;
  private readonly engineConfig: EngineConfig;
  private readonly pool: WorkerPool | undefined;
  /** Who chose `direct` knows that it gives no places. */
  private readonly onNoPlaces: (() => void) | undefined;

  constructor(userConfig: Partial<LiteParseConfig> & PoolOptions = {}) {
    this.config = resolveConfig(userConfig, availableParallelism(), defaultBackend());
    this.engineConfig = engineConfig(this.config);
    this.onNoPlaces = this.config.officeReader === "direct" ? undefined : warnOfNoPlaces;
    if (userConfig.parseTimeoutMs !== undefined && userConfig.poolSize === undefined) {
      throw new Error("parseTimeoutMs requires poolSize");
    }
    if (userConfig.poolSize !== undefined) {
      this.pool = new WorkerPool(this.engineConfig, userConfig.poolSize, userConfig.parseTimeoutMs);
    }
  }

  /** Carries out one request in a program of its own. */
  private async request(request: EngineRequest, data?: Uint8Array): Promise<Answer> {
    const engine = new Engine(this.engineConfig);
    try {
      await engine.ready();
      return await engine.request(request, data);
    } finally {
      engine.kill();
    }
  }

  async parse(input: LiteParseInput): Promise<ParseResult> {
    const [request, data] = forInput("parse", input);
    request.text_items_apart = true;
    const source = typeof input === "string" ? input : `<${input.byteLength} bytes>`;
    const { result, files } = await (this.pool?.request(request, data, source) ??
      this.request(request, data));
    return toParseResult(result, files, this.onNoPlaces);
  }

  /**
   * Resolves once every pool worker is initialized. No-op without `poolSize`.
   *
   * Optional: the first parse on each worker waits for its init anyway.
   */
  async warmUp(): Promise<void> {
    await this.pool?.warmUp();
  }

  /**
   * Shut down pool workers, if pool mode is enabled. Idempotent.
   *
   * Without `poolSize` this is a no-op. An idle pool never keeps the event
   * loop alive and workers exit when the parent does, so forgetting to call
   * this leaks nothing past process exit.
   */
  close(): void {
    this.pool?.close();
  }

  /**
   * Parse a document in bounded-memory page batches of `batchSize` pages.
   *
   * Each yielded result is independent and becomes collectible once the caller
   * advances the iterator, so a consumer that does not retain batches never
   * holds more than one batch of pages in memory. A non-PDF source is
   * converted once when the iterator starts, not once per batch; the
   * program that holds it ends when iteration does, also after an early `break`
   * or `throw`.
   *
   * Cross-page passes see only the pages in their own batch, so repeated
   * header/footer removal and image deduplication are batch-local and the
   * output can differ from `parse()`. Prefer `parse()` unless the size of the
   * materialized result is the problem.
   *
   * As with any async generator, work starts on the first `next()` call, so
   * errors (an unreadable file, or a parser configured with `targetPages` —
   * ambiguous with generated batch ranges) surface on the first iteration
   * rather than when `parseBatches()` itself is called.
   */
  async *parseBatches(
    input: LiteParseInput,
    options: ParseBatchOptions = {},
  ): AsyncGenerator<ParseBatch> {
    const [request, data] = forInput("open", input);
    const engine = new Engine(this.engineConfig);
    try {
      await engine.ready();
      const opened = await engine.request({ ...request, batch_size: options.batchSize }, data);
      const totalPages: number = opened.result.total_pages;
      for (;;) {
        const { result: batch, files } = await engine.request({ op: "next", text_items_apart: true });
        if (batch === null) return;
        yield {
          startPage: batch.start_page,
          endPage: batch.end_page,
          totalPages,
          result: toParseResult(batch.result, files, this.onNoPlaces),
        };
      }
    } finally {
      engine.kill();
    }
  }

  /**
   * Parse from pre-extracted pages: lays them out and writes the output, without
   * a document and without OCR. Synchronous, so it holds up the event loop
   * while it works.
   */
  parsePages(pages: PageInput[]): ParseResult {
    const { result, files } = requestSync(this.engineConfig, {
      op: "parse_pages",
      text_items_apart: true,
      pages: fromPages(pages),
    });
    return toParseResult(result, files);
  }

  /**
   * Determine per-page complexity without running a full parse. Returns one
   * entry per page with signals and a `needsOcr` verdict — a cheap pre-OCR
   * check to decide whether a document needs advanced parsing.
   */
  async isComplex(input: LiteParseInput): Promise<PageComplexityStats[]> {
    const { result } = await this.request(...forInput("is_complex", input));
    return result.map(toComplexity);
  }

  /** Render pages, counted from 1, as PNG pictures. Without `pageNumbers`, all of them. */
  async screenshot(input: LiteParseInput, pageNumbers?: number[]): Promise<ScreenshotResult[]> {
    const [request, data] = forInput("screenshot", input);
    const { result, files } = await this.request({ ...request, page_numbers: pageNumbers }, data);
    return toScreenshots(result, files);
  }

  getConfig(): LiteParseConfig {
    return structuredClone(this.config);
  }
}

/** `LiteParse` is the name in LiteParse's package, for code that comes from there. */
export { BloodParse as LiteParse };
export default BloodParse;
