# The checks and the saved results

Most checks compare `./bp` with what LiteParse 2.26.0 gave, saved in `fixtures`, so they need no LiteParse. Build `./bp` first
(`blood build -o ./bp`). On a Mac, put `scripts/without_mac_fonts.sh` in front: the saved results were made without its fonts.
[CONTRIBUTING.md](../CONTRIBUTING.md#before-you-send-it) says which to run before sending a change.

## Against LiteParse
`-v` shows what differs, where a check has it. Many read the state between two steps of a parse, from the hidden command
`bp dump FILE` with the option shown. `run_checks.sh` runs those that CI runs, side by side, or the ones you name.

| Check | Compares | Saved in `fixtures/` |
|:---|:---|:---|
| `compare.py` | Text, JSON and Markdown, byte for byte. It and the other checks read with `--old-paragraphs` to compare Markdown and layout blocks with LiteParse's. It also compares the default way to cut paragraphs with ours, saved in `paragraphs`. `--with LITEPARSE [PDF...]` compares with a LiteParse build instead | `expected`, `shapes`, `markdown`, `paragraphs` |
| `compare_items.py` | Every text item and page field before layout (`dump`, `dump --markdown`) | `items` |
| `compare_layout.py` | The pages after layout (`dump --layout`) | `layout` |
| `compare_signals.py` | What the Markdown text rules say of each page and line (`dump --signals`) | `signals` |
| `compare_text_tables.py` | Tables without drawn lines (`dump --text-tables`) | `text_tables` |
| `compare_ruled_tables.py` | Tables with drawn lines (`dump --ruled-tables`) | `ruled_tables` |
| `compare_blocks.py` | Layout blocks (`--extract-blocks`), also with OCR and table models. The blocks of the default way to cut paragraphs must hold the same letters | `blocks` |
| `compare_extras.py` | The opt-in extras, image files and metadata (`dump --metadata`) | `extras` |
| `compare_screenshots.py` | Pictures of pages (`bp screenshot`, `dump --screenshots`), as digests | `screenshots` |
| `compare_complexity.py` | Which pages need OCR and why (`is-complex`, `--complexity`) | `complexity` |
| `compare_ocr_merge.py` | Made-up OCR results merged into pages (`dump --ocr-merge`) | `ocr_merge` |
| `compare_ocr.py` | Parses with an OCR server and what they send it. `ocr_stand_in.py` plays the server | `ocr` |
| `compare_tesseract.py` | Parses with the built-in OCR | `tesseract` |
| `compare_ocria.py` | The OCR engine ocria-nano, with made-up models (`dump PICTURE --ocria`) | `ocria` |
| `compare_table_model.py` | Table models with made-up weights (`dump --table-model MODEL`) | `table_model` |
| `compare_office.py` | How files other than PDFs are read. `office_stand_in.sh` plays LibreOffice | `office` |
| `compare_pictures.py` | The PDFs made of picture files (`dump --picture-pdf`) | `pictures` |
| `check_languages.py` | That the language of a scan is found with Tesseract's real data: pages drawn in ten languages, what is said without a connection, that `--ocr-language` wins, and that a Japanese page leaves those after it as they are. It downloads about 150 MB and needs Pillow and fonts for the languages, so run it without `without_mac_fonts.sh`. Run it after a change to `find_language.blood` or the build of Tesseract | nothing |
| `check_draw_guard.py` | That a page PDFium crashes on, or never ends, costs only its own OCR: from a file, stdin, in a batch and through `serve`; and that a crash while a batch reads files ahead loses and repeats none. Linux only | nothing |
| `check_limits.py` | That a document over the limits on time and memory is stopped, with what it says: in `parse`, `screenshot`, a batch, also one that reads files at once, and `serve`, and that time in which the program is suspended doesn't count | nothing |
| `check_mcp.py` | The server for AI agents, as its client: each version of the protocol, that files outside its folders are refused, also by way of links, that it goes on after a crash, a limit and a cancelled call, that a search of a folder finds what its documents have, and that what a search shows stands in the document with every sign | nothing |
| `ask_agent.py` | What a real agent answers through the server, about documents with known answers. Run it before a change to the server is merged. Needs Claude Code, signed in, and costs a few cents | nothing |
| `compare_jobs.py` | `batch-parse --jobs 3` with `--jobs 1`, also when a job or the program is killed | nothing |
| `compare_wasm.mjs` | The WebAssembly package, with `node`. `--with DIR PDF...` compares with a build of LiteParse's | `wasm` |
| `compare_packages.py` | The Node and Python packages, field by field. Always needs `--with LITEPARSE`: see [packages/README.md](../packages/README.md). Run it after a change to `packages`, `library_json.blood`, `serve.blood` or `parse_session.blood` | nothing |

With a [LiteParse build](#build-liteparse) some also take PDFs or other files of yours: `--with LITEPARSE FILE...` for
`compare_blocks.py`, `compare_ocr.py`, `compare_tesseract.py` and `compare_office.py`, which then needs the real LibreOffice, and
`--with LITEPARSE DUMP FILE...` for `compare_screenshots.py`, `compare_table_model.py`, `compare_ocria.py` and
`compare_pictures.py`, where `DUMP` is the example of LiteParse that the script names.

## Our own PDF reader against PDFium
Run the first and the third of these on many real PDFs after every change to `src/reader`: our reader gives the same as PDFium, to
the last bit, or leaves the page to it.

`compare_readers.py [FILE or FOLDER...]` reads every page with both (`bp dump --letters FILE`) and compares all that PDFium says of
each character, bit for bit. It takes the PDFs in `fixtures` if none are given. Pages that our reader leaves to PDFium are
counted by reason and are no failure; a page that differs is. It also compares what the layout and the repair of wrong text ask of the
page's fonts: names, flags, weight, ascent and descent, encoding, the name, number and character of each glyph used, widths, and the
text items that come of it. `-v` shows more differences, `--left REASON` which files were left for a
reason, `--layer` the pages whose size or commands our reader doesn't get, and `--rounds 5 --jobs 1` measures the time.

`compare_fonts.py [FILE or FOLDER...]` does the same for each font with one byte per code and all its 256 codes, whether a page
shows them or not: characters, widths, boxes, glyphs and their names (`bp dump --fonts FILE`).

`fuzz_reader.py [FILE or FOLDER...]` changes real PDFs at random and reads them with both. A finding is a file that stops our reader,
takes more than 10 seconds or 2 GB, or far longer than PDFium, or gives a page that differs. It changes bytes, tables of contents,
objects, commands of pages, and fonts, unpacked first and packed again, and makes each file with a finding smaller. `--only values`
puts null, missing objects and values of another kind into the dictionaries of fonts, graphics states, resources and notes, and
`--only lookups` repeats commands that look up a name. A seed gives the same file again (`--make 123`).
`--minutes 30` sets the time, `--only commands` what is changed, `--facts` compares also what isn't text, `--check FOLDER` runs
files as they are, and `--hostile --times` runs files made by hand to do harm, such as ones that unpack to 300 MB.
`bp dump --letters --alone FILE` reads with our reader only. That tells which of the two a file stops.

`bp dump --page-order FILE` reads all pages with our reader forwards, backwards, and each with a new worker, and names every page
that isn't the same each time, or isn't refused for the same reason. There must be none.

`bp dump --page-facts FILE` compares what isn't text: the pages' size, labels, links, tags, lines, pictures, colours and whether they
need OCR, and the document's bookmarks. It writes a line for each part of a page that is refused or `differs`, and how many microseconds our
reader and PDFium took for each part.

## Of other things
| Script | What it does |
|:---|:---|
| `accuracy.py --work DIR` | Scores words, reading order and tables on real pages with known answers, for `./bp` and any other program (`--tool`). `--worst ROW` lists the pages that lose most, and `--warnings` counts the badly read pages that `./bp` warns of. [accuracy.md](accuracy.md) has the results, and `accuracy_test.py` tests the scoring |
| `train_paragraph_ends.py`, `score_paragraphs.py` | Learn from tagged PDFs of the web and from DocLayNet where paragraphs end and what is a title, and score that, and with `--old-paragraphs` the way before, on pages set aside. Both say how to get the files, which aren't here |
| `benchmark.py` | Measures speed, processor time, memory, size, build times and accuracy against LiteParse and the other readers written in Blood, and where the output differs from LiteParse's. Takes about 110 minutes, and some 20 more the first time, on an otherwise idle machine. `--only` runs one part |
| `benchmark_results.py` | Makes `benchmarks/results.json`, which the README's chart and others read, and the tables in [BENCHMARKS.md](../BENCHMARKS.md) from what `benchmark.py` measured |
| `compare_python_tools.py --work DIR` | Measures the Python package against PyMuPDF4LLM and MarkItDown, all from PyPI: size, speed, memory and accuracy, into `benchmarks/python_tools.json` and [python-tools.md](python-tools.md). `python_tool.py` calls one tool on one file for it |
| `readme_images.py` | Draws the README's pictures and badges, and writes the part of `README.md` with numbers, from `benchmarks/results.json`. Run it after that file changes, and with `--demo` after a change to the version or to the output for `docs/images/blood_count.pdf` |
| `build_release.sh` | Builds `./bp` to give to others: with link-time optimization, for which it needs lld on Linux and nothing more on a Mac. Takes longer than `blood build -o ./bp` |
| `order_functions.py` | Lists the functions that Office files and ordinary PDFs need (`function_order/first_functions.txt`), with valgrind on Linux. `build_release.sh` puts those first in the program, through `function_order/ordered-clang`, so that it starts sooner and takes less memory. An old list does no harm but brings less |
| `build_portable.sh` | On Linux, runs `setup.sh` and `build_release.sh` in a container with an older system (`portable.Dockerfile`), so that `./bp` runs from glibc 2.28 on. Needs Docker. The first run takes about 7 minutes |
| `build_packages.sh`, `test_packages.sh` | Build the Node and Python packages and the archive to download with `./bp` inside, and install and test them |
| `collect_release.sh`, `make_bottle.py`, `test_install.sh` | Bring the packages of both systems together with `install.sh`, the Homebrew formula and its bottle for Macs, and install them on clean Linux systems, old and new. [releasing.md](releasing.md) has all steps |
| `test_half.sh 1`, `test_half.sh 2` | Run the tests of `blood test` in two parts, as CI does on two machines |
| `test_blood_package.sh` | Builds and tests `packages/blood/sample`, a project that depends on this one through Git |
| `build_wasm.sh`, `check_wasm_browser.mjs` | Build `packages/wasm` (needs clang, lld and llvm, and `scripts/setup.sh` or its short form `scripts/setup.sh --wasm` first), and try it in Chromium. `node --test packages/wasm/package.test.mjs` tests it |
| `check_docs.py` | Finds links and names of files in the docs that lead nowhere, files the docs don't mention, options in the agent skill (`skills/bloodparse/SKILL.md`) that the program doesn't have, and `Map` or `Set` in the Office reader |

### What a person sees on the page
`check_pages.py` tests `./bp` against facts that were read off the pictures of pages: a table's column names, two cells of one row, what comes
first, where a paragraph ends, what is a title and what isn't, that there is no table. It doesn't see lost spaces between words. It takes a second, and CI runs it. A fact with `!` before it is known to be read
wrongly; the check also fails when such a fact comes right, so that the mark is taken off. `--against OTHER_BP` says what reads worse and
better than with another program. To add a fault, put its page and its facts into `pages`, if the page may be passed on.
That folder isn't in `fixtures`, since several checks compare every PDF there with LiteParse.

`judge_pages.py` is for what no script can tell. It finds the pages that two programs read in different ways, picks some to be judged by eye
without saying which output is the new one. Verdicts on a set of pages are kept with a digest of the output, so that none is judged twice.
It draws the pages with `pdftoppm` of Poppler.
[releasing.md](releasing.md#check-the-accuracy) says how both are used before a release. `pages_test.py` tests the two.

`blood test` leaves out one test on a Mac, as macOS allows no file names that aren't UTF-8.

## What is in `fixtures`
Nearly all of it is LiteParse's own output, so never edit it to make a check pass. Each check's `--save`, or the `dump_*.rs` file
in `scripts`, makes it again from a LiteParse build.

| Folder | What it holds | Made with |
|:---|:---|:---|
| `pdf` | PDFs from LiteParse's repository | |
| `expected` | LiteParse's text, JSON and Markdown for them (`--no-ocr`) | LiteParse |
| `items`, `layout` | What it reads before layout, and the pages after, gzipped | `dump_items.rs`, `dump_layout.rs` |
| `signals` | What its Markdown text rules say | `dump_signals.rs` |
| `text_tables`, `ruled_tables` | The tables it finds, each with a generated PDF of its own | `dump_text_tables.rs`, `dump_ruled_tables.rs` |
| `markdown` | Its Markdown for `made_up_pages.pdf` there and the generated PDFs of the other checks | LiteParse |
| `shapes` | Its output for fonts it doesn't trust, with a made-up glyph database | `dump_shapes.rs` |
| `blocks`, `complexity`, `ocr`, `tesseract`, `office` | Its answers for the checks of those names, with generated files | `--save` |
| `extras` | Extras, digests of images, and metadata for generated PDFs | `--save`, `dump_metadata.rs` |
| `screenshots` | Digests of its pictures of pages | `--save`, `dump_screenshots.rs` |
| `ocr_merge` | Made-up pages and OCR results with what it makes of them, and an invoice from its tests | `dump_ocr_merge.rs` |
| `table_model` | What it makes of some PDFs with table models from `make_table_model.py` | `--save`, `dump_table_model.rs` |
| `ocria` | What it reads with the models of `make_ocria_models.py` | `--save`, `dump_ocria.rs` |
| `pictures` | Picture files from `make_pictures.py`, and what it makes of them | `--save`, `dump_picture_pdf.rs` |
| `wasm` | Digests of what its WebAssembly package gives | `--save` |
| `paragraphs` | **Ours:** the Markdown of the PDFs whose paragraphs, titles or lists our way cuts in another way than LiteParse's ([DIFFERENCES.md](../DIFFERENCES.md#paragraphs-titles-and-lists-cut-in-our-own-way)). Look at each difference before saving | `compare.py --save-paragraphs` |
| `fixed` | **Ours:** what `./bp` gives where a fix, or a table or reading order read better, listed in [DIFFERENCES.md](../DIFFERENCES.md), changes a saved result, for those inputs only. `table_model_pages.json.gz` has pages after layout. The checks that have `--save-fixed` use it in place of LiteParse's, `compare.py` for Markdown only | `--save-fixed`, by name |

`compare_packages.py` runs `dump_package.py` and `dump_package.mjs`, which call one package each. On a Mac it needs
`scripts/without_mac_fonts.sh` in front too: with the fonts of the system, 10 more calls differ from LiteParse than on Linux.

## Build LiteParse
Check out https://github.com/run-llama/liteparse at commit `4ba3c654a1177ed95095e466ad752c1296e0540b`. With the full paths of
`vendor/lib` and `vendor/include` here:

```sh
export PDFIUM_LIB_PATH=.../vendor/lib PDFIUM_INCLUDE_PATH=.../vendor/include
cargo build --release -p liteparse --no-default-features
```

Add `--features tesseract` for `compare_tesseract.py`, and `--features ocria-nano` for `compare_ocria.py`. Each `dump_*.rs` in
`scripts` is an example to put into that checkout; the comment at its top says how to build it.

## Files written by scripts
Edit the script, not the file.

| File | Script |
|:---|:---|
| `tables.blood` | `gen_tables.py`, which needs `rustc` |
| `file_signatures.blood` | `gen_signatures.py` |
| `code_pages.blood` | `gen_code_pages.py` |
| `asian_letters.blood` | `gen_asian_letters.py`, from a checkout of PDFium |
| `bidi_tables.blood` | `gen_bidi_tables.py` |
| `cmyk_colors.blood` | `gen_cmyk_colors.py`, from a checkout of PDFium |
| `encoding_tables.blood` | `gen_encoding_tables.py`, from a checkout of PDFium |
| `letter_tables.blood` | `gen_letter_tables.py`, which asks the PDFium in `vendor/lib` |
| `letter_ways.blood` | `gen_letter_ways.py`, from a checkout of PDFium |
| `tessdata_files.blood` | `gen_tessdata_files.py` |
| `language_words.blood` | `gen_language_words.py`, which downloads word lists of Tesseract |
| `standard_fonts.blood` | `gen_standard_fonts.py`, which needs PDFium's source and freetype-py |

`setup.sh` runs `build_tesseract.sh` and `build_resvg.sh`. The settings of the first are those of the crate tesseract-rs.
`tesseract_lines.patch` makes Tesseract read several lines at once, with the same results, and bloodparse doesn't link against one
built without it. `tesseract_pictures.patch` speeds up what it does before reading, `tesseract_loading.patch` loads its language
data faster, `tesseract_network.patch` speeds up the steps between the matrix products of its networks, and
`tesseract_scripts.patch` puts a table in order that it reads to tell the script of a page
and leaves out memory it never uses for that, all also with the same results. `tesseract_covered.patch` leaves out lines whose words the merge would drop, as the
page's own text covers them, and `tesseract_quiet.patch` messages that nobody can act on, or that come again for each language tried.
`tesseract_languages.patch` keeps what the data of Japanese and Chinese sets from changing how pages in other languages are read. The second pins resvg and two of its parts to LiteParse's versions, so change them
together with the reference; `resvg_licenses.py` collects their licences.

On Linux it then runs `build_start_libraries.sh`, or goes on without it where that fails. It makes `vendor/start/lib`, which programs here
are linked with first, so that a small Office file isn't kept waiting for what only PDFs need. PDFium and libm are loaded at the first call
of one of their functions (`start/late_library.S`, on arm64 `start/late_library_arm64.S`, and `start/late_library.c`), and Tesseract and the
C++ library prepare themselves in `TessBaseAPICreate` (`start/tesseract_start.c`), so no C++ code may run before that. `readelf -d bp`
should name only `libc` and `ld-linux`. After a change to `build_tesseract.sh` or `start`, run `setup.sh` again.

On a Mac it runs `build_start_library_mac.sh`, which only makes PDFium load late (`start_mac`): that is what takes long there, as
PDFium brings some 600 of the system's libraries with it. `otool -L bp` should name only `libc++` and `libSystem`. The program looks for
`libpdfium.dylib` beside itself first, and then in the `vendor/lib` that it was built with, which `build_packages.sh` takes out.
