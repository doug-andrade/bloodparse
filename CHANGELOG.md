# Changelog

What a user would notice, newest first. Before 1.0, names and options can still change. The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added
- `bloodparse mcp FOLDER...`, a [server for AI agents](docs/usage.md#for-ai-agents-an-mcp-server) by the Model Context Protocol. An agent can list,
  read and search the documents in the folders that you name, one by one or all at once, and look at their pages, but reach no other file. It works over stdin and stdout
- A warning for each page of a scan that the built-in OCR was unsure of, so that many words may be wrong, and for one that shows
  writing of which OCR could read hardly anything. Old scans with many such pages take about 2% longer for it
- A document that takes longer than 5 minutes or more than 4 GB of memory is stopped, with an error that says so, and a batch goes on with
  the next file. Each page that OCR reads adds 60 seconds. `--timeout` and `--max-memory`, or `BLOODPARSE_TIMEOUT` and
  `BLOODPARSE_MAX_MEMORY`, set other limits, and 0 takes one away. The Python and Node packages have them too
- bloodparse can be built on Linux on arm64, such as NVIDIA's Jetson and DGX Spark, and gives the same text, Markdown and JSON as
  on x86-64. Only the last digit of a slanted text's angle, which `--extract-text-metadata` shows, depends on the C library, as it
  does on x86-64. There is no download for it: [CONTRIBUTING.md](CONTRIBUTING.md#set-up) says how to build it

### Changed
- Markdown and layout blocks cut text into paragraphs, titles and lists in a new way. Paragraphs without a gap between them no longer run together, and more titles are
  found, such as those of sections of laws. On pages that it wasn't made with, those with every paragraph cut right went from 58 to 229 of 426 and from 225 to 583 of 993.
  Markdown of a PDF takes about 11% more processor time for it. `--old-paragraphs`, and `old_paragraphs` or `oldParagraphs` in the packages, brings back the old way.
  A later version will drop it
- Scans in other languages are read in their language without being told, page by page. Before, every scan was read as English unless
  `--ocr-language` named another, so a Russian or Japanese one came out as nonsense. The data for a language is downloaded the first time a page needs it,
  3 to 16 MB for most, and without a connection a warning names the language. Such a page takes at least twice as long as before. Clear English scans
  take as long as they did, but poor copies and handwriting can take longer and need 11 MB once, to see that they aren't in another script.
  `--ocr-language eng` brings back the old way. The option's default is now `auto`, in the packages too
  ([more](docs/usage.md#scans-in-other-languages))
- Tables in Markdown and layout blocks are found in a new way. It finds more tables of text, and takes fewer lists, charts and columns of text for tables.
  `--old-tables`, and `old_tables` or `oldTables` in the packages, brings back the tables of 0.2. A later version will drop it
- With `--target-pages`, or `--max-pages` under 100, damage to parts of the PDF that these pages don't use is no longer reported

### Fixed
- Scans in Japanese, Chinese and Thai no longer have a space after every word or character
- Code in a font that joins signs, such as JetBrains Mono, Fira Code or Cascadia Code, keeps all its characters. Before, "!=" could read "=",
  and "--all" read "-all", in PDFs from Chrome, LibreOffice and Typst
- The numbers and names of a drawn chart are written as a few lines of text in Markdown and layout blocks. Before, they often became tables,
  titles and rules, and could take in the text beside the chart
- Drawn tables on pages with text turned in the margin, such as those of the US Code of Federal Regulations, keep their names, columns and rows,
  and pictures there keep their place in the text. Before, they came first
- In tables, names of groups of rows ("Unpaid obligations:") have a row of their own, names with years above financial tables are their header,
  rows that were packed into one are parted, also where the drawn lines only part the columns, and words that a line end had cut ("re-sponse") are whole
- Tables of the US Code of Federal Regulations and the Federal Register, and of many papers made with LaTeX, which draw the lines between columns
  anew for each row, keep their names and each row whole, with all lines of its cells, and notes in their cells are marked as raised
- Tables with lines between all rows but none at their sides, such as model cards and those of many leaflets, are read by their lines, with
  the titles between their rows. Cells that Word shades line by line stay one cell
- Numbers in drawn tables are no longer left out because they look like page numbers
- Wide drawn tables with few marks in them are tables, and column names set sideways in their cells are kept
- A label that stands once for several rows spans them, and a table's own top and bottom line gives no `---` beside it
- Rows of tables that were written as two halves are one row, and a bold title inside a cell gets a row of its own
- Running text beside lists of names, such as in the Congressional Record, and lists of places no longer become tables
- Numbers below each other in the middle of a page, such as in a chart, are no longer dropped from Markdown and JSON as if they numbered lines
- The grid lines and axes of a chart no longer strike through the numbers and names that they cross, such as "~~40~~"
- Python reports the directory name when given a folder instead of a document, before starting a parser process
- ":" and ">" between small letters in a font for code are no longer read as "ti" and "ft", as in "servercoretilatest" for
  "servercore:latest"
- When the program crashes while it reads a large folder and goes on, it no longer says twice that a file is done. No file was lost or wrong
- Forms whose labels take several lines beside a value of one are tables in Markdown more often, with each value beside its whole
  label. Before, a telephone number with spaces, or a white line between labels and values that only shows in shaded rows, could leave
  all labels before all values, or a value in the middle of its label
- A program that was built on an older Linux (binutils 2.38 or before, such as Ubuntu 20.04 and 22.04) crashed on the first page that needed
  the built-in OCR. The packages were never affected

### Speed
- A few pages of a large PDF (`--target-pages`, or `--max-pages` under 100) come much sooner and take less memory: one page of a 32 MB yearbook
  takes 0.07 s, before 0.80 s, and a fifth of the memory. The file is no longer read from start to end for them. How much
  it helps depends on the file: with some, memory falls by up to 63% and the time stays about the same

## 0.2.0 - 2026-12-30

### Added
- Excel files whose formulas have no saved results, as scripts write them: common formulas, such as SUM, IF and VLOOKUP, are worked
  out without LibreOffice. A file with any other formula still goes to LibreOffice
- `--ocr-data fast`, and `ocr_data` and `ocrData` in the Python and Node packages: the built-in OCR reads with Tesseract's smaller language
  data. Scans take about half the processor time, and less memory, with a download of 4 MB in place of 15 for English. It is worse on old scans and tiny print,
  so the default stays as it was
- `--ocr-cache DIR` (`ocr_cache` in Python, `ocrCache` in Node) keeps what OCR read in a folder of your choice, so that parsing the same
  pages again takes a fraction of the time: 25 scanned pages took 24.8 seconds and then 0.4. Off by default, as the files have the text
  of your documents

### Changed
- JSON of Word, Excel and PowerPoint files comes straight from the file, as Markdown and text do, in milliseconds and without LibreOffice.
  JSON is what the Python and Node packages give by default. **Each page has its text, but no longer text items**, as such a file
  doesn't say where its words stand. It says `"has_places": false` then, and the packages warn who looks for them: `--office-reader libreoffice` (`office_reader="libreoffice"`, `officeReader:
  "libreoffice"`) gives them as before. Nine files took 0.002 to 0.032 s of processor time and 9 to 17 MB, where
  LibreOffice's way takes 0.5 to 7.2 s and 148 to 512 MB. `parse_batches` reads such a file directly too, in every format
- **Built with Blood 0.0.28.** A Blood project that uses bloodparse needs that version too, and `source: .Blood` in each of its grants for
  bloodparse: [packages/blood](packages/blood/README.md) shows them
- **Older Office files (`.doc`, `.xls`, `.ppt`), RTF, OpenDocument (`.odt`, `.ods`, `.odp`), CSV and TSV files are read directly too,** in milliseconds and
  without LibreOffice. Headings, lists with their numbers, tables, links, notes and comments are kept, as in `.docx`, `.xlsx` and `.pptx` files.
  `--office-reader libreoffice` gives what it gave before, and files of Office 95 and before still need LibreOffice. In seconds:
  - a typical `.doc` file takes 0.002 where it took 0.41, a `.ppt` 0.002 where it took 0.45, an `.odp` 0.003 where it took 0.64, and an
    `.odt` 0.002 where it took 0.58
  - an `.xls` file of 4.7 MB takes 0.02 in place of 13, and 25 MB of memory in place of 200. Tables wider than a page come out whole, and
    formulas show the results saved in the file
  - an `.ods` file of 60,000 rows takes 0.2 in place of 13, and 48 MB in place of 325
  - an RTF report of 2.9 MB takes 0.02 in place of 7, and 12 MB in place of 237
  - a CSV file of 50,000 lines takes 0.03 in place of 7, and 15 MB in place of 227. Every value stays as it is in the file, where columns ran
    together, long numbers lost digits and `00123` became `123`. Semicolons, tabs, `|`, UTF-16 and Windows-1252 work too

### Fixed
- With an OCR server and no `--num-workers`, 0.1.1 could lose pages when the server refused requests because too many came at once,
  most of all with status 529 (overloaded). Now a page that the server refuses while there are more at once than at first is sent again,
  and the number stays at the first one for the rest of the run
- A number of 16 digits in an Excel file that is just under a 5 at its end, such as 0.7030407620656315, is shown as Excel shows it,
  0.703040762065631 and not ...632
- Ticked and empty boxes of older forms in Word files, and what was chosen from a list, no longer vanish from Markdown and text where the
  program that saved the file also marked an empty text for them
- BMP pictures whose header lists the bits of the colours and of the transparency apart (compression type 6) are read. They were
  refused

### Speed
- The package for the browser reads PDFs with bloodparse's own reader by default, with the same output: in Node the 11 PDFs of the
  benchmark take 27 to 57% of the processor time to plain text, and 500 other real files 59% (72% to Markdown). Small files that our
  reader has to leave to PDFium take about 5% longer. `pdfReader: "pdfium"` goes back to PDFium
- Table models and ocria-nano take less processor time and memory, with the same output: a scanned page of the tests went from 1.7 to
  1.2 seconds and from 310 to 244 MB, and Apple's 10-K with a made-up table model from 345 to 212 MB
- On Linux, `batch-parse` reads small files at once by itself in folders of 300 files or more, for 2 to 4 MB more memory. 500 PDFs of a
  few pages to Markdown took 0.8 s in place of 2.3 on 4 cores. Folders of longer files take as long as before
- A PDF with the same logo, or note in the margin that is a picture, on page after page isn't read by the built-in OCR for it on each:
  NIST SP 800-53 with its 492 pages takes under half the time. Few files gain
- The built-in OCR takes 15 to 23% less processor time, with the same words, places and confidences
- The command `bloodparse` that `pip` installs starts several times faster
- Programs that start at the same time, such as one for each document in Python or Node, download Tesseract's file for a language
  once and not once each
- PDFs of more than 8 MB that are mostly pictures, such as papers with photos, are read by bloodparse's own reader too, with the same
  output
- Less memory on Linux: what PDFium lets go of is given back at once. With OCR, 39 large PDFs took 10% less in all and none took more, and with
  PDFium's reader digital PDFs take 9 to 28% less, for 1 to 4% more processor time

## 0.1.1 - 2026-12-30

### Added
- `BloodParse` is the main name of the class in the Python, Node and browser packages. `LiteParse` keeps working: it is the same
  class
- A warning when a document has more pages, sheets or slides than are read, 1,000 unless `--max-pages` says otherwise: on stderr, in the
  JSON output and in the packages. Before, the rest was left out without a word

### Changed
- **More pages at once go to an OCR server (`--ocr-server-url`) by default.** The number begins as before, with one for each processor core
  but one, and doubles up to 32 while the server answers as fast as at first and no more memory is needed. It goes back when the server
  slows down or refuses a page. If yours limits or bills by the number of requests at a time, `--num-workers` keeps a fixed one. The
  Python and Node packages always have a fixed number

### Fixed
- `brew install` no longer asks for a current Xcode on a Mac
- `install.sh` puts the old installation back when an update is interrupted between moving it away and moving the new one in
- LibreOffice no longer runs on by itself when bloodparse is stopped in the moment it starts it, which happened now and then on a
  busy machine

### Speed
- The package for the browser is smaller: 11.9 MB in place of 13.5, or 3.9 in place of 4.3 compressed with Brotli
- Pages with dense charts and maps take about half the processor time to Markdown: one paper went from 22.3 to 11.6 seconds, another from
  6.9 to 3.3, with the same output. Long scans with stored text take 10 to 15% less with PDFium
- Less memory with the built-in OCR on Linux: 10% over 70 real PDFs, and up to 20% for a paper of 15 pages, for 3% more processor time
- Long manuals and standards of 8 to 32 MB take about half the processor time to plain text and JSON, and less memory: the Intel manual of
  5,364 pages went from 9.1 to 4.0 seconds and from 373 to 331 MB, with the same output
- Pages on which only some text has no meaning, such as the letters of one font, take the built-in OCR less time, on some a quarter of
  what it was: it leaves out lines whose text the page keeps anyway. The output is the same
- Less memory with an OCR server: a quarter less with 3 requests at once, and about a third of what it was with 32. The next
  page is drawn while the server reads
- The Python and Node packages make the text items of a page only when they are asked for. Several PDFs to Markdown at once in
  Python (`pool_size`) take about half the time, and the calling program needs about half the memory

## 0.1.0 - 2026-12-29
The first version, with the behaviour of LiteParse 2.26.0. [ROADMAP.md](ROADMAP.md) has what is missing.

### Added
- `parse` and `batch-parse`: PDF to text, JSON and Markdown, with layout, tables, headings, lists, links, bookmarks and math set
  by TeX
- OCR for pages that need it: built-in Tesseract, a server of your own, or ocria-nano if you have its models
- `is-complex` and `--complexity`: which pages need OCR, and why
- `screenshot`: pages as PNG files
- Office files, through LibreOffice, and PNG, JPEG, GIF, BMP, TIFF, WebP and SVG files
- Word files as Markdown and text without LibreOffice, in milliseconds: headings, numbered lists, tables, links, equations, notes
  and comments
- PowerPoint files as Markdown and text without LibreOffice, in milliseconds: titles, lists, tables, the numbers of charts, the
  words of diagrams, speaker notes and comments
- Excel files as Markdown and text without LibreOffice, in milliseconds: each sheet with its name, tables, links and comments, and
  numbers as Excel shows them. `--office-reader libreoffice` goes back to LibreOffice, and `--include-hidden` reads hidden cells
- bloodparse's own reader of PDFs takes the place of PDFium for the text of the pages that it understands in full, with the same output.
  `--pdf-reader pdfium` goes back to PDFium for all
- Extras: annotations, form fields, the structure tree, vector graphics, XFA packets and image files
- `--extract-blocks`: the headings, paragraphs, lists, tables and figures of each page, with their boxes
- `--table-model`: tables found by a neural network in LiteParse's format. No weights come with it
- Damaged PDFs: files that were cut short or partly overwritten give the text that is left, and a warning names the pages that may
  lack some, on stderr, in the JSON output and in the packages
- A page that crashes PDFium or takes it longer than a minute when it is drawn for OCR loses only its OCR, with a warning, where it ended the
  whole parse
- An install script, and packages for npm and pip that run on Linux from glibc 2.28 on and on macOS
- A package for the browser, to build yourself, and a library for other Blood projects
- A skill that teaches coding agents to read documents with bloodparse: `npx skills add doug-andrade/bloodparse`
- macOS on Apple Silicon, next to Linux on x86-64. Text whose font isn't in the PDF can come out a little differently there, as
  in LiteParse
- A text under `/ActualText` with a byte order mark inside keeps its own place and width, as in LiteParse, and isn't joined with its
  neighbours

### Different from LiteParse
- Bugs of LiteParse that are fixed here; [DIFFERENCES.md](DIFFERENCES.md) lists each
- Pages that show only text, lines and boxes aren't read by the built-in OCR, which made up letters such as "Il" from them
- Pages in Thai, Arabic, Hindi and other scripts keep their own text where OCR set to English would replace it with nonsense
- SVG files don't show pictures from other files, unless `--svg-linked-pictures` is given
- Markdown and text of a Word, Excel or PowerPoint file come from the file itself, not from a PDF of it
- Tables of numbers keep their rows and columns in Markdown more often, where LiteParse puts several rows in one cell or finds no
  table
- In a table whose boxes are all drawn, each box is one cell in Markdown, also with several lines of text, and boxes over several
  columns or rows are merged cells
- In a table with a line after every row, the text between two lines is one row in Markdown, also with several lines of text
- Tables of text without drawn lines, such as lists of people, terms or signatures side by side, are tables in Markdown more often
- Names over several columns, and headings of several lines, are read whole more often in tables of numbers
- Tables of text that were cut in pieces, or had a row for each line of a cell, are read as one table in Markdown more often
- Rows of numbers that shared one row get a row each in Markdown, and names or numbers right beside a table are a column of it
- Cells of tables keep their links in Markdown, and charts are written as text instead of as tables
- Columns of text are read one after the other more often, where LiteParse mixes their sentences: beside figures, under titles, on
  drawn backgrounds and on slides. Signature blocks side by side come one signer after the other
- Two columns that each hold tables, as in budgets, are read one after the other, and their rows no longer end up in one table
- A bold paragraph is no longer cut into a heading and the rest, which lost the links in its first lines
- Letters that LiteParse loses or mixes up are read: accents drawn as signs of their own, Hindi, Thai, Bengali and pointed Arabic
  as browsers print them, small capitals, old-style figures, Greek of the Symbol and Mathematical Pi fonts, and files saved again
  by Preview on a Mac. The line beside a large first letter is no longer lost
- The hidden text of a scan is kept if it looks as good as what OCR reads, says the same, and none
  of it is blacked out or covered in the picture
- Scans with stored text, such as old newspapers, dictionaries and directories, are read in the order in which that text was
  stored (Markdown), so close columns and lines that lie askew are no longer mixed, and justified lines aren't taken for tables
- Fewer paragraphs, footnotes and last lines of references are taken for running headers and footers and lost
- Contracts typed in a font such as Courier are read as text, not as code, and clause numbers keep their space ("2.1 Term")

### Speed
- Less memory: 6 to 20% for scans read with the built-in OCR, and about 10% for long PDFs as Markdown
- Word, Excel and PowerPoint files and PDFs made to be slow by names that collide in a table of the program no longer are: a
  Word file of 1 MB took a minute and takes a third of a second. Other files take as long as before
- The WebAssembly package reads documents that need much memory with up to a third less time in Node, and somewhat less in Chromium
- On Linux the program starts about a millisecond sooner: PDFium is loaded only for files that need it. Small Office files take
  a bit more than half the time
- The program in the packages for Linux reads small Office files in 5 to 10% less time, 0.1 to 0.2 milliseconds: what files
  need of it now stands together. For the same reason it needs 3 to 6 MB less memory for each file, Office or PDF
- On a Mac the program starts about 2 milliseconds sooner in the same way: small Office files take about 40% less time, and small PDFs
  half a millisecond more. The peak memory that the system shows is about 5 MiB lower for Office files and 6 MiB higher for PDFs
- PDF to plain text takes less time than with LiteParse on each of the 11 PDFs, and on the 57 contracts together, that it was
  timed on. That was on one machine
- The built-in OCR takes about half the time, with the same words
- Short PDFs with a page for the built-in OCR take about 40% less time if there is little to read, as its language data loads faster
- Slides and pages with little text no longer wait for OCR when they show only text, lines and boxes: lecture slides of 123
  pages went from 1.6 to 0.5 seconds
- Scans whose hidden text is clearly good take a quarter to a third of the processor time, as OCR reads only five lines of each page
- A long scan fails after about five minutes when the OCR server was down all that time, not after over a minute for every
  three pages
- Pages with little for the built-in OCR to read, such as slides, go through it faster: what Tesseract does before it
  reads took 39 ms of processor time a page and takes 9 on a set of slides, with the same words
- Slides and reports in which the built-in OCR looks at many pages with little text take about half the time
- Long PDFs to Markdown take up to a sixth less time on 4 cores, as several pages are laid out at once
- A few pages of a long manual with thousands of bookmarks come up to 16 times sooner
- PDFs with many drawn lines take less time as text and JSON, which no longer read what they don't show: 15 to 20% less for
  a report with charts and for a map, 5 to 10% for other files. Markdown gains 2 to 4%
- Long tagged PDFs to text and JSON take up to half the time
- A page with thousands of colored shapes with white borders is read faster: one of county maps went from 155 to 16 seconds
- Charts drawn with very many lines are read faster: one such paper went from 61 to 8 seconds
- Topographic maps, and other pages with thousands of drawn lines, take a third to two thirds less time
- Reading a long PDF in small batches from Python or Node (`parse_batches`, `parseBatches`) takes up to 7 times less
  processor time where no page needs OCR: the first 400 pages of a manual of 5,364, one at a time, went from 31 to 5 seconds
- `batch-parse --jobs N` reads several files at once. With 4 jobs on 4 free cores, folders took a third to half of the time, but
  scans with many pages hardly gain, as OCR already uses all cores
- The program in the packages for Linux takes 5 to 10% less processor time on PDFs that have text, without OCR, and the one for
  macOS 4 to 9% less on all but very short ones
- PDF to Markdown takes a tenth to a third less processor time, with the same output
- PDFs with text then need another 3 to 17% fewer processor instructions, to Markdown and to plain text, with the same output,
  counted on five of 16 to 121 pages
- PDF to Markdown takes another 5 to 21% less processor time with `--pdf-reader auto`, and the 11 PDFs of the benchmark in one
  run 635 ms in place of 755, with the same output. Pages with drawings of thousands of lines gain most
- PDFs with text take 7 to 17% less processor time to plain text, measured on five of 71 to 849 pages, as most letters
  need fewer checks
