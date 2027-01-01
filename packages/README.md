# Node and Python packages

The one for browsers is in [wasm](wasm/README.md), and [blood](blood/README.md) is about using the library in a Blood project.

Both have the interface of LiteParse's own packages, and run the program `bloodparse`, which comes inside them, instead of
Rust bindings. They are for Linux on x86-64 with glibc 2.28 or later, or for macOS on Apple Silicon: each build is for
the system it is made on. [docs/releasing.md](../docs/releasing.md) says how they are published.

```sh
scripts/build_portable.sh    # makes ./bp in a container, for older systems too; on arm64 or a Mac: scripts/build_release.sh
scripts/build_packages.sh    # a wheel, two npm tarballs and an archive in packages/dist
scripts/test_packages.sh     # installs them in new folders and runs their tests there
```

For npm there is one package with the program for each system, `@bloodparse/linux-x64` and `@bloodparse/darwin-arm64`.
`bloodparse` has the JavaScript and depends on both, and npm installs only the one that fits (`node/src/program.ts`).
On Linux on arm64 the scripts build these packages too, but none is published, and `bloodparse` doesn't name
`@bloodparse/linux-arm64`: give `npm install` both files.

On a Mac, put `scripts/without_mac_fonts.sh` in front of the tests, which expect the measures of a system without its fonts.
The programs in the packages are signed there by nobody (ad hoc), which
[stops only those that a browser downloaded](../docs/releasing.md#what-a-mac-says-about-it).

To test while you change them, run `scripts/build_packages.sh engine` once for each new `./bp`, then:

```sh
(cd packages/python && PYTHONPATH=$PWD ../../vendor/.packaging/bin/pytest)
(cd packages/node && npm ci && npm run build && npm test)
```

## How they work
`bloodparse serve` reads requests from stdin and answers on stdout; `program/serve.blood` describes them and `library_json.blood`
what an answer holds. A call starts one, which takes about 10 ms, and ends it. A pool keeps some running, and kills one
whose parse takes too long.

The program stops a document at its [limits on time and memory](../docs/usage.md#limits-on-time-and-memory), as on the command line, and
the parse then fails with its message. The program itself goes on, in a pool too. `BLOODPARSE_TIMEOUT` and `BLOODPARSE_MAX_MEMORY` set
others. In a pool with `parse_timeout` / `parseTimeoutMs`, that takes the place of the limit on time.

The text items of a page come beside the rest of the answer, and both packages make objects of them only when somebody
asks for `text_items` or `textItems`: with the box of every word they are over four fifths of an answer in Markdown. A
caller sees no difference (`_TextItems` in `types.py`, `addTextItems` in `convert.ts`).

The program ends when nobody can read its answers any more, however its caller ended and also in the middle of a parse
(`program/caller_watch.blood`). A LibreOffice that it had started for an Office file is stopped a few seconds later.

After a `fork`, a Python process leaves the programs of its parent alone, and its pools start others. What was opened
before with `parse_batches` can't be read on in the child. A program that can't be started, such as when no file
descriptors are left, is tried again at the next parse.

A C library was tried too. Blood can build one, but calls from a second thread of the host came back empty, with no
error, and a crash or a parse that never ends would be the host's own.

LiteParse counts in 32-bit numbers and hands them on as they are, so both packages round what they read back to those.

`node/src/types.ts`, `config.ts`, `convert.ts` and `search.ts` need nothing of Node but its type `Buffer`.

## Checked against LiteParse's packages
`scripts/compare_packages.py --with LITEPARSE` makes about 7,500 calls of LiteParse's packages and of these, with `old_paragraphs` here, and
compares every field. All give the same but for five made-up PDFs, `made_up_1`, `made_up_2`, `made_up_pages`, `made_up_tables` and
`borderless_tables`, and the Markdown of one made-up page of the caller's, for which bugs of LiteParse are fixed or text and
tables read better here
([DIFFERENCES.md](../DIFFERENCES.md)).

It takes other files too. Of 11,920 calls for the pictures in `fixtures/pictures`, 11,153 give the same. The others are
errors for damaged, unsupported or too large files, which both refuse in different words, and pages of four TIFF files with
JPEG data, whose pixels differ slightly.

It needs a checkout of LiteParse with both packages built in place:

```sh
export PDFIUM_LIB_PATH=.../vendor/lib PDFIUM_INCLUDE_PATH=.../vendor/include    # full paths
cargo build --release -p liteparse-napi -p liteparse-python --no-default-features
cp target/release/libliteparse_napi.so packages/node/liteparse.linux-x64-gnu.node
cp target/release/lib_liteparse.so packages/python/liteparse/_liteparse.abi3.so
cd packages/node && npm install && npm run build:ts
rm -r node_modules/@llamaindex/liteparse-*    # an older release, which it would load instead
```

On a Mac the libraries end in `.dylib`, and the first goes to `packages/node/liteparse.darwin-arm64.node`. The one for Python
links with `cargo rustc --release -p liteparse-python --no-default-features --lib -- -C link-arg=-undefined -C
link-arg=dynamic_lookup`. If Node can't load the other one ("mis-aligned LINKEDIT"), build it with `cargo rustc ... --lib --
-C strip=none`.

## What differs from LiteParse's packages
- The class is called `BloodParse`. `LiteParse` is another name for it, so code written for LiteParse needs only a new import.
- `models`, which downloads LlamaIndex's models for the OCR engine `ocria-nano`, is left out. The engine is there, and used
  by default, where LiteParse's own command has installed them.
- `svgLinkedPictures` / `svg_linked_pictures` is new. Without it, an SVG file shows no pictures out of other files, which
  LiteParse's packages always do.
- `officeReader` / `office_reader` and `includeHiddenCells` / `include_hidden_cells` are new. A
  Word, Excel or PowerPoint file is read without LibreOffice, unless `libreoffice` or an option about pages is asked for. A Word document is one page, and
  each sheet or slide is one, all without a size or text items. The name of a sheet is in `pageLabel` / `page_label`.
  LiteParse's packages give the place of each word, which here needs `libreoffice`. `hasPlaces` / `has_places` of a result is false
  without them, and looking into `textItems` / `text_items` then gives a warning.
- `ocrData` / `ocr_data` is new: `fast` has Tesseract read with smaller language data, on scans in about half the processor time. The default, `best`, is
  what LiteParse reads with. [docs/usage.md](../docs/usage.md#with-smaller-language-data) says what it costs. The browser package has no Tesseract, so no such option.
- `ocrCache` / `ocr_cache` is new: a folder that keeps what OCR read, for the next parse of the same pages.
  [docs/usage.md](../docs/usage.md#keeping-what-ocr-read) says when it is read anew. The browser package has no OCR of its own, so no such option.
- `pdfReader` / `pdf_reader` is new: `auto` reads PDFs with bloodparse's own reader where it can, and PDFium
  does the rest. `blood` raises an error for a page or an option that needs PDFium. Pictures for OCR come from PDFium with
  each. The default is `auto`. [docs/usage.md](../docs/usage.md#more-options) says what else needs PDFium.
- `oldTables` / `old_tables` is new, and will go again in a later version. It finds tables as before 0.3.0, with LiteParse's steps.
- `oldParagraphs` / `old_paragraphs` is new, and will go again in a later version. It cuts text into paragraphs, titles and lists as before 0.3.0, with LiteParse's rules.
- The command that comes with them is the program itself, so it has no `--config` in Node.
- An option of the wrong type is refused in other words, and so is a number that isn't finite, such as `dpi` infinity,
  which LiteParse takes. JSON has no such numbers. `parsePages` in Node refuses them too.
- In Python, `get_config()` works. In LiteParse at the pinned commit it always fails, as `keep_clipped_text` is missing
  from its native class.
- In Python, a parse that waits for a worker when the pool is closed raises `ParseError`.
- In Node, text items without `words` are accepted by `parsePages` and `searchItems`.
- `num_workers` counts the cores the process may use, but not a container's limit on processor time, by default.

## The version
It is in `python/pyproject.toml`, `node/package.json`, `program/commands.blood`, `package.blood` and
`blood/sample/package.blood`; `scripts/test_packages.sh` and `scripts/test_blood_package.sh` check that they agree.
`"private": true` in `package.json` and the classifier `Private :: Do Not Upload` keep npm and PyPI from accepting an upload by
mistake. `scripts/build_packages.sh publishable` leaves both out.
