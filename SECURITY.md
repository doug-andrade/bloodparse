# Security

bloodparse is early software, on a language that isn't finished. Don't rely on it to protect anything yet.

## Report a problem
Please don't open a public issue. Use GitHub's private form:
**[Report a vulnerability](https://github.com/doug-andrade/bloodparse/security/advisories/new)**. Say what happens, with which
command and version (`git rev-parse HEAD`), and attach a file that shows it if you can.

This is a small project without a team on call, so there is no promised time for an answer. Only the newest `main` gets fixes.

## What counts
Please report, for example:
- a document that makes bloodparse run code, or read or write outside its own memory;
- a document or picture that shows, changes or sends other files of the computer. SVG files with `--svg-linked-pictures` may
  show pictures from other files: that is what the option is for;
- a way for an agent to read a file through `bloodparse mcp` that [the guide](docs/usage.md#for-ai-agents-an-mcp-server) says it can't;
- a password, a login or a page that ends up where it shouldn't, such as at another host than the OCR server you named;
- a download that is used without its checksum being right.

A flaw in PDFium, Tesseract, Leptonica, resvg, LibreOffice or Blood itself is best reported to that project. Tell us too if
bloodparse should change how it uses it. If LiteParse has the same flaw, it has
[a policy of its own](https://github.com/run-llama/liteparse/security/policy).

## What is known
These aren't secrets, so an ordinary issue is fine for them:
- **`https` to an OCR server relies on Blood's TLS package, which is unaudited.** So do the downloads of language data, whose
  checksums are checked. [docs/usage.md](docs/usage.md#with-a-server) says what to do instead.
- **A document can take much time or memory, or end the program.** Some made-up SVG files do, and so do some PDFs. PDFium has no
  limit on how much a page may draw, so one of 2 KB can ask for all the memory, while its text is read, too. bloodparse stops such a
  document after 5 minutes or at 4 GB, unless you [set other limits](docs/usage.md#limits-on-time-and-memory). Nothing of it
  comes out then. A few files still crash the program, such as an SVG file nested so deeply that the stack runs out, and that ends a
  batch of one job.
- **The limits don't cover everything.** LibreOffice's own memory isn't counted, and each job of `batch-parse --jobs` and each program
  of a pool has the whole limit to itself. The library for other Blood projects and the package for the browser have no limits.
- **`bloodparse mcp` looks at a path before it opens the file.** Somebody who can change the folders that you named could swap the file for a
  link to another in between.
- **Programs and libraries that you name are run as they are:** LibreOffice, ONNX Runtime and the models beside it.

## If you read files from strangers
Run bloodparse in a container or another sandbox, one document at a time, with limits on time, memory and disk, without
network access, and as a user that can read nothing else that matters.

bloodparse has limits of its own, which are wide enough for large documents. For files from strangers, set lower ones:

```sh
bp parse file.pdf --timeout 60 --max-memory 1000
```

It exits with 1 if the file goes over one of them. These limits are there to keep a computer usable, and they are no sandbox: they
look 20 times a second, and code that a document managed to run could turn them off. So set those of the sandbox too.
