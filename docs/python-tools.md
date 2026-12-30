# bloodparse against PyMuPDF4LLM and MarkItDown

Three packages that `pip install` gives you and that turn documents into Markdown, on the same files and the same machine. Rows that
bloodparse loses are here too. [BENCHMARKS.md](../BENCHMARKS.md) compares it with LiteParse and with readers written in Blood.

**Unfinished: the tables without numbers haven't been measured yet.**

<!-- conditions: written by scripts/compare_python_tools.py -->

<!-- end -->

## What was run
Each package came from PyPI into an environment of its own, and ran with its default options but for what a column says.

| Column | What it is |
|:---|:---|
| bloodparse | Default options, with the built-in Tesseract for pages that need OCR |
| bloodparse, OCR off | `--no-ocr` |
| PyMuPDF4LLM | `pip install pymupdf4llm`, `to_markdown(file)`. It finds the layout with small neural networks. It has no OCR engine of its own, so scans stay empty |
| PyMuPDF4LLM with RapidOCR | The same with `rapidocr`, which its README recommends for OCR |
| PyMuPDF4LLM, layout model off | `use_layout(False)`, its older way with rules only |
| MarkItDown | `markitdown[pdf,docx,pptx,xlsx]`, the command `markitdown`. It has no OCR but through paid services |

They aren't the same kind of tool. PyMuPDF4LLM is part of PyMuPDF, which also draws, edits and writes PDFs. MarkItDown also reads web pages,
mail, sound and more, which bloodparse doesn't.
Licences differ too: bloodparse is under Apache-2.0, MarkItDown under MIT, and PyMuPDF under the AGPL or a commercial licence.

## Install size
With everything that each needs, for Linux on x86-64. Python itself isn't counted.

<!-- size: written by scripts/compare_python_tools.py -->

<!-- end -->

bloodparse also downloads 15 MB of Tesseract's data for English at the first page that needs OCR.

## Speed
Whole runs, from the start of the command to its end. For several files that is one command after another, but for the 11 documents, which each tool gets
at once: `batch-parse` in bloodparse and `convert_batch` in PyMuPDF4LLM, which uses several processes.

<!-- speed: written by scripts/compare_python_tools.py -->

<!-- end -->

PyMuPDF4LLM reads Office files only with PyMuPDF Office, which needs a key, so it wasn't measured there. Without OCR, PyMuPDF4LLM and MarkItDown give nothing for
a scan, so their times for scans aren't those of reading one.

Much of a short run is the time that Python takes to load the other two. A program that stays running pays that once. So this is the time inside a Python
that has the tool loaded and has read a file before. bloodparse runs beside it as a program of its own, one of them (`pool_size=1`):

<!-- loaded: written by scripts/compare_python_tools.py -->

<!-- end -->

## Memory
The most that a run took, by the system's count. For several files or processes it is the largest one, not their sum.

<!-- memory: written by scripts/compare_python_tools.py -->

<!-- end -->

## Processor time
What all cores did together, for a machine that has other work too.

<!-- busy: written by scripts/compare_python_tools.py -->

<!-- end -->

## Accuracy
Scores from 0 to 100 on three public test sets, higher is better. [accuracy.md](accuracy.md) says how each is scored. ▲ is better than bloodparse with its default options, ▼ is worse, and without a mark the difference may be chance.

**These sets favour bloodparse.** LiteParse, which it is a port of, was partly tuned on them, and bloodparse's own rules for tables and reading order were made on 60% of the
pages. The other 40% were set aside and only scored:

<!-- aside: written by scripts/compare_python_tools.py -->

<!-- end -->

All pages:

<!-- accuracy: written by scripts/compare_python_tools.py -->

<!-- end -->

<!-- failures: written by scripts/compare_python_tools.py -->

<!-- end -->

For Office files there is no such test. This is only how many of the words in the files each gives, not whether they are in the right place:

<!-- words: written by scripts/compare_python_tools.py -->

<!-- end -->

## Run it
```sh
scripts/compare_python_tools.py --work ../python-tools
```

It takes about 90 minutes on an otherwise idle Linux machine and needs `scripts/setup.sh` run before. `--only speed` measures one part again.
Every measurement is in [benchmarks/python_tools.json](../benchmarks/python_tools.json).
