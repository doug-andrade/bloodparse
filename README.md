<h1 align="center">
<img src="docs/images/banner.svg" width="100%" alt="bloodparse draws text, tables and layout out of documents. A page drains through a glass bulb into three vials, for Markdown, text and JSON.">
</h1>

<p align="center">
  <a href="https://github.com/doug-andrade/bloodparse/releases/latest"><img src="docs/images/badge-version.svg" alt="Version 0.2.0"></a>
  <a href="https://blood-lang.org"><img src="docs/images/badge-blood.svg" alt="Written in Blood 0.0.28"></a>
  <a href="#blood-types"><img src="docs/images/badge-reads.svg" alt="Reads PDF, scans and Office files"></a>
  <a href="#blood-work"><img src="docs/images/badge-speed.svg" alt="How long 121 pages take to become text, with OCR off"></a><br>
  <a href="#quick-start"><img src="docs/images/badge-systems.svg" alt="Runs on Linux x64 and macOS arm64"></a>
  <a href="#for-coding-agents"><img src="docs/images/badge-agents.svg" alt="A skill for AI agents is included"></a>
  <a href="LICENSE"><img src="docs/images/badge-licence.svg" alt="License: Apache-2.0"></a>
</p>

**PDFs, scans, Word, Excel and PowerPoint in. Markdown, text or JSON out, on your own machine.** One program does it, with no
account and no cloud. It started as a port of LlamaIndex's [LiteParse](https://github.com/run-llama/liteparse) to
[Blood](https://github.com/anomalyco/blood), then grew its own PDF and Office readers.

**[Try it in your browser](https://bloodparse.dev)**: drop a PDF with text there, and it never leaves your computer.

<p align="center">
  <a href="#quick-start">quick start</a> ·
  <a href="#blood-types">blood types</a> ·
  <a href="#blood-work">blood work</a> ·
  <a href="#side-effects">side effects</a> ·
  <a href="docs/usage.md">guide</a> ·
  <a href="CHANGELOG.md">changelog</a>
</p>

<!-- The launch film, which GitHub plays. Keep the link bare and alone on its line: in a video tag it gets an address that didn't load for everyone. -->

https://github.com/user-attachments/assets/2a827e82-66f6-482a-aee4-a9bb2b014f3f

## quick start

```sh
curl -fsSL https://github.com/doug-andrade/bloodparse/releases/latest/download/install.sh | sh
```

or with a package manager:

```sh
brew install doug-andrade/tap/bloodparse
npm install -g bloodparse    # or without installing: npx -y bloodparse parse report.pdf
pip install bloodparse       # or without installing: uvx bloodparse parse report.pdf
```

Then draw some:

```sh
bloodparse parse report.pdf --format markdown    # headings, lists, tables and figures
bloodparse parse report.pdf                      # text, laid out as on the page
bloodparse parse report.pdf --format json        # text with boxes, fonts and bookmarks
bloodparse batch-parse reports out --jobs 4      # every document in a directory, 4 at a time
bloodparse screenshot report.pdf -o pages        # each page as a PNG file
bloodparse is-complex report.pdf                 # which pages need OCR, and why
```

It runs on Linux on x86-64 with glibc 2.28 or later (Debian 10, Ubuntu 20.04, RHEL 8 and newer, not Alpine) and a processor
with AVX2, and on macOS 15 or later on Apple silicon. For Linux on arm64 you can [build it](CONTRIBUTING.md#set-up). OCR is
on for the pages that need it, and downloads 15 MB for English the first time. `--no-ocr` turns it off.

## reads a page

<p><img src="docs/images/before-after.svg" width="100%" alt="On the left, a page of a made-up lab report, with its table under blood. A line runs from there to the Markdown on the right: headings, a paragraph with bold text, the table of four blood tests and a numbered list."></p>

<p align="center"><sub>Real output, from <code>bloodparse parse docs/images/blood_count.pdf --no-ocr --format markdown</code></sub></p>

In Python, or in [Node](packages/node/README.md) with the same names:

```python
from bloodparse import BloodParse

result = BloodParse(output_format="markdown").parse("report.pdf")
print(result.text)
```

The interface is LiteParse's own, so `bloodparse` can take its place in an import, where the class is also
called `LiteParse`. There is a [Python guide](packages/python/README.md), a [Blood library](packages/blood/README.md), and a
[browser package](packages/wasm/README.md) that you build yourself for now.

### for coding agents

```sh
npx skills add doug-andrade/bloodparse
```

teaches Claude Code, Codex, Cursor and others to read documents with it. [The skill](skills/bloodparse/SKILL.md) is one file.

Agents that can't run commands, or shouldn't, get an [MCP server](docs/usage.md#for-ai-agents-an-mcp-server) from version 0.3 on. It gives them the documents in the
folders that you name, and nothing else:

```sh
claude mcp add bloodparse -- npx -y bloodparse mcp ~/Documents/contracts
```

## blood types

| in | read with |
|:---|:---|
| **PDF** | [bloodparse itself](docs/usage.md#more-options), and PDFium for the pages that it doesn't understand in full and for large files |
| **Scans**, and pages without usable text | OCR: Tesseract, built in, or [a server of yours](docs/usage.md#with-a-server) |
| **PNG, JPEG, GIF, BMP, TIFF, WebP, SVG** | OCR, as a PDF of one page |
| **Word** (.docx, .doc), **RTF**, **Excel** (.xlsx, .xls), **OpenDocument** (.odt, .ods, .odp), **PowerPoint** (.pptx, .ppt) | bloodparse itself. The place of each word needs [LibreOffice](docs/usage.md#office-files) |
| **CSV, TSV** | [bloodparse itself](docs/usage.md#csv-and-tsv), as one table |
| Office files of 1995 and before | LibreOffice, if it is [installed](docs/usage.md#all-others) |

| out | what you get |
|:---|:---|
| **Markdown** | Headings, lists, links, tables, figures, code, and math set by TeX as LaTeX |
| **Text** | Lines and columns where they are on the page |
| **JSON** | Each piece of text with its box, font and size, and the bookmarks |
| **PNG** | Pictures of the pages |
| **Extras** | [Annotations, form fields, images and more](docs/usage.md#more-options), if you ask |

## blood work

<!-- numbers: written by scripts/readme_images.py -->
<p><img src="docs/images/speed.svg" width="100%" alt="Bars of the time each program takes. 121 pages to text: bloodparse 54 ms, LiteParse 388 ms. 121 pages to Markdown: 99 ms, LiteParse 510 ms. 5 real scans: 9.1 s, LiteParse 21.2 s. Large Excel file: 78 ms, LiteParse 13.2 s. Every number is in BENCHMARKS.md."></p>

Against LiteParse, a 121-page report becomes text 7.2× faster and Markdown 5.1× faster, and scans are read 2.3× faster with the same OCR engine. **The times for PDFs with text are with OCR off.** It is on by default, and then the same report takes 134 ms to text, and LiteParse 713 ms.

It isn't the fastest PDF reader in Blood: blooddoc, bpdf (sn41lz), bloody-markitdown and bpdf (aligunesv) are quicker on that report. bloodparse also reads scans, which none of them does.

<p><img src="docs/images/tables.svg" width="100%" alt="Bars of the scores for tables. ParseBench: pdfblood 87.4, bloodparse 84.1, LiteParse 71.4. olmOCR-bench: pdfblood 71.9, bloodparse 77.6, LiteParse 64.3. opendataloader-bench: pdfblood 71.2, bloodparse 80.4, LiteParse 75.3."></p>

pdfblood leads on ParseBench, 87.4 to 84.1. bloodparse scores higher than pdfblood on olmOCR-bench and opendataloader-bench, but with 68 and 18 pages that may be chance. These pages were set aside: they were only scored, and not looked at, while bloodparse's rules for tables were made. So they say most about new documents.
<!-- end of the numbers -->

[BENCHMARKS.md](BENCHMARKS.md) has every test, the ones we lose too, and the script to run them again.
[docs/accuracy.md](docs/accuracy.md) has how tables, words and reading order are scored.
[docs/python-tools.md](docs/python-tools.md) compares the Python package with PyMuPDF4LLM and MarkItDown.

## same blood type

It started as a port, so its output was checked against LiteParse's, byte for byte.

- **510 real contracts, 9,348 pages, all the same.** Text, JSON and Markdown equalled LiteParse's on every one, before the changes
  below.
- **Then different, on purpose.** Faults that both programs shared are fixed here, and tables and columns are read better.
  [DIFFERENCES.md](DIFFERENCES.md) lists each change, and [ROADMAP.md](ROADMAP.md#small-differences-from-liteparse-that-are-left)
  the small ones that are left.

## side effects

> [!WARNING]
> **Early work, on a pre-alpha language: don't use it in production.**

- **Old scans and handwriting are read [badly](docs/accuracy.md#scans),** and photos are hardly tested.
- **Don't send documents that matter to an `https` OCR server.** Blood's TLS package is unaudited.
  [Use a tunnel instead](docs/usage.md#with-a-server).
- **Run strangers' files in a sandbox.** One that takes over 5 minutes or 4 GB is [stopped](docs/usage.md#limits-on-time-and-memory),
  but some can still crash the program. [How to run it safely](SECURITY.md#if-you-read-files-from-strangers).
- **Only the first 1,000 pages, sheets or slides are read.** A warning says so, and `--max-pages` raises that. A long CSV or
  Excel file reaches it too with `--office-reader libreoffice`, as LibreOffice makes pages of it first.
- **There is no Windows version,** and the Mac one was tested on [one Mac](docs/usage.md#on-a-mac).

## give blood

Bug reports are welcome, above all a [document that comes out wrong](https://github.com/doug-andrade/bloodparse/issues).
[CONTRIBUTING.md](CONTRIBUTING.md) has how to check and send a change. Report a security problem [in private](SECURITY.md), not in an
issue.

<details>
<summary><b>Build it yourself</b></summary>

You need Linux on x86-64 or arm64, or a Mac with Apple silicon, with Git, Python 3, Clang 16 or later, CMake and
[Rust](https://rustup.rs). The setup script gets the rest: Blood, PDFium, Tesseract and resvg. It takes a few minutes the
first time.

```sh
git clone https://github.com/doug-andrade/bloodparse
cd bloodparse
scripts/setup.sh
export PATH="$HOME/.blood/bin:$PATH"
blood build -o ./bp
export LD_LIBRARY_PATH=vendor/lib    # not needed on a Mac
./bp parse report.pdf
```

</details>

## donors

[LiteParse](https://github.com/run-llama/liteparse) by LlamaIndex did the hard thinking.
[PDFium](https://pdfium.googlesource.com/pdfium/) draws the pages and reads those that our own reader won't,
[Tesseract](https://github.com/tesseract-ocr/tesseract) reads the scans, and [resvg](https://github.com/linebender/resvg) draws the
SVG files. [NOTICE](NOTICE) credits everyone.

Not affiliated with LlamaIndex or the Blood team. Licensed under [Apache-2.0](LICENSE).
