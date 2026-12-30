# Changelog

What a user would notice, newest first. Before 1.0, names and options can still change. The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Changed
- **OpenDocument presentations (`.odp`) are read directly for Markdown and text,** without LibreOffice, as `.pptx` files are. Titles, lists,
  tables, links, charts with their numbers, speaker notes and comments are kept. A typical file takes 0.003 s where it took 0.64.
  `--office-reader libreoffice` gives what it gave before
- **Files of PowerPoint 97 to 2003 (`.ppt`) are read directly for Markdown and text,** without LibreOffice, as `.pptx` files are. Titles, lists
  with their bullets and numbers, tables, links, speaker notes and comments are kept. A typical file takes 0.002 s where it took 0.45, and one of 2.6 MB 0.013 s where it took 5.
  `--office-reader libreoffice` gives what it gave before
- **Files of Word 97 to 2003 (`.doc`) are read directly for Markdown and text,** without LibreOffice, as `.docx` files are. Headings, lists
  with their numbers, tables, links, notes, comments and text boxes are kept. A typical file takes 0.002 s where it took 0.41, and one of 6 MB 0.02 s where it took 19.
  `--office-reader libreoffice` gives what it gave before
- **Files of Excel 97 to 2003 (`.xls`) are read directly for Markdown and text,** without LibreOffice, as `.xlsx` files are. Tables come out whole,
  also those wider than a page, with sheet names, links and comments. Formulas show the results saved in the file. A file of 4.7 MB takes
  0.02 seconds in place of 13, and 25 MB in place of 200. `--office-reader libreoffice` gives what it gave before
- **RTF files are read directly for Markdown and text,** without LibreOffice, as `.docx` files are. Headings, lists with their numbers, tables,
  links, notes and comments are kept. A report of 2.9 MB takes 0.02 seconds in place of 7, and 12 MB in place of 237.
  `--office-reader libreoffice` gives what it gave before
- **OpenDocument spreadsheets (`.ods`) are read directly for Markdown and text too.** One of 60,000 rows takes 0.2 seconds in place of 13,
  and 48 MB in place of 325

### Fixed
- Ticked and empty boxes of older forms in Word files, and what was chosen from a list, no longer vanish from Markdown and text where the
  program that saved the file also marked an empty text for them

## 0.1.2 - 2026-12-30

### Fixed
- With an OCR server and no `--num-workers`, 0.1.1 could lose pages when the server refused requests because too many came at once,
  most of all with status 529 (overloaded). Now a page that the server refuses while there are more at once than at first is sent again,
  and the number stays at the first one for the rest of the run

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
