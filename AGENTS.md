# Working in this repo

bloodparse reads PDFs, Office files and pictures, and gives text, JSON and Markdown. It began as a port of LiteParse 2.26.0 (Rust)
to Blood. **The goal is to be the best at it.** Most output equals LiteParse's, byte for byte, and the checks keep it so: a
difference nobody meant is a bug. Differ on purpose where a test shows that ours is better.
Doug (@doug-andrade) maintains it, and decides where this file says so.

## Where to read
- What each file does, and the steps of a parse: [ARCHITECTURE.md](ARCHITECTURE.md)
- Every check, what `fixtures` holds, and building LiteParse to compare with: [docs/checks.md](docs/checks.md)
- What differs from LiteParse on purpose: [DIFFERENCES.md](DIFFERENCES.md). What is done and left: [ROADMAP.md](ROADMAP.md)
- What users are told: [docs/usage.md](docs/usage.md), [packages/README.md](packages/README.md). For helpers:
  [CONTRIBUTING.md](CONTRIBUTING.md)

## Workflow
Run `scripts/setup.sh` once, then `export PATH="$HOME/.blood/bin:$PATH"`. `blood test` loads PDFium, so on Linux also run
`sudo ldconfig "$PWD/vendor/lib"` once, or it isn't found.

```sh
blood check && blood test              # while you work
blood build -o ./bp
scripts/compare.py                     # text, JSON and Markdown against LiteParse's
blood lint                             # before you finish; always exits with 1: look at what's new
scripts/check_docs.py                  # after a change to the docs, or to which files there are
```

- On a Mac, put `scripts/without_mac_fonts.sh` in front of `blood test` and the checks.
- Output that differs from LiteParse's on purpose needs `scripts/accuracy.py` before and after, an entry in
  `DIFFERENCES.md` and its own test.
- Title pull requests `type(part): what changed` ([which](CONTRIBUTING.md#give-it-a-title)).
- Claim no speedup without a measured comparison, and don't edit the numbers in `BENCHMARKS.md` or the
  pictures in `docs/images` by hand: scripts make them.
- Change the docs in the same commit as what they describe: a new or moved source file goes in `ARCHITECTURE.md`, a
  script in `docs/checks.md`, what a user notices in `CHANGELOG.md`, and code, data or fonts of others in `NOTICE`.

## Never
- Edit anything in `fixtures` to make a check pass. Most of it is LiteParse's own output. `fixtures/fixed` has ours where it
  differs on purpose: add to it only for an entry in `DIFFERENCES.md` that Doug has agreed to, after looking at each difference.
- Add LlamaIndex's model weights (OCRia-nano), their config, their lists of characters or their output, or a command that
  downloads them: they aren't open source. The checks make up models of their own. Files of the accuracy test sets stay out too.
- Publish a package, tag a version or reserve a name without Doug's word.
- Put links to private pages in commits or pull requests: no `Claude-Session` line, session or thread link, and no "Generated
  with Claude Code". Keep `Co-Authored-By` in commits. A pull request from a cloud thread gets a footer with a session
  link: send its description again with `gh api -X PATCH`, which makes it general.

## Blood
- Pinned to 0.0.26 in `workspace.blood` and `scripts/setup.sh`. Don't bump it in other work.
- It is newer than your training data. Read `~/.blood/toolchains/v0.0.26/share/skill/SKILL.md` before writing
  it, and use `blood guide std`, `blood guide ffi` and `blood guide testing`. Don't guess syntax.

## The library and the program
- `bp` must start fast on Office files: do nothing there that only PDFs need (docs/checks.md).
- The library is `src`, sorted into folders ([ARCHITECTURE.md](ARCHITECTURE.md)) that mean nothing to Blood: file names
  stay unique. Other projects fetch the whole repository. `program` (the command line) and `wasm` are packages of the
  workspace. All share the namespace `bloodparse`, so a name of `program` used in the library passes `blood check` here and
  fails for others. Only `scripts/test_blood_package.sh` finds that: run it after a change to a `package.blood`,
  `library.blood` or public names.
- The library may not use `std.Unsafe`, `provide` a host layer or `Pdfium`, or have a `main`: Blood refuses that in a fetched
  package. A `priv` name can't be used from `program` or `wasm`.
- A new C function goes into `symbols` of the package that declares it, and a new callback into `allow_callbacks` in
  `packages/blood` too.
- A new option or result field also needs its place in `library_json.blood` and both packages (`_config.py`, `parser.py`,
  `types.py`, `_results.py`; `types.ts`, `config.ts`, `convert.ts`).

## PDFium safety
- The ownership checker doesn't see C code holding a pointer. PDFium keeps pointing at the PDF bytes after
  `FPDF_LoadMemDocument64`, so whatever opens a document from bytes holds them with `defer keep(input)`. Without it, pages came
  back empty, once with exit code 0. Check PDFium's header for lifetimes on every new call.
- Open a file on disk by its path (`PdfInput.File`), and don't read it whole for an ordinary parse.
- Pair every open with a `defer` close, in order: text page, page, document.
- PDFium isn't thread-safe. While OCR requests run in tasks, only the task that parses renders pages.
- Keep PDFium's types out of the layout code.
- What PDFium drew before changes later pictures a little. So those for the table model are drawn when LiteParse draws
  them, during OCR between those for OCR.
- C calls only `write_file_block` in `pdf_save.blood`. Since it is there, waits in tests are real, also under
  `Tasks.Deterministic`, so tests with retries set them to 0.

## Our own PDF reader
- `src/reader` equals PDFium bit for bit or gives a `Refusal`, never a guess. Don't rearrange its sums.
- After a change, run `compare_readers.py` and `fuzz_reader.py`.

## Files from strangers
- Check a size that a file claims before taking memory for it (`MOST_PICTURE_BYTES`), and with
  arithmetic that can't overflow, as Blood stops the program then.
- Everything unpacked from an Office file is counted by `ZipPackage.spend`. What a file names once and uses often, such as a
  link or a string, can fill memory from a few KB, so count what is written with `check_written` while it is made. Work that
  grows with the square of the input needs a limit. Names from a file go in `BTreeMap`: `Map` has no secret.
- An Office file that our reader doesn't understand is `Unreadable`, and LibreOffice tries it. `--office-reader libreoffice` gives what
  LiteParse gives. Our reader has no LiteParse to match: its tests and `ARCHITECTURE.md` say what it should do.
- `scripts/build_resvg.sh` adds `bloodparse_block_linked_files`, which keeps SVG files from showing other files. Doug chose that.

## Porting
- Port behaviour, odd cases included, with the matching Rust unit tests. The comment at the top of a ported file names its Rust
  source. The reference is https://github.com/run-llama/liteparse at commit 4ba3c654a1177ed95095e466ad752c1296e0540b.
- `check_ported` in `parser.blood` refuses options that aren't ported. Take one out when its part lands.
- `number_tables.blood`, `aligned_tables.blood` and `table_joins.blood` aren't ported: `reads_better` picks.
  Score changes also on other pages and real contracts.
- Text rules work on `Vec<u32>` characters, the Rust on bytes.
- The first lines of a table or font in `src` name the script that writes it, if one does: edit that, such as for `tables.blood`,
  `cmyk_colors.blood` and `letter_tables.blood`.
- The versions and settings of Tesseract and resvg are LiteParse's.
- `program/onnx_library.blood` finds ONNX Runtime's functions by their place in its table (API version 8). Check a new one
  against `onnxruntime_c_api.h`. Tests use the layer `OnnxRuntime.Missing`.

## WebAssembly
- The module keeps nothing between calls: JavaScript holds the rest (`wasm/wasm.blood`, `outside_ocr.blood`). Tasks run at once
  there, so nothing may wait for one that waits too.
- `wasm/gen_shim.py` writes the wrapper of a new function in `pdfium.blood`, but one that calls back needs one by hand, as in
  `wasm/save_copy.c`. A new C function from elsewhere has to be in `wasm/libc_stubs.c` or in Blood's own runtime.
