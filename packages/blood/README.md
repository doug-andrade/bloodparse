# bloodparse in a Blood project

bloodparse can be a dependency of another Blood project, straight from its Git repository. Blood 0.0.28 has no central
registry, so a version is a Git tag, such as `v0.2.0`. [sample](sample) is a whole project that does it.

## What Blood doesn't do for you
**It doesn't bring the native libraries.** bloodparse needs PDFium, Tesseract (with Leptonica) and resvg, all of them, also for
documents that need no OCR. A Blood package can only name such libraries. It can't hold, download or build them. So get
them once, from a checkout of the same version of this repository (Linux on x86-64 or arm64, or macOS on
Apple Silicon; needs CMake, a C++ compiler and Rust, and takes a few minutes):

```sh
scripts/setup.sh --libraries ~/bloodparse-libraries
```

Then tell the linker and the finished program where they are:

```sh
export LIBRARY_PATH=~/bloodparse-libraries       # for blood build and blood test
export LD_LIBRARY_PATH=~/bloodparse-libraries    # for PDFium, which is loaded when the program starts
```

On a Mac the second line isn't needed: a program finds `libpdfium.dylib` by the full path of that folder. Before you give it
to others, change that path to one beside the program, with `install_name_tool -change` and then `codesign`, as
`scripts/build_packages.sh` does.

`libpdfium.so` (or `.dylib`) has to come with your program; the others are inside it, and so is bloodparse. If you give the program to
others, the folder `licenses` there goes with it: it has the licenses of all of them, and bloodparse's own with its `NOTICE`.

**ONNX Runtime doesn't work from a package.** Calling it needs `std.Unsafe`, which Blood gives to no package that is
fetched. So `.onnx` table models and the OCR engine ocria-nano only work in the program `bloodparse`, not in a project that
depends on it. There an `.onnx` model is left out with a warning, Tesseract is used also where ocria-nano is installed, and
asking for ocria-nano is an error. A `.bin` table model works.

## Adding it
In `package.blood`, with the tag, or with `rev: "..."` and a full commit in its place:

```blood
Package {
    name: "sample"
    entry: "sample.main"
    toolchain: "0.0.28"
    deps: [
        Dep {
            name: "bloodparse"
            source: .Git { url: "https://github.com/doug-andrade/bloodparse.git", tag: "v0.2.0" }
            caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
            allow_ffi: true
            allow_callbacks: ["bloodparse_write_file_block"]
        }
    ]
    grants: [
        Grant { source: .Blood, via: ["bloodparse", "http"], caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }
        Grant { source: .Blood, via: ["bloodparse", "http", "schedule"], caps: [.Clock] }
        Grant { source: .Blood, via: ["bloodparse", "tls"], caps: [.Fs] }
        Grant { source: .Blood, via: ["bloodparse", "http", "tls.io"], caps: [.Fs, .Net] }
    ]
}
```

Then run `blood pkg lock`. Blood asks for each of these permissions, as the package runs LibreOffice for Office files, talks to
OCR servers and calls C code. Use the same version of Blood, 0.0.28: others may not read this code.

## Using it

```blood
namespace sample;

pub fn markdown_of(path: str) -> str needs { bloodparse.Parsing } fails { bloodparse.ParseError } {
    let config = bloodparse.LiteParseConfig { output_format: .Markdown, quiet: true }
    bloodparse.parse_file(path, config)?.markdown.clone()
}

pub fn main() -> u8 {
    provide { bloodparse.Host } {
        let .Some(path) = std.sys.Env.arg(0) else {
            std.sys.Stdio.eprintln("usage: sample FILE")
            return 2
        }
        try {
            std.sys.Stdio.write_out(markdown_of(path)?)?
            0
        } catch {
            std.sys.IoError { .. } => 1
            e => {
                std.sys.Stdio.eprintln("error: ${e.message()}")
                1
            }
        }
    }
}
```

`bloodparse.Parsing` is all that the functions need, and `bloodparse.Host` provides it in a `main` or a test, with the host
layers of `std` and `http`.

| Function | What it does |
|---|---|
| `parse_file(path, config)`, `parse_data(bytes, config)` | Parse a document, whatever its type |
| `open_session(path, config, batch_size)`, `open_data_session` | Open a long document, to parse some pages at a time: see below |
| `screenshot_file(path, pages, config)`, `screenshot_data` | Draw pages as PNG files; `.None` is every page |
| `file_complexity(path, config)`, `data_complexity` | Say which pages need OCR, and why |
| `format_text(result.pages)`, `format_json(result, false)`, `result.markdown` | The output of the program. Markdown is only written with `output_format: .Markdown` |

```blood
let session = bloodparse.open_session(path, config, 25)?
let model = bloodparse.configured_table_model(config)    // .None unless `table_model` names one
while session.next_batch(model)? is .Some(batch) { use(batch.result) }
```

`next_batch` only uses the model it is given. With `.None`, a `table_model` in the configuration does nothing.

`LiteParseConfig` in [config.blood](../../src/config.blood) has every option with its default, `ParseResult` in
[parser.blood](../../src/parser.blood) what comes back, `ParsedPage` in [types.blood](../../src/types.blood) what a page has, and
`ParseError` in [errors.blood](../../src/errors.blood) what can fail. Set `num_workers` for OCR, layout and our own reader with
several pages at once; it is 1 here, where the program uses the number of cores. Everything else that Blood shows under `bloodparse` is
there for the parts of this library and can change at any time.

Before version 1.0, a new version may also change what is listed here. New options, result fields and kinds of `ParseError` are
to be expected, so end a `match` on an error with `_`, and make a `LiteParseConfig` by naming only what you set. Pin a tag or
commit, and read what changed before you move to another.

- **One parse at a time.** PDFium must only be used from one thread, so don't parse in two tasks at once.
- **An OCR server** (`ocr_server_url`) has to have a public address and `https`, as `bloodparse.Host` has the careful web client of
  Blood's package `http`. For one on your own machine or network, add `http` and `tls` to `deps`, with the
  lines that `blood pkg lock` prints in place of the grants above. Then provide `http.Client.Reactor(http.ClientReactorConfig {
  allow_http: true, allow_private_ips: true })` with `std.sys.Host, std.tasks.PoolTasks, http.DnsLookup, tls.Unaudited` and the
  rest of `Host` in [library.blood](../../src/library.blood).
  `tls.Unaudited`, which `bloodparse.Host` has too, is what its name says: nobody has audited it, so don't send documents that
  matter through it.
- **OCR** downloads Tesseract's language file the first time, as [docs/usage.md](../../docs/usage.md#ocr) says.

## Testing it
`scripts/test_blood_package.sh` takes this checkout as Git would hand it out, builds the sample project against it in a folder of
its own, and runs its tests and the program.
