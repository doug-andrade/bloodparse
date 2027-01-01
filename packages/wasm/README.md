# bloodparse for the browser

bloodparse as one WebAssembly module of 11.9 MB (4.8 MB compressed with gzip, 3.9 MB with Brotli), PDFium included, with JavaScript around it. It has the
names and results of LiteParse's `@llamaindex/liteparse-wasm` 2.26.0 (`LiteParse` is the same class as `BloodParse`), and runs in browsers, Node 20 and later, and other
hosts with the same functions. It asks for nothing from the network but its own `bloodparse.wasm`, and documents stay on the
machine unless your OCR engine sends them away.

It isn't published. `scripts/build_wasm.sh` makes `bloodparse.wasm` here; the other files need no build.

```js
import init, { BloodParse, searchItems } from "bloodparse-wasm";

await init(); // or init("/where/it/is/bloodparse.wasm")
const parser = new BloodParse({ outputFormat: "markdown" });
const { text, pages } = await parser.parse(new Uint8Array(await file.arrayBuffer()));

const found = searchItems(pages[0].textItems, { phrase: "total due" }); // boxes, also over several items
const needOcr = (await parser.isComplex(bytes)).filter((page) => page.needsOcr);
```

A long document takes less memory in batches. Rules that look across pages, such as those for running headers, see one
batch.

```js
const session = await parser.openBatchSession(bytes, 25);
for (let batch; (batch = await session.nextBatch()); ) use(batch.result, batch.startPage, batch.endPage);
session.free();
```

[index.d.ts](index.d.ts) has every option and result. Parsing takes the thread it is on, so run it in a worker to keep a page
responsive.

## OCR
There is no engine inside. Give one of yours, such as Tesseract.js or a service:

```js
const parser = new BloodParse({
  ocrEnabled: true,
  numWorkers: 2, // calls at once
  ocrEngine: {
    // a PNG file of the page; boxes are left, top, right, bottom in its pixels
    async recognize(png, width, height, language) {
      return [{ text: "Hello", bbox: [10, 20, 80, 40], confidence: 0.98 }];
    },
  },
  onOcrPage(page) {}, // each page as soon as it is read, before the whole document is laid out
});
```

A page the engine fails on keeps its own text. If all fail and one has hardly any text, `parse` fails, unless
`ocrFailureFatal` is false.

## Differences from LiteParse's package
- `OcriaNano` and `LiteParse.withOcriaNano`, the engine inside LiteParse's package, are missing, and with them the table
  model.
- SVG files are refused with a message, as resvg, which draws them, isn't in the module. PNG, JPEG, GIF, BMP, TIFF and WebP
  files are read. Some pixels of JPEG pictures inside TIFF files differ by 1, as in the program.
- `oldTables` is new, and will go again in a later version. It finds tables as before 0.3.0, with LiteParse's steps.
- `oldParagraphs` is new, and will go again in a later version. It cuts text into paragraphs, titles and lists as before 0.3.0, with LiteParse's rules.
- `pdfReader` is new: `auto`, the default as in the program, reads PDFs with bloodparse's own reader where it can, and PDFium does the rest.
  `pdfium` reads every page with PDFium. Both gave the same on 900 PDFs, as text and as Markdown, but for one number about how
  complex a page is in each of two files. There PDFium differs here in the seventh digit from PDFium in the program, and our reader doesn't.
- The bytes of images and screenshots are a `Uint8Array`, not an array of numbers.
- `docMeta.xmp` is there, and form fields that the document's own list leaves out are found, as in the program.
  LiteParse can do neither in WebAssembly.
- PDFium measures some text slightly differently after it drew a page. Each parse starts afresh here, so the same document
  always gives the same result; LiteParse's can change a little with what was parsed before.
- `init` gives the compiled module, not its functions.
- An engine's box, corner or confidence that is NaN or infinite counts as a failure of the engine. LiteParse gives such
  numbers on, crashes or never ends.
- Messages about an error in your engine or `onOcrPage` are worded a little differently, and leave out its stack.
- `DIFFERENCES.md`, in the root of the repository and beside this file in a built package, lists the bugs of LiteParse that
  are fixed here.
