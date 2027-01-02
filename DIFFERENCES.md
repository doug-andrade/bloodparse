# Where the output differs from LiteParse's on purpose

bloodparse aims to give the output LiteParse 2.26.0 gives, byte for byte, but for the bugs of LiteParse that are fixed
here, and for paragraphs, titles, lists, tables, the reading order and some letters, which it reads better.
What isn't ported is in [ROADMAP.md](ROADMAP.md), not here.

## Fixed
Each has a test of its own. Some change results saved from LiteParse, all for made-up inputs, and none in
`fixtures/expected`. LiteParse's files stay as they are, and `fixtures/fixed` has what bloodparse gives for those inputs,
which the checks compare with instead.

The layout blocks (`--extract-blocks`) are those that the Markdown is written from, so every fix of the Markdown below shows
in them too: their kinds and text, and which items belong to them.

| What LiteParse does | When | Here |
|---|---|---|
| Misses a heading that a bookmark names (Markdown) | The page is turned on its side or upside down, starts elsewhere than at 0, or has a `/UserUnit`: the bookmark's height in the file is taken for the one on the page | The bookmark is placed on the page as it is shown. One to the edge of such a page may name any line on it, as with LiteParse. `y_pdf` in the JSON is still the number in the file |
| Says that a scan with old OCR text under it needs no OCR (`is-complex`, `--complexity`, OCR) | The page is turned on its side: its size is compared with that of the unturned scan | The reason `invisible-text-layer` is given |
| Takes two columns of ragged lines for a table, and reads across them | A third, sparse column, such as equation numbers or a chart's labels, was dropped: the numbers of the wrong columns are looked at after that | The numbers of the columns that are left are used |
| Leaves a wide fraction in pieces | Papers and slides set by TeX on pages much wider than US Letter, as every page is taken to be 612 points wide | The page's own width counts if it is wider |
| Gives a heading the box of a line that isn't part of it, and a long note in larger type the box of only one of its lines | Headings of several lines that reach the limit of 140 characters. The layout blocks (`--extract-blocks`) show the box, and it steers which blocks belong together | The box is the one around its lines |
| Loses numbers in the middle of the page (all formats; the text output keeps them) | Three or more short numbers below each other there, such as in a chart: they are taken for the numbers of lines between two columns | They go only if they count up by even steps |
| Writes screenshots to the root directory | `screenshot -o ""` | They go to the current directory, which LiteParse prepares for them too |
| Can leave LibreOffice running, and leaves temporary files | It is ended while an Office file is converted, by Ctrl-C, a signal or a closed terminal. LibreOffice's own files also stay after the time limit | LibreOffice is stopped and the directories are removed, also after `kill -9`. An empty socket of LibreOffice can stay in `/tmp` |
| Fails to convert an Office file whose name starts with `-` | The path is relative, such as `-- -x.docx`: LibreOffice takes it for an option | The path gets `./` in front |
| Doesn't open an Office file that is protected by a password | `--password` is given: it is passed on in a way LibreOffice doesn't take for a password | If the file doesn't open as in LiteParse, LibreOffice gets the password from a macro. It can't open every kind of protection, such as that of `.ppt` files |
| Shows the password of an Office file to every user of the computer, in the list of running programs, and splits a CSV file at the letters of the password | `--password` is given: it is an argument of LibreOffice, which takes it for the separators of a CSV file | Only a file that no other user can read has it, for as long as LibreOffice runs. The arguments of `bp` itself are still in that list |
| Says "LibreOffice conversion succeeded but output PDF not found" | The Office file isn't there | "file not found" |
| Spoils the colours, or shows columns of the picture at the wrong end | A TIFF file with more samples than its colours and alpha need, which is stored as differences or in tiles | They are left out |
| Refuses the file ("no lzw end code found") | Some TIFF files with LZW data in tiles that reach past the edge of the picture | It is read |
| Refuses the file | A BMP file whose header lists the bits of the colours and of the transparency apart (compression type 6) | It is read, with the colours it would have as type 3 |
| Sends every page ten times to an OCR server that is down, and waits over a minute for each: a scan of 100 pages takes over half an hour to fail | The server refused every connection, or its name wasn't known, for five minutes, and nothing else has happened in the run: no answer, not even an error, no dropped connection and no timeout | The pages after that, also those of the next files of a `batch-parse`, are sent once. The first sign of the server gives all pages their ten attempts back. The cost: if the server first starts more than five minutes after the run, the pages after that can fail too, where LiteParse loses only those it had given up on by then |
| Shows another host the whole address of the OCR server, with a key in its query, and sends that host the login and cookies too once it redirects again | The OCR server redirects to another host | The other host gets only the server's origin as `Referer`, and never the login or cookies |
| Garbles or drops the prefix of page labels, such as "i" for "AÿIi" | An encrypted file whose form fields had to be repaired (`--extract-form-fields`), and a prefix with letters outside ASCII | The label is as it is without that option |
| Shows any picture on the computer that reads the file, also a private one | An SVG file names it by its path | It is left out, unless `--svg-linked-pictures` is given. Pictures inside the SVG file are shown |
| Misplaces all text, and squeezes or stretches it, also in the picture sent to OCR | A page with a filled in form field that takes its `/MediaBox` or `/CropBox` from `/Pages` and isn't US Letter (A4, say), or whose `/CropBox` reaches past its `/MediaBox` | The page keeps its boxes when its form fields are drawn into it |
| Sends a page to OCR without need, or doesn't send it | Text drawn as shapes, on a page that is turned, starts elsewhere than at 0 or has a `/UserUnit`: the shapes are measured in the wrong place | They are measured where they are shown |
| Leaves the page's own text, such as a stamped page number, up to some tens of points off | Slanted scans read by OCR: the text is moved to set the scan straight, and only OCR's text is moved back | The page's own text is moved back too |
| Shows text as code, some of it as Python, and joins what is left with less regard for its layout (Markdown) | A document typed in Courier or another font with even widths, as many older contracts are | If most of the document is in such a font and reads as text, with 5 or more words a line and hardly any signs that only code has, it is treated as in any other font, but a line that ends early on purpose, and each line of a list or an address, stays a paragraph of its own. Diagrams and grammars in it, by their signs, stay code. In lines that read as text, words that are also English, such as "for" and "from", count as Python only where they have the shape of code, such as `from a import b`. A log of whole sentences, typed in such a font, is taken for text too |
| Puts letters into the text that aren't on the page, such as "Il" for the "i = 1" under a sum | OCR is on, and has pages read that show only text the file already gives, straight lines and boxes, or nothing at all, such as slides with little text | Such pages aren't read by Tesseract or ocria-nano. An OCR server, and an engine in JavaScript, still get them. A page is read as before if anything else is on it, such as a picture, a curve, a dashed or slanted line, a box filled with a pattern or a gradient, small boxes side by side or thick bars that touch, or a letter that isn't in the text. What can be missed: letters over an inch high made of thin boxes or lines, or over 3 inches made of any. Tesseract's message "Empty page!!" is gone for the pages left out. `is-complex` and `--complexity` still say what LiteParse says |
| Reads the same picture again and again, such as a logo on each of hundreds of pages. The text is the same as here | OCR is on, and pages look the same to it once the text that the file already gives is painted over | Tesseract or ocria-nano reads the first of them, and the others get what it found. The same means each byte of the page's picture, its size and its resolution. If reading the first fails, so do the others. An OCR server, and an engine in JavaScript, still get every page |
| Replaces text in Thai, Arabic, Hindi and other scripts with Latin letters that make no sense, or loses most of it | Built-in OCR or an OCR server is on and set to English, and the page looks garbled, as the fonts of these scripts often lack a Unicode for joined letters | The page's own text stays if OCR isn't sure of most of what it reads there, or reads what the text says. Where a broken font makes English look like another script, OCR is sure, and replaces it as before |
| Puts a space into a word where its underline ends, such as "Render X" for "RenderX" | Text and JSON of the command line, rarely: some words of which only a part is underlined | "RenderX", as `parse` and `batch-parse` don't read underlines for these outputs. The packages, and options that need the page's lines, such as `--extract-vector-graphics`, `--extract-blocks` and `--complexity`, still give the space |
| Reads "2.1Term" | The number of a clause ("2.1", "3." or "(a)") starts a line and is drawn apart from its text, but closer than words are | "2.1 Term". It stays joined where the page shows no gap, but the white edge of a wide letter such as M counts as one, so a line that starts with "1.5MHz" reads "1.5 MHz" |

A damaged PDF gives what is left of it, also where LiteParse refuses the file or leaves pages out, and a warning for each page
that may lack text, where LiteParse says nothing. The JSON output has a list `warnings` only if there are any. A sound file gives the same as
before. [docs/usage.md](docs/usage.md#damaged-files) has more.

A document with more pages, sheets or slides than `--max-pages`, 1,000 by default, gives such a warning too, where LiteParse leaves out
the rest and says nothing. The pages that are read are the same, and a limit below 1,000 gives no warning.

A page that the built-in OCR was unsure of, or that shows writing of which OCR read hardly anything, gives a warning too. LiteParse
says nothing there. The text is the same. [docs/usage.md](docs/usage.md#pages-that-ocr-read-badly) has more.

The output for Word, Excel and PowerPoint files (`.docx`, `.docm`, `.doc`, `.xlsx`, `.xlsm`, `.xls`, `.pptx`, `.pptm`, `.ppt`) and for RTF (`.rtf`), OpenDocument texts, spreadsheets and presentations (`.odt`, `.ott`, `.ods`, `.ots`, `.odp`, `.otp`) and CSV and TSV files comes from bloodparse's
own reader, not from a PDF that LibreOffice made. A document is one page, with each header and footer once, and its notes and comments at the end.
Each sheet is a page with its name as the label, and each slide is one with its notes and comments. Hidden slides are left out. No table is cut at the edge of the paper, and no OCR or PDF is involved.
A CSV or TSV file is one page with one table: LiteParse gives the text of a printed page, where columns can run together, long numbers lose digits, and `00123` is `123`.
JSON has the text of each page, but no text items, as an Office file doesn't say where its words stand. It says `"has_places": false`, and the size of a page only for `.docx` and `.pptx` files. Doug chose that as the default, since LibreOffice takes seconds.
`--office-reader libreoffice` gives what LiteParse gives. [docs/usage.md](docs/usage.md) has more.

LiteParse stops with a crash, which also ends a whole `batch-parse`, where bloodparse goes on:

- a bookmark that leads to itself (its stack overflows, or it never ends);
- a very large page, such as 14,400 by 14,400 units with a `/UserUnit` of 100, with a long slanted line or a large box
  drawn on it (it asks for 12 GB of memory, and for 585 GB on some others), or one much wider still with text in columns;
- a TIFF file with colours in planes of their own and in tiles;
- a PNG file whose palette ends in the middle of a colour. The colours before are used;
- an SVG file that says it is huge, such as 60,000 by 60,000 pixels (it asks for 14 GB of memory). It is refused here;
- a table model whose parts don't fit together, or that reads pages at a size it can't: a `.bin` file at another than 1024
  pixels, an `.onnx` file at more than 4096 here. Some such models LiteParse runs, but it reads numbers past the ends of
  its lists. They are ignored here, with a warning;
- a page that PDFium crashes on while it is drawn for OCR, or takes longer than a minute for. LiteParse never stops waiting. Here the page
  keeps the text it has, without OCR, and a warning names it.

LiteParse can be kept busy for minutes or hours by a small TIFF file whose strips all share the same data. Here the file is
refused if more than 16 MB are read again that way, or if unpacking it all would take more than 2 GB.

## Tables of numbers, read better
LiteParse reads each region of a page on its own, so a table that the layout cut in pieces comes out as text, and one whose
lines part only groups of rows has several rows in each cell (`| MD TX WV | A A A | 1 38 1 |`). `number_tables.blood` is a
step of our own before that, for Markdown and `--extract-blocks`:

- It looks at the whole page for numbers that stand below each other. From them come the columns, from the rows of numbers
  the rows, and from the lines above the header, with a heading over several columns repeated in each. A sign such as `$`,
  `%` or `)` stays with its number.
- The heading of each such table is read once more when all tables are found, also of those that LiteParse's rules found
  (`table_headings.blood`). Lines above the numbers that were left in a text become part of it, and a title in it a text.
  No word is lost: a heading stays as it was where that isn't sure, or where a name would be cut or be over fewer columns.
- A table of text, without numbers, gets the names above it too, and so does a list with pages, if each column has one. The names stand close above it,
  with more than a space between them, so that no sentence, title of a part or head of the page is taken for names.
- When a line has as many names as the table has columns, each gets one, also where they stand close. Where the names below
  repeat, as in "2024 | 2023 | 2024 | 2023", each name above is over one round of them.
- Names over names that repeat, such as "2024" and "2023" each over "Home | Abroad | Total", are over their group also where they
  stand far from the middle of it.
- The title of a part of the table, between the names and the numbers or on a line of its own further down, is a row of its own and
  no name of the column that it stands above. A column with nothing in it and no name of its own is left out.
- The turned name of a group of rows left of a table is written as text right after it. LiteParse leaves it out.
- What it finds is used only where LiteParse's rules find no table, or one that is clearly worse: fewer rows, fuller cells or
  columns without names. It isn't used if it would leave out much of the other table's text, or for only a part of it.
- A total such as "$ 950" stays in its column where a ")" or "%" behind the numbers above stands further out.
- A long label without numbers, such as the first of its two lines or the title of the next rows, does not cut a table when numbers
  go on right below it in the same columns.
- Lines of running text from another region of the page, such as the column of text beside a table, are left out of it, and stay text.
  That needs at least half of the rows beside them to have names of their own.
- The page's number right below a table, such as "- 15 -", is no part of it and comes after it.
- The name of the rows below it, such as "Unpaid obligations:", is a row of its own, and isn't joined to the label above it.
- Names with a year over each column of numbers, such as "2023 actual", are the header also where they stand up to four lines above the
  numbers, as where drawn lines and the title of the first rows come between.
- Names of groups of rows left of the table, such as "MPT" beside its rows "7B" and "30B", get a column of their own.
- Lines below the names that give sizes, such as "7.1B" and "6.9B", are rows of the table and no names.
- Dots that lead from a label to its numbers make no rows, also where their boxes are only as high as the dots.
- Numbers that stand halfway down a label of two lines make one row with it.
- One row of numbers is enough where a row of years stands above it.
- Numbered clauses, lists, phone numbers and lines typed with even widths are read as before.

It was made on 60% of the pages of three public test sets. The other 40%, by document, weren't looked at. They were scored
when it was done, and again after each of two rounds of fixes for faults that a review had found in other documents. Without OCR, the scores for tables there went from
70.4 to 78.0 (ParseBench), 75.3 to 77.0 (opendataloader-bench) and 57.5 to 63.8 (olmOCR-bench);
[docs/accuracy.md](docs/accuracy.md) has all pages. Of these pages, 73 got better and 14 worse. Of the 510 contracts of
CUAD, 459 give the same Markdown as before.

Plain text is unchanged, and so is JSON but for the layout blocks. The tests are in `number_tables_tests.blood`.

## Tables of text, cut tables, charts and links
A second round, for Markdown and `--extract-blocks`:

- **Tables without numbers** are found by the white space between their columns, on the whole page (`aligned_tables.blood`), also
  where they go across both halves of a page. References, lists whose entries start with bullets, numbered clauses, equations and running text
  in columns are left alone, and so are words one space apart in typed text. A list of contents becomes a table only where its page
  numbers would otherwise end up apart from its names, or its entries would run on in one paragraph. Names, addresses and signatures of two parties side by side become a table on purpose: before, the
  lines of both were run together.
  Two columns of which one has long text are a table only where each row starts in both, such as fees and what they pay for;
  numbered or lettered ones need names of the columns above them. References of papers stay text, and so do the short texts under
  large headings and numbers of a designed page.
- **Headings of several lines** over several columns stay together: "Three months ended / 30 September" is one name.
- **Tables that were cut in pieces** are joined, lines that go on with a text in the row above join it, and the name of a group of
  rows that stands at half their height is given to each of them (`table_joins.blood`). The same row twice in a row no longer
  starts a new table.
- **Tables side by side** that were read as one are parted (`side_tables.blood`): where the same names repeat behind a gap at least
  1.3 times as wide as the others, or where drawn lines go over all of each table and none goes on between them. LiteParse needs an empty column
  between them.
- **Tables are repaired** before their headings are read (`table_repairs.blood`): a row whose cells hold several lines of numbers
  at the same heights becomes a row for each. Latitudes and longitudes, ranges such as 3.5-3.6, marks of notes between them and names of several
  lines beside them count too, if two columns or more hold numbers. A row also becomes several where its names each start at the left
  edge and go on in lines further in, or where entries beside one label start at the same heights, or where most names have a short value beside each. Running texts side by side stay in one row. Numbers in one merged cell get the cells of the columns they stand in, and numbers
  cut at the spaces between their thousands are whole again, unless they may be two columns of three digits. Names or numbers
  right beside a table of numbers, a line for each row, become a column of it, or several. Labels and values
  at the top of a form, such as "State: Texas Filing Company:", are lines of text, but not where two parties sign beside each
  other. LiteParse's rules leave all of these as they found them.
- **Two halves of one row** are joined, where a sheet sets some cells of a row at its top and others at its foot: two rows that share a
  part of their height and no column are one. The bold or larger title of a group of rows that stood in one cell with the name below it
  gets a row of its own.
- **Names of columns set so tight** that no space parts them are still parted where each starts at the left edge of its column.
- **Labels of several lines** beside values of one stay with them, in the last row too if two rows above show how far apart the
  lines of a label are. A note right below the last row stays out of its label if it starts with a capital where the other
  labels go on in lower case, or if its first word had room in the line above. A telephone number written with spaces, such as
  "055 1234567", is one value and no longer keeps the form around it from being a table. LiteParse gives all labels first and
  all values after them, or a value in the middle of its label.
- **Tables of text are read again as a whole** (`whole_tables.blood`), if fewer than four in ten of their cells are numbers. Every way
  to part the region into rows and columns has a cost, such as for a cell without text, a line of a cell that had room in the line
  before, or a drawn line within a row. The cheapest one replaces the tables found there if it is clearly better than they are by
  the same sum. So a table that was cut in pieces is one again, and a cell of several lines is one cell. It stays as found
  where the new reading would lose text, take in a text beside the table, or part what drawn lines hold together.
- **Charts** whose axis was read as a table, such as "80% | 60% | 40%" below each other, are written as lines of text.
- **The grid lines of a chart** no longer strike through the numbers and names that they cross (`decorations.blood`, `strike` in JSON
  too). A line strikes through text only if the texts at its height cover at least 30% of it.
- **Drawn charts** are found before tables (`charts.blood`), by numbers that go down by even steps and have a grid line or a mark at their
  middle, or such numbers below the chart. Each axis is written on a line of its own, and the other numbers and names of the
  chart as lines of text, the values of a bar behind its name ("Spring: 37 3"). Before, they became tables, titles and rules. A chart whose text reads as a table, with values beside
  six names or more, or that has a table in it, is left to the finders of tables. So are rows with values in the same columns below such
  numbers, as in a table with years as its names, rows of short words such as "Yes" there, and numbers that each have the same names right
  below, as "Men" and "Women". A page with more than 2,000 runs of even numbers is left to them too. `--old-tables` turns this off.
- **Words parted at the end of a line** are whole again in cells and names of columns, "re-sponse" as "response", as they are in paragraphs. The hyphen
  stays after "non" and "self", after tens such as "twenty", before "and" and "or", in addresses and in "ready-to-eat", and where the page has both parts as words of their own, unless the page also
  has the word without it. All hyphens stay on a page where no line surely ends with a part of a word, such as "regula-tions", and only a few
  end with a hyphen: browsers break lines only after hyphens that belong there. LiteParse keeps all hyphens in cells. `--old-tables` does too.
- **Links in cells** are written in Markdown, and as `<a>` in tables written as HTML (`cell_links.blood`). LiteParse drops them. In
  the layout blocks, cells are plain text still.
- **Yearly reports** with a link to their contents on every page aren't taken for a table of contents.

It was made on the same 60% of the test pages. Without OCR, those went from 83.1 to 85.2 (ParseBench), 81.6 to 85.6
(opendataloader-bench) and 62.9 to 67.2 (olmOCR-bench). The pages set aside, scored twice, gained less on ParseBench: 78.0 to
79.3, with 77.0 to 79.1 and 63.8 to 70.0 on the others. The program pdfblood has 83.5 on those of ParseBench. 131 of the 510 contracts
of CUAD give other Markdown than without this round, mostly from signatures, addresses and lists of terms. Reading contracts as
Markdown took about 12% more processor time.

## Tables in a closed grid of lines
For Markdown and `--extract-blocks` (`closed_grids.blood`): where drawn lines close every box of a table, one box is one cell,
however many lines of text it has, and a box over several columns or rows is a merged cell. LiteParse joins all lines at one height,
so that tables side by side become one, looks at each part of the page alone, and parts a box where its text does.

A grid is left to the other rules if its boxes hold several rows or columns, if a table goes on past its lines, if text runs over the
edges of its columns, or if it looks like a form, a drawing or a frame around parts of a page. So is a table that LiteParse finds in the
same lines, if most of its cells are empty.

A line drawn in white shows only over shading. So in a form with every other row shaded, the line between labels and values is missing
from the rows between. A box over several columns is parted there if its text stands apart on both sides of the edge, and starts where the
texts of these columns do in the other rows. No page of the accuracy test sets changes by this, nor by the labels of several
lines above, so the scores stay as they were.

Without OCR, on pages not held back: 85.1 to 85.9 (ParseBench), 85.6 to 86.2 (opendataloader-bench) and 66.8 to 70.3 (olmOCR-bench). 32
of the 510 contracts of CUAD give other Markdown. The tests are in `closed_grids_tests.blood`.

Where a line runs across after every row and none down (`ruled_rows.blood`), the text between two lines is one row. The columns are
where the lines are drawn in pieces, one for each cell, or else where the rows leave white space. Four lines with the same ends are
needed, and text in several columns in most rows. A line that starts at a later column parts the rows of one label. One short line in
the middle between two lines is the title of the rows below it. A table with lines only around its header and sums, or with several
rows between two lines, is left to the other rules: where labels or numbers stand far apart, or all cells have as many lines. On the same pages this gave 85.9 to 86.2 (ParseBench), 86.2 to 87.3 (opendataloader-bench)
and 70.3 to 71.7 (olmOCR-bench). 26 of the 510 contracts of CUAD give other Markdown for it. Its tests are in
`ruled_rows_tests.blood`.

Drawn lines, tables side by side and the new step for headings were made in one round, with fixes for faults that a review found in
other documents. Without OCR, the pages worked with went from 85.2 to 87.9 (ParseBench), 85.6 to 87.1 (opendataloader-bench) and 67.2
to 72.8 (olmOCR-bench), and those set aside, scored three times and not after the last fixes, from 79.3 to 82.1, 79.1 to 80.4 and 70.0 to 70.2. 357 pages from 264 other
documents went from 85.0 to 90.6, where pdfblood has 87.0, but variants of the step for headings were compared on these. 101 of the 510
contracts of CUAD give other Markdown. Reading contracts takes about 8% more processor time than before the round for tables of text.

### Lines down that are drawn anew for each row

The US Government's printer, whose books the Code of Federal Regulations and the Federal Register are, draws the lines between columns
in pieces, one for each row, and nothing across between rows. `stepped_tables.blood` ends a row where all lines down break at one
height, if they do so twice or more with no line across there. So a row keeps all lines of its cells, and the names above the first line
across are its header. Many papers made with LaTeX draw their tables the same way, often with a little space beside each line across.

- Names between two lines across stand in the header also where no line down parts them, if they have wide spaces between them.
- The title of a group of rows, between two lines across, is a row of its own. Where more text stands there and the names of columns
  come again, a new table starts.
- A column whose first row has two names, with a clear space between them through all rows, is two. Many papers part some columns only so.
  Numbers below as many names are parted too where the other rows have one text in the middle of all, which then goes over them (`colspan`).
  Four columns or more of numbers, as many in each row as names, need no such text, such as the scores of 20 classes side by side.
- Names that repeat on other pages, and numbers that look like the page's or a line's, stay in the table if they stand inside its lines.
  Before, they were taken for running headers and left out, with an empty cell in their place.
- Where three lines or more across are drawn over the columns on the right only, and the first column has one label between two lines over
  all columns, that label stands for all of these rows (`rowspan`).
- Columns that lie within a wider table, or below lines over groups of names, aren't a table of their own.
- A short table with one such break counts if it starts at the height of another, as tables side by side do.
- A drawn row that holds several entries is parted where all of its cells with more text end a sentence.
- A table with a line across below each of its rows and lines down only inside is read the same way, so it needs no lines at its sides. One
  title above the names belongs to it, and so does one between its rows. A row with several texts and no lines down, as where every other row is shaded, leaves it to the other rules.
  Such a white row isn't taken for a title, also where its columns stand close together.
- So is a table of one row below its names, unless that row may hold several: short texts of two lines or more in every column.
- A line across after an empty strip starts a second table, also if its columns are the same. So does an empty strip with no line at its sides.
- A grid that is mostly empty is a table if it has eight rows or more and two full columns, such as names and sums with few marks between.
- White space through all of a drawn row parts it where a label and text beside it stand below each time.
- Text set sideways in an empty cell of a drawn grid is the text of that cell.
- The coloured boxes that Word draws behind each paragraph of a cell are no lines of the table (`rule_segments.blood`). Before, each line of
  text in such cells was a row. The same goes for a box behind the one paragraph of a cell that has the same color.
- Where the lines break after every line of text, where a column still holds two, rows stand in one box or cells hold matrices, the
  other rules read the table.
- So is code with a shaded strip behind the numbers of its lines: lines of text, as before.
- Forms are left to the other rules too: their lines down end at lines across.
- In all tables of boxes, raised and lowered words are marked as in the rest of the page (`<sup>`, `<sub>`), also in tables written as HTML.

The first and last line across of a table, of any kind, isn't a dividing line (`---`) beside it any more.

On 26,107 pages of 31 such books, about 2,100 change, and nearly all of those looked at are better. Some dotted lists beside such a table
are lines of text now, where before they were a table by chance. The tests are in `stepped_tables_tests.blood`. `--old-tables` brings back
LiteParse's way.

## All tables of a page, found in one way
Since 0.2.0, for Markdown and `--extract-blocks`. LiteParse has one way to find tables with drawn lines and another for those
without, and each reads the page region by region. Those two no longer run first. The order is now:

1. Tables of numbers, closed grids and ruled rows, as in the sections above.
2. What is left (`leftover_tables.blood`): lines with several parts are read as one table in the way that costs least, with the
   costs of `whole_tables.blood`. Running text, also a column of it beside a chart, indexes, lists beside each other, formulas, numbered lines and the axes of charts are
   refused, and so is a reading that puts two amounts at one height into one cell. The title of a table is cut off. A form to fill in, with names of columns and rows
   and nothing in it, is a table.
   Justified lines, whose spaces are stretched to one width in each line, are no table where words happen to stand below each other. A table between
   drawn lines that all end with its column of the page doesn't take in a figure beside it. Where a table is close to the text
   above and below it and both were read as one, its lines are tried alone if they have as many parts each, with wide spaces between them.
   These few lines give way to a larger table that goes on with them, and columns of text of the page are no such text. Lines that part a word at
   their end, while the next one goes on with it at the left and below the space between two parts, are running text, so no small table is made of
   them, and a larger one is cut there.
   Text in columns is refused also where many rows end with a part of a word that goes on at the left of the next one, where a column has the
   same word with a comma in nearly all rows, and where the first or last column is a text that runs on beside lists of names. Such text right above a table is cut off it.
   Dots that lead from the cells of one column to those of the next tell a table. Where lines drawn between groups of rows make no table, the lines of text are read once more without them.
   So are tables whose drawn cells still hold several rows, seen by values at the same heights in two columns. The second reading counts if it hides fewer rows and gives at least as many. On
   a page with text turned in its margin it counts also without a table, since lines of text are read more easily than such full cells.
   Names of columns that are set sideways go above their columns (`turned_headers.blood`). Two halves side by side whose rows stand at the same heights are one table.
   A row below at the same edges is the table's last, and so is a line that goes on with a sentence of its last row (`table_ends.blood`).
   On a page with text turned in its margin, drawn lines are looked for where its level text is: layout moves that text down below the turned one,
   and LiteParse leaves the lines where they were, so that it finds no drawn table there.
   Pictures move with the text too. LiteParse writes a picture from further down such a page before the page's text.
3. A drawn grid with lines between its columns takes the place of tables that lack a tenth of its text, such as a column of long descriptions.
4. The columns of white space (`aligned_tables.blood`) in what is still left, and then LiteParse's drawn grids, for more than two columns or three rows.

LiteParse's rules for tables without lines only tell columns of running text now, which are read one after the other. On a page turned on its side
all its steps run as before. `--old-tables` (`old_tables`, `oldTables`) brings back the tables of 0.2. A later version will drop it.

Scores for tables, 0.2 and now, without OCR: 82.9 to 83.6 (ParseBench), 80.4 to 87.8 (opendataloader-bench) and 69.4 to 72.5 (olmOCR-bench) on
the pages set aside, whose totals were read several times on the way, and 88.3 to 89.6, 87.8 to 88.6 and 73.1 to 74.8 on those worked with. On documents
that no rule was made on, and of which only totals were read, reports and papers went from 90.8 to 91.9, web pages printed as PDF from 86.2 to 88.5,
and tables of text from 74.1 to 91.8. The reading order is the same within 0.3, but for the pages set aside of olmOCR-bench: 84.1 to 83.3. Without OCR, Markdown of 31
reports, papers and manuals takes about 1% longer, and about 1.5 to 2% more memory once the
functions of both programs are put in order anew. A book of 849 pages in two columns of small print takes 16 to 17% longer. The tests are in `leftover_tables_tests.blood`, `table_ends_tests.blood`,
`turned_headers_tests.blood` and `page_blocks_tests.blood`.

A table of a few rows more than three lines apart, with fewer than five columns, may be read as text now, and so may a small one that made LiteParse's rules join two regions.

## Paragraphs, titles and lists, cut in our own way
For Markdown and `--extract-blocks`. `--old-paragraphs` (`old_paragraphs`, `oldParagraphs`) brings back LiteParse's way, and a later version will
drop it. LiteParse goes from line to line with fixed rules, mostly on gaps and sizes, so two paragraphs without a
gap between them become one. Here:

1. Each line of a region is told apart as the start of something new or not (`text_blocks.blood`). Numbers and letters in sequence,
   bullets, tags and bookmarks of the file decide alone, and a bookmark also says over how many lines its title goes. For the rest, small decision trees weigh 47 facts
   (`paragraph_ends.blood`), such as the gap, the indent, the print, and whether the next word would have fit on the line above.
2. What was cut is then looked at as a whole. Other trees weigh 40 facts (`title_signs.blood`) and say if it is a title, such as its print
   against that of the page, its length, and what stands around it. A tag or bookmark over a whole paragraph makes no title of it, and
   neither do letters that OCR was unsure of, such as specks. A bold part that starts with "§" is a title even in the size of the text,
   but not the head of a page that only names a section, such as "§ 150.506".
3. A paragraph or an item that goes on in the next column is joined with the rest in more cases, and not if the print is of another size,
   such as a caption and the text beside it.
4. A point of a text, such as "(2) The buyer pays", gives no names of columns to a table below it, and two rows of names stay two.

The numbers of the trees were learned from two kinds of pages: 2,700 tagged PDFs from the web, and 5,800 pages of DocLayNet whose
blocks people marked. `scripts/train_paragraph_ends.py` makes them, and `scripts/score_paragraphs.py` scores. On pages that nothing was tuned on:

| Pages | | LiteParse's way | Here |
| --- | --- | --- | --- |
| 426 tagged, of the web | every paragraph cut right | 58 | 229 |
| | of 5,168 ends, missed / too many | 2,036 / 399 | 427 / 418 |
| 993 marked by people | every paragraph cut right | 225 | 583 |
| | of 9,082 ends, missed / too many | 3,234 / 705 | 356 / 834 |
| | of 1,744 titles, missed / too many | 463 / 164 | 264 / 126 |

Whole pages were judged too, 100 random ones of the web that nobody had looked at, without knowing which output was which: 13 are right in LiteParse's
way and 37 in this one, and none got worse. 28 have serious faults in both, from tables, scans, charts and the reading order.

The scores of `scripts/accuracy.py` for words, order and tables are the same in both ways, as they don't count paragraphs. Markdown of 60 PDFs from the web, without OCR,
takes 11% more processor time and 1% more memory.

Not solved: the lines of a title beside other text may be read across both, as the lines are made before. A title in two colours may come apart, and
each line of an address or a chart's label may be a paragraph.
The tests are in `text_blocks_tests.blood` and `paragraph_ends_tests.blood`. The checks compare `--old-paragraphs` with LiteParse, and the default with `fixtures/paragraphs`.

## Reading order, read better
LiteParse cuts a page in two again and again, at blank space or where many lines start. Where a title, a figure or a table hides
the space between two columns, it reads across both and mixes their sentences. These steps of our own change that, for text,
JSON, Markdown and `--extract-blocks` unless one is named:

- **Columns of prose** are parted if their gutter is clear over a run of at least four lines a side, with prose along both
  (`prose_gutter.blood`). What lies above, below or beside the run, such as a figure, is cut off first. A gap between
  paragraphs doesn't cut across two such columns, and paragraphs above a table are cut off from it as a whole.
- **Numbers and bullets stay with their text:** page numbers with the titles of a table of contents, section numbers and
  bullets with their paragraphs. LiteParse may take them for a column.
- **Signature blocks side by side** are read one signer after the other (`signatures.blood`), if two lines each have the same
  label twice, such as "Name:". Text left of the first label, or a column between the two, makes it a table.
- **Panels of a slide,** such as two charts each with a title and notes, are read one after the other (`panels.blood`).
- **Drawings behind text,** such as the background of a page or a frame around it, no longer keep its columns from being parted.
- **Columns of prose aren't a table** (Markdown, layout blocks), be it with drawn lines around them or without. A table with long
  cells stays one if its rows start with section numbers, bullets or short terms, or if it has three columns or more that can't be
  read one after the other. The lines of a chart are no table either.
- **Paragraphs, footnotes and the end of a reference** at the top or bottom of a page are no longer dropped as running headers
  or footers when they look like one (Markdown). Slanted headings are kept.
- **The hidden text of a scan stays** if it has at least 85% as many letters as OCR reads, in words that look about as good
  (`hidden_text.blood`), and has 85% of the longer words that OCR is sure of. LiteParse always puts OCR's text in its place.
  Text that somebody covered in the picture shouldn't come out, so OCR reads the whole page if any hidden text lies on a black
  spot half a line high and as wide, or on a stretch of any one color that is three times as wide as the line is high while
  most lines have ink. The hidden text goes then even if OCR finds nothing. Not noticed: single short words under white or
  light grey, and a few wrong words. With `--no-ocr` nothing looks at the picture, so covered text is printed, as in LiteParse.
- **Scans are read in their own language** (`find_language.blood`), where LiteParse reads every scan as English unless told otherwise. This
  holds for the built-in Tesseract and only without `--ocr-language`. English scans come out the same, but a poor one can take longer, as its script is looked for too unless enough
  common English words came out. A page counts as another language with Latin letters if its common words
  say so clearly, and as another script if Tesseract, unsure of its English reading, sees one and is surer of its reading there.
  There are no spaces between Chinese, Japanese and Thai words, which Tesseract gives one by one, also with `--ocr-language`.
  Beside 200 letters or more of English text in the PDF, pictures are read as English, as before.
- **Columns that these cuts still tear** are read as the page draws them, line after line, where at least three lines of prose
  were drawn in a row and text from beside them came in between (`stream_order.blood`). A label or two aren't enough, and few short
  lines need more of it. Text in a figure or a drawn table, from OCR, or set sideways has no say. A drawn table stays whole when
  the text around it is put in this order, unless its cells hold columns of the page.
- **The stored text of a scan is read as it was stored** (Markdown, layout blocks), line by line and column by column
  (`scan_text.blood`), so columns that stand close and lines that lie askew aren't mixed. That is text of which nine tenths are
  invisible, or that a picture of the whole page covers. Text side by side is taken for a table's if one of its columns has few
  letters. A space of up to two line heights is one between words, not between cells, unless lines near it have one at the same
  place. The places alone decide, as in LiteParse, if there are fewer than ten lines, if OCR has added some, if the text
  reads from right to left, if the stored lines go across two columns, or if more than a fifth of them don't follow the one
  before in their column. Not solved: spaces that line up by chance can still make a table of justified lines, and a table with
  close columns and a wrapped line under each row can lose its first and last rows.
- **Two columns that each hold tables,** as in a budget, are parted even if the space between them is narrower than those in
  their rows (`twin_columns.blood`). They have to be about equally wide, with numbers on both sides, at least 14 rows each, and
  at most 40% of these at the height of a row on the other side: the two sides of one table stand at the same heights. Such a
  column isn't cut between its labels and values, no table is joined or found across both, and each table is written
  in its column (Markdown, layout blocks).
- **A paragraph right below a table** isn't put together with the last cell of the table's last row when columns are read as drawn.
- **A bold paragraph stays one** (Markdown, layout blocks) if a line that starts in lower case goes on with it where a heading
  would be too long. LiteParse makes a heading of the first lines, without their links, and a paragraph of the rest. A short
  line above, followed by a capital, is still a heading if it has no colon.
- **Codes such as "012-1144-0-1-351"** aren't taken for a range of pages, so the first row of a table that has one isn't dropped as a
  running header (Markdown, layout blocks).
- **Two borders close together** in a drawn table count as one at the left border, not in the middle, if at least eight
  texts start right after that and none crosses it (Markdown, layout blocks). LiteParse cuts texts such as "0°C to 70°C" in two there.
- **A justified line with wide spaces** stays one line (Markdown, layout blocks) if it is exactly as wide as two whole lines near
  it (`loose_lines.blood`), but not beside dots that lead to a number. LiteParse takes its pieces for cells.
- **Running text over drawn lines is no table** (Markdown, layout blocks) if its words lie across the edges of the columns in at
  least three lines, and in more than keep to them, or if no gap goes through half of its lines (`running_text.blood`). With
  merged cells it is still a table: one edge that more lines keep to than cross, or three such rows, are enough.
- **Clearly good hidden text is kept without reading the whole scan** (`clear_hidden_text.blood`), but only with the built-in
  Tesseract. OCR then reads just five lines where the text is densest. The page has to pass all of this: at least 200 letters in words of
  three or more, 90% of them in words that look right; nothing covered; no lines of letters in the picture far from the text;
  and 85% of the words of four letters or more that OCR is sure of in the five lines, of which there have to be eight. Every other
  page is read whole, as above. Pages that also have pictures or little text are still read beside their own text. `is-complex` and
  `--complexity` still give `invisible-text-layer`.
  What gets through, as OCR no longer sees the whole page:
  - Text that is wrong in a few places. In a test with every tenth word scrambled, about three of four pages were kept; with
    every fifth word, about one of four; with nearly every third, about one of fourteen; with all, none.
  - Text that is wrong only outside of the five lines, such as an altered amount or name.
  - Text that leaves out a part of the page, if that is a small part or has no lines of letters. On a made-up page of 45
    lines, 9 missing at the end weren't noticed and 10 were. On another, of 34, OCR read all where up to 8 were missing. Of 30
    pages without the lower half of their text, 3 weren't noticed.
  - Text that lies a little beside its print. Of 78 pages, 60 to 73 were kept with the text up to a line lower or half an inch to
    the right, 12 with it half an inch lower and 3 with it an inch lower. Its words are still those of the print.
- **Words that Tesseract reads one by one are joined to lines** before layout, and get boxes of one height (`ocr_lines.blood`).
  LiteParse takes the gaps between them for columns at times.

The first round was made on 60% of the pages of three public test sets, the second (what the page draws, wide spaces, running text
over lines, and the letters below) mostly on other documents. On the other 40%, by document, which weren't looked at but
were scored several times during the work, the scores for order went from 78.4 to 89.8 (olmOCR-bench), 72.4 to 77.3 (ParseBench) and
96.7 to 98.0 (opendataloader-bench). The program pdfblood has 87.3, 78.3 and 98.5 there, so it is still a little ahead on two of
them. No table score fell in the second round. [docs/accuracy.md](docs/accuracy.md) has all pages, and
new documents. Of the 510 contracts of CUAD, 333 gave the same Markdown after the first round; the second changed 11 of them,
mostly where clauses had been taken for a table. Of their 4.06 million words, 5 went and 8 came in the second round.

What can go wrong: a table without lines whose cells are long sentences can be read column by column, as in three of the 510
contracts, and a page number or margin
number far from its line can still end up apart from it. The tests are in `reading_order_tests.blood`, `twin_columns_tests.blood`,
`ocr_lines_tests.blood` and those of the files that changed.

## Letters that LiteParse loses
Text, JSON and Markdown have these letters now, found on pages of the accuracy test and on papers, journals and web pages:

- **Accents drawn as signs of their own** over or under a letter are joined to it, as in old TeX fonts and many journals: "Go´mez"
  is "Gómez" (`loose_accents.blood`). An accent beside a word stays a sign.
- **Hindi, Bengali, Thai, Arabic with vowel marks** and other scripts, as Chromium prints them, are read from the text that the
  file gives for each group of glyphs (`actual_text.blood`). LiteParse repeats some letters and puts spaces into words.
- **Signs that a font for code joins,** such as "!=", "->" and "--" in JetBrains Mono, Fira Code and Cascadia Code. The font draws one
  wide sign and an empty glyph beside it, and PDFium leaves out what has no width, so that LiteParse reads "=" for "!=" and "-all" for
  "--all". The PDF has the character of the empty glyph too, and it is read now (`covered_glyphs.blood`, with the tests in
  `covered_glyphs_tests.blood`). That goes for signs, letters and digits of ASCII whose place a neighbour's glyph of the same font, size and line
  reaches over; other empty glyphs stay out. Of a sign drawn twice, as for a shadow, one copy
  stays where PDFium keeps one of its neighbour's. The text of 2,068 PDFs, nearly all from the web, stayed the same with it.
- **":", "^" and ">" between small letters in a font for code** stay as they are. Some files of Word read ":" for the ligature "ti" and
  ">" for "ft", so LiteParse takes a wide sign for one, and "servercore:latest" reads "servercoretilatest". Here a sign that is exactly as
  wide as the letters around it stays (`is_in_code_font` in `page_text.blood`), as every sign is that wide in such a font.
- **Files saved again by Preview on a Mac** may number the glyphs of a font anew and keep the old table of letters, so that "shifts"
  reads "shi!s". If the names of the glyphs show that, they are used.
- **Small capitals and old-style figures** with codes of their own, the codes that Word writes for the Symbol font, and the names and
  numbers of the Mathematical Pi fonts are read as the letters, digits and signs they show. Fonts of icons use some of the same
  codes: those keep theirs.
- **The line beside a large first letter** is kept. LiteParse gives its text the height of that letter, takes the next line for a
  second copy painted over it, and drops one of the two.

## Requests to an OCR server
LiteParse sends an OCR server as many pages at once as `--num-workers` says, or one for each core but one. A request mostly
waits, so on a small computer that leaves a server idle that could read more. Here an explicit number is kept, and without
one it is only the beginning (`request_pace.blood`):

- **It doubles, up to 32,** after a round of pages (at least three) that took at most 1.5 times as long as with the first
  number, by the middle one, and none over 15 seconds.
- **It goes back to half,** never below the first number, when pages take over 1.75 times as long, and doesn't grow past that
  again in the run, in later files too. When the server refuses a page (status 429, or 500 and more), drops it or times out, it
  goes back to the first number for good.
- **A page that failed like that while there were more than the first number** is sent again once fewer than that are on their way,
  and has all its attempts then. That goes for statuses such as 529 (overloaded) too, for which LiteParse sends a page once. So a
  server can see more requests than LiteParse sends, up to eleven for a page.
- **Pictures and requests together take no more memory** than LiteParse's way with its number, which kept each picture and
  its copies until the answer. That can hold the number under 32: dense scans get about 5 to 8 at once on 4 cores, pages with
  little on them all 32.

What a page gives doesn't change, unless the server's answers depend on how many it gets. The table model, duplicate
requests (`ocr_hedge_delays_ms`), `--jobs`, and the packages for Node, Python and WebAssembly keep to a fixed number.

## Odd, but kept
These may look like bugs, but are choices or limits of LiteParse, and are the same here.

- A bookmark that two others lead to is listed twice.
- A page whose `/MediaBox` is a billion units wide and high takes about 2 GB of memory: PDFium itself asks for it.
- A numbered heading in bold ends with its line, while one without a number can go on in the next.
- A line without a level of its own joins the heading right above it when it has the same type and spacing, even if it
  is the first line of the text.
- Bold Fraktur and sans-serif letters of Unicode's math alphabets aren't turned into LaTeX.
- The box of an image drawn as a rule is rounded once more than others, which can change its last digit.
- An OCR request that fails is sent up to 10 times, which can take over a minute, unless the server refused every connection for five minutes (see above).
- A Word, Excel or PowerPoint file of the newer kind (`.docx` and so on) that needs a password can't be read on stdin, only by
  its name: its bytes don't tell which kind it is.
