# bloodparse for Python

Reads text from PDF, Office and picture files, with its layout, tables and Markdown. It is a port of
[LiteParse](https://github.com/run-llama/liteparse) and has the interface of its Python package, so
`from bloodparse import LiteParse` can take the place of `from liteparse import LiteParse`: it is the same class as `BloodParse`.

It needs Linux on x86-64 with glibc 2.28 or later (not Alpine) and a processor with AVX2, or macOS 15 on Apple Silicon, and Python 3.10 or later. The program it
runs comes with it. Early software: don't use it in production.

```sh
pip install bloodparse
bloodparse parse document.pdf
```

```python
from bloodparse import BloodParse

parser = BloodParse(output_format="markdown", ocr_enabled=False)
result = parser.parse("document.pdf")   # or bytes
print(result.text)
for page in result.pages:
    for item in page.text_items:
        print(item.text, item.x, item.y, item.width, item.height)
```

- `parse_batches(file, batch_size=25)` gives a long document a few pages at a time.
- `is_complex(file)` says which pages need OCR, and why.
- `screenshot(file, page_numbers=[1, 2])` gives pages as PNG.
- `await parser.aparse(file)` doesn't block the event loop.
- `search_items(page.text_items, "phrase")` finds a phrase and its box.

Each call starts the program and ends it again. For many small files, keep some running, which can also have a time limit:

```python
with BloodParse(pool_size=4, parse_timeout=30) as parser:
    result = parser.parse("document.pdf")   # ParseTimeoutError after 30 seconds
```

A document that takes over 5 minutes or 4 GB of memory is stopped, with a `ParseError` that says so. `BLOODPARSE_TIMEOUT` and `BLOODPARSE_MAX_MEMORY` in
the environment set other limits, in seconds and MB, and 0 takes one away.

**Office and CSV files** are read in milliseconds and without LibreOffice. Each page has its text, but no `text_items`, as
such a file doesn't say where its words stand. If you need the places, `office_reader="libreoffice"` has LibreOffice make a PDF first, which takes
seconds. Otherwise `result.has_places` is false, and a warning comes when code looks into `text_items`. Office files of 1995 and before always need LibreOffice.

All options are in `help(BloodParse)`. The first parse with OCR downloads Tesseract's data for the language. The command `bloodparse` comes with the package too.

Not there yet: LiteParse's `models`, which downloads models for the OCR engine `ocria-nano`.

Apache-2.0. Not affiliated with or endorsed by LlamaIndex.
