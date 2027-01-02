# Roadmap

Line counts are LiteParse's Rust without its unit tests.

## Done
- [x] Call PDFium from Blood with no C glue
- [x] Text and JSON equal to LiteParse's, byte for byte, on all 18 fixtures (2 of those have no text without OCR)
- [x] Core types and config
- [x] Extraction
- [x] Layout
- [x] Text and JSON output, and the command line
- [x] Markdown, equal to LiteParse's on every fixture that has it saved

## 1. Text and layout
Done when `.txt` and `.json` match `fixtures/expected`, or each difference is explained here.
- [x] Core types and config (`types.rs`, `config.rs`, about 1,500 lines)
- [x] Extraction: fonts, rotation, clipping, encoding repair, form values (`extract.rs`, about 6,500), with
      links, underlines, right-to-left order and tagged structure. Text items and page fields equal LiteParse's
      on every fixture (`scripts/compare_items.py`)
- [x] Math set by TeX, turned into LaTeX (`tex_math/`, about 2,500). Text and JSON were also equal on 72 papers from
      arXiv
- [x] The lookup of unknown glyphs by their outline, in the database that `LITEPARSE_FONT_DB_DIR` names
      (`font_db_resolver.rs`, `glyph_resolver.rs`). Checked by `scripts/compare.py` with `fixtures/shapes`, whose
      database is made up, as LiteParse publishes none. LiteParse's debug output (`LITEPARSE_DEBUG_GLYPH`) is left out
- [x] The opt-in extras: image files, vector graphics, annotations, form field and structure tree lists, XFA packets,
      and the document metadata, which LiteParse gives its library callers but not its command line (parts of
      `extract.rs`, `parser.rs` and `acroform_repair.rs`). Checked by `scripts/compare_extras.py`. LiteParse reads
      two things with lopdf, and Blood's `pkg/pdf` does here: the XMP metadata, and form fields the file's catalog
      doesn't list. `pkg/pdf` reads no encrypted files, so PDFium makes a decrypted copy in memory first. Both equalled
      LiteParse's on 676 generated PDFs encrypted in every usual way. Damaged files can differ, see the end
- [x] Layout: lines, columns, spacing (`projection.rs`, about 6,500, with `figure_cluster.rs` and the grid search
      of `markdown_layout/tables.rs`). Text, items, lines, regions and figures equal LiteParse's on every fixture
      (`scripts/compare_layout.py`)
- [x] Text and JSON output, bookmarks, page selection, passwords, going on after a page that fails, and the commands
      `parse` and `batch-parse` (`output/`, `parser.rs`, `main.rs`, `batch_output.rs`). Checked by `scripts/compare.py`.
      The walk through the bookmarks turns back where one leads to itself, where LiteParse never ends
- [x] macOS on Apple Silicon: the program, OCR with both engines, the table models and the Node and Python packages. With the
      system's fonts hidden, as they change what PDFium measures (`scripts/without_mac_fonts.sh`), the checks give what is
      saved from Linux. With them, output equals that of LiteParse built on the same Mac, but for the bugs fixed here. Tried
      on one Mac, with macOS 27. Not tried there: a real LibreOffice, only its stand-in, and building the WebAssembly package

## 2. Markdown
`markdown_layout/`, about 16,700 lines. Done: every `.md` matches `fixtures/expected`, byte for byte.
- [x] Text rules: emphasis and links, paragraphs, lists, headings, horizontal rules, running headers and footers, line
      numbers in the margin (`inline.rs`, `paragraphs.rs`, `lists.rs`, `headings.rs`, `hr.rs`, `repetition.rs`), with
      the types of blocks and the parts of `tables.rs` that every search for tables shares. What each rule says about
      each page and line equals LiteParse's on every fixture (`scripts/compare_signals.py`), and did on 20 papers from
      arXiv and thousands of generated PDFs and pages
- [x] Tables without drawn lines (`tables.rs`, to line 4010). The tables equal LiteParse's on every fixture
      (`scripts/compare_text_tables.py`), and did on 34 papers from arXiv and thousands of generated pages
- [x] Tables with drawn lines (the rest of `tables.rs`). The tables found equal LiteParse's on every fixture
      (`scripts/compare_ruled_tables.py`), and did on 16 papers from arXiv and thousands of generated pages
- [x] Writing blocks, and cleaning up tables (`blocks.rs`, `table_fix.rs`). Its output equalled
      LiteParse's for the blocks LiteParse finds in the fixtures and 32 papers from arXiv, and for thousands of
      generated ones.
- [x] Putting pages together, and turning Markdown on (`classify.rs`, `cross_region.rs`, the Markdown stages of
      `stages.rs`). Checked by `scripts/compare.py`, also on generated PDFs (`fixtures/markdown`). The output equalled
      LiteParse's on 36 papers from arXiv and about 4,700 generated PDFs, but for two on which LiteParse itself aborts, and
      the blocks of each page, with their boxes and items, on 7,000 altered documents. Left out: debug output
- [x] The list of layout blocks (`--extract-blocks`, `layout.rs`): headings, paragraphs, list items, tables with a box for each
      cell, code, rules and figures, with the text items each was read from, also for turned and slanted pages, with OCR
      and with a table model. All blocks equal LiteParse's on every fixture (`scripts/compare_blocks.py`) and did on 1,137
      other PDFs, papers and generated ones, but where a bug that is fixed here changes them
      ([DIFFERENCES.md](DIFFERENCES.md)). In the Node, Python and WebAssembly packages too. Left out: making a result from
      blocks that the caller brings (`parse_from_blocks`), which only LiteParse's Rust library offers, and debug output

## 3. OCR
`ocr_merge.rs`, about 3,300 lines, with parts of `render.rs`, `parser.rs` and the `ocr` folder.
- [x] Which pages need OCR and why (no text, a scan, hidden or garbled text, text drawn as shapes), and how hard the
      layout is: `--complexity` and the command `is-complex`. Checked by `scripts/compare_complexity.py`, and the output
      equalled LiteParse's on 16 papers from arXiv and about 5,500 generated PDFs
- [x] Clearly good hidden text of a scan is kept after reading five lines of the page (`clear_hidden_text.blood`), where
      LiteParse reads it whole, but only with the built-in OCR. See [DIFFERENCES.md](DIFFERENCES.md#reading-order-read-better)
      for what it can't notice.
      With little text, the scan is still read beside it, which is worth its time: on 12 of 78 such pages, from the
      test sets and from books and typed letters on archive.org, that found more, and on 11 it was real, such as the
      name under a letter or a whole verse
- [x] Rendering pages: the command `screenshot`, screenshots for library callers with solid rectangles and form fields
      drawn in, and pixels for OCR with the specks taken off 1-bit scans (`render.rs`, `despeckle` in `ocr_merge.rs`).
      Files and pixels equal LiteParse's on every fixture (`scripts/compare_screenshots.py`), and did on 750 generated
      PDFs. Left out: the hidden command `image-bounds`. The pinned PDFium is built without JavaScript, so a
      form whose scripts fill it in is drawn as the file has it, in LiteParse too
- [x] Merging what OCR read into the text of the page, setting slanted scans straight and turning sideways ones, with
      the two tests with skewed OCR words that layout and Markdown left out. The pages after merging and after layout,
      and the Markdown, equal LiteParse's on made-up cases (`scripts/compare_ocr_merge.py`), and did on 12,500 more.
      Left out: debug output
- [x] Turning OCR on: the client for an OCR server with retries and duplicate requests, painting over the page's own
      text, and several requests at once (`ocr/http_simple.rs`, `render_pages_for_ocr`, `parser.rs`). The requests, with
      the picture in each, the output, the messages and the exit code equal LiteParse's on every fixture with a page for
      OCR (`scripts/compare_ocr.py`, against a stand-in server), and did on about 220 generated PDFs. No real OCR
      server was tried. Left out: OCR of page pictures that a library caller brings (refused with a message), proxies, debug
      output, and `image_rects` for library callers. `https` relies on Blood's TLS package, which is unaudited and speaks
      only TLS 1.3. The small differences that are left are listed at the end
- [x] Built-in OCR with Tesseract, so scans work without a server (`ocr/tesseract.rs`). It is the same version, built with
      the same settings. Checked by `scripts/compare_tesseract.py`: the output, the messages and the exit code equal
      LiteParse's on every fixture with a page for OCR, and did on 120 generated PDFs and 18 made-up scans of papers.
      Differences: language data is checked against a known hash, downloaded once for all pages, and downloaded for
      scripts too (`script/Latin`), and the messages about a failed download are in other words. Proxies are ignored for
      it
- [x] LiteParse's other OCR engine, ocria-nano (`ocr/ocria/`, about 5,000 lines), which finds lines and reads them with
      models in ONNX Runtime, and is used by itself once its models are installed. LlamaIndex's models have a licence that
      isn't an open source one, so none come with this and there is no command to download them. With made-up models,
      `scripts/compare_ocria.py` finds the same results as LiteParse's in 112 readings of pictures and 9 parses, with a page that is read in tiles. With
      LlamaIndex's own they were the same on 165 pictures, among them made-up pages in 12 languages, and in the parses of
      14 PDFs. No photos or scans of real paper were tried. Left out: `lit models`, which downloads the models, `lit serve`,
      which shares the engine over HTTP. Messages about missing models are in other words

## 4. Other files
- [x] Office files: Word, Excel, PowerPoint, OpenDocument, RTF, CSV and more, which LibreOffice makes a PDF of first, as in
      LiteParse (`conversion.rs`). Files on stdin are told apart by their bytes, by the rules of the crate file-format
      that LiteParse uses. Checked by `scripts/compare_office.py`: with a stand-in for LibreOffice, the arguments, output,
      messages and exit codes are equal, and so is the type of about 1,060 made-up files. With LibreOffice 24.2, JSON
      and Markdown equalled LiteParse's for 164 Word, Excel and PowerPoint files from Apache POI's tests. With
      `--password`, 8 of 11 protected files there open, and none in LiteParse. On stdin,
      sound, video and programs can go by another type in the message that refuses them. What is better on purpose is in
      [DIFFERENCES.md](DIFFERENCES.md)
- [x] Pictures: PNG, JPEG, GIF, BMP, TIFF, WebP and SVG files become a PDF of one page, as in LiteParse
      (`image_pdf.rs`). PNG and TIFF, with fax, LZW, deflate and PackBits data, are read by ports of the Rust crates
      that LiteParse uses, GIF, BMP, WebP and odd JPEG files by Blood's package `image`, and SVG by the Rust library
      resvg, as in LiteParse. Its build needs Rust, bp itself doesn't. Checked by `scripts/compare_pictures.py`: of 190
      made-up files, damaged ones among them, 186 give the same pixels, the same page and the same JSON, or are refused
      by both. In the other 4, TIFF files with JPEG data, samples differ by 1. In others of that kind, whose colours are
      stored at a lower resolution, some at the edge of a small strip or tile differ by up to 20, and one with cut-off
      JPEG data can be refused. What else doesn't match: a damaged lossy WebP file that LiteParse still shows something
      of is refused, and so are GIF frames, WebP and BMP files, and strips of JPEG data in TIFF files, of more than 67
      million pixels, where LiteParse goes up to 134 or 178 million. The words for damaged files are other ones. PNM,
      DDS, ICO, HDR, EXR, QOI and farbfeld files, which LiteParse reads only if they have the extension of another
      picture, are refused. SVG files show no pictures out of other files, unless `--svg-linked-pictures` is given

## Speed and memory
- [x] Less memory and faster pictures, with the output unchanged. PDFium reads a file from the disk as it needs it, where
      the whole file was held in memory; it is still read whole for form fields (as in LiteParse) and for the document
      metadata (where LiteParse reads it piece by piece). PNG rows are filtered 32 bytes at a time, and images shown more
      than once are found by a hash
- [x] The search for columns looks at each text once, not again in every region, and sorts a page once (`cut_text.blood`), with
      the output unchanged: 3 to 9% fewer processor instructions for six documents to Markdown (counted before the letters
      of a page went faster)
- [x] Memory for the search for figures and columns no longer grows with the size of the page.
- [x] Less memory at the peak, with the output unchanged. A page's picture for the built-in OCR kept four times the memory it
      needed while Tesseract read it. For Markdown of 16 pages or more, what reading and layout let go of is given back to the
      system before the next step, whose tasks would take new memory. A file over 8 MB is opened again after about 4 MB of its
      pages, not 8. With pictures of the pages it stays at 8, as what PDFium drew before changes later ones. On 4 cores: five
      real scans went from 213 to 175 MiB (LiteParse 187), Apple's 10-K as Markdown from 51 to 47 (50), 11 documents in one
      run from 107 to 96 (98) and a volume of the CFR from 359 to 275 (296). That takes 1 to 3% more time for Markdown of the
      11 documents and of a file of 13 MB, and none that could be measured for the others
- [x] Less memory while an OCR server reads, with the output unchanged. A page's picture and PNG are let go of once its
      request is written, the request isn't copied for each attempt, and PDFium draws into the picture that is sent, where
      a copy was made. With more than one request at once, the next page is drawn while the server reads. A made-up scan
      of 30 pages, with a server that takes half a second a page, went from 79-83 to 58-59 MiB with 3 requests at once and
      from 46-48 to 36-37 MiB with one; 300 pages with 32 at once went from 620 to 223 MiB. With 3 at once the 30 pages took
      5.7 s in place of 6.1
- [x] An OCR server gets more pages at once while it keeps up, where no `--num-workers` is given, with the output unchanged and
      no more memory than before (`request_pace.blood`; [DIFFERENCES.md](DIFFERENCES.md) has the rules). On Linux the large
      blocks of such a run also go back to the system as they are freed. With a server that takes half a second a page: a
      made-up dense scan of 300 pages took 43 s in place of 60, with 56 MiB in place of 83; on one core 100 pages took 37 s in
      place of 58, with 44 MiB in place of 48; 100 pages with little on them took 6 s in place of 18, with 32 MiB in place
      of 50. A server that reads one page after the other, or refuses more than a few, took no longer than before
- [x] A run no longer waits for hours for an OCR server that is down: once the server has refused every connection for five
      minutes, the pages left are sent once instead of ten times. A scan of 100 pages fails after 312 seconds, not 2,291;
      one of 12 pages takes the same 270 as before. Any answer, error or dropped connection in the run turns this off;
      see [DIFFERENCES.md](DIFFERENCES.md)
- [x] `batch-parse --jobs N` reads N files at once, each in a process of its own, and writes the results in the order of the
      files. On 4 cores, 4 jobs took 1.3 s in place of 3.2 for 11 papers and reports to Markdown, 0.9 in place of 2.6 for 2,000
      PDFs of a page or a few, and 1.2 in place of 3.2 for 12 scans of one page, with two to three times the memory. It
      needs free cores, many files of a like size, and little OCR within a file: 6 scans of 6 pages took 19 s in place of
      21, as OCR already uses all cores
- [x] `batch-parse` without `--jobs` reads small files that need neither PDFium nor OCR nor another program at once, in one
      process, from 300 files on. To Markdown on 4 cores, 500 PDFs of a few pages took 0.83 s in place of 2.26 (peak memory 32 MB
      in place of 29), and 1,473 took 2.94 in place of 7.17 (41 and 37), with 8 to 14% more processor time. 899 longer ones (20 to 400 KB) gained nothing. Without the limits that keep memory down it was 2.5 times as fast, but took up to twice the memory.
      Folders of 100 or 200 files would take 1 to 5 MiB more than before, so they are read as before. So are those on a
      Mac, where the memory in use can't be told in the same way
- [x] Markdown with `--extract-images` no longer slows down with the square of the pictures shown again. A made-up PDF of
      1,000 pages took 22.2 s of processor time with the same 20 small pictures on each page, and now takes 3.3 s; with 40
      pictures it was 46.3 s and is 3.3 s. With one logo on each page it is 3.0 s instead of 3.8 s
- [x] Blocks of one colour in a page's picture (`detect_screenshot_rects`, an option of the Node, Python and WebAssembly
      packages that is off unless asked for) are found in time that grows with the number of pixels, also under a slanted
      edge. A screenshot of a 960 x 540 pt slide with one large triangle took 621 ms at 150 dpi and takes 31, and of one
      of 1920 x 1080 pt 5.5 s and 0.12 s. Ordinary pages take about as long as before
- [x] A folder that keeps what OCR read (`--ocr-cache`), so that pages parsed again skip it, with the output unchanged. A made-up scan
      of 25 pages took 24.8 s and then 0.4, the GPT-3 paper 3.5 s and then 1.2 (4 cores), with less memory. The pages are still
      drawn, as their picture says what is the same. Our own, and off by default, as the files have the text of documents
- [x] The built-in OCR takes about half the processor time, with the same words, boxes and confidences to the last bit:
      Tesseract reads 12 lines of a page at once, as its weights don't fit in the processor's cache and were read again
      for each line (`scripts/tesseract_lines.patch`). Where there are fewer pages than workers, those left over help with
      the lines. On 4 cores with AVX-512 and pages of 150 dpi, one scanned page went from 7.3 to 2.8 s, 6 pages from 6.2 to
      3.5 s and 25 from 34 to 18 s. Not for several languages at once, nor for language data other than "best"
- [x] Pages with the same picture for OCR, byte for byte, are read once by the built-in OCR or ocria-nano, and the others get what was found
      (`same_pictures.blood`), such as pages with the same logo beside text that is painted over
- [x] The built-in OCR, and ocria-nano, leave out pages that show nothing but text the PDF already gives, lines and boxes. In
      43 PDFs, mostly slides, reports and papers, that is 259 of the 816 pages that went to OCR. Their Markdown stays the same
      but for 5 pages of one set of slides, which lose what OCR made up from formulas, such as "Il" for "i = 1". In 1,788
      single pages of three public test sets it is 66 of 1,018, all with the same Markdown. As text, on 4 cores, least
      time of 5 runs: 123 lecture slides took 0.54 s in place of 1.55, 33 of a talk made with LaTeX 0.13 in place of 0.21, and
      a court opinion 0.23 in place of 0.28; 49 slides with pictures gain next to nothing. To see that no box is filled with a pattern,
      a page is drawn small twice, as PDFium can't tell without drawing the pattern as large as the file says it is, up to
      2 GB. A page with a picture, a curve or a dashed line goes to OCR as before. An OCR server still gets every page.
      Known and rare: words in a pattern are still missed where the box is cut into strips under 2 points high (`LEAST_PAINTED`)
- [x] Scans whose hidden text is clearly good are no longer read whole by the built-in OCR. It reads five lines of each page,
      and the text is kept if it has their words. On a busy 4-core machine a scanned book of 568 pages (Origin of Species)
      went from 790 to 212 s of processor time. Not for text in which fewer than 90% of
      the letters are in words, nor where something is covered in the picture; `DIFFERENCES.md` says what gets through.
      Asking for 95% was tried, for a journal page whose headings are misread (olmOCR-bench `02e31046…page_2`), and left:
      of 69 pages from other scans with a share near that only 2 changed, and neither got better. A better rule would also have to compare how
      many words each reading has
- [x] What the built-in OCR does with a whole page before it reads goes faster over the white of the page, with the same
      words, boxes and confidences to the last bit (`scripts/tesseract_pictures.patch`): turning it into black and white,
      looking for drawn lines and finding outlines. On 123 lecture slides at 150 dpi, whose own text is painted white
      first, this took 39 ms of processor time a page and takes 9; reading what is left took 15 and takes 14. Scans full
      of text gain next to nothing
- [x] Text in scripts that OCR isn't set to read, such as Thai, Arabic or Hindi, is no longer replaced by what an English OCR
      makes of it (`unread_scripts.blood`). Known: a page whose font mixes several scripts up, as some in Telugu and Bengali
      do, is still replaced, and neither text is of use there. `is-complex` still calls all these pages garbled
- [x] The built-in OCR loads its language data for English in about 25 ms in place of 75, and in 9 in place of 73 if the program did
      so before, with the same results (`scripts/tesseract_loading.patch`). Tesseract made a table of characters that look
      alike each time, which only its engine from before version 4 reads, and copied the data more often than it needs. Every PDF with a page for OCR
      gains this once per worker, so short ones gain most: of 3,303 PDFs, the 1,327 that took 0.08 to 0.4 s of processor time went from
      0.144 to 0.083 s in the middle
- [x] The built-in OCR loads its language data, 15 MB for English, once for each page that is read at the same time, and no
      longer for every page. That saves about 0.1 s of processor time a page, about half of it where there is little text to
      read, as on slides and most pages of born-digital reports. On 4 busy cores, in processor time: 123 slides of a lecture
      took 19.4 s and take 8.6 s, 49 slides of another 9.9 and 5.2 s, a report of the IPCC 6.7 and 3.6 s. Dense scans gain
      little. Data that also has the engine from before Tesseract 4 is still loaded for every page, as that engine learns from
      each page and could read the next one differently. Nothing is kept from one document to the next
- [x] `--ocr-data fast` has the built-in OCR read with Tesseract's smaller language data. 16 scanned pages took 26.2 s of processor time
      and take 12.9, a scan of 12 dense pages 38.1 and 18.2 (13.8 and 7.2 s from start to end), and 11 digital PDFs to Markdown 25.4 and
      17.5, with up to 38% less memory. It isn't the default, as old scans and tiny print are read worse. Left: sharing the lines of a single page between
      processor cores, which is done only with the data `best`, and scores in other languages than English
- [x] Reading a few pages of a long manual no longer waits for its bookmarks. The first page of Intel's manual (5,364 pages,
      4,106 bookmarks) as text takes 0.12 s in place of 1.85 s, as text doesn't show them, and as JSON or Markdown 0.48 s.
      It needs a million bookmarks times pages, a file of at most 32 MB that isn't encrypted, and a page tree without
      mistakes; others are read as before
- [x] The tags of a PDF are read only for Markdown and `--extract-blocks`, which use them (`--extract-structure-tree` reads its own).
      PDFium goes through most of the document's tags again on each page. Text of the first 1,000 pages of Microsoft's MS-XLSB
      took 10.1 s of processor time and takes 4.3 s; 2,000 made-up pages with all tags in one list took 24.6 s and take
      4.1 s. Untagged files gain nothing, and Markdown still pays for its tags
- [x] White lines over colored shapes, as in maps and heatmaps, are looked up among the shapes near them, and no longer
      among all on the page. Without OCR, in processor time: a page of county maps in a paper (arXiv 2506.02303, 12,900
      shapes) took 17 s as text in place of 185, made-up maps of 16,000 and 32,000 regions 0.3 and 0.8 s as Markdown in
      place of 3.0 and 10.7, and page 25 of the Llama 2 paper 0.45 s in place of 0.62. At 1,000 regions it saves 0.01 s
- [x] Markdown blocks: rules that can fail at once do so before texts are taken apart, with the output unchanged: 5 to 11% fewer
      processor instructions for six documents to Markdown (counted before the letters of a page went faster)
- [x] Letters, formulas and tables are read with less work once more, with the output unchanged: what a text object or a row
      shares is looked up once, middle values are found without sorting, and most words need one look to tell that they are
      no number. With our own reader 7 to 14% fewer processor instructions for five documents to Markdown and 8 to 17%
      fewer to plain text; with PDFium 5 to 10% and 3 to 10% fewer for three of them
- [x] Drawings, the check for damage, tables and layout take less work, with the output unchanged: the lines of a drawing are
      put in order by sorting numbers, the check unpacks a sound stream the quicker way, long numbers of drawings are read
      the quick way, and a table's readings that can't win are given up early. On 4 cores without OCR, the 11 PDFs of the
      benchmark to Markdown in one run took 635 ms in place of 755 with `--pdf-reader auto` and 2.22 s in place of 2.31
      without it. Peak memory stayed the same or fell by up to 1.4 MiB. Handing out the pages with the most text first was
      tried and left out: no gain that could be measured, and 1.1 MiB more for Apple's 10-K
- [x] Charts drawn with very many lines are read faster, with the output unchanged, as lines that are already joined to a
      figure aren't compared with each other again. A made-up page with 4,000 curves (196,000 lines) took 0.25 s of
      processor time instead of 9.2 s. Real papers gain where they have such charts: one with large network diagrams took
      0.8 s instead of 1.3 s, the Llama 2 paper about 15% less, most others the same
- [x] Table models and ocria-nano with less work around the models, with the output unchanged. Of a page's picture only what the
      model gets is kept once 16 pages are drawn, where 2 MB a page waited for it; the pictures are made with fewer steps, the picture layers of a model
      in LiteParse's format go row by row, and a script's model is opened for its first line. With LlamaIndex's models one scanned page took 1.2 s
      of processor time in place of 1.7 and 244 MB in place of 310, six took 7.6 in place of 10.0 and 635 MB in place of 695. With
      made-up models, Apple's 10-K took 212 MB in place of 345 with OCR on, and 197 in place of 332 without
- [x] A smaller module for the browser: HarfBuzz, which PDFium uses only to leave letters out of fonts it saves, isn't linked in, as nothing asks
      for that. 13.5 MB went to 11.9, and with Brotli 4.31 to 3.91
- [x] Four slow spots on pages with thousands of lines and boxes, found by timing 4,218 real PDFs, with the output unchanged: white borders are
      looked up only if they may be rules, crowded lines are joined into figures spot by spot, two halves of a cut table are ruled out
      sooner, and filled cells are gone over once. In processor time to Markdown, arXiv 2506.02303v1 went from 22.3 to 11.6 s,
      2607.28494v2 from 6.9 to 3.3 s and a map of Brooklyn from 1.64 to 0.96 s. PDFium also loads the text of a scanned page
      once in place of twice (10 to 15% less on long scans)
- [x] Text items in the packages are made when they are first asked for. In Python that work holds the lock that all threads
      share, so a pool of programs waited for it, also where only the Markdown was wanted. Apple's 10-K to Markdown in a pool went from
      0.95-1.18 to 0.50-0.58 s a file, the calling program's own processor time from about 0.29 to 0.02 s and its peak from about 180 to 83 MB
- [x] Finding what is underlined, struck through or linked compares only what is at the same height. Topographic maps, with
      thousands of drawn lines and texts on a page, took 3.4, 3.5 and 4.9 seconds of processor time and take 1.0, 1.0 and
      2.0; two with fewer lines gained about a third. Ordinary documents take as long as before
- [x] The program in the packages for Linux is built with link-time optimization (`scripts/build_release.sh`), with the
      output unchanged. On five digital documents of 71 to 849 pages, without OCR and on a busy machine, the median
      processor time fell by 6 to 11%, and by 20% for Apple's 10-K as text, which is
      partly noise: a second measurement gave 7% for it and 5 to 10% in all. The program is 0.6% larger, and building it from nothing took 268 s of processor time in place of 165. `blood build -o ./bp` stays as
      it was
- [x] The program in the packages for Linux has the functions that most files need side by side (`scripts/order_functions.py`), with
      the output unchanged. Eight small Office files took 0.1 to 0.3 ms less, of 1.7 to 3.9. Peak memory is 3 to 6 MB lower: 5.4 MB in place
      of 8.7 or more for a small Word file, 49 to 51 in place of 53 to 55 for Apple's 10-K without OCR. About 0.4 ms of the start is left against
      blooddoc, a smaller program. Part of it is tables with addresses in them (268 KB, such as names of glyphs and parts of the
      OCR and SVG libraries), which the system fills in at every start
- [x] The program in the packages for macOS is built with link-time optimization too, by Apple's own linker, with the output
      unchanged. On one Mac (M2 Pro), without OCR, 11 PDFs took 5% less time as text and 8% less as Markdown, Apple's 10-K
      7 and 9%, 40 contracts 4 and 7%, and a large Excel file 8%. A one-page PDF gains 1%, and a scan nothing, as its time goes
      to Tesseract. The program is 1% smaller. Building it from nothing takes 63 s in place of 6
- [x] Formulas are looked for only on lines with letters of a formula font, and sizes are counted, not sorted, with the output
      unchanged: 7 to 22% fewer processor instructions for four papers to Markdown (counted before the letters of a page
      went faster)
- [x] What the chosen output doesn't show is no longer read, with the output unchanged: lines, pictures and the colours of text
      for plain text and JSON, unless an option or a formula needs them, and tags other than headings for Markdown. Each page's
      objects are listed once, not up to six times. Without OCR, in processor time as text (LiteParse / before / after): a
      Federal Reserve report with charts 298 / 234 / 186 ms, a map 2.45 / 0.94 / 0.73 s, the tax guide IRS 17 1.77 / 1.12 /
      1.02 s, Apple's 10-K 390 / 322 / 293 ms and the GPT-3 paper 289 / 230 / 217 ms. Markdown runs 2 to 4% fewer
      instructions on the same files. Callers of the library still get everything
- [x] A long PDF that the Python and Node packages read in batches (`parse_batches`, `parseBatches`) stays open between
      them, where each batch opened it again. The first 400 pages of Intel's manual (5,364 pages) as text took 31 s of
      processor time one page at a time and take 4.6, five at a time 8.5 and 3.0, and 25 at a time, the default, 3.3 and
      1.7. NIST SP 800-53 as Markdown, 200 pages one at a time, went from 10.5 to 2.1 s. An annual report of 121 pages
      gains a tenth to a quarter, and nothing at 25. It needs at least four batches, a file of at most 32 MB that isn't
      encrypted, small pages and a page tree without mistakes, and nothing that draws a page or fills in forms: a table
      model, screenshots, image files or form fields. Others are opened for each batch as before, and so are a file that
      was changed since and a damaged one, unless a rebuilt copy is read, which stays open like any other. After about 1
      MB of its pages a document is opened again, so that memory stays low. It can still take more than before: 84 MB in
      place of 44 in the worst case seen
- [x] Markdown copies lines less often and goes through each text fewer times, with the output unchanged. Without OCR, in
      processor time on a busy machine: Apple's 10-K (121 pages) went from 547 to 468 ms, the GPT-3 paper (75) from 410 to
      353 ms, IRS Publication 17 (142) from 2,454 to 2,244 ms and a volume of the CFR (849) from 4,932 to 4,330 ms. Plain
      text gains next to nothing
- [x] Finding tables turns away what can't be one before it is built, groups crossing rules once for a page, and keeps cells in
      flat lists, with the output unchanged: 8 to 15% fewer processor instructions for five documents to Markdown (counted
      before the letters of a page went faster). A made-up sheet of 50,000 cells went from 14.9 to 1.1 s
- [x] Finding tables makes fewer lists and reads a page's words once, with the output unchanged. With the step above, in
      processor time (LiteParse / before / after): Apple's 10-K 500 / 580 / 502 ms, the GPT-3 paper 422 / 529 / 409 ms, the
      BERT paper (16 pages) 162 / 205 / 158 ms, a contract (18) 68 / 58 / 48 ms, IRS Publication 17 2.26 / 3.60 / 2.34 s and
      the volume of the CFR 4.13 / 6.97 / 5.11 s, which still takes longer than with LiteParse
- [x] Most letters of a PDF go on in the run of the one before, and are added to the text without the checks that can't
      change anything there (`extend_run.blood`), with the output unchanged. In processor time, to plain text without
      OCR: Apple's annual report (121 pages) 245 ms in place of 276, the GPT-3 paper (75) 215 in place of 233, a report
      of the Federal Reserve (71) 197 in place of 237, IRS Publication 17 (142) 0.94 s in place of 1.02, and a volume of
      the Code of Federal Regulations (849) 1.87 s in place of 2.23. Not on pages with right-to-left letters, nor for
      slanted lines or with `--extract-text-metadata`
- [x] Layout and Markdown of several pages at once, on all cores or `--num-workers`, from 8 pages on. PDFium still
      reads the pages one after the other, which is most of the time, so this helps Markdown more than text. Without
      OCR, on 4 cores of a busy machine, Apple's 10-K (121 pages) took 0.37 s as Markdown in place of 0.45 and 849
      pages of US regulations 4.4 s in place of 5.1; as text both took about as long as before. It takes up to 6% more
      processor time and about a third more memory for the text of very long files (107 to 146 MiB at 849 pages, where
      LiteParse takes 199). One core gains and loses nothing

## LiteParse's own bugs
- [x] Those noticed while porting are fixed; see [DIFFERENCES.md](DIFFERENCES.md). Three change results saved from
      LiteParse for five made-up inputs, which are checked against results of our own in `fixtures/fixed`

## Small differences from LiteParse that are left
What a user would notice first comes first. Fixes of LiteParse's bugs are in [DIFFERENCES.md](DIFFERENCES.md) instead.
- `https` to an OCR server needs TLS 1.3, and proxies are ignored. That is up to the HTTP and TLS packages of Blood.
- The headers `Host`, `Content-Length` and `Transfer-Encoding` can't be set for an OCR server; a message says so. Blood's
  client writes them itself.
- Errors are worded for people. LiteParse prints Rust's own form, such as `Error: Pdf(FileNotFound)`, where this says
  `Error: PDF error: file not found`. Exit codes are the same. The help and the usage line under an error are laid out by
  Blood's command line package, and hints such as "a similar argument exists" can name another option.
- Damaged PDFs: `pkg/pdf` and lopdf forgive different mistakes. Of 1,339 generated PDFs with random damage, 6
  differed in the XMP metadata, 4 of 1,000 in form fields, and 2 of 339 in the page. Damaged files that are
  encrypted too differ more often: 27 of 538 that opened, most with form fields listed here and not by LiteParse, 19 of
  them the same before encrypted files had their forms repaired. Only porting lopdf would close this.
- XMP metadata packed with LZW or ASCII85 comes out packed, as `pkg/pdf` can't unpack those. PDFs rarely pack it so.
- An OCR server's error is named by the usual name of its status, not the server's own words, as Blood's client doesn't
  tell them. Broken JSON from it is reported at the same place in other words, and accepted where the broken part isn't
  used or is half of a character in two parts (`\ud83d`).
- Characters such as `|` and `[` in an OCR server's address are sent percent-encoded, which servers read the same.
- `-0.0` stands for `0.0`, or the other way round, in some numbers of slanted pages read by OCR. Seen only in made-up pages
  with corners exactly at 0.

## Later
- [x] Comparison with LiteParse and six readers written in Blood: speed, memory, size, build times and accuracy, in [BENCHMARKS.md](BENCHMARKS.md), measured by
      `scripts/benchmark.py` on Linux x86-64, with a smaller table from a Mac
- [x] Comparison of the Python package with PyMuPDF4LLM and MarkItDown: size, speed, memory and accuracy, in [docs/python-tools.md](docs/python-tools.md),
      measured by `scripts/compare_python_tools.py`
- [x] LiteParse's table models (`table_model/`, about 8,500 lines, with `resegment.rs` and their parts of `stages.rs` and
      `classify.rs`): `--table-model FILE` has a small neural network find tables, columns, the reading order, headings
      and running lines. Weights in a `.bin` file run in Blood, and `.onnx` files in ONNX Runtime, which is loaded only
      then. The licence of LlamaIndex's own weights isn't an open source one, so none come with this. What models
      with made-up weights read and find, and the output, equal LiteParse's on the fixtures
      (`scripts/compare_table_model.py`) and did in 155 runs on real documents; with LlamaIndex's weights the output
      was the same on 45 PDFs. Scores differ in their last digits, so a score right at a limit could go the
      other way. Left out: settings for experiments (environment variables), a model or page pictures that a library
      caller brings. A model that can't be read is ignored in
      both, with a warning here, and so is one whose parts don't fit together, where LiteParse mostly crashes
- [x] Node and Python packages for Linux on x86-64 and macOS on Apple Silicon, with the interface of LiteParse's own (`packages/`). They run the program,
      through its hidden command `serve`. About 7,400 calls gave what LiteParse's packages give, field by field
      (`scripts/compare_packages.py`), but for five made-up PDFs whose results differ on purpose. Left out: `models`;
      [packages/README.md](packages/README.md) has the smaller differences. For Linux from glibc 2.28 on, with an archive,
      an install script and a Homebrew formula ([docs/releasing.md](docs/releasing.md)). Released as 0.1.0, 0.1.1 and 0.2.0
- [x] A test on real documents: the 510 contracts of CUAD (9,348 pages, almost all digital). Text, JSON, Markdown, with and
      without OCR, and the extras equalled LiteParse's on every one. Two faults that both had are fixed here since, see
      [DIFFERENCES.md](DIFFERENCES.md): typed contracts shown as code, and clause numbers stuck to their titles. 98 old
      scans were scored since, and are read badly ([docs/accuracy.md](docs/accuracy.md#scans)). Photos are hardly tested
- [x] A library for other Blood projects, which depend on it from Git, as Blood has no central registry. The program and the
      WebAssembly module are packages of their own in the workspace (`program`, `wasm`), since Blood refuses their code in
      a package that is fetched. `scripts/test_blood_package.sh` builds a sample project against it. What Blood 0.0.28 can't do:
      native libraries don't come with a package, so [packages/blood/README.md](packages/blood/README.md) says how to build
      them, and ONNX Runtime can't be used from one. No version is tagged
- [x] A WebAssembly package for browsers and other JavaScript hosts, with PDFium in the same module (`crates/liteparse-wasm`):
      parsing, `isComplex`, batches of pages, search, and OCR by the caller's engine with a preview of each page. Checked by
      `scripts/compare_wasm.mjs`: what it gives equals what LiteParse's own WebAssembly package gives on every PDF in
      `fixtures` and 173 made-up pictures, and did on 3 papers from arXiv and 112 generated PDFs, but for bugs that are
      fixed here. For 4 more pictures, JPEG inside TIFF, some pixels differ by 1. It runs in Chromium, on the page and in a
      worker (`scripts/check_wasm_browser.mjs`); other browsers were not tried. Left out: the engine ocria-nano with its
      table model, and SVG files. Small differences are listed in
      [packages/wasm/README.md](packages/wasm/README.md). It isn't published, and for a document over 1 MB
      it asks for 128 MB of memory at once, as JavaScript looks for garbage each time it grows. It reads PDFs with our own reader
      by default since that gave the same as PDFium on 900 PDFs: 500 real ones took 12.7 s of processor time in place of 21.5 as text, and
      36.0 in place of 49.8 as Markdown
- [x] Faster plain text: characters, fonts and spaces are looked up less often, and what only Markdown, layout blocks and
      the reasons for OCR need is left out of a parse to plain text or JSON. On 11 PDFs (ten papers and Apple's 10-K of
      2024) plain text took 0.73 to 0.90 times as long as LiteParse, where it took 0.92 to 1.18 times before. For 57 of
      the CUAD contracts in turn it took 0.70 to 0.73 times as long, before 1.03. What it gives didn't change. Markdown
      of the 10-K takes 0.96 times as long as LiteParse, before 1.19
- [x] A faster start on Linux, for small Office files: PDFium, Tesseract, the C++ library and libm are only loaded or prepared for
      files that need them, and cores are only counted for PDFs. On 114 Word, Excel and PowerPoint files from Apache POI's
      tests, Markdown took 1.7 ms at the median, where it took 3.1 before. The Blood program bloodling takes 1.9 ms as released
      (0.1.0-beta.1) and 1.8 built from its source of 2026-12-28, so the two are close. That was on one machine; on others the
      times and the gaps differ. What bloodparse gives didn't change
- [x] A faster start on a Mac: PDFium is only loaded for files that need it, as it brings some 600 of the system's libraries. On one
      Mac (M2 Pro) ten small Word files took 38 ms, where they took 63 before, one run of the program each. Loading PDFium later
      takes a little longer: a one-page PDF went from 8.7 to 9.2 ms. What bloodparse gives didn't change.
      The peak of resident memory went from 15.0 to 9.7 MiB for a Word file, but from 18.8 to 24.5 for a one-page PDF and from 34 to
      40 for 121 pages to text. Of these 6 MiB, 0.2 are the program's own (its "footprint"). The rest are pages of the system's
      libraries that all programs share, which macOS reads when it loads a library later. Apple's `-delay-l` and the other ways
      of `dlopen` that were tried cost the same
- [x] A test of accuracy: words, reading order and tables on 1,788 real pages with known answers, for bloodparse, LiteParse
      and four other programs (`scripts/accuracy.py`, [docs/accuracy.md](docs/accuracy.md)). It finds the most words, and
      scored the same as LiteParse then. Weak: rows of tables squashed into one cell, OCR in place of good text, and columns
      close together read across
- [x] Tables of numbers that lost their rows or weren't found (`number_tables.blood`), the first part that is our own and not
      LiteParse's. It finds columns by the numbers below each other, on the whole page. [DIFFERENCES.md](DIFFERENCES.md)
      has the details
- [x] A second round on tables: those of text (`aligned_tables.blood`), headings of several lines, tables cut in pieces, links in
      cells, and charts kept out. Still weak: headings with names of groups on several levels, and pages set aside for the
      test score lower than those it was made on
- [x] Reading order: columns beside figures, under titles, on drawn backgrounds and on slides, signature blocks side by side, good
      hidden text of scans, and words of OCR joined to lines. After this first round, on all pages of the accuracy test the order is now about level with
      pdfblood's: ahead on olmOCR-bench (86.4 to 85.3) and ParseBench (76.5 to 76.4), behind on opendataloader-bench (98.4 to
      98.9). On the 40% of pages set aside pdfblood is still ahead on all three. Markdown of the 510 contracts takes about 3%
      longer than before. Still weak: wrong letters, which cost more than the layout now, and tables without lines whose cells
      are long sentences, which can come apart (contracts 052, 393 and 408). [DIFFERENCES.md](DIFFERENCES.md) has the details
- [x] A second round on reading order, made on new documents: columns that were torn are read as the page draws them, justified lines
      with wide spaces stay whole, running text over drawn lines is no table, and letters that were lost are read (loose accents,
      Hindi and other scripts, small capitals, fonts renumbered by Preview, the line beside a large first letter). Now ahead of
      pdfblood on olmOCR-bench, also on the pages set aside (89.8 to 87.3), and a little behind on those of ParseBench (77.3 to
      78.3) and opendataloader-bench (98.0 to 98.5). Still weak: tagged forms and brochures, lists of contents with dotted
      lines, vertical Chinese and Japanese, and numbers of lines in transcripts. An idea for later: a dark bar along the page's edge
      isn't the side of a table. It was tried and left out, as it helped no page of the tests
- [x] Smaller faults in the reading order: two columns that each hold tables, as in the appendix of the US budget, are parted, bold
      paragraphs stay whole with their links, and rows with codes aren't dropped as running headers. On 1,180 pages of yearly
      reports that changed, numbers missing from Markdown fell from 2,896 to 1,199, and those in cells of their own rose from
      154,857 to 167,205. On 24 of these pages tables have at least five such cells fewer, on 356 more
- [x] The signs that fonts for code join, such as "!=", keep all their characters (`covered_glyphs.blood`)
- [x] All tables of a page found in one way (`leftover_tables.blood`), in place of LiteParse's steps and two of ours. On by default,
      with `--old-tables` for the way before. Pages set aside gain most, and tables of text. [DIFFERENCES.md](DIFFERENCES.md) has the
      scores. Still weak: the order on the pages of olmOCR-bench set aside (84.1 to 83.3), and tables whose rows stand far apart
  - [ ] Take out `--old-tables` with the finders behind it that turned pages don't need
- [x] Text cut into paragraphs, titles and lists in our own way (`text_blocks.blood`). On by default, with `--old-paragraphs` for the way before. On pages set aside, those with every
      paragraph cut right rise from 58 to 229 of 426 and from 225 to 583 of 993. [DIFFERENCES.md](DIFFERENCES.md) has the scores
  - [ ] Take out `--old-paragraphs` with LiteParse's rules behind it, and then compare Markdown with our own saved output alone
  - [ ] Titles whose lines are read together with the text beside them
- [x] A README with pictures, drawn by `scripts/readme_images.py` from `benchmarks/results.json` and from bp's own output.
      What it said about files, OCR and options in detail is in [docs/usage.md](docs/usage.md)
- [x] Damaged PDFs: text is rescued from files that were cut short, overwritten in places or have a wrong table of contents, and
      a warning names the pages that may lack some ([docs/usage.md](docs/usage.md#damaged-files)). PDFium still reads
      the pages, from a copy whose list of pages, table of contents and lost fonts are written anew. Left out: finding
      damage within encrypted files, repairing pictures, a page whose own commands are lost while the text they place is
      still there, and wrong bytes in a font's list of what its codes mean
- [x] Our own reader for Office files, faster and with less lost than LibreOffice's PDF of them gives, for Markdown and text.
      Pictures of pages and options that need pages still go through LibreOffice.
  - [x] Excel (`.xlsx`, `.xlsm`): sheet names, tables, numbers as Excel shows them, merged cells, links, comments, text
        boxes and titles of charts. Hidden sheets, rows and columns are left out unless asked for. Tried on 373 files from
        Apache POI's tests: 350 are read, and the 23 others are damaged, protected or made to do harm
  - [x] Excel formulas without a saved result, as scripts write them: the common ones are worked out here, all in a file or none
        ([docs/usage.md](docs/usage.md#excel)). In 1,112 real workbooks that
        Excel saved, 835,318 results were compared with Excel's own: 42 differ, in the last of 15 digits only, and 14 texts have
        a decimal point where a European Excel wrote a comma. A sheet of 400,000 rows takes 1 second, not 60. Left out, so for LibreOffice: dates from functions, SUMIFS, COUNTIFS and other functions, names, and formulas for several cells at once
  - [x] Word (`.docx`, `.docm`): headings, lists with their numbers, tables, links, equations as LaTeX, text boxes, notes,
        comments, and headers and footers once. Tried on 131 files from Apache POI's tests: 116 are read, and the 15 others
        are damaged or protected
  - [x] RTF: the same as for Word. Tried on 188 files, 42 from Apache Tika's tests and 146 Word files that LibreOffice saved as RTF:
        184 are read, one is cut off, and three have Japanese text in an old encoding, which LibreOffice still reads
  - [x] PowerPoint (`.pptx`, `.pptm`): titles, lists with their bullets and numbers, tables, links, charts with their numbers,
        the words of diagrams, speaker notes and comments. Tried on 99 files from Apache POI's tests: 87 are read, and the
        12 others are damaged or made to do harm
  - [x] JSON, which the packages ask for unless told otherwise: the text of each page, without places. Who needs places asks for
        `--office-reader libreoffice`, or for word boxes or blocks. Three made-up files of each kind, `--no-ocr`, with all programs that `bp` starts:
        a Word file of 205 pages takes 0.007 s of processor time and 12 MB in place of 4.1 s and 258 MB, a sheet of 12,500 rows 0.032 s and
        16 MB in place of 3.1 s and 189 MB, and 500 slides 0.010 s and 10 MB in place of 4.2 s and 512 MB
  - [x] CSV and TSV: values as they are in the file, whatever separates them. 3,000 made-up files give the same values as
        Python's `csv` module
  - [x] Word 97 to 2003 (`.doc`): the same as for Word. Tried on 193 files from Apache POI's and Tika's tests: 165 are read, and the others are
    of Word 95 and before, have a password or are damaged. For 125 the Markdown is the same as from the `.docx` that LibreOffice made
    of them
  - [x] Excel 97 to 2003 (`.xls`): the same as for `.xlsx`, but for descriptions of pictures. Tried on 403 files from Apache POI's
        tests: 382 are read, and the 21 others are damaged, protected or older
  - [x] OpenDocument texts (`.odt`): the same as for Word. Tried on 162 files, most of them Word files from Apache POI's tests that LibreOffice
        saved as `.odt`: 160 are read, one has a password and one is no such file. For 150 the Markdown is the same as from the `.docx` that
        LibreOffice made of them
  - [x] OpenDocument spreadsheets (`.ods`). Tried on 399 of those files, which LibreOffice saved as `.ods`
  - [x] OpenDocument presentations (`.odp`): the same as for `.pptx`. Tried on 208 files, most of them PowerPoint files from Apache POI's
        tests that LibreOffice saved as `.odp`: all are read. For 197 the Markdown is the same as from the `.pptx` that LibreOffice made of them
  - [x] PowerPoint 97 to 2003 (`.ppt`): the same as for `.pptx`, but for the numbers of charts. Tried on 147 files from Apache POI's tests:
        125 are read, and the others are older, have a password or are damaged. For 104 the Markdown is the same as from the `.pptx` that
        LibreOffice made of them
- [x] A page that can't be drawn costs only its OCR, not the document (`program/draw_guard.blood`). Of pdf.js's 1,136 test files,
      PDFium crashes on `jpx_numcomps.pdf` while it draws it for OCR, and takes longer than two minutes for
      `tiling-pattern-tiny-steps.pdf` and `tiling-pattern-tiny-steps-large.pdf`, in LiteParse too. The program then starts itself again
      without drawing that page, so other files take no longer. Left out: screenshots, pictures for table models, and pages that
      crash PDFium while their text is read
- [x] Limits on time and memory by default, on Linux and Mac, in batches and the Python and Node packages too (`program/limits.blood`).
      Ordinary files take no longer than before on Linux. Left out: LibreOffice's memory, files that use up the stack, the library
      for other Blood projects, and WebAssembly
- [x] A server for AI agents by the Model Context Protocol (`bp mcp`, `program/mcp_server.blood`), for files on the same computer, over stdin and
      stdout. Left out: files that need LibreOffice, and showing hidden sheets, rows and slides: the agent is only told how many there are
- [x] The language of a scan is found by itself (`find_language.blood`). Of 259 scans from the web that it wasn't tuned on, 109 are now read in another language
      than English, two of them in a close but wrong one, and the other 150 come out as before. About ten of those are in another language that it missed
  - [ ] Pages turned on their side or upside down, and scripts that Tesseract's data for scripts doesn't know, such as Georgian
- [ ] Less OCR for pages where only a few characters have no meaning, such as the apostrophes of one font. The whole page is read again for
      those
  - [x] Tesseract leaves out lines whose words are dropped for the page's own text, with the same output: page 8 of arXiv 1512.03385
        takes 0.9 instead of 3.2 s
  - [ ] Keep a line of which one character has no meaning. All of it goes now, so on page 28 of arXiv 2005.14165 most lines have to be read
        (2.7 s)
- [ ] Our own PDF reader, in place of PDFium for the text (`--pdf-reader`, [ARCHITECTURE.md](ARCHITECTURE.md#our-own-pdf-reader)). On
      by default (`auto`). Of 34,505 pages from the tests of PDF programs, contracts and other collections, it read 33,970,
      with the same characters as PDFium on every one, and left the others to PDFium (`scripts/compare_readers.py`)
  - [x] Text, also from right to left, with the fonts in the file, those that PDFium has itself and those of the machine, links,
        bookmarks, tags, lines, places of pictures, colours with a profile, encrypted files, and whether a page needs OCR
  - [x] Two pages at once, or one with `--num-workers 1`, from 8 pages on
  - [x] Long manuals and standards of 8 to 32 MB (`is_light_file`), which went to PDFium before to save memory. Without OCR, in
        processor time and peak memory: the Intel manual (5,364 pages) as text 9.1 s and 373 MB before, 4.0 s and 331 MB after, as Markdown
        20.6 to 14.1 s and 929 to 811 MB; ISO 32000 as text 1.7 to 0.7 s and 81 to 77 MB. Of 55 files of 8 to 48 MB, 8 real ones and 2 made-up
        ones go to our reader now, with 1.9 to 3.0 times less processor time as text, with less memory in every format, and the others stay with PDFium.
        Fewer than one page for each 40,000 bytes asked for, such as one page of a manual, stays with it too
  - [x] A few pages of a large file (fewer than 100): only what they use is checked for damage, not the whole file, and of files over 8 MB our reader
        holds only that. Page 3 without OCR, as text, in time and peak memory: a yearbook of 32 MB 0.80 s and 292 MB before, 0.07 s
        and 58 MB after; the Intel manual 0.31 to 0.08 s and 124 to 56 MB; a file of 47.6 MB 0.18 to 0.05 s and 137 to 57 MB. The text was the same
        for 9,893 PDFs, and for more than 30,000 damaged at random
  - [ ] Files over 32 MB, and large ones with many pictures, without more memory than PDFium takes. A document of 1,131 pages and 47.6 MB would take
        1.2 s of processor time in place of 3.9 as text, but 139 MB in place of 119, as our reader holds the whole file. For papers with
        pictures it would be enough to leave the pictures out
  - [ ] Vertical text, ready-made maps for Chinese, Japanese and Korean
  - [ ] Form fields, annotations and the other extras, image files
  - [ ] Pictures of pages, for OCR and screenshots
