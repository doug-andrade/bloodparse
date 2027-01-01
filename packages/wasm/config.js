// The options, as LiteParse's package names and checks them, and as the module reads them.

const f32 = (v) => {
  if (typeof v !== "number") refuse(v, "f32");
  return Math.fround(v);
};
const bool = (v) => (typeof v === "boolean" ? v : refuse(v, "a boolean"));
const string = (v) => (typeof v === "string" ? v : refuse(v, "a string"));
const integer = (name, most) => (v) => {
  if (!Number.isInteger(v) || v < 0) refuse(v, name);
  if (v > most) throw new Error(`invalid config: Error: invalid value: integer \`${v}\`, expected ${name}`);
  return v;
};
const usize = integer("usize", 2 ** 32 - 1);
const u32 = integer("u32", 2 ** 32 - 1);
const u16 = integer("u16", 2 ** 16 - 1);
const u64 = integer("u64", Number.MAX_SAFE_INTEGER);

/** Fails as LiteParse does for a value of the wrong type. */
function refuse(v, expected) {
  let found = "a value of another type";
  if (typeof v === "string") found = `string ${JSON.stringify(v)}`;
  else if (typeof v === "boolean") found = `boolean \`${v}\``;
  else if (typeof v === "number") found = `floating point \`${Number.isInteger(v) ? v.toFixed(1) : v}\``;
  else if (Array.isArray(v)) found = "sequence";
  throw new Error(`invalid config: Error: invalid type: ${found}, expected ${expected}`);
}

function list(item, expected = "a sequence") {
  return (v) => (typeof v === "object" && v !== null && Symbol.iterator in v ? Array.from(v, item) : refuse(v, expected));
}

/** An object whose missing fields are 0. */
function numbersIn(name, fields) {
  return (v) => {
    if (typeof v !== "object" || v === null) refuse(v, `struct ${name}`);
    return Object.fromEntries(Object.entries(fields).map(([key, read]) => [key, v[key] === undefined ? 0 : read(v[key])]));
  };
}

/** Only the program finds the language of a page by itself, which it calls "auto". An engine in JavaScript gets English. */
function language(v) {
  const name = string(v);
  return name.trim().toLowerCase() === "auto" ? "eng" : name;
}

const FORMATS = { json: "json", text: "text", markdown: "markdown", md: "markdown" };

function outputFormat(v) {
  const name = string(v);
  if (Object.hasOwn(FORMATS, name)) return FORMATS[name];
  throw new Error(`invalid outputFormat: ${name} (expected 'json', 'text', or 'markdown')`);
}

function imageMode(v) {
  const name = string(v);
  if (name === "off" || name === "none") return "off";
  return name === "embed" ? "embed" : "placeholder";
}

function pdfReader(v) {
  const name = string(v);
  if (name === "pdfium" || name === "auto" || name === "blood") return name;
  throw new Error(`invalid pdfReader: ${name} (expected 'pdfium', 'auto', or 'blood')`);
}

function headers(v) {
  if (typeof v !== "object" || v === null) refuse(v, "a map");
  const entries = v instanceof Map ? [...v] : Object.entries(v);
  return entries.map(([name, value]) => ({ name: string(name), value: string(value) }));
}

/** Each option: how it is read, and its default. */
const OPTIONS = {
  ocrLanguage: [language, "eng"],
  ocrEnabled: [bool, false],
  ocrServerUrl: [string],
  ocrServerHeaders: [headers, []],
  tessdataPath: [string],
  maxPages: [usize, 1000],
  targetPages: [string],
  continueOnPageError: [bool, false],
  extractScreenshots: [bool, false],
  detectScreenshotRects: [bool, false],
  dpi: [f32, 150],
  outputFormat: [outputFormat, "json"],
  imageMode: [imageMode, "placeholder"],
  extractImages: [bool, false],
  extractLinks: [bool, true],
  keepHeadersFooters: [bool, false],
  keepClippedText: [bool, false],
  oldTables: [bool, false],
  oldParagraphs: [bool, false],
  normalizePunctuation: [bool, true],
  extractAnnotations: [bool, false],
  extractFormFields: [bool, false],
  extractStructureTree: [bool, false],
  extractXfaPackets: [bool, false],
  extractDocumentMetadata: [bool, false],
  extractContentBounds: [bool, false],
  ocrFailureFatal: [bool, true],
  ocrHedgeDelaysMs: [list(u64), []],
  preserveVerySmallText: [bool, false],
  password: [string],
  quiet: [bool, false],
  // zero counts as one
  numWorkers: [(v) => Math.max(usize(v), 1), 1],
  emitWordBoxes: [bool, false],
  cropBox: [numbersIn("CropBox", { top: f32, right: f32, bottom: f32, left: f32 })],
  skipDiagonalText: [bool, false],
  pageOrientationCorrections: [list(numbersIn("PageOrientationCorrection", { page: u32, angle: u16 })), []],
  includeComplexity: [bool, false],
  extractVectorGraphics: [bool, false],
  extractTextMetadata: [bool, false],
  renderFormFields: [bool, false],
  extractBlocks: [bool, false],
  pdfReader: [pdfReader, "auto"],
};

const snake = (name) => name.replace(/[A-Z]/g, (c) => `_${c.toLowerCase()}`);

/** The configuration for the module, from the caller's options. An option it doesn't know is passed over. */
export function readConfig(init) {
  if (init != null && typeof init !== "object") refuse(init, "struct LiteParseConfig");
  const config = {};
  for (const [name, [read, missing]] of Object.entries(OPTIONS)) {
    const value = init?.[name];
    const read_value = value == null ? missing : read(value);
    if (read_value !== undefined) config[snake(name)] = read_value;
  }
  return config;
}

/** The options that `config` came from, all of them. */
export function showConfig(config) {
  const out = {};
  for (const name of Object.keys(OPTIONS)) out[name] = structuredClone(config[snake(name)]);
  const pairs = config.ocr_server_headers.map((h) => [h.name, h.value]);
  out.ocrServerHeaders = pairs.length === 0 ? undefined : new Map(pairs);
  return out;
}
