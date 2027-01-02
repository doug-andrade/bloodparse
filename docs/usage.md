# Using bloodparse

What each kind of file needs, what can go wrong, and the options beyond the everyday ones. To install the program and run it
for the first time, see the [README](../README.md#quick-start).

[Office files](#office-files) · [Pictures](#pictures) · [OCR](#ocr) · [Several files at once](#several-files-at-once) · [For AI agents](#for-ai-agents-an-mcp-server) · [More options](#more-options) · [On a Mac](#on-a-mac)

The options are LiteParse's: `--target-pages 1-5,10`, `--max-pages`, `--password`, `--continue-on-page-error`,
`-o FILE` and more (`./bp parse --help`).

Only the first 1,000 pages, sheets or slides are read, unless `--max-pages` says otherwise. If a document has more, a warning says how
many: on stderr, also with `--quiet`, in the list `warnings` of the JSON output, and in the results of the packages. The exit code
stays 0. A limit below 1,000 gives no warning, as whoever sets it wants just the first pages.

## Office files
Word, Excel and PowerPoint files (`.docx`, `.docm`, `.doc`, `.xlsx`, `.xlsm`, `.xls`, `.pptx`, `.pptm`, `.ppt`) are read straight from the file, without LibreOffice and in milliseconds.
So are RTF files (`.rtf`), OpenDocument texts, spreadsheets and presentations (`.odt`, `.ott`, `.ods`, `.ots`, `.odp`, `.otp`) and CSV and TSV files.

An Office file doesn't say where its words stand. So in JSON each page has the text that `--format text` gives and an empty list
`text_items`, and a sheet has its name in `page_label`. A Word document is one page, and each sheet or slide is
one. `total_pages` counts them without the hidden ones. `width` and `height` are those of the slides of a `.pptx` file, or of the
first page of a `.docx` file, and 0 for all others.

The JSON has `"has_places": false` then, which it doesn't have otherwise (`result.has_places` in Python, `result.hasPlaces` in Node),
and the command line says so on stderr, once for a batch, unless `--quiet` is given. In the packages, code that looks into `text_items` / `textItems` of such a page gets a warning:
`warnings.warn` in Python, and in Node once `process.emitWarning` with the code `BLOODPARSE_NO_PLACES`. Who only takes the text gets none, nor does
who chooses `--office-reader direct`.

**If you need the place of each word**, `--office-reader libreoffice` (`office_reader="libreoffice"` in Python, `officeReader:
"libreoffice"` in Node) has LibreOffice make a PDF first, which takes seconds, as for [all others](#all-others) and as LiteParse does.
That also happens by itself with an option about pages, such as `--target-pages`, `--extract-images`, and for a file
with a password or one that is damaged; the JSON has places then. `is-complex` and `screenshot` need pages, so they always use LibreOffice.
With `--office-reader direct` LibreOffice is never used to parse: options about pages and files that can't be read directly are errors.
A file whose text would take more than 256 MB is not read.

### Word
The whole document is one page, as the file doesn't say where its pages end. Headings come from the styles, lists have the
numbers that Word gives them, and tables, links, quotes, bold and italic text are there too. Equations become LaTeX in Markdown.
Text boxes and the numbers of charts come after the paragraph they belong to. Each header comes once, at the start, and each footer once after the text,
without page numbers. Then come footnotes and endnotes, and comments with the words they are about.

Files of Word 97 to 2003 (`.doc`) are read the same way. Those of Word 95 and before, and those with a password, still go to LibreOffice.
Fields such as the name of the file or the date show what was saved in it. Equations in them are pictures.

RTF files (`.rtf`) are read the same way. Those with Chinese, Japanese or Korean text in an old encoding, as programs before Unicode
wrote it, still go to LibreOffice.

OpenDocument texts (`.odt`, `.ott`) are read the same way too. Those with a password go to
LibreOffice.

Changes that are tracked are read as accepted. Hidden text is left out; `--include-hidden` reads it.

### Excel
Each sheet is a page. In Markdown its name is a heading, tables come apart where a row is empty, and lines of text above and below them
are paragraphs. In plain text there is a tab between columns. Numbers and dates look as Excel shows them, but for dates
in the system's own short format, which come out as 2026-03-04. Links, comments, text boxes, and the titles or descriptions of charts and pictures are there too.

Hidden sheets, rows and columns are left out, with a note that says so; `--include-hidden` reads them. Headers and footers for
printing are left out.

Files written by a program other than a spreadsheet, such as a script, often have formulas without results. bloodparse works them
out itself if it understands every one of them: `+ - * / ^ & %` and comparisons, cells and ranges of any sheet, and SUM, AVERAGE,
MIN, MAX, COUNT, COUNTA, SUMIF, COUNTIF, SUMPRODUCT, ROUND, ABS, INT, MOD, IF, IFERROR, AND, OR, NOT, CONCATENATE, CONCAT, LEFT,
RIGHT, MID, LEN, UPPER, LOWER, TRIM, INDEX, and VLOOKUP and MATCH for exact matches. It never guesses. With any other function,
with a name, or where Excel and LibreOffice give different results, LibreOffice reads the file, as it works the results out. That
is also so for a total without a number format over cells with a currency, a date or a percentage: give the total a format of its own.
If LibreOffice isn't installed, the formulas themselves are shown then, with a message that says so.

Files of Excel 97 to 2003 (`.xls`) are read the same way. Those of Excel 95 and before, and those with a password, still go to LibreOffice.
Formulas show the results that were saved in the file, where LibreOffice worked them out anew, so `TODAY()` is the day it was saved. One
without a result shows `=?` if LibreOffice isn't there to work it out. The descriptions of pictures aren't read.

OpenDocument spreadsheets (`.ods`, `.ots`), as LibreOffice and Google Sheets save them, are read the same way too. Everything looks as
the file says that it was shown, dates included.

### PowerPoint
Each slide is a page. Its title is a heading; a slide without one is called "Slide 7" in Markdown. Then come its texts, from the
top and from the left, with bullets and numbers as the slide, its layout or its master has them, and tables, links and equations.
A chart comes with its numbers as a table, and a diagram (SmartArt) with its words. Speaker notes follow under a heading of
their own, then comments with who wrote them.

The number and date of each slide are left out, and a footer comes only once. Hidden slides are left out with a note that says so,
and so are hidden shapes; `--include-hidden` reads both.

Files of PowerPoint 97 to 2003 (`.ppt`) are read the same way. Those of PowerPoint 95 and before, and those with a password, still go to LibreOffice.
Charts and equations in them are pictures.

OpenDocument presentations (`.odp`, `.otp`) are read the same way too, with the numbers of their charts. Those with a password go to LibreOffice.

### CSV and TSV
The whole file is one page with one table, whose first line is the header. Lines with one value above it become paragraphs, and after
empty lines, lines of another shape start a new table. Every value stays as the file has it: `00123` keeps its zeros and `=1+1` isn't worked out.
Only `="00123"` loses its `="`, as in Excel. Empty lines and columns are left out.

Values may be separated by commas, semicolons, tabs or `|`: the one that fits the first 100 lines best is taken, or what a first line such as
`sep=;` says. In a `.tsv` file they are tabs. Text is UTF-8, UTF-16 if the file starts with its mark, or else Windows-1252, and then a note says so.

### All others
LibreOffice makes a PDF of OpenDocument drawings and of Office files of 1995 and before first, as in LiteParse. Install it with
`apt-get install libreoffice` or `brew install --cask libreoffice`. Each file takes a few seconds, and
one that takes over two minutes is given up, or over four if it needs a password. Files on stdin work too, but CSV and
other plain text need a file name. `--password` opens most Word and Excel files that need one, but no old `.ppt` files.

## Pictures
PNG, JPEG, GIF, BMP, TIFF, WebP and SVG files are read too, as a PDF of one page: the text comes from OCR, so
`--no-ocr` finds none. Of a file with several pages or frames, only the first is read, as in LiteParse. A picture counts
as 150 dpi if a PNG or JPEG file doesn't say otherwise. One whose pixels would take more than 512 MB is refused.

An SVG file can name pictures in other files on this computer. LiteParse shows them, but here they are left out, so that
nobody can send an SVG file to see pictures they mustn't. `--svg-linked-pictures` shows them, for SVG files you trust.
Pictures inside the SVG file itself are always shown.

Some made-up SVG files would fill the memory or never finish. They are stopped at the
[limits on time and memory](#limits-on-time-and-memory). A few still crash the program, and end a `batch-parse` of one job with it.

## OCR
OCR is on unless `--no-ocr` is given, as in LiteParse, and only pages that need it are read. The engine is Tesseract
5.5.2, built by `scripts/setup.sh` with the settings LiteParse uses, so both read the same text.
A scan that already has clearly good invisible text from another OCR program keeps it, and OCR reads only five lines to check
that it says the same. With one of the other engines below, the whole page is read. So a few wrong words, or a name or an
amount that was altered in the text and not in the picture, aren't noticed. If that matters, check what comes out against the
pages. Text that is blacked out in the picture is left out, but not with `--no-ocr`, which never looks at the picture.

The text stored under a scan stays if it is as good as what OCR reads. If some of it is blacked out in the picture, OCR reads
the page instead. `--no-ocr` doesn't look at the picture, so with it blacked-out text is printed too.

Tesseract needs a file for each language, which is downloaded the first time it is used: 15 MB for English, 2 to 101 MB
for others. If several programs need it at the same time, one downloads it and the others wait. The files are kept in
`~/.tesseract-rs/tessdata`, on a Mac in `~/Library/Application Support/tesseract-rs/tessdata`, which LiteParse uses too, or in the folder that `--tessdata-path` or the variable
`TESSDATA_PREFIX` names. They come from [tessdata_best](https://github.com/tesseract-ocr/tessdata_best), and one whose hash
isn't the expected one is refused. Without a direct connection, for example behind a proxy, save the file there yourself.

### Scans in other languages
The language of each page is found by itself. A page is read as English first, and its words then tell whether it is in another
language with Latin letters. If Tesseract is unsure of what it read, it looks which script the page is in. The page is then read again with the data for its
language, and that text is only taken if Tesseract is sure enough of it. A line on stderr says so, such as "OCR read page 1 as Japanese (jpn)".

- 57 languages can be found: 45 by their common words, such as French, Polish, Russian and Hindi, and the rest by their script: Japanese, Korean, both
  kinds of Chinese, Greek, Hebrew, Thai, Bengali, Tamil, Telugu, Kannada and Malayalam. Name any other, such as Georgian, Armenian or Khmer, yourself:
  Tesseract's data for scripts doesn't know theirs.
- **Downloads.** The data for a language comes the first time a page needs it: 3 to 16 MB for most, such as 4 MB for French, 9 for German,
  14 for Spanish and Japanese and 15 for Russian. The data that tells scripts apart is 11 MB, once. A Chinese page may need about 40 MB in all, as it
  is read as Japanese, simplified and traditional Chinese to see which fits.
- **Without a connection,** the page is read as English, as if nothing were found, and a [warning](#pages-that-ocr-read-badly) names the language and its pages.
  The same happens if the connection is too slow: such downloads get at most half of the time that a document may take (`--timeout`), and 2 minutes
  at most. After a failure nothing of the kind is tried for 10 minutes, also for the other files of a batch.
- **Time.** An English scan is read once, as before, if it is clear. For poor copies, receipts and handwriting, where Tesseract is unsure and few English words come out,
  it looks for the script too, which needs the 11 MB once and takes longer. A page in another language is read twice or more and takes at least twice as long. In a long
  document in one language, pages from the ninth on begin with it.
- **More than one language.** Each page is read in one language, and English words that are clear stay in a page in another script. For pages that mix
  others, name them all.
- It can be wrong or miss a language, mostly on pages with few words, on bad scans, and between languages that are much alike, such as Spanish and Galician.

`--ocr-language fra` reads every page as French, `--ocr-language fra+eng` as both, and `--ocr-language eng` as English, as before. That
is also quicker if you know the language. An OCR server, ocria-nano and the engine of a browser aren't asked to find a language: they get `eng` unless you name another.

### With smaller language data
`--ocr-data fast` takes the files of [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) in place of those, also by the
same people. They are smaller, 4 MB for English, and need less memory. Scans take about half the processor time, and digital
PDFs, of which OCR reads only some pages, about a third less. A single page gains less in seconds, as it is then read on one processor core. On ordinary pages they were as
good in our tests, which were in English only. On old scans the order of the text was worse, and in tiny print fewer words were right. They are kept in the
folder `fast` of the one that the other files are in, also where `--tessdata-path` names that. They are downloaded and checked in the same way.

### Pages that OCR read badly
A warning names the pages of a scan whose text you shouldn't trust, on stderr, in the list `warnings` of the JSON output and in the
packages' results, as for [damaged files](#damaged-files):

- "OCR was unsure of much of the text, so many words may be wrong": Tesseract read most of the page, and its confidence is under 0.85 on
  average. Only the built-in Tesseract gives this, as nobody has tested what the numbers of other engines mean.
- "OCR could read hardly anything, though the page seems to have writing on it": often a page written by hand. An empty sheet,
  ruled paper, a title that was read and a photo don't count, but a map, a drawing or a QR code can get it too.
  An OCR server doesn't give this, as the page's picture is let go of while it reads.
- "The page seems to be in German (deu), but was read as English, as there is no data for that language": the download failed, for which the reason follows.
  The same is said if the data that tells scripts apart is missing. An English page can get that one, if it is a poor copy.

A page without a warning can still be wrong. A scan so blurred, grainy or pale that no writing stands out can come out empty and
without one. Nothing is said of tables and of the order of the text, or of pages whose text comes from
the file, and `--no-ocr` turns this off. [docs/accuracy.md](accuracy.md#warnings-of-pages-that-were-read-badly) has how many bad pages it finds.

### With ocria-nano

LiteParse's other engine, ocria-nano, finds and reads lines with small neural networks. It needs LlamaIndex's models,
which don't come with this. **They aren't open source**: read
[their licence](https://huggingface.co/llamaindex/OCRia-nano/blob/v1.5.2/LICENSE) first, which limits who may use them and
for what. LiteParse's command `lit models pull ocria-nano` downloads them, with [ONNX Runtime](https://onnxruntime.ai), to
`~/.cache/liteparse/models/ocria-nano`, and this program looks there too. The variable `LITEPARSE_MODEL_DIR` names
another folder that has `ocria-nano` in it, and `ORT_DYLIB_PATH` another ONNX Runtime library. The program runs what is in
that library.

As in LiteParse, this engine is used once both are there, and so is the table model that comes with it.
`--ocr-backend tesseract` goes back to Tesseract. `--with-tiling` reads large pages of small print in parts.

### With a server

`--ocr-server-url URL` sends the pages to a server instead, one that works with LiteParse: it gets a POST with a form
that has the page's picture (`file`, a PNG) and `language`, and answers with JSON.
`--ocr-server-header "Name: Value"`, `--ocr-language`, `--num-workers` and
`--dpi` work as in LiteParse. A request that fails is sent up to 10 times, which can take over a minute.

Without `--num-workers`, the server first gets as many pages at once as in LiteParse: one for each core but one. While it
answers as fast as with those, the number doubles, up to 32, as far as the memory goes that LiteParse's way would need.
If the server slows down, the number goes back to what worked, at the lowest the first one, and doesn't grow past that again in
the run. If it refuses a page with status 429 or an error of its own, such as 503 or 529, or drops it, the number goes back to the
first one, and the page is sent again. Give `--num-workers` for a server
that should never get more pages at once than that. The packages for Node and Python, and `--jobs`, always give a number.

`--num-workers` also limits how many pages are laid out at once, and read at once by bloodparse's own reader (two at most), without OCR too.
The built-in OCR never reads more pages at once than there are cores.

**Don't use an `https` server for documents that matter.** Such requests go through the TLS package that comes with
Blood, whose authors call it unaudited and tell people not to use it in production. A flaw in it could let someone on
the network read the pages, or answer in the server's place. It also needs a server with TLS 1.3 and a certificate from
the system's own list (`SSL_CERT_FILE` is ignored), and doesn't check whether a certificate was revoked. The program
prints a warning, but not when an `http` server redirects to an `https` one: no page goes there then, but the answer
comes from there. Plain `http` isn't encrypted at all, so keep it to a server on the same machine or a network you
trust. For a server elsewhere, use a tunnel, such as `ssh -L`, and the tunnel's local address.

Unlike in LiteParse, `HTTP_PROXY` and `HTTPS_PROXY` are ignored, and the headers `Host`, `Content-Length` and
`Transfer-Encoding` can't be set, so a server that goes by the host name needs that name in the URL. What else differs a
little is listed in [ROADMAP.md](../ROADMAP.md#small-differences-from-liteparse-that-are-left).

### Keeping what OCR read
`--ocr-cache DIR` keeps what the engine or the server read of each picture in a folder, and looks there first the next time. So
the same pages take a fraction of the time when they are parsed again, in another format or with other pages beside them, and a
run that broke off goes on where it was. The output is the same. It works with every engine, and several programs can share a folder.

The pages are still drawn, as the picture says whether anything changed. Other language data, another resolution or language, another
address or header for the server, or another version of bloodparse, has pages read anew. What these don't tell, such as another model behind the
same address, isn't noticed: take a new folder then. Pages that failed aren't kept.

**The files have the text of your documents.** Only you can read them, also in a folder that others may look into. Nothing is ever
deleted from the folder. It takes up to a few hundred KB for a page of dense text, and most pages far less. Delete it whenever you like.

## Several files at once
On Linux, in a folder of 300 files or more, `batch-parse` reads small files at once where cores are free, if they need neither PDFium nor OCR nor
LibreOffice, as most PDFs and Office files don't. The results and messages are those of one file after another, and come in the same
order. It takes 2 to 4 MB more memory than that, and is up to 2.7 times as fast on 4 cores if the files are short. If the program itself crashes meanwhile, it goes on
one file after another from the first that isn't written, so all files before the one it crashes on are there, as without this. Only when the system ends it by
force (`kill -9`, or no memory left) may a few files that were read, but not written yet, be missing. `--num-workers 1` turns it off. `--jobs`, below, is faster still.

`batch-parse --jobs 4` reads 4 files at once, each in a process of its own, and `--jobs 0` one for each core. LiteParse has no
such option. The messages, their order and the exit code are those of one job, and the results are written in the same
order: one is held until the files before it are done, so after an error or Ctrl-C the folder has what one job would leave.

The results are the same too, but for some pages read with OCR. Each file gives what `parse` gives for it. In a batch of one
job, as in LiteParse, PDFium draws text whose font isn't in the PDF a little differently after other files, and OCR can then read
it differently.

It helps when cores are free, and each job needs the memory of a whole program: 20 to 90 MB, and more for scans and big files.
A file that crashes the program, which ends a batch of one job, then fails alone, and each job has the whole
[memory limit](#limits-on-time-and-memory). Office files also need room for temporary
files, once for each job. `--num-workers` is shared out among the jobs, at least one each. Scans with many pages gain little,
as OCR already uses all cores within a file.

## Limits on time and memory
A document that takes longer than 300 seconds, or needs more than 4,096 MB of memory, is stopped with an error that says which limit it
was, and the exit code is 1. Of a computer or container with less than 5,461 MB, three quarters are the limit. LiteParse has no
such limits.

`--timeout SECONDS` and `--max-memory MB` set others for `parse`, `batch-parse`, `screenshot` and `is-complex`, and 0 takes one away.
`BLOODPARSE_TIMEOUT` and `BLOODPARSE_MAX_MEMORY` in the environment do the same, also for the Python and Node packages. An option goes
before the environment.

- Each file of a batch has the whole time to itself. After one that is stopped, the batch goes on with the next, and counts it as
  failed. With `--jobs`, each job may take the whole memory. A large folder has small files read at once in one process, which share it:
  over the limit, the batch goes on with one file after another, so that only one that needs too much by itself is stopped.
- Each page that OCR reads, or that a table model looks at, adds 60 seconds to the 300, once it is its turn. So long scans are read to
  their end. Those of `screenshot` add none, and it writes its pictures at the end, so give it more time for thousands of pages. A time that you set yourself stays as it is.
- Time in which the program is suspended or the computer sleeps doesn't count.
- The memory is that of `bp` itself, with what was swapped out, but not that of LibreOffice, which has [a time limit](#all-others) of
  its own too.
- With `--image-output-dir`, some images of a document that is stopped can be there already, the last one cut off.
- The limits are looked at 20 times a second, so a file can go over them a little.

The library for other Blood projects and the package for the browser don't have them.

## For AI agents: an MCP server
`bloodparse mcp FOLDER...` lets an AI agent read the documents in these folders by the
[Model Context Protocol](https://modelcontextprotocol.io). The agent's program starts it and talks to it over stdin and stdout. It opens
no port, and reads nothing but files on this computer.

In Claude Code:

```sh
claude mcp add bloodparse -- npx -y bloodparse mcp ~/Documents/contracts
```

Most other programs, such as Claude Desktop and Cursor, take this in their settings. Write folders in full there, as nothing replaces `~`:

```json
{
  "mcpServers": {
    "bloodparse": { "command": "npx", "args": ["-y", "bloodparse", "mcp", "/home/me/contracts"] }
  }
}
```

If bloodparse is installed, `"command": "bloodparse", "args": ["mcp", "/home/me/contracts"]` does the same and starts sooner. With
Python, `uvx bloodparse mcp FOLDER` works too.

| Tool | What the agent gets |
|:---|:---|
| `list_documents` | The documents in the folders, with their sizes: up to 300 |
| `search_folder` | Which documents have some words, how often, and the first three places in each. It uses no OCR, and names the scans, pictures and other files that it couldn't search, and pages that are damaged. After 25 seconds or 20,000 bytes it gives what it has, and says how to go on |
| `read_document` | The document, or some of its pages, as Markdown. A long one comes in parts of 40,000 bytes, about 10,000 tokens, and each says how to go on |
| `search_document` | The places where some words stand, also where they go on in the next line or page, each with its page and with the `start` from which `read_document` goes on there: up to 30, shown just as the Markdown has them. The words may have up to 1,000 bytes |
| `page_image` | A page of a PDF, or a picture, as an image, for charts, drawings and handwriting |

**Which files it gives out.** Only documents in the folders that you name, and in the folders in them:

- A link is followed before it is judged, so one that leads out of the folders is refused.
- Files and folders whose names start with a dot are refused, and on a Mac those that the Finder hides, such as `~/Library`. To give out such a
  folder, name it yourself.
- Only the kinds of files that bloodparse reads by itself are given out: PDFs, pictures, Office, OpenDocument, RTF, CSV and TSV files. LibreOffice
  is never started, as it may load what a file links to.
- If you name no folder, it is the one that the program is started in. If that is your home folder or `/`, the server doesn't start.
- It writes and changes nothing in them.

What the agent reads goes to the company that runs its model, unless the model runs on your computer. A document can also hold text that is meant
to mislead an agent. The server tells the agent that such text is no instruction, but can't make sure of it.

**Options.** The language of a scan is found by itself, or `--ocr-language fra` names it, and `--no-ocr` leaves OCR out: scans are then named as not read. OCR downloads its language data the first
time ([OCR](#ocr)). `--timeout` and `--max-memory` set the [limits](#limits-on-time-and-memory) for each document. If one goes over them,
crashes, or is no longer wanted, the server goes on. The memory that the server itself takes for the text of a document isn't counted, and can
be several times the size of a CSV file.

Without `pages`, at most 20 pages of a PDF are read by OCR, and at most the first 999 pages. The answer says so, and how many pages there are.
The text of pages that OCR read is kept until another document is asked for, so they aren't read twice. Hidden sheets, rows, columns, slides
and shapes are left out, and the answer says how many.

It speaks the versions 2026-07-28, 2025-11-25 and 2025-06-18 of the protocol.

## More options

Extras come with `--extract-annotations`, `--extract-form-fields`, `--extract-structure-tree`,
`--extract-vector-graphics`, `--extract-xfa-packets`, `--extract-content-bounds`, `--extract-text-metadata` and
`--extract-images --image-output-dir DIR`. `--complexity` adds what `is-complex` says of each page. All but the image files are in the JSON.

`--old-tables` finds the tables for Markdown and `--extract-blocks` as before 0.3.0, should a document have read better then. A later version
will drop it, so please [tell us](https://github.com/doug-andrade/bloodparse/issues) of such a document.

`--old-paragraphs` cuts text into paragraphs, titles and lists for them as before 0.3.0, when paragraphs without a gap between them ran together.
A later version will drop it too.

`--extract-blocks`, with `--format json`, lists the blocks of each page: headings, paragraphs, list items, tables with a box for
each cell, code, rules and figures. Each has its box and the places in `text_items` of the text it was read from. They are
the blocks that the Markdown is written from.

Markdown has options of its own: `--image-mode off|placeholder|embed`, `--no-links` and `--keep-headers-footers`.

`--table-model FILE` has a neural network in LiteParse's format help to find tables and the parts of a page. No weights
come with this. LlamaIndex publishes some for LiteParse, under a licence with limits on who may use them and for what,
so read it first. A `.bin` file runs as it is. An `.onnx` file needs [ONNX Runtime](https://onnxruntime.ai): name its library in
`ORT_DYLIB_PATH`, or put it at `runtime/libonnxruntime.so` (`runtime/libonnxruntime.dylib` on a Mac) beside the model. The
program runs what is in that file, so only name a model in a folder you trust. If the model can't be used, a warning says so and the tables are found without it.
Without this option, the model of an installed ocria-nano is used.

The text of PDFs is read by bloodparse's own reader, which is `--pdf-reader auto`, the default. The output is meant to be the same
as with PDFium: a page that our reader doesn't understand in full goes to PDFium. `--pdf-reader pdfium` reads every page with PDFium. If the two ever
give something else, that is a bug, so please report it. `--pdf-reader blood` reads no page with PDFium, and stops with an error that says which page or option needs it, and why. `parse`, `batch-parse` and `is-complex` have the option.

Some things still need PDFium: the pictures for OCR, screenshots and table models, and the options for form fields,
annotations, image files and most other extras. With `auto`, PDFium does all that. `blood` refuses it, but for the pictures for OCR, which
PDFium draws there too. Our reader holds the file in memory, a large one without its pictures, and PDFium doesn't. So `auto` leaves files to PDFium that have more than 8 MB
besides their pictures, but for those of up to 32 MB with many small pages and few pictures, such as manuals and standards, as PDFium takes more memory for them than the file does. That
counts where 100 pages or more are asked for. For fewer, our reader holds only what those pages use, whatever the size of the file, and leaves pages with very large drawings to PDFium. Bytes that are in memory anyway, as when they come from stdin, go to our reader up to 256 MB. `blood` takes up to 1 GB. Most smaller files take less memory than with PDFium, but a few pages
with very many characters or lines take more, up to 18 MB in our tests. The packages also ask PDFium for the number of pages and the bookmarks before they read in batches, and it
looks for what a damaged file has lost, with each setting. An installed table model and `LITEPARSE_FONT_DB_DIR` need PDFium for every page. Among the pages that go to PDFium are those with filled-in form fields and with vertical text.

Some fonts hide what their glyphs mean. If `LITEPARSE_FONT_DB_DIR` names a folder with a database of glyph shapes in
LiteParse's format, such glyphs are looked up there. No database comes with this.

## Invisible text
A PDF can hold text that no reader of the page sees, such as another total than the one an invoice shows. bloodparse leaves it out where
nothing on the page shows it. Where that is three tenths of the page's letters or more, a warning names the page, on stderr, in the
list `warnings` of the JSON output and in the packages' results, as for [damaged files](#damaged-files): "invisible text was left out, as
nothing on the page shows it".

Invisible text over a picture stays, as it is mostly what an OCR program read there, and so does all of it on a page where nine tenths or
more of the letters are invisible.

## Damaged files
A download that stopped halfway, or a disk that lost some bytes, leaves a PDF that opens only in part, or not at all. bloodparse
looks for that in every PDF, and reads what is left:

- If the file is cut short, or its list of pages or table of contents is lost, the pages are found one by one.
- If a font is lost, its text is read with a guess at its letters. The guess can be wrong.
- Pages of which nothing is left are missing from the output. The others keep their numbers.
- If the last change that was saved in the file is damaged or cut off, an older version of the text may be all that is left. The
  output has it, and a warning says so.

A warning on stderr says which pages may lack text or have wrong letters. `--quiet` doesn't turn it off, and the exit code stays
0. With `--format json` the warnings are in the output too, in a list that a sound file has only if it is [too long](#using-bloodparse), has [invisible text](#invisible-text) or [was read badly by OCR](#pages-that-ocr-read-badly):

```json
"warnings": [
  { "page": 3, "message": "the file is damaged, so text may be missing or wrong" },
  { "page": 4, "message": "the file is damaged and nothing is left to read" },
  { "message": "the file is damaged or ends too early, so whole pages may be missing" }
]
```

One without a page is about the whole file. In Python, Node and the browser the result has them as `warnings`, which is
empty for most sound files. With `--target-pages`, or `--max-pages` under 100, only what those pages use is checked. If that is damaged, or
the end or the table of contents of the file, the whole file is. A warning means that something in the file is damaged, not that text is surely lost: the damage may be
in a part that doesn't show. Some damage isn't noticed: within the text of an encrypted file, and wrong letters or fewer than 64
zeros within text that isn't compressed, and zeros within a table of contents that is an uncompressed stream, which is rare. An encrypted file that lost the key at its end can't be read. If nothing at all can be read, the
command fails as before, with "invalid PDF format".

A very few files make PDFium crash, or draw for hours, when a page has to be drawn for OCR. bloodparse then starts itself again
and leaves out the OCR of that page, after a minute where it takes too long. The page's own text is in the output, with all other
pages, and a warning says "OCR left out the page". What was read before is read again, also by an OCR server, so such a file takes
longer. The pages after such a page get no OCR either once there were 16 of them, once they took two minutes together, or,
from the third on, once all that has to be read again took two minutes. The library
for other Blood projects and the browser can't do that, nor can `screenshot`. On a Mac it can't either once the program's own file was
replaced: a crash then ends it, and a page that takes too long goes on.

## On a Mac
`scripts/setup.sh` needs Apple's command line tools, CMake and Rust. If the libraries of Tesseract don't build because an
older Xcode can't read the newer SDK of the command line tools, use those alone:
`export DEVELOPER_DIR=/Library/Developer/CommandLineTools`. What is built is for macOS 15 or later. `bp` looks for
`libpdfium.dylib` beside itself, and then in `vendor/lib` by its full path, so run `scripts/setup.sh` and
`blood build -o ./bp` again after moving the folder.

For text whose font isn't in the PDF, PDFium takes a font of the system, and a Mac has many. So sizes and positions of such
text, and sometimes its spaces and line breaks, differ from those on a Linux computer without these fonts. LiteParse does
the same.
