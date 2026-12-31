# How accurately bloodparse reads

`scripts/accuracy.py` scores bloodparse and other programs on 1,788 real pages, against the
answers of three public test sets. One of the sets is by LlamaIndex, who also make LiteParse.
Measured on 2026-12-29 with the bloodparse that first had `table_headings.blood`. Each score is from 0 to 100, averaged over pages.
The newest scores, with later versions of bloodparse and the others and their speed, are in [BENCHMARKS.md](../BENCHMARKS.md#accuracy).

## Pages with text in the file
| What | Pages | bloodparse | LiteParse | pdfblood | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | bloodparse, no OCR | LiteParse, no OCR |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| olmocr/order | 220 | 88.6 | 75.5 ▼ | 85.3 ▼ | 58.6 ▼ | 83.4 ▼ | 10.4 ▼ | 87.8 | 81.1 ▼ |
| olmocr/table cells | 173 | 79.5 | 59.8 ▼ | 69.5 ▼ | 26.4 ▼ | 0.0 ▼ | 16.1 ▼ | 78.1 ▼ | 60.8 ▼ |
| olmocr/tiny print | 39 | 96.0 | 48.0 ▼ | 70.6 ▼ | 65.3 ▼ | 96.4 | 30.1 ▼ | 96.0 | 72.8 ▼ |
| opendataloader/order | 199 | 98.4 | 97.3 ▼ | 98.9 | 93.4 ▼ | 94.5 ▼ | 68.0 ▼ | 98.6 ▲ | 97.5 ▼ |
| opendataloader/tables | 42 | 86.0 | 79.4 ▼ | 66.6 ▼ | 34.2 ▼ | 0.0 ▼ | 15.4 ▼ | 84.2 | 77.7 ▼ |
| opendataloader/words | 199 | 97.4 | 97.3 | 96.4 ▼ | 91.2 ▼ | 95.7 ▼ | 66.1 ▼ | 96.0 ▼ | 95.9 ▼ |
| parsebench/order | 389 | 77.9 | 71.3 ▼ | 76.4 | 67.8 ▼ | 74.7 ▼ | 51.2 ▼ | 75.9 ▼ | 72.8 ▼ |
| parsebench/tables | 496 | 87.3 | 73.4 ▼ | 85.1 | 28.7 ▼ | 0.0 ▼ | 28.5 ▼ | 86.7 ▼ | 73.2 ▼ |
| parsebench/words | 398 | 88.9 | 88.0 ▼ | 84.7 ▼ | 82.5 ▼ | 83.8 ▼ | 80.0 ▼ | 85.3 ▼ | 85.0 ▼ |

▲ better than bloodparse, ▼ worse; no mark: the difference may be chance (95% range over pages). bpdf by sn41lz has 0.0 for
tables because it writes none, as its README says.

## Scans
Pages with fewer than 50 letters in the file. Of these programs, in these versions, only bloodparse and LiteParse have OCR.

| What | Pages | bloodparse | LiteParse | pdfblood | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | bloodparse, no OCR | LiteParse, no OCR |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| olmocr/old scans | 98 | 15.6 | 10.1 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| olmocr/old scans order | 83 | 13.7 | 6.9 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| olmocr/order | 11 | 27.4 | 12.6 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| olmocr/table cells | 15 | 35.9 | 28.6 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| olmocr/tiny print | 23 | 57.8 | 48.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| parsebench/order | 101 | 25.1 | 14.1 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| parsebench/words | 108 | 70.8 | 70.6 ▼ | 5.1 ▼ | 4.6 ▼ | 5.1 ▼ | 4.9 ▼ | 4.9 ▼ | 4.9 ▼ |

## What this says
- **bloodparse finds the most words** in both sets that score them. With OCR off it is about level with pdfblood.
- **bloodparse reads tables better than LiteParse** since it has steps of its own for them: 87 to 73 on ParseBench, 80 to 60 on
  olmOCR-bench and 86 to 79 on opendataloader-bench.
- **bloodparse keeps passages in order better than LiteParse,** by 89 to 75 on olmOCR-bench, 78 to 71 on ParseBench and 98 to 97
  on opendataloader-bench, with steps of its own for columns ([DIFFERENCES.md](../DIFFERENCES.md#reading-order-read-better)).
- **In tables it is ahead of pdfblood over all pages:** 87 to 85 on ParseBench (insurance, finance and government), which may be
  chance, 79.5 to 69.5 on olmOCR-bench, and 86 to 67 on the 42 pages of opendataloader-bench.
- **The gain is smaller on pages it wasn't made on.** The steps for tables were made in three rounds on 60% of the pages. The other
  40%, by document, weren't looked at. They were scored with OCR off a few times: when a round was done, and after fixes for
  faults that a review had found in other documents, though not after the last of these fixes. They are the fairer numbers for new
  documents, and there **pdfblood is still ahead on ParseBench**, by 83.5 to 82.1:

  | Tables, no OCR | Pages used, before | round one | round two | round three | pdfblood | Pages set aside, before | round one | round two | round three | pdfblood |
  |---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
  | ParseBench | 73.6 | 83.1 | 85.2 | 87.9 | 84.6 | 70.4 | 78.0 | 79.3 | 82.1 | 83.5 |
  | opendataloader-bench | 79.6 | 81.6 | 85.6 | 87.1 | 74.1 | 75.3 | 77.0 | 79.1 | 80.4 | 56.8 |
  | olmOCR-bench | 54.8 | 62.1 | 67.2 | 72.8 | 65.3 | 57.5 | 63.8 | 70.0 | 70.2 | 61.8 |

  Since then `table_repairs.blood` was added, looking at the same used pages and at 184 pages from other documents. It gives 0.3 more
  on ParseBench and 0.3 on olmOCR-bench on the pages set aside, scored once for it, 0.3 and 0.0 on the used ones, and changes nothing on
  opendataloader-bench or in the order of any set. After it came `whole_tables.blood`, for tables of text, which these sets have few of.
  On the pages set aside it gives 0.3 more on ParseBench (3 pages better, 1 worse) and 1.1 less on olmOCR-bench (1 page of 76), and
  0.0, 0.2 and 0.6 more on the used ones of ParseBench, olmOCR-bench and opendataloader-bench. It was kept for what it does to
  contracts and to pages of web tables: on 46 of those that weren't looked at, the score went from 61.8 to 68.3. The tables on this
  page don't have these two steps yet.

- **In order it is ahead of pdfblood on olmOCR-bench** (88.6 to 85.3), and about level on the others: 77.9 to 76.4 on ParseBench and
  98.4 to 98.9 on opendataloader-bench. The last two differences may be chance.
- **On pages it wasn't made on, it is mixed.** The steps for order were made on 60% of these pages and, in a second round, on
  other documents. The other 40%, by document, weren't looked at, only scored as a whole, a number of times while the work went
  on. There **pdfblood is still a little ahead on ParseBench and opendataloader-bench**:

  | Order, with OCR | Pages used, before | round one | round two | pdfblood | Pages set aside, before | round one | round two | pdfblood |
  |---|--:|--:|--:|--:|--:|--:|--:|--:|
  | olmOCR-bench | 72.7 | 86.3 | 86.7 | 83.5 | 78.4 | 86.1 | 89.8 | 87.3 |
  | ParseBench | 70.6 | 76.5 | 78.1 | 75.1 | 72.4 | 76.1 | 77.3 | 78.3 |
  | opendataloader-bench | 97.7 | 98.8 | 98.7 | 99.2 | 96.7 | 98.0 | 98.0 | 98.5 |

  "Before" is without the steps for tables too. Both rounds are with them, and round two with the five lines below (4.) as well.
- **New documents say the same.** For the second round, pages were gathered whose right order is known from another source: the XML
  of journals, the tags in a PDF, the source of papers, texts in 32 languages, and pages set for the test with
  text from old books. Some documents were set aside and only scored, a few times. Order there, no OCR:

  | Pages set aside | Documents | bloodparse, before round two | after | pdfblood |
  |---|--:|--:|--:|--:|
  | Medical journals | 50 | 97.8 | 98.5 | 98.4 |
  | Tagged PDFs from the web | 25 | 90.4 | 93.0 | 96.2 |
  | Pages in many languages | 33 | 86.5 | 91.0 | 90.5 |
  | Papers set by TeX | 39 | 98.8 | 99.0 | 98.5 |
  | Pages set for the test | 231 | 96.4 | 97.9 | 97.6 |

  These files aren't in the repository, and `scripts/accuracy.py` doesn't use them.
- **Old scans are read badly:** a sixth of the passages asked for are found. Many of these pages are handwritten.

### Where bloodparse loses
1. **Tables that lose rows or aren't found.** Before the new reading order and the second round on tables, it gave less than 60% of the rows on
   46 of ParseBench's 503 table pages, and no table at all on 13. For LiteParse these are 78 and 22. Causes seen: tables without numbers, tables side by side,
   and tables on a page that is taken for a table of contents.
2. **Letters.** Before the second round on order, of the 23 points missing for it on ParseBench, about 14 are lost because letters of a passage are wrong or
   missing (OCR, and fonts that don't say what their letters are), about 5 because of the answer itself, and about 4 because of the
   layout. Of the 14 missing on olmOCR-bench, it is about 5, 5 and 3. This is an estimate from the pages that were looked at.
3. **Layout that is still mixed,** mostly pages with columns of different widths, notes in the margin and text around figures.
4. **Hidden text of scans.** It is kept now if it looks as good as what OCR reads, so tiny print went from 48 to 96. The rule compares
   the two, or for clearly good text only five lines, so it can pick wrong. The five lines take
   about 0.2 points from order on olmOCR-bench: one page loses 60 points and one gains 25.

## Warnings of pages that were read badly
bloodparse names pages that the built-in OCR was unsure of or could hardly read ([docs/usage.md](usage.md#pages-that-ocr-read-badly)).
Of the 706 pages whose words are scored, this many have such a warning, by that score:

| Pages | Words under 70 | 70 to 80 | 80 to 90 | 90 and over |
|---|--:|--:|--:|--:|
| Text in the file, used | 12 of 21 | 1 of 9 | 0 of 27 | 0 of 303 |
| Text in the file, set aside | 6 of 17 | 0 of 3 | 0 of 18 | 0 of 199 |
| Scans, used | 18 of 20 | 3 of 10 | 1 of 13 | 0 of 24 |
| Scans, set aside | 9 of 10 | 3 of 4 | 1 of 14 | 0 of 14 |

`scripts/accuracy.py --work DIR --warnings` counts them. The limits were chosen on the pages used, and the pages set aside were
scored twice. Pages with text in the file get a warning only where OCR read them all the same, such as a scan with a few letters of its
own.

- **With `--ocr-data fast`** the limits, which were chosen for the usual data, do about as well: of the pages set aside, 14 of 28 with
  words under 70 have a warning, and 0 of 244 with 80 and over.
- **Badly read pages without a warning** mostly have text in the file that is wrong or stored in the wrong order, such as Hindi and Thai,
  or words in a picture that OCR left out.
- **Nothing is said of tables or of the order.** No simple sign of a wrong table was found: of 47 pages with under half of a table right, a
  missing table, several numbers in one cell or many empty cells showed at most 9, or came as often on good pages.
- A map, a drawing without words or a QR code, as the only thing on a page, can get the warning too, and a scan so dark, grainy, pale
  or blurred that no writing stands out gets none, even if nothing was read.

## How it is scored
- **words**: the F1 score of the words on the page, wherever they are. Missing, wrong, joined and made-up words all cost.
- **order**: of pairs of passages where one comes first, the share in the right order, each passage in one piece. So a passage
  mixed with another column counts as wrong. For opendataloader-bench, which has whole pages as answers: how much of the
  words found is in the order of the answer.
- **tables**: the F1 score of pairs of neighbouring cells, across and down, as in the ICDAR 2013 table competition.
- **table cells**: of questions such as "what is above 4.11", the share with the right answer.
- **scans** and **tiny print**: of passages asked for, the share found.

Style doesn't count: Markdown and HTML marks, upper and lower case, kinds of quotes and dashes (also the
letters ʼ and ˮ where they stand for quotes), line breaks, words split at the end of a line, and whether a merged cell is repeated or left empty are taken away from both sides first.
`scripts/accuracy_test.py` tests that. Speed is in [BENCHMARKS.md](../BENCHMARKS.md).

**Checked against the test sets' own scoring.** olmOCR-bench's tests put bloodparse, pdfblood, bloody-markitdown and the two bpdf
in the same order for reading order and tables. What they count as right, ours do too, but for tiny print, where they pass
nearly every passage when a program gives only a line break, as some do for scans. That is why ours are used. Theirs
are a little stricter: of 2,346 answers, ours count 120 to 160 more as right,
mostly for hyphens, quotes and headings of merged cells. ParseBench's two table scores, on every fourth page, were 67 and 24 for
bloodparse and 79 and 48 for pdfblood, where ours were 72 and 87. That was before `number_tables.blood`.

## The test sets
None of their files are in this repository. The script fetches them (about 1.5 GB on disk), at fixed versions.

| Set | Licence | Used here | Answers made by |
|---|---|---|---|
| [ParseBench](https://huggingface.co/datasets/llamaindex/ParseBench) | Apache-2.0 | text and tables | an AI model, corrected by people |
| [olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench) | ODC-BY 1.0 | columns, tables, old scans, tiny print | AI models and people |
| [opendataloader-bench](https://github.com/opendataloader-project/opendataloader-bench) | Apache-2.0 | all 200 pages | based on DP-Bench by Upstage |

## What to keep in mind
- **Some programs were tuned on these sets.** ParseBench is by LlamaIndex, who also make LiteParse. LiteParse's README gives its
  scores on all three sets, its changes are tried on olmOCR-bench and on ParseBench-2, the next version of ParseBench, and
  comments in its code name pages of ParseBench and opendataloader-bench that a rule was made for. bloodparse is a port of it,
  so it has those rules too, and its own steps for tables and for order were each made on 60% of these pages. pdfblood says it fitted its rules for headings on opendataloader-bench and others; headings
  aren't scored here. We don't know of tuning in the rest.
- The answers have mistakes, so 100 can't be reached. On ParseBench's 389 pages with text in the file, 19% of the
  pairs of passages come out right with none of the six programs.
- Each file is one page, so what helps over many pages, such as finding running headers, isn't tested. Leaving out headers
  and footers, as bloodparse and LiteParse do, can cost words.
- Not used: formulas, charts, headings, bold text, and olmOCR-bench's test that headers and footers are left out, which is a
  matter of taste.

## Run it
It needs `./bp`, Python 3.10, Git and Git LFS. With OCR the first run takes about ten minutes, later ones a minute.

```sh
scripts/accuracy.py --work ../accuracy
scripts/accuracy.py --work ../accuracy --tool "pdfblood=/path/to/pdfblood markdown {pdf}"
scripts/accuracy.py --work ../accuracy --tool "pdfblood=/path/to/pdfblood markdown {pdf}" --worst parsebench/tables
```

Any command that prints Markdown or plain text for one PDF can be a `--tool`. The last line lists the pages where bloodparse is
furthest behind. The versions scored above, all run with their default options:

| Program | Version | Command |
|---|---|---|
| bloodparse | 28d9f83 with the third round on tables added, a port of LiteParse 2.26.0 | `bp parse -q --format markdown --image-mode off FILE` |
| [LiteParse](https://github.com/run-llama/liteparse) | 2.26.0 (4ba3c65), with Tesseract | `lit parse -q --format markdown --image-mode off FILE` |
| [pdfblood](https://github.com/ohernandezdev/pdfblood) | 0.2.0 (b5028ae) | `pdfblood markdown FILE` |
| [bloody-markitdown](https://github.com/pcstyleorg/bloody-markitdown) | 0.3.3 (b9c0376) | `bloody-markitdown FILE` |
| [bpdf by sn41lz](https://github.com/sn41lz/bpdf) | 0.1.0 (129f267) | `bpdf md FILE` |
| [bpdf by aligunesv](https://github.com/aligunesv/bpdf) | 0.1.0 (1c0a93a) | `bpdf FILE` |

A page on which a program fails counts as empty: 7 for bloody-markitdown, and 248 for bpdf by aligunesv, nearly all scans, which
it refuses.
