# Contributing to bloodparse

Thanks for helping, and be kind to each other here. bloodparse is a port of [LiteParse](https://github.com/run-llama/liteparse) to Blood
that aims to become better than it. Nearly all output is the same, byte for byte, and that decides most questions: LiteParse's
behaviour is right, odd cases included, unless a test shows that something else is better.
[DIFFERENCES.md](DIFFERENCES.md) lists where that is so.

## Report a problem
[Open an issue](https://github.com/doug-andrade/bloodparse/issues/new/choose) with the command, what you got and what you
expected. A small PDF that shows it helps most. **Issues are public, so never attach a private document**: make a page up
that has the same problem. Security problems go [through SECURITY.md](SECURITY.md) instead.

If LiteParse gives the same wrong result, please say so. It can still be fixed here.

## Good things to work on
- A document that comes out wrong, also if LiteParse gets it wrong too
- What [docs/accuracy.md](docs/accuracy.md#where-bloodparse-loses) lists as weak
- What [ROADMAP.md](ROADMAP.md) lists as left out or different
- Trying it on real scans and photos, or on a Mac with another macOS than 27, and telling what happened

For anything large, open an issue first, so that nobody works on it twice.

## Set up
You need Linux on x86-64 or arm64, or a Mac with Apple Silicon, with Git, Python 3, Clang 16 or later, CMake and
[Rust](https://rustup.rs). On Ubuntu 24.04 that is `sudo apt-get install git python3 clang cmake curl g++`, and Rust. On a Mac
it is Apple's command line tools, CMake and Rust; [docs/usage.md](docs/usage.md#on-a-mac) has what can go wrong. On arm64, Blood
builds for processors with ARMv8.2 and dot products. For older ones, such as that of a Raspberry Pi 4, set `BLOOD_CPU=generic`.

```sh
scripts/setup.sh                        # Blood, PDFium, Tesseract, resvg; a few minutes the first time
export PATH="$HOME/.blood/bin:$PATH"
sudo ldconfig "$PWD/vendor/lib"         # the tests load PDFium; not on a Mac
blood check && blood test
blood build -o ./bp
scripts/compare.py
```

**On a Mac, put `scripts/without_mac_fonts.sh` in front of `blood test` and every check.** The saved results were made without
its fonts, which change what PDFium measures, so most checks fail with them.

Everything downloaded goes to `vendor`, which Git ignores, and `~/.blood`.

Blood is young and changes often, so what you remember of it may be out of date. The guide of the pinned version is in
`~/.blood/toolchains/v0.0.28/share/skill/SKILL.md`, and `blood guide` lists more. Please don't change the version as part of
other work.

## Make a change
[ARCHITECTURE.md](ARCHITECTURE.md) says how a parse works and which file does what.
[docs/checks.md](docs/checks.md) says what each check compares and what every folder in `fixtures` holds. [AGENTS.md](AGENTS.md) is
written for coding agents, but its rules, such as those for PDFium's memory, hold for everyone. The most important ones:

- **Port behaviour together with its tests.** A ported file starts with a comment that names its Rust source file.
- **Never edit `fixtures/expected` or other saved results of LiteParse to make a check pass.** They are the measure.
- **A result that differs from LiteParse on purpose** needs an entry in [DIFFERENCES.md](DIFFERENCES.md), a test of its own, the
  scores of `scripts/accuracy.py` before and after, and the maintainer's agreement.
- **Never add LlamaIndex's model weights,** their settings, their lists of characters or anything made with them. Their licence
  isn't an open source one. The checks use made-up models.
- **Add only files that may be passed on.** For a new fixture, say in the pull request where it comes from. Make one up if you
  can. Code, data or fonts of others also need a line in [NOTICE](NOTICE).
- **Don't claim a speedup without a measured comparison.** `scripts/benchmark.py` has the way we measure.

## Before you send it
Run these, and say in the pull request which you ran:

```sh
blood check
blood lint        # exits with 1 and prints about 50 findings on unchanged code too: look at what is new
blood test
blood build -o ./bp
for check in scripts/compare_*.py; do
  [ "$check" = scripts/compare_packages.py ] || "$check" || echo "FAILED: $check"    # that one needs a LiteParse build
done
scripts/compare.py
scripts/check_docs.py
```

`.github/workflows/ci.yml` has the full list, with the checks of the Node, Python and WebAssembly packages. You need those only
if you changed what they use. After a change to a `package.blood` or to names that `program` or `wasm` uses, run
`scripts/test_blood_package.sh` too: only that finds what works here but not for a project that uses the library.

Keep a pull request to one subject, and add a line to [CHANGELOG.md](CHANGELOG.md) if a user would notice the change. You may
use AI tools; much of bloodparse was written with one. You answer for what you send, so read it and test it first.

## Give it a title
Write the title of a pull request as `type(part): what changed`. It becomes the title of the commit on `main`, and a check looks at it.

- `perf(pdf): read manuals over 8 MB with our own reader`
- `fix(office): stop LibreOffice when bloodparse is stopped as it starts`
- `docs: say which macOS versions were tried`

**Types:** `feat` (something new), `fix` (something was wrong), `perf` (less time, memory or size, with the same output), `refactor`
(other code that does the same), `test`, `docs`, `ci` and `chore` (anything else, such as a new version of a dependency).

**Parts:**

| part | what it is |
|---|---|
| `pdf` | reading and drawing PDFs: `src/pdf`, `src/reader`, `src/render`, `src/text` |
| `office` | Word, Excel and PowerPoint files, also through LibreOffice |
| `ocr` | all OCR engines, and which pages need them |
| `tables` | finding and reading tables, with the table models |
| `layout` | lines, columns, blocks and reading order |
| `markdown` | Markdown output, with math |
| `cli` | the `bloodparse` command: `program` |
| `python`, `node`, `wasm` | that package |
| `packages` | several packages, the Blood package, Homebrew and the install script |

Leave the part out if none fits or the change is in several: `feat: warn when reading stops at the page limit`.

After the colon, say exactly what is different now, in a few words that start with a verb, without a full stop. "Fix bug" or
"improvements" tells nobody anything.

If code or commands that worked before stop working, add a line to the description that starts with `Breaking:` and says what
to do instead.

## Licence
bloodparse is under [Apache-2.0](LICENSE). As section 5 of it says, what you send is under the same licence. There is no
other agreement to sign.
