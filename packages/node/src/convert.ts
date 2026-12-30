// Turns the program's JSON (library_json.blood) into the types of this package, and pages of the caller into the
// program's. Follows LiteParse packages/node/src/lib.ts and crates/liteparse-napi/src/types.rs. Nothing here needs Node.

import type {
  DocumentAnnotation,
  ExtractedImage,
  FormField,
  Graphic,
  LayoutBlock,
  PageComplexityStats,
  PageInput,
  ParsedPage,
  ParseResult,
  ScreenshotResult,
  StructureTreeElement,
  TextItem,
  VectorGraphics,
} from "./types.js";

type Json = Record<string, any>;

/** Whole numbers that can be too large for a 32-bit fraction to hold exactly. */
const WHOLE = new Set([
  "total_pages", "page_num", "page_number", "page", "page_index", "text_length", "char_codes", "mcid",
  "marked_content_ids", "field_flags", "object_number", "annotation_index", "widget_index", "control_count",
  "control_index", "index", "content_length", "permissions", "raw_file_size", "eof_section_count", "startxref_count",
  "signature_count", "security_handler_revision", "file_version", "form_type", "image_error_count", "size",
  "font_weight", "text_item_indices",
]);

const camelNames = new Map<string, string>();

/** `font_name` as `fontName`. */
function camelCase(name: string): string {
  let camel = camelNames.get(name);
  if (camel === undefined) {
    camel = name.replace(/_([a-z])/g, (_, letter: string) => letter.toUpperCase());
    camelNames.set(name, camel);
  }
  return camel;
}

/**
 * The same data with camelCase names. The program counts in 32-bit numbers and writes the shortest text that stands for
 * each; LiteParse gives the numbers themselves, so they are rounded back. What is null is left out.
 */
function camel(value: unknown, name = ""): any {
  if (typeof value === "number") return WHOLE.has(name) ? value : Math.fround(value);
  if (typeof value !== "object" || value === null) return value;
  if (Array.isArray(value)) return value.map((entry) => camel(entry, name));
  const out: Json = {};
  // the names of attributes come from the document
  const keep = name === "attributes";
  for (const key in value) {
    const entry = (value as Json)[key];
    if (entry !== null) out[keep ? key : camelCase(key)] = camel(entry, keep ? "" : key);
  }
  return out;
}

function toTextItem(item: Json): TextItem {
  const out = camel(item);
  out.words ??= [];
  return out;
}

function toAnnotation(annotation: Json): DocumentAnnotation {
  return { quadpointRects: [], ...camel(annotation) };
}

function toFormField(field: Json): FormField {
  return { options: [], selectedOptions: [], ...camel(field) };
}

function toStructureElement(element: Json): StructureTreeElement {
  const { children, annotations, ...rest } = element;
  return {
    attributes: {},
    ...camel(rest),
    children: children.map(toStructureElement),
    annotations: annotations.map(toAnnotation),
  };
}

function toVectorGraphics(graphics: Json): VectorGraphics {
  return { figures: [], ...camel(graphics) };
}

function toBlock(block: Json): LayoutBlock {
  return { bold: false, italic: false, ...camel(block) };
}

export function toComplexity(stats: Json): PageComplexityStats {
  return camel(stats);
}

/**
 * Gives `page` its `textItems`, which are read when somebody asks for them: as JSON they take less memory, and most
 * callers only want the text. Then, or when they are replaced, it is an ordinary property.
 */
function addTextItems(page: Json, json: Buffer): void {
  let unread: Buffer | undefined = json;
  let items: TextItem[] = [];
  const become = (target: object, value: unknown) =>
    Reflect.defineProperty(target, "textItems", { value, writable: true, enumerable: true, configurable: true });
  const read = () => {
    if (unread !== undefined) {
      items = JSON.parse(unread.toString()).map(toTextItem);
      unread = undefined;
      become(page, items); // not if the page is frozen
      Reflect.deleteProperty(page, INSPECT);
    }
    return items;
  };
  Object.defineProperty(page, "textItems", {
    get: read,
    set(value: unknown) {
      if (!become(this, value)) throw new TypeError("Cannot assign to read only property 'textItems' of object");
    },
    enumerable: true,
    configurable: true,
  });
  // console.log would show that they are still to be read
  Object.defineProperty(page, INSPECT, {
    value: () => {
      read();
      return page;
    },
    configurable: true,
  });
}

const INSPECT = Symbol.for("nodejs.util.inspect.custom");

function toPage(page: Json, files: Files): ParsedPage {
  const { text_items_size, vector_graphics, annotations, form_fields, structure_tree, blocks, ...rest } = page;
  const out = camel(rest);
  addTextItems(out, files.take(text_items_size));
  if (vector_graphics) out.vectorGraphics = toVectorGraphics(vector_graphics);
  if (annotations) out.annotations = annotations.map(toAnnotation);
  if (form_fields) out.formFields = form_fields.map(toFormField);
  if (structure_tree) out.structureTree = { roots: structure_tree.roots.map(toStructureElement) };
  if (blocks) out.blocks = blocks.map(toBlock);
  return out;
}

/** The pictures and text items of an answer, which follow each other without a gap. Each gets memory of its own. */
class Files {
  private start = 0;
  constructor(private readonly data: Buffer) {}

  take(size: number): Buffer {
    const file = Buffer.from(this.data.subarray(this.start, this.start + size));
    this.start += size;
    return file;
  }
}

function toImages(images: Json[], files: Files): ExtractedImage[] {
  const byId = new Map<string, Buffer>();
  return images.map(({ size, ...rest }) => {
    // the bytes of a duplicate are only sent once
    const bytes = byId.get(rest.duplicate_of) ?? files.take(size);
    byId.set(rest.id, bytes);
    return { ...camel(rest), bytes };
  });
}

function toScreenshot(shot: Json, files: Files): ScreenshotResult {
  const { size, ...rest } = shot;
  return { ...camel(rest), imageBuffer: files.take(size) };
}

export function toScreenshots(shots: Json[], data: Buffer): ScreenshotResult[] {
  const files = new Files(data);
  return shots.map((shot) => toScreenshot(shot, files));
}

/** Has the first look at the text items of a page call `told`. */
function watchTextItems(page: ParsedPage, told: () => void): void {
  const { textItems } = page;
  Object.defineProperty(page, "textItems", {
    configurable: true,
    enumerable: true,
    get() {
      told();
      return textItems;
    },
    set(value) {
      Object.defineProperty(page, "textItems", { value, configurable: true, enumerable: true, writable: true });
    },
  });
}

/** `onNoPlaces` is called when someone looks for text items in a file that was read without places. */
export function toParseResult(result: Json, data: Buffer, onNoPlaces?: () => void): ParseResult {
  const files = new Files(data);
  const { pages: found, images, screenshots, ...rest } = result;
  const pictures = toImages(images, files);
  const shots = screenshots.map((shot: Json) => toScreenshot(shot, files));
  const pages: ParsedPage[] = found.map((page: Json) => toPage(page, files));
  if (rest.has_places === false && onNoPlaces) pages.forEach((page) => watchTextItems(page, onNoPlaces));
  return {
    ...camel(rest),
    pages,
    images: pictures,
    screenshots: shots,
  };
}

function f32(value: number | null | undefined): number {
  const number = Math.fround(value ?? 0);
  // JSON has no others
  if (!Number.isFinite(number)) throw new RangeError(`${value} is not a finite number`);
  return number;
}

const optionalF32 = (value: number | null | undefined) => (value == null ? null : f32(value));

function fromTextItem(item: TextItem): Json {
  return {
    text: item.text,
    x: f32(item.x),
    y: f32(item.y),
    width: f32(item.width),
    height: f32(item.height),
    rotation: f32(item.rotation),
    font_name: item.fontName ?? null,
    font_size: optionalF32(item.fontSize),
    font_height: optionalF32(item.fontHeight),
    font_ascent: optionalF32(item.fontAscent),
    font_descent: optionalF32(item.fontDescent),
    font_weight: item.fontWeight ?? null,
    text_width: optionalF32(item.textWidth),
    font_is_buggy: item.fontIsBuggy ?? false,
    mcid: item.mcid ?? null,
    fill_color: item.fillColor ?? null,
    stroke_color: item.strokeColor ?? null,
    char_codes: item.charCodes ?? [],
    trailing_space_generated: item.trailingSpaceGenerated ?? false,
    confidence: optionalF32(item.confidence),
  };
}

/** A graphic of any other kind is left out, as in LiteParse. */
function fromGraphic(g: Graphic): Json[] {
  if (g.kind === "stroke") {
    const line = { x1: f32(g.x1), y1: f32(g.y1), x2: f32(g.x2), y2: f32(g.y2) };
    return [{ Stroke: { ...line, color: g.strokeColor ?? null, width: f32(g.lineWidth) } }];
  }
  if (g.kind === "rect") {
    const bbox = { x: f32(g.x), y: f32(g.y), width: f32(g.width), height: f32(g.height) };
    // an empty colour is one that isn't known
    const fill = g.hasFill ? (g.fillColor ?? "") : null;
    const stroke = g.hasStroke ? (g.strokeColor ?? "") : null;
    return [{ Rect: { bbox, fill, stroke } }];
  }
  return [];
}

export function fromPages(pages: PageInput[]): Json[] {
  return pages.map((page) => ({
    page_number: page.pageNumber,
    page_width: f32(page.pageWidth),
    page_height: f32(page.pageHeight),
    text_items: page.textItems.map(fromTextItem),
    graphics: (page.graphics ?? []).flatMap(fromGraphic),
  }));
}
