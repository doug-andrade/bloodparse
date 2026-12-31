# bloodparse for Node

Reads text from PDF, Office and picture files, with its layout, tables and Markdown. It is a port of
[LiteParse](https://github.com/run-llama/liteparse) and has the interface of its Node package, so `bloodparse` can take the
place of `@llamaindex/liteparse` in an import: `LiteParse` is the same class as `BloodParse`.

It needs Linux on x86-64 with glibc 2.28 or later (not Alpine) and a processor with AVX2, or macOS 15 on Apple Silicon, and Node 18.14 or later. The program it runs comes with
it, in a package of its own for each system, so don't install with `--omit=optional`. Early software: don't use it in production.

```sh
npm install bloodparse
npx bloodparse parse document.pdf
```

```js
import { BloodParse } from "bloodparse"; // or require("bloodparse")

const parser = new BloodParse({ outputFormat: "markdown", ocrEnabled: false });
const result = await parser.parse("document.pdf"); // or a Buffer or Uint8Array
console.log(result.text);
for (const page of result.pages) {
  for (const { text, x, y, width, height } of page.textItems) console.log(text, x, y, width, height);
}
```

- `for await (const batch of parser.parseBatches(file, { batchSize: 25 }))` gives a long document a few pages at a time.
- `isComplex(file)` says which pages need OCR, and why.
- `screenshot(file, [1, 2])` gives pages as PNG.
- `parsePages(pages)` lays out text that you read yourself.
- `searchItems(page.textItems, { phrase: "total due" })` finds a phrase and its box.

Each call starts the program and ends it again. For many small files, keep some running, which can also have a time limit:

```js
const parser = new BloodParse({ poolSize: 4, parseTimeoutMs: 30_000 });
const result = await parser.parse("document.pdf"); // ParseTimeoutError after 30 seconds
parser.close();
```

A document that takes over 5 minutes or 4 GB of memory is stopped, and `parse` throws an error that says so. `BLOODPARSE_TIMEOUT` and `BLOODPARSE_MAX_MEMORY` in
the environment set other limits, in seconds and MB, and 0 takes one away.

**Office and CSV files** are read in milliseconds and without LibreOffice. Each page has its text, but no `textItems`, as
such a file doesn't say where its words stand. If you need the places, `officeReader: "libreoffice"` has LibreOffice make a PDF first, which takes
seconds. Otherwise `result.hasPlaces` is false, and a warning comes once when code looks into `textItems`. Office files of 1995 and before always need LibreOffice.

The type `LiteParseConfig` describes all options. The first parse with OCR downloads Tesseract's data for the language.
The command `bloodparse` comes with the package too.

Not there yet: LiteParse's `models`, which downloads models for the OCR engine `ocria-nano`.

Apache-2.0. Not affiliated with or endorsed by LlamaIndex.
