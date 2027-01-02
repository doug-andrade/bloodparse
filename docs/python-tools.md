# bloodparse against PyMuPDF4LLM and MarkItDown

Three packages that `pip install` gives you and that turn documents into Markdown, on the same files and the same machine. Rows that
bloodparse loses are here too. [BENCHMARKS.md](../BENCHMARKS.md) compares it with LiteParse and with readers written in Blood.

In short, bloodparse is the smallest to install and, with OCR off, the fastest and lightest on every row, though it then
reads no scans. Where the others do better:

- **Tables:** once PyMuPDF4LLM is asked for tables as HTML, its tables are as good as bloodparse's: on the pages set aside 86.0 to 84.0, 81.6 to 84.5
  and 78.8 to 77.6, which may all be chance. With its default options it is behind on ParseBench.
- **Scans:** with RapidOCR, PyMuPDF4LLM scores higher on 6 of the 7 rows of scans, on 4 of them by more than chance. The largest gap is the order
  on ParseBench's scans, 53.9 to 25.2. It takes almost 3 times as long
  on five real scans as bloodparse does with Tesseract.
- **Words on pages with text:** with RapidOCR it scores higher on opendataloader-bench, 98.6 to 97.4.
- **Order:** as `pip` installs it, it scores higher on the pages of opendataloader-bench that were set aside, 98.9 to 97.8.
- **Memory:** without its layout model, it takes less than bloodparse with OCR on for the 121 pages and for the scans, which it doesn't read.
- **Many mixed pages:** with the tools already loaded and OCR on, bloodparse takes as long as MarkItDown for the mean of 200 pages, 267 and 260 ms, as it reads the scans
  among them and MarkItDown doesn't.
- **What they read:** MarkItDown takes many kinds of files that bloodparse can't read, and kept every word of the small PowerPoint files, where bloodparse kept 99.7%.

<!-- conditions: written by scripts/compare_python_tools.py -->
Intel(R) Xeon(R) Processor @ 2.80GHz, 4 cores, Linux x86_64, Python 3.13.18, 2026-12-30. Lower is better, and the lowest is bold, with those within 10% of it.
<!-- end -->

## What was run
Each package came from PyPI into an environment of its own, and ran with its default options but for what a column says.

| Column | What it is |
|:---|:---|
| bloodparse | Default options, with the built-in Tesseract for pages that need OCR |
| bloodparse, OCR off | `--no-ocr` |
| PyMuPDF4LLM | `pymupdf4llm.to_markdown(file)`, which has been a part of PyMuPDF since 2.0. It finds the layout with small neural networks. It has the Tesseract engine inside, but not the language data, so as `pip` installs it, scans stay empty |
| PyMuPDF4LLM, tables as HTML | `to_markdown(file, table_output="html")`, which can show merged cells. Only scored, not timed |
| PyMuPDF4LLM with RapidOCR | The same with `rapidocr`, which its README recommends for OCR |
| PyMuPDF4LLM, layout model off | `use_layout(False)`, its older way with rules only |
| MarkItDown | `markitdown[pdf,docx,pptx,xlsx]`, the command `markitdown`. It has no OCR of its own: a plugin sends pages to a vision model, and there are paid Azure services |

PyMuPDF now asks for `pip install pymupdf`. This was measured with the older `pip install pymupdf4llm`, which installs the same packages.
PyMuPDF4LLM can also do OCR with Tesseract's data. On a sample of 80 of the scans that scored lower than RapidOCR, alone and together with it, and asking for HTML
tables changed nothing there. So only RapidOCR is in the tables. That sample isn't in the saved measurements.

They aren't the same kind of tool. PyMuPDF4LLM is part of PyMuPDF, which also draws, edits and writes PDFs. MarkItDown also reads web pages,
mail, sound and more, which bloodparse doesn't.
Licences differ too: bloodparse is under Apache-2.0, MarkItDown under MIT, and PyMuPDF under the AGPL or a commercial licence.

## Install size
With everything that each needs, for Linux on x86-64. Python itself isn't counted.

<!-- size: written by scripts/compare_python_tools.py -->
|  | bloodparse | PyMuPDF4LLM | PyMuPDF4LLM with RapidOCR | MarkItDown |
|:---|---:|---:|---:|---:|
| Version | 0.1.1 | 2.3 | 2.3 and 3.10.1 | 0.1.10 |
| Download | **13 MB** | 117 MB | 219 MB | 104 MB |
| On disk | **28 MB** | 263 MB | 510 MB | 258 MB |
| Packages | **1** | 12 | 26 | 35 |
<!-- end -->

bloodparse also downloads 15 MB of Tesseract's data for English at the first page that needs OCR.

## Speed
Whole runs, from the start of the command to its end. For several files that is one command after another, but for the 11 documents, which each tool gets
at once: `batch-parse` in bloodparse and `convert_batch` in PyMuPDF4LLM, which uses several processes. The machine is a rented one, and on the same day another
run was faster by 1 to 36%, not by the same share in each row. So compare the numbers of a row with each other, not with those of other pages.

<!-- speed: written by scripts/compare_python_tools.py -->
| Start to exit | bloodparse | bloodparse, OCR off | PyMuPDF4LLM | PyMuPDF4LLM with RapidOCR | PyMuPDF4LLM, layout model off | MarkItDown |
|:---|---:|---:|---:|---:|---:|---:|
| One-page PDF | **87 ms** | **90 ms** | 1.3 s | 1.9 s | 598 ms | 1.4 s |
| Apple 10-K, 121 pages | 399 ms | **259 ms** | 42.2 s | 43.7 s | 31.0 s | 20.5 s |
| 11 documents, 576 pages, in one run | 21.3 s | **1.9 s** | 192.7 s | 363.5 s | 98.9 s | – |
| 5 real scans, a page each | 14.5 s | **419 ms** | 5.9 s | 41.7 s | 2.3 s | 6.3 s |
| 5 real scans with old invisible text, a page each | 6.5 s | **386 ms** | 13.4 s | 73.0 s | 8.9 s | 7.6 s |
| 10 small Word files | **706 ms** | **712 ms** | – | – | – | 14.6 s |
| 10 small Excel files | **681 ms** | **679 ms** | – | – | – | 12.2 s |
| 10 small PowerPoint files | **711 ms** | **695 ms** | – | – | – | 11.4 s |
| Word file, 3,000 paragraphs | **76 ms** | **76 ms** | – | – | – | 5.6 s |
| Excel file, 60,000 rows | **170 ms** | **170 ms** | – | – | – | 41.0 s |
| PowerPoint file, 300 slides | **70 ms** | **70 ms** | – | – | – | 1.2 s |
<!-- end -->

PyMuPDF4LLM reads Office files only with PyMuPDF Office, which without a key gives only the first 3 pages, so it wasn't measured there. Without OCR, PyMuPDF4LLM and MarkItDown give nothing for
a scan, so their times for scans aren't those of reading one.

Much of a short run is the time that Python takes to load the other two. A program that stays running pays that once. So this is the time inside a Python
that has the tool loaded and has read a file before. bloodparse runs beside it as a program of its own, one of them (`pool_size=1`).
Pages that a tool didn't end on within a minute in the accuracy test are left out for all. A few slow pages raise the mean a lot: those that need OCR in
bloodparse and with RapidOCR, and one that takes two minutes with the layout model off:

<!-- loaded: written by scripts/compare_python_tools.py -->
| Tool already loaded | bloodparse | bloodparse, OCR off | PyMuPDF4LLM | PyMuPDF4LLM with RapidOCR | PyMuPDF4LLM, layout model off | MarkItDown |
|:---|---:|---:|---:|---:|---:|---:|
| A page of the accuracy test, median of 200 | 17 ms | **8 ms** | 394 ms | 490 ms | 218 ms | 205 ms |
| The same pages, mean | 267 ms | **10 ms** | 628 ms | 1.6 s | 1.3 s | 260 ms |
| Apple 10-K, 121 pages | 397 ms | **280 ms** | 40.4 s | 39.0 s | 23.2 s | 20.8 s |
<!-- end -->

## Memory
The most that a run took, by the system's count. For several files or processes it is the largest one, not their sum.

<!-- memory: written by scripts/compare_python_tools.py -->
| Peak memory | bloodparse | bloodparse, OCR off | PyMuPDF4LLM | PyMuPDF4LLM with RapidOCR | PyMuPDF4LLM, layout model off | MarkItDown |
|:---|---:|---:|---:|---:|---:|---:|
| One-page PDF | **17 MiB** | **17 MiB** | 253 MiB | 289 MiB | 76 MiB | 154 MiB |
| Apple 10-K, 121 pages | 99 MiB | **30 MiB** | 380 MiB | 423 MiB | 87 MiB | 166 MiB |
| 11 documents, 576 pages, in one run | 215 MiB | **97 MiB** | 699 MiB | 1033 MiB | 414 MiB | – |
| 5 real scans, a page each | 165 MiB | **17 MiB** | 270 MiB | 683 MiB | 78 MiB | 150 MiB |
| 5 real scans with old invisible text, a page each | 101 MiB | **17 MiB** | 306 MiB | 558 MiB | 242 MiB | 172 MiB |
| 10 small Word files | **17 MiB** | **17 MiB** | – | – | – | 210 MiB |
| 10 small Excel files | **17 MiB** | **17 MiB** | – | – | – | 155 MiB |
| 10 small PowerPoint files | **17 MiB** | **17 MiB** | – | – | – | 163 MiB |
| Word file, 3,000 paragraphs | **17 MiB** | **17 MiB** | – | – | – | 224 MiB |
| Excel file, 60,000 rows | **30 MiB** | **30 MiB** | – | – | – | 838 MiB |
| PowerPoint file, 300 slides | **17 MiB** | **17 MiB** | – | – | – | 154 MiB |
<!-- end -->

## Processor time
What all cores did together, for a machine that has other work too.

<!-- busy: written by scripts/compare_python_tools.py -->
| Processor time, all cores together | bloodparse | bloodparse, OCR off | PyMuPDF4LLM | PyMuPDF4LLM with RapidOCR | PyMuPDF4LLM, layout model off | MarkItDown |
|:---|---:|---:|---:|---:|---:|---:|
| One-page PDF | **87 ms** | **90 ms** | 2.9 s | 3.8 s | 872 ms | 2.0 s |
| Apple 10-K, 121 pages | 856 ms | **566 ms** | 127.5 s | 130.4 s | 31.3 s | 21.1 s |
| 11 documents, 576 pages, in one run | 49.0 s | **3.6 s** | 723.0 s | 1392.0 s | 195.5 s | – |
| 5 real scans, a page each | 21.4 s | **420 ms** | 13.0 s | 121.4 s | 3.7 s | 9.1 s |
| 5 real scans with old invisible text, a page each | 9.4 s | **392 ms** | 22.4 s | 181.2 s | 10.3 s | 10.3 s |
| 10 small Word files | **701 ms** | **709 ms** | – | – | – | 20.0 s |
| 10 small Excel files | **677 ms** | **675 ms** | – | – | – | 17.5 s |
| 10 small PowerPoint files | **704 ms** | **692 ms** | – | – | – | 16.6 s |
| Word file, 3,000 paragraphs | **76 ms** | **76 ms** | – | – | – | 6.1 s |
| Excel file, 60,000 rows | **169 ms** | **169 ms** | – | – | – | 41.5 s |
| PowerPoint file, 300 slides | **70 ms** | **70 ms** | – | – | – | 1.7 s |
<!-- end -->

## Accuracy
Scores from 0 to 100 on three public test sets, higher is better. [accuracy.md](accuracy.md) says how each is scored. ▲ is better than bloodparse with its default options, ▼ is worse, and without a mark the difference may be chance.

**These sets favour bloodparse.** LiteParse, which it is a port of, was partly tuned on them, and bloodparse's own rules for tables and reading order were made on 60% of the
pages. The other 40% were set aside and only scored:

<!-- aside: written by scripts/compare_python_tools.py -->
|  | bloodparse | bloodparse, OCR off | PyMuPDF4LLM | PyMuPDF4LLM, tables as HTML | PyMuPDF4LLM with RapidOCR | PyMuPDF4LLM, layout model off | MarkItDown |
|:---|---:|---:|---:|---:|---:|---:|---:|
| olmOCR-bench, order, 107 pages | 89.8 | 89.6 | 86.0 ▼ | 85.5 ▼ | 82.2 ▼ | 71.2 ▼ | 62.0 ▼ |
| olmOCR-bench, table cells, 68 pages | 77.6 | 77.6 | 75.8 | 78.8 | 77.6 | 27.1 ▼ | 29.7 ▼ |
| olmOCR-bench, tiny print, 23 pages | 96.3 | 96.3 | 51.1 ▼ | 51.1 ▼ | 47.8 ▼ | 91.2 | 70.7 ▼ |
| opendataloader-bench, order, 80 pages | 97.8 | 98.0 ▲ | 98.9 ▲ | 99.1 ▲ | 98.5 | 96.8 | 91.7 ▼ |
| opendataloader-bench, tables, 18 pages | 84.5 | 80.4 | 74.9 | 81.6 | 74.3 | 36.9 ▼ | 29.9 ▼ |
| opendataloader-bench, words, 80 pages | 97.4 | 95.9 ▼ | 96.3 ▼ | 96.2 ▼ | 98.8 ▲ | 93.6 ▼ | 90.3 ▼ |
| ParseBench, order, 154 pages | 77.4 | 76.4 | 74.8 | 74.5 | 78.5 | 69.7 ▼ | 66.5 ▼ |
| ParseBench, tables, 203 pages | 84.0 | 84.1 | 72.6 ▼ | 86.0 | 72.9 ▼ | 45.4 ▼ | 27.6 ▼ |
| ParseBench, words, 157 pages | 88.8 | 86.7 | 85.9 ▼ | 85.8 ▼ | 89.4 | 78.6 ▼ | 83.7 ▼ |
| olmOCR-bench, old scans, 38 scans | 11.6 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 20.2 ▲ | 0.0 ▼ | 0.0 ▼ |
| olmOCR-bench, old scans order, 30 scans | 13.3 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 16.7 | 0.0 ▼ | 0.0 ▼ |
| olmOCR-bench, tiny print, 11 scans | 32.8 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 47.5 | 0.0 ▼ | 0.0 ▼ |
| ParseBench, order, 39 scans | 26.9 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 50.9 ▲ | 0.0 ▼ | 0.0 ▼ |
| ParseBench, words, 41 scans | 71.4 | 4.8 ▼ | 4.8 ▼ | 4.8 ▼ | 79.6 | 5.0 ▼ | 4.8 ▼ |
<!-- end -->

All pages:

<!-- accuracy: written by scripts/compare_python_tools.py -->
|  | bloodparse | bloodparse, OCR off | PyMuPDF4LLM | PyMuPDF4LLM, tables as HTML | PyMuPDF4LLM with RapidOCR | PyMuPDF4LLM, layout model off | MarkItDown |
|:---|---:|---:|---:|---:|---:|---:|---:|
| olmOCR-bench, order, 220 pages | 88.6 | 87.8 | 82.8 ▼ | 82.5 ▼ | 79.9 ▼ | 75.0 ▼ | 58.6 ▼ |
| olmOCR-bench, table cells, 173 pages | 79.3 | 77.9 ▼ | 72.7 ▼ | 76.3 | 74.3 | 32.4 ▼ | 26.4 ▼ |
| olmOCR-bench, tiny print, 39 pages | 96.0 | 96.0 | 67.9 ▼ | 67.9 ▼ | 65.6 ▼ | 78.1 ▼ | 65.3 ▼ |
| opendataloader-bench, order, 199 pages | 98.5 | 98.8 ▲ | 98.5 | 98.6 | 98.2 | 97.2 | 93.4 ▼ |
| opendataloader-bench, tables, 42 pages | 86.3 | 84.6 | 79.4 | 82.8 | 79.9 | 39.0 ▼ | 34.2 ▼ |
| opendataloader-bench, words, 199 pages | 97.4 | 96.0 ▼ | 96.4 ▼ | 96.4 ▼ | 98.6 ▲ | 93.7 ▼ | 91.2 ▼ |
| ParseBench, order, 389 pages | 78.0 | 76.0 ▼ | 73.3 ▼ | 73.0 ▼ | 77.7 | 67.1 ▼ | 67.8 ▼ |
| ParseBench, tables, 496 pages | 87.7 | 87.1 ▼ | 76.2 ▼ | 86.7 | 76.3 ▼ | 38.0 ▼ | 28.7 ▼ |
| ParseBench, words, 398 pages | 88.9 | 85.3 ▼ | 84.0 ▼ | 83.8 ▼ | 88.8 | 76.1 ▼ | 82.5 ▼ |
| olmOCR-bench, old scans, 98 scans | 15.6 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 22.4 ▲ | 0.0 ▼ | 0.0 ▼ |
| olmOCR-bench, old scans order, 83 scans | 13.7 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 18.7 ▲ | 0.0 ▼ | 0.0 ▼ |
| olmOCR-bench, order, 11 scans | 27.4 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 46.4 | 0.0 ▼ | 0.0 ▼ |
| olmOCR-bench, table cells, 15 scans | 35.9 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 42.0 | 0.0 ▼ | 0.0 ▼ |
| olmOCR-bench, tiny print, 23 scans | 57.8 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 53.9 | 0.0 ▼ | 0.0 ▼ |
| ParseBench, order, 101 scans | 25.2 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 53.9 ▲ | 0.0 ▼ | 0.0 ▼ |
| ParseBench, words, 108 scans | 70.8 | 4.9 ▼ | 5.1 ▼ | 5.1 ▼ | 76.5 ▲ | 4.2 ▼ | 4.6 ▼ |
<!-- end -->

<!-- failures: written by scripts/compare_python_tools.py -->
Pages that a tool failed on count as 0: PyMuPDF4LLM, tables as HTML on 1 (1 of them after a minute without an end), PyMuPDF4LLM with RapidOCR on 1 (1 of them after a minute without an end), PyMuPDF4LLM, layout model off on 1 (1 of them after a minute without an end), MarkItDown on 7.
<!-- end -->

For Office files there is no such test. This is only how many of the words in the files each gives, not whether they are in the right place:

<!-- words: written by scripts/compare_python_tools.py -->
| Words kept | bloodparse | MarkItDown |
|:---|---:|---:|
| 10 small Word files | 99.8% | 99.5% |
| 10 small Excel files | 99.9% | 99.7% |
| 10 small PowerPoint files | 99.7% | 100.0% |
| Word file, 3,000 paragraphs | 97.8% | 97.8% |
| Excel file, 60,000 rows | 100.0% | 100.0% |
| PowerPoint file, 300 slides | 100.0% | 100.0% |
<!-- end -->

## Run it
```sh
scripts/compare_python_tools.py --work ../python-tools
```

It takes several hours on an otherwise idle Linux machine, most of them for the accuracy, and needs `scripts/setup.sh` run before. `--only speed` measures one part again,
and `--tools bloodparse,bloodparse-no-ocr` only those tools.
Every measurement is in [benchmarks/python_tools.json](../benchmarks/python_tools.json).
