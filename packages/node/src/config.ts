// The options as the program takes them, and as `getConfig` shows them. The checks are those of LiteParse
// crates/liteparse-napi/src/types.rs. Nothing here needs Node.

import type { LiteParseConfig } from "./types.js";

/** The program's configuration (config.blood). What is missing has its default. */
export type EngineConfig = Record<string, unknown>;

const U32 = 2 ** 32 - 1;

function fail(what: string, value: unknown): never {
  throw new TypeError(`expected ${what}, not ${value === null ? "null" : typeof value}`);
}

const bool = (v: unknown) => (typeof v === "boolean" ? v : fail("a boolean", v));
const str = (v: unknown) => (typeof v === "string" ? v : fail("a string", v));
function num(v: unknown): number {
  if (typeof v !== "number") fail("a number", v);
  // JSON has no others
  if (!Number.isFinite(Math.fround(v))) throw new RangeError(`${v} is not a finite number`);
  return Math.fround(v);
}
const object = (v: unknown) =>
  typeof v === "object" && v !== null ? (v as Record<string, unknown>) : fail("an object", v);
const list = (v: unknown) => (Array.isArray(v) ? (v as unknown[]) : fail("an array", v));

function count(v: unknown): number {
  if (typeof v !== "number") fail("a number", v);
  if (!Number.isInteger(v) || v < 0 || v > U32) {
    throw new RangeError(`${v} is not a whole number from 0 to ${U32}`);
  }
  return v;
}

function fields(v: unknown): Record<string, string> {
  return Object.fromEntries(
    Object.entries(object(v)).flatMap(([name, value]) =>
      value === undefined ? [] : [[name, str(value)]],
    ),
  );
}

function outputFormat(v: unknown): string {
  if (v === "md") return "markdown";
  if (v === "json" || v === "text" || v === "markdown") return v;
  throw new Error(`invalid outputFormat: ${v} (expected 'json', 'text', or 'markdown')`);
}

function ocrBackend(v: unknown): string {
  const name = str(v).toLowerCase();
  if (name === "tesseract") return name;
  if (name === "ocria-nano" || name === "ocria_nano") return "ocria-nano";
  throw new Error(`unknown OCR backend "${name}" (expected tesseract or ocria-nano)`);
}

function imageMode(v: unknown): string {
  if (v === "off" || v === "none") return "off";
  return v === "embed" ? "embed" : "placeholder";
}

function ocrData(v: unknown): string {
  if (v === "best" || v === "fast") return v;
  throw new Error(`invalid ocrData: ${v} (expected 'best' or 'fast')`);
}

function officeReader(v: unknown): string {
  if (v === "auto" || v === "direct" || v === "libreoffice") return v;
  throw new Error(`invalid officeReader: ${v} (expected 'auto', 'direct', or 'libreoffice')`);
}

function pdfReader(v: unknown): string {
  if (v === "pdfium" || v === "auto" || v === "blood") return v;
  throw new Error(`invalid pdfReader: ${v} (expected 'pdfium', 'auto', or 'blood')`);
}

function pageRequestFields(v: unknown): Record<string, Record<string, string>> {
  const out: Record<string, Record<string, string>> = {};
  for (const [page, value] of Object.entries(object(v))) {
    if (!/^\+?\d+$/.test(page) || Number(page) > U32) {
      throw new Error(`invalid ocrPageRequestFields key: ${page} (expected a page number)`);
    }
    out[String(Number(page))] = fields(value);
  }
  return out;
}

function cropBox(v: unknown): unknown {
  const { top, right, bottom, left } = object(v);
  return { top: num(top), right: num(right), bottom: num(bottom), left: num(left) };
}

function corrections(v: unknown): unknown {
  return list(v).map((entry) => {
    const { page, angle } = object(entry);
    return { page: count(page), angle: Math.min(count(angle), 65535) };
  });
}

type Check = (v: unknown) => unknown;

/** Every option: its default and its check. */
const OPTIONS: { [K in keyof Required<LiteParseConfig>]: [unknown, Check] } = {
  ocrLanguage: ["auto", str],
  ocrEnabled: [true, bool],
  ocrServerUrl: [undefined, str],
  ocrServerHeaders: [undefined, fields],
  ocrRequestFields: [{}, fields],
  ocrPageRequestFields: [{}, pageRequestFields],
  tessdataPath: [undefined, str],
  ocrData: ["best", ocrData],
  ocrCache: [undefined, str],
  ocrBackend: [undefined, ocrBackend],
  maxPages: [1000, count],
  targetPages: [undefined, str],
  extractScreenshots: [false, bool],
  continueOnPageError: [false, bool],
  dpi: [undefined, num],
  outputFormat: ["json", outputFormat],
  imageMode: ["placeholder", imageMode],
  extractImages: [false, bool],
  imageOutputDir: [undefined, str],
  extractLinks: [true, bool],
  keepHeadersFooters: [false, bool],
  tableModel: [undefined, str],
  keepClippedText: [false, bool],
  normalizePunctuation: [true, bool],
  extractAnnotations: [false, bool],
  extractFormFields: [false, bool],
  extractStructureTree: [false, bool],
  extractBlocks: [false, bool],
  extractXfaPackets: [false, bool],
  extractDocumentMetadata: [false, bool],
  extractContentBounds: [false, bool],
  detectScreenshotRects: [false, bool],
  renderFormFields: [false, bool],
  preserveVerySmallText: [false, bool],
  password: [undefined, str],
  quiet: [false, bool],
  numWorkers: [undefined, count],
  ocrFailureFatal: [true, bool],
  ocrDespeckleScans: [true, bool],
  ocrHedgeDelaysMs: [[], (v) => list(v).map(count)],
  emitWordBoxes: [false, bool],
  extractTextMetadata: [false, bool],
  cropBox: [undefined, cropBox],
  skipDiagonalText: [false, bool],
  pageOrientationCorrections: [[], corrections],
  includeComplexity: [false, bool],
  extractVectorGraphics: [false, bool],
  svgLinkedPictures: [false, bool],
  officeReader: ["auto", officeReader],
  includeHiddenCells: [false, bool],
  pdfReader: ["auto", pdfReader],
  oldTables: [false, bool],
  oldParagraphs: [false, bool],
};

/** `cropBox` as `crop_box`. */
function snakeCase(name: string): string {
  return name.replace(/[A-Z]/g, (letter) => `_${letter.toLowerCase()}`);
}

/** Checks the options, and gives them in full, as `getConfig` shows them. `cores` is the machine's number of them,
 * and `backend` the OCR engine unless the options name one. */
export function resolveConfig(
  options: Partial<LiteParseConfig>,
  cores: number,
  backend: "tesseract" | "ocria-nano",
): LiteParseConfig {
  const config: Record<string, unknown> = {};
  for (const [name, [fallback, check]] of Object.entries(OPTIONS)) {
    const value = options[name as keyof LiteParseConfig];
    if (value === undefined || value === null) {
      config[name] = structuredClone(fallback);
      continue;
    }
    try {
      config[name] = check(value);
    } catch (e) {
      if (e instanceof TypeError || e instanceof RangeError) e.message = `${name}: ${e.message}`;
      throw e;
    }
  }
  const headers = config.ocrServerHeaders;
  if (headers !== undefined && Object.keys(headers as object).length === 0) {
    config.ocrServerHeaders = undefined;
  }
  config.numWorkers ??= Math.max(cores - 1, 1);
  config.ocrBackend ??= backend;
  const nano = config.ocrBackend === "ocria-nano" && config.ocrServerUrl === undefined;
  config.dpi ??= nano ? 250 : 150;
  return config as unknown as LiteParseConfig;
}

/** A configuration in the program's own form. */
export function engineConfig(config: LiteParseConfig): EngineConfig {
  const out: EngineConfig = {};
  for (const [name, value] of Object.entries(config)) {
    if (value !== undefined) out[snakeCase(name)] = value;
  }
  out.ocr_server_headers = Object.entries(config.ocrServerHeaders ?? {}).map(
    ([name, value]) => ({ name, value }),
  );
  return out;
}

