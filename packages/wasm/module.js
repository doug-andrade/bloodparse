// Loads bloodparse.wasm and passes requests to it. wasm.blood says what a request holds.

/** The compiled module. */
let compiled;

function isOptions(input, name) {
  return typeof input === "object" && input !== null && Object.getPrototypeOf(input) === Object.prototype && name in input;
}

/** Loads the module from its bytes or a compiled `WebAssembly.Module`, without waiting. */
export function initSync(input) {
  if (!compiled) {
    const source = isOptions(input, "module") ? input.module : input;
    compiled = source instanceof WebAssembly.Module ? source : new WebAssembly.Module(source);
  }
  return compiled;
}

let loading;

/**
 * Loads the module. `input` is where it is (a URL, `Request` or `Response`), its bytes, or a compiled module; by
 * default the file next to this one.
 */
export async function loadModule(input) {
  if (compiled) return compiled;
  loading ??= load(input).finally(() => {
    loading = undefined;
  });
  compiled = await loading;
  return compiled;
}

async function load(input) {
  let source = await (isOptions(input, "module_or_path") ? input.module_or_path : input);
  source ??= new URL("bloodparse.wasm", import.meta.url);
  if (source instanceof WebAssembly.Module) return source;
  const isUrl = typeof source === "string" || source instanceof URL;
  if (isUrl && String(source).startsWith("file:") && globalThis.process?.versions?.node) {
    // fetch in Node doesn't read files
    const { readFile } = await import(/* webpackIgnore: true */ /* @vite-ignore */ "node:fs/promises");
    source = await readFile(new URL(source));
  } else if (isUrl || (typeof Request === "function" && source instanceof Request)) {
    source = await fetch(source);
  }
  if (typeof Response === "function" && source instanceof Response) {
    if (!source.ok) throw new Error(`${source.url || "bloodparse.wasm"}: HTTP ${source.status}`);
    const isWasm = source.headers.get("Content-Type")?.startsWith("application/wasm");
    if (isWasm && WebAssembly.compileStreaming) return WebAssembly.compileStreaming(source);
    source = await source.arrayBuffer();
  }
  return WebAssembly.compile(source);
}

/** `config` for JSON, which has no NaN and no infinity: options with one go as the bits of an f32, in `float_bits`. */
function withFloatBits(what) {
  const { dpi, crop_box: crop } = what.config ?? {};
  const sides = crop && [crop.top, crop.right, crop.bottom, crop.left];
  const odd = (v) => typeof v === "number" && !Number.isFinite(v);
  if (!odd(dpi) && !sides?.some(odd)) return what;
  const bits = (list) => Array.from(new Uint32Array(Float32Array.from(list).buffer));
  return {
    ...what,
    config: { ...what.config, dpi: undefined, crop_box: undefined },
    float_bits: { dpi: dpi === undefined ? undefined : bits([dpi])[0], crop_box: sides && bits(sides) },
  };
}

/** Text as JSON for the module. Half of a surrogate pair becomes U+FFFD, as in any text turned into UTF-8. */
function encode(value) {
  const whole = (_, v) => (typeof v === "string" ? v.replace(/\p{Surrogate}/gu, "\ufffd") : v);
  return new TextEncoder().encode(JSON.stringify(value, whole));
}

/**
 * For a document over 1 MB the memory grows at once by this many pages of 64 KB: 128 MB. The module grows it by little as it
 * needs more, and each time JavaScript looks for garbage. It would do that for each small document too if all began so.
 */
const FIRST_PAGES = 2048;
const LARGE_DOCUMENT = 1e6;

/**
 * One running copy of the module, with a memory of its own. Each parse has one, so that its memory is let go of after
 * it, a crash harms no other, and the same document always gives the same result: PDFium measures some text slightly
 * differently after it drew a page.
 */
export class Instance {
  #exports;
  /** What the module gave during the request that is running. */
  #given = [];
  /** The pages that it gave, one at a time. */
  #pages = [];
  /** It got its share for a large document. */
  #hasGrown = false;

  static async start() {
    if (!compiled) throw new Error("the module isn't loaded: await init() first");
    const it = new Instance();
    const bp_host_give = (part, pointer, length) => {
      const start = pointer >>> 0;
      const bytes = new Uint8Array(it.#exports.memory.buffer).slice(start, start + (length >>> 0));
      if (part === 2) it.#pages.push(JSON.parse(new TextDecoder().decode(bytes)));
      else it.#given[part] = bytes;
    };
    // browsers don't allow the main thread to do this without waiting for a module of this size
    it.#exports = (await WebAssembly.instantiate(compiled, { env: { bp_host_give } })).exports;
    it.#exports.__wasm_call_ctors?.();
    return it;
  }

  #store(bytes) {
    const pointer = this.#exports.blood_alloc(Math.max(bytes.length, 1), 16) >>> 0;
    if (pointer === 0) throw new Error("not enough memory");
    new Uint8Array(this.#exports.memory.buffer).set(bytes, pointer);
    return pointer;
  }

  /** Carries out one request about `data`. Gives the answer, with the bytes of its pictures as `files`. */
  request(what, data) {
    if (data.length > LARGE_DOCUMENT && !this.#hasGrown) {
      this.#hasGrown = true;
      try {
        this.#exports.memory.grow(FIRST_PAGES);
      } catch {
        // where there isn't that much, it grows as needed
      }
    }
    const json = encode(withFloatBits(what));
    this.#given = [];
    this.#pages = [];
    try {
      const jsonAt = this.#store(json);
      const dataAt = this.#store(data);
      this.#exports.bp_request(jsonAt, json.length, dataAt, data.length);
      this.#exports.blood_free(dataAt, data.length);
      this.#exports.blood_free(jsonAt, json.length);
    } catch (e) {
      if (!(e instanceof WebAssembly.RuntimeError)) throw e;
      throw new Error(`the module crashed: ${this.#trapReason() ?? e.message}`, { cause: e });
    }
    const [answer, files] = this.#given;
    this.#given = [];
    const out = JSON.parse(new TextDecoder().decode(answer));
    if (out.error !== undefined) throw new Error(out.error);
    if (this.#pages.length > 0) out.result.pages = this.#pages;
    this.#pages = [];
    return { ...out, files };
  }

  /** Why Blood's code stopped, if it did. PDFium's, and memory that ran out there, leave no reason. */
  #trapReason() {
    try {
      const at = this.#exports.__blood_last_trap_ptr() >>> 0;
      return at === 0 ? undefined : trapReason(new DataView(this.#exports.memory.buffer).getUint32(at, true));
    } catch {
      return undefined;
    }
  }
}

/** Blood's `std.test.TrapKind`, from 1. The others are for tests and for programs with more than one thread. */
const TRAPS = {
  1: "integer overflow",
  2: "division by zero",
  3: "shift out of bounds",
  4: "index out of bounds",
  7: "out of memory",
  9: "assertion failed",
  10: "text cut inside a character",
  17: "read of an empty value",
  18: "use after free",
  19: "double free",
  20: "change under a view",
};

/** What a kind of trap means; nothing for 0, which stands for none. */
export function trapReason(kind) {
  return kind === 0 ? undefined : (TRAPS[kind] ?? `trap ${kind}`);
}

/** Carries out one request in an instance of its own. */
export async function request(what, data) {
  return (await Instance.start()).request(what, data);
}
