// The types of @llamaindex/liteparse-wasm, but for what README.md lists as different.
// Boxes are in points from the top left corner of the page, unless something else is said.

export interface OcrEngine {
  /** Reads the text in `imageData`, a PNG file of `width` x `height` pixels. Boxes are in its pixels. */
  recognize(imageData: Uint8Array, width: number, height: number, language: string): Promise<OcrResult[]>;
}

export interface OcrResult {
  text: string;
  /** Left, top, right, bottom. */
  bbox: [number, number, number, number];
  /** From 0 to 1. */
  confidence: number;
  /** The corners, for text that may be turned: top left, top right, bottom right and bottom left as it reads. */
  polygon?: [[number, number], [number, number], [number, number], [number, number]] | undefined;
}

export interface LiteParseConfig {
  /** What `recognize` gets as its last argument. Default "eng". */
  ocrLanguage?: string | undefined;
  /** Read pages without usable text with `ocrEngine`. Default false. */
  ocrEnabled?: boolean | undefined;
  /** Has no effect here, like the other settings for engines outside the browser. */
  ocrServerUrl?: string | undefined;
  /** Has no effect here. */
  ocrServerHeaders?: Map<string, string> | Record<string, string> | undefined;
  /** Has no effect here. */
  tessdataPath?: string | undefined;
  /** Default 1000. */
  maxPages?: number | undefined;
  /** Such as "1-5,10,15-20". */
  targetPages?: string | undefined;
  /** Report a page that fails in `pageErrors` and go on. Default false. */
  continueOnPageError?: boolean | undefined;
  /** Give a PNG file of each page in `screenshots`. Default false. */
  extractScreenshots?: boolean | undefined;
  /** Look for rectangles and lines of one colour in the screenshots. Default false. */
  detectScreenshotRects?: boolean | undefined;
  /** The resolution of screenshots and of pictures for OCR. Default 150. */
  dpi?: number | undefined;
  /** What `text` is. Default "json", which gives plain text as "text" does. */
  outputFormat?: "json" | "text" | "markdown" | "md" | undefined;
  /** What Markdown has for images. "embed" also gives their bytes in `images`. Default "placeholder". */
  imageMode?: "off" | "none" | "placeholder" | "embed" | undefined;
  extractImages?: boolean | undefined;
  /** Write links in Markdown. Default true. */
  extractLinks?: boolean | undefined;
  /** Keep running headers and footers in Markdown. Default false. */
  keepHeadersFooters?: boolean | undefined;
  /** Keep words that a clip hides. Default false. */
  keepClippedText?: boolean | undefined;
  /** Find tables as before 0.3.0, with the steps of LiteParse. A later version will drop this. Default false. */
  oldTables?: boolean | undefined;
  /** Cut text into paragraphs, titles and lists in bloodparse's own way, in place of LiteParse's. Being tried. Default false. */
  newParagraphs?: boolean | undefined;
  /** Turn typographic quotes and dashes into ASCII. Default true. */
  normalizePunctuation?: boolean | undefined;
  extractAnnotations?: boolean | undefined;
  extractFormFields?: boolean | undefined;
  extractStructureTree?: boolean | undefined;
  extractXfaPackets?: boolean | undefined;
  extractDocumentMetadata?: boolean | undefined;
  extractContentBounds?: boolean | undefined;
  /** Fail when OCR failed for every page that needed it and one of them has hardly any other text. Default true. */
  ocrFailureFatal?: boolean | undefined;
  /** Has no effect here. */
  ocrHedgeDelaysMs?: number[] | undefined;
  preserveVerySmallText?: boolean | undefined;
  password?: string | undefined;
  quiet?: boolean | undefined;
  /** The most calls of `ocrEngine.recognize` at once. Default 1. */
  numWorkers?: number | undefined;
  /** Give each text item the boxes of its words. Default false. */
  emitWordBoxes?: boolean | undefined;
  cropBox?: CropBox | undefined;
  /** Drop text that is turned more than 2 degrees from a right angle. Default false. */
  skipDiagonalText?: boolean | undefined;
  pageOrientationCorrections?: PageOrientationCorrection[] | undefined;
  /** Give each page the signals that `isComplex` gives. Default false. */
  includeComplexity?: boolean | undefined;
  extractVectorGraphics?: boolean | undefined;
  /** Give text items the details of their font, colours and character codes. Default false. */
  extractTextMetadata?: boolean | undefined;
  /** Draw form fields into the pictures as filled in, which runs the document's actions. Default false. */
  renderFormFields?: boolean | undefined;
  /** List each page's blocks: headings, paragraphs, tables and so on, with their boxes. Default false. */
  extractBlocks?: boolean | undefined;
  /**
   * What reads the text of PDFs. `auto` uses bloodparse's own reader for the pages that it understands in
   * full, and PDFium for the others and for pictures of pages. `blood` fails on what needs PDFium, but for the pictures that
   * OCR reads. The result is meant to be the same with each. Default `auto`.
   */
  pdfReader?: "auto" | "pdfium" | "blood" | undefined;
}

/** The share of the page to cut from each side, 0 to 1. */
export interface CropBox {
  top?: number;
  right?: number;
  bottom?: number;
  left?: number;
}

/** How far the content of a page is turned, so that it can be turned back. */
export interface PageOrientationCorrection {
  /** Counted from 1. */
  page?: number;
  /** Clockwise degrees: 0, 90, 180 or 270. */
  angle?: number;
}

export interface LiteParseInit extends LiteParseConfig {
  ocrEngine?: OcrEngine | undefined;
  /**
   * Gets each page as soon as OCR read it, in any order, before the whole document is laid out: it has no Markdown and
   * no complexity. What it returns is ignored, and an error it throws makes `parse` fail. Not for batches.
   */
  onOcrPage?: ((page: ParsedPage) => void) | undefined;
}

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}
export type VectorRect = Rect;
export type AnnotationRect = Rect;
export type ImageRect = Rect;

export interface WordBox extends Rect {
  text: string;
  confidence?: number;
}

export interface TextItem extends Rect {
  text: string;
  fontName?: string;
  fontSize?: number;
  /** From 0 to 1, for text from OCR. */
  confidence?: number;
  /** Degrees, counter-clockwise. */
  rotation: number;
  /** This and the next ones come with `extractTextMetadata`. */
  fontHeight?: number;
  fontAscent?: number;
  fontDescent?: number;
  fontWeight?: number;
  textWidth?: number;
  fontIsBuggy?: boolean;
  mcid?: number;
  /** ARGB, such as "ff000000". */
  fillColor?: string;
  strokeColor?: string;
  charCodes?: number[];
  trailingSpaceGenerated?: boolean;
  words?: WordBox[];
}

export interface ParsedPage {
  /** Counted from 1. */
  pageNum: number;
  /** The document's own label for the page, such as "iv". */
  pageLabel?: string;
  width: number;
  height: number;
  contentBounds?: Rect;
  text: string;
  markdown: string;
  textItems: TextItem[];
  complexity?: PageComplexityStats;
  vectorGraphics?: VectorGraphics;
  annotations?: DocumentAnnotation[];
  formFields?: FormField[];
  structureTree?: StructureTree;
  /** In the order of the page's Markdown. */
  blocks?: LayoutBlock[];
}

export interface LayoutCell {
  text: string;
  /** Left out for a cell that only fills up a short row, or was cut from a merged one at a guess. */
  bbox?: Rect;
  /**
   * How many columns and rows it spans, when more than one. A cell of a `merged_table` that another one spans over is
   * left out of its row. In a `table` it stays, empty and without a box.
   */
  colspan?: number;
  rowspan?: number;
  /** The places in the page's `textItems` of those it was read from, in reading order. */
  textItemIndices: number[];
}

/** A block of the page. The fields that its kind doesn't have are left out. */
export interface LayoutBlock {
  kind: "heading" | "paragraph" | "list_item" | "code" | "table" | "merged_table" | "grid_fallback" | "rule" | "figure";
  /** Of a heading, paragraph or list item. */
  text?: string;
  /** The level of a heading, 1 to 6, or how deep a list item is nested. */
  level?: number;
  /** All text of a paragraph or list item is so. Left out when false. */
  bold?: boolean;
  italic?: boolean;
  /** Of a list item. The marker is as the page shows it. */
  ordered?: boolean;
  marker?: string;
  /** Of `code` and `grid_fallback`, as they are on the page. */
  lines?: string[];
  /** A guess, for `code`. */
  lang?: string;
  /** The first row of a `table`, when it has headings. */
  header?: LayoutCell[];
  /** The other rows of a `table`, or all of a `merged_table`, of which the first `headerRows` have headings. */
  rows?: LayoutCell[][];
  headerRows?: number;
  /** Of a figure. Markdown names it `img_{id}.{format}`. */
  id?: string;
  format?: string;
  bbox?: Rect;
  /** The places in the page's `textItems` of all it was read from, sorted. */
  textItemIndices: number[];
}

export interface VectorGraphics {
  shapes: VectorShape[];
  lines: VectorLine[];
  figures: Rect[];
}

export interface VectorShape {
  bbox: Rect;
  stroke: boolean;
  strokeColor: string | undefined;
  fill: boolean;
  fillColor: string | undefined;
  hasCurve: boolean;
}

export interface VectorLine {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  stroke: boolean;
  strokeWidth: number | undefined;
  strokeColor: string | undefined;
  fill: boolean;
  fillColor: string | undefined;
}

export interface DocumentAnnotation {
  subtype: string;
  contents?: string;
  created?: string;
  modified?: string;
  title?: string;
  rect?: Rect;
  quadpointRects: Rect[];
  uri?: string;
}

export interface FormField {
  id: string;
  type: string;
  page: number;
  annotationIndex: number;
  widgetIndex: number;
  objectNumber: number | undefined;
  name: string | undefined;
  alternateName: string | undefined;
  value: string | undefined;
  exportValue: string | undefined;
  fieldFlags: number;
  controlCount: number | undefined;
  controlIndex: number | undefined;
  checked: boolean | undefined;
  rect: Rect | undefined;
  options: string[];
  selectedOptions: string[];
}

export interface StructureTree {
  roots: StructureTreeElement[];
}

export type StructureAttributeValue = boolean | number | string;

export interface StructureTreeElement {
  type: string;
  id?: string;
  actualText?: string;
  altText?: string;
  title?: string;
  attributes: Map<string, StructureAttributeValue>;
  markedContentIds: number[];
  children: StructureTreeElement[];
  annotations: DocumentAnnotation[];
}

export interface PageComplexityStats {
  pageNumber: number;
  textLength: number;
  textCoverage: number;
  hasSubstantialImages: boolean;
  /** The images that count here and in the next two: neither tiny nor as large as the page. */
  imageBlockCount: number;
  imageCoverage: number;
  largestImageCoverage: number;
  /** An image covers the page, as in a scan. */
  fullPageImage: boolean;
  uncoveredVectorArea: number | undefined;
  isGarbled: boolean;
  pageArea: number;
  needsOcr: boolean;
  /** Such as "scanned", "no-text", "sparse-text", "embedded-images", "garbled", "vector-text" or "annotation-text". */
  reasons: string[];
  layout: LayoutComplexityStats | undefined;
}

export interface LayoutComplexityStats {
  columnCount: number;
  ruledTableCount: number;
  ruledTableCoverage: number;
  textTableRunCount: number;
  figureCount: number;
  figureCoverage: number;
  isComplex: boolean;
  reasons: string[];
}

export interface ParseResult {
  /** The pages of the document, also those that were left out. */
  totalPages: number;
  /** `false` for a Word, Excel or PowerPoint file: its pages have text, but no `textItems`. Left out for all others. */
  hasPlaces?: false;
  pages: ParsedPage[];
  /** The document as text, or as Markdown if that is the output format. */
  text: string;
  images: ExtractedImage[];
  screenshots: ScreenshotResult[];
  imageErrorCount: number;
  pageErrors: PageError[];
  /** What may be missing, as the PDF is damaged or longer than `maxPages`. */
  warnings: ParseWarning[];
  formType?: number;
  creator?: string;
  producer?: string;
  docMeta?: DocumentMetadata;
  xfaPackets?: XfaPacket[];
}

export interface PageError {
  pageNum: number;
  message: string;
}

export interface ParseWarning {
  /** Missing where it is about the whole document. */
  pageNum?: number;
  message: string;
}

export interface ExtractedImage {
  id: string;
  name: string;
  path: string | undefined;
  page: number;
  bbox: Rect;
  width: number;
  height: number;
  rotation: number;
  format: string;
  duplicateOf: string | undefined;
  /** The file. */
  bytes: Uint8Array;
}

export interface ScreenshotResult {
  pageNum: number;
  width: number;
  height: number;
  /** A PNG file. */
  imageBytes: Uint8Array;
  /** The page has only one colour, as an empty one does. */
  isSolidFill: boolean;
  /** With `detectScreenshotRects`. */
  rects: ScreenshotRect[];
}

export interface ScreenshotRect extends Rect {
  /** ARGB, such as "ff1a2b3c". */
  color: string;
  isLine: boolean;
}

export interface DocumentMetadata {
  creationDate?: string;
  modDate?: string;
  fileVersion?: number;
  isEncrypted?: boolean;
  securityHandlerRevision?: number;
  permissions?: number;
  eofSectionCount?: number;
  startxrefCount?: number;
  trailerIdPairDiffers?: boolean;
  rawFileSize?: number;
  xmp?: string;
  /** The XMP was longer than 64 KiB. */
  xmpTruncated?: boolean;
  signatureCount?: number;
  signatureByteRangeReachesEof?: boolean;
}

export interface XfaPacket {
  index: number;
  name?: string;
  contentLength: number;
  content?: string;
}

export interface ParseBatch {
  /** Counted from 1, both included. */
  startPage: number;
  endPage: number;
  result: ParseResult;
}

export class BloodParse {
  constructor(init?: LiteParseInit | null);
  /** The options in effect, with the defaults filled in. */
  readonly config: LiteParseConfig;
  /** Reads a PDF, or a picture (PNG, JPEG, GIF, BMP, TIFF or WebP) as a document of one page. */
  parse(data: Uint8Array): Promise<ParseResult>;
  /** Says which pages need OCR and why, and which have a difficult layout. */
  isComplex(data: Uint8Array): Promise<PageComplexityStats[]>;
  /** Opens a PDF to read `batchSize` pages at a time (25 by default), which takes less memory. */
  openBatchSession(data: Uint8Array, batchSize?: number | null): Promise<ParseSession>;
  /** There is nothing to free; it is here for code written for LiteParse. */
  free(): void;
}

/** The name in LiteParse's package, for code that comes from there. */
export { BloodParse as LiteParse };

export class ParseSession {
  private constructor();
  readonly totalPages: number;
  /** The next pages, or `undefined` after the last ones. After an error, the same pages are tried again. */
  nextBatch(): Promise<ParseBatch | undefined>;
  /** Lets go of the document. */
  free(): void;
}

export interface SearchTextItem extends Rect {
  text: string;
  fontName?: string | undefined;
  fontSize?: number | undefined;
  confidence?: number | undefined;
}

export interface SearchOptions {
  phrase?: string;
  caseSensitive?: boolean;
}

/** Finds a phrase in text items, also where it runs over several. Each match is one item with the box around them. */
export function searchItems(items: SearchTextItem[], options: SearchOptions): TextItem[];

/** Where the module is, its bytes, or the module itself. */
export type ModuleSource = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

/** Loads the module, by default `bloodparse.wasm` next to this file. Await it before anything else. */
export default function init(
  source?: { module_or_path: ModuleSource | Promise<ModuleSource> } | ModuleSource | Promise<ModuleSource>,
): Promise<WebAssembly.Module>;

/** Loads the module without waiting. A browser allows this only in a worker. */
export function initSync(module: { module: BufferSource | WebAssembly.Module } | BufferSource | WebAssembly.Module): WebAssembly.Module;
