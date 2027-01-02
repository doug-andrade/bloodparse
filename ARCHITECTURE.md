# How bloodparse is built

A parse is a chain of steps, each of which hands plain values to the next. [A reader of our own](#our-own-pdf-reader)
reads the text of most PDFs, and PDFium, behind one layer, the rest and all pictures of pages. Most files are ports: the comment at the top of each says what it does and which Rust file it comes from.

The library is in `src`, and its package, which other Blood projects can use, is the whole repository.
`program` has the command line program and
`wasm` the WebAssembly module, each a package of its own (`workspace.blood`). They hold what Blood refuses in a library that
others fetch, such as calling functions by their address.

## The folders of `src`
They only sort the files: all of `src` is one package with one namespace, so a file can move without a change to the code. No
two files have the same name, and this page names them without their folder.

| Folder | What it does |
|:---|:---|
| `src` itself | A whole parse, with its types, options and errors |
| `src/input` | Tells what a file is, and makes a PDF of it if it is none |
| `src/pdf` | Reads the text, pictures, forms and the rest of a page with PDFium |
| `src/reader` | Our own reader of a PDF's text, without PDFium |
| `src/text` | Characters: what they are, repairs, glyphs, right-to-left text |
| `src/tex` | Math set by TeX |
| `src/ocr` | Which pages need OCR, the engines, and putting in what they read. `src/ocr/nano` is ocria-nano |
| `src/layout` | Puts text in reading order, in lines and on the grid |
| `src/tables` | Finds tables by rules, with and without drawn lines |
| `src/table_model` | Finds tables with a learned model |
| `src/markdown` | Turns pages into blocks, and those into Markdown |
| `src/office` | Reads Office files without a PDF |
| `src/output` | Text, JSON, layout blocks, and the files of `batch-parse` |
| `src/render` | Pictures of pages |

## A parse, step by step
`parser.blood` runs the steps in this order.

1. **Make a PDF of it.** `file_type.blood` tells what the file is. LibreOffice turns Office files into a PDF
   (`office_files.blood`), and pictures become a PDF of one page (`image_pdf.blood`, with `picture_pixels.blood`, `tiff.blood`,
   `fax.blood` and `resvg.blood`).
2. **Read the pages.** `extract.blood` joins characters into text items with a place, a font and a style. `page_text.blood`,
   `segment.blood`, `dedup.blood`, `text_clip.blood`, `encoding_repair.blood` and `tex_math.blood` do parts of it, and
   `page_objects.blood` reads lines, images and links. `loose_accents.blood`, which isn't from LiteParse, joins accents to letters.
   Nor is `covered_glyphs.blood`: it has PDFium give the signs that a font for code draws as part of their neighbour, such as the "!" of "!=".
   What the program's output doesn't show, such as the colours of text, is left out (`details_unused` in `config.blood`); callers
   of the library get all of it.
   Beside that, `damage.blood` looks for damage (below).
3. **OCR, where it's needed.** `page_complexity.blood` finds the pages, mostly while they are still open from step 2.
   `ocr_engine.blood` opens only those again and has them read, but for those that show only text already read, lines and boxes,
   which `nothing_to_read.blood` leaves out. Pages with the same picture, byte for byte, are read once (`same_pictures.blood`). Where text of the page stays in the picture, Tesseract leaves out the lines whose
   words the merge would drop for it (`staying_text`). `ocr_merge.blood` puts the results among the page's own text.
   `find_language.blood`, which isn't from LiteParse, finds the language of a page that Tesseract reads, with the common words of
   `language_words.blood`, and has it read again with the right data. Before, `quick_looks.blood`
   tries a guess about the script on a part of the page. Downloads of that data are given up soon, and
   `LanguageDownloads` keeps a failure in mind for the whole run.
   `hidden_text.blood` keeps the hidden text of a scan if it is as good and none of it is covered, and `ocr_lines.blood`
   joins words to lines. `clear_hidden_text.blood` is the quick way for hidden text that is clearly good: OCR reads only five
   lines. `unread_scripts.blood` keeps text in scripts that OCR can't read. `doubtful_pages.blood` warns of pages that OCR read
   badly or not at all. None of the six is from LiteParse.
4. **Layout.** `projection.blood` cuts the page into regions in reading order (`xy_cut.blood`, `column_cut.blood`), gathers
   lines (`lines.blood`) and draws them on a grid of characters (`grid.blood`). Several pages at once, in tasks, as nothing
   from here on needs PDFium, but for the pictures of the table model. What the pages say together (sizes of headings,
   running titles) is found in between, on one.
5. **Table model,** only if there is one: `table_model_stage.blood`.
6. **Output.** Text and JSON come straight from the layout (`output_text.blood`, `output_json.blood`). Markdown first turns
   each page into blocks (`page_markdown.blood`, `page_blocks.blood`, `region_blocks.blood`) and then writes them
   (`markdown_writer.blood`). `--extract-blocks` lists those same blocks with the page, in JSON too (`layout_blocks.blood`).

## Damaged files
PDFium opens many damaged files and says nothing about what is missing. So `pdf_scan.blood` reads the whole file once more, in a task
beside PDFium: whether each object ends, each stream unpacks and the table of contents names the right places. It holds a
few parts of the file at a time, never all of it, and a sound file costs nothing more than that.

Where fewer than 100 pages are asked for, `sound_pages.blood` first tries to do without that, as it takes most of the time for one page of a
large file. By the file's own table of contents it goes through all that those pages use: their fonts, contents, pictures, links and, where they
are read, tags. The file is sound for them if each object is where the table says and ends as it should, each stream unpacks to what it was, the
pages are as many as the list of pages says, and nothing follows the end of the file. If anything is odd, the whole file is read as above. An
object that the table lacks is odd too, as a rebuilt file may have it. Damage to anything else isn't noticed then, and it can't change the pages
that are asked for.

If something is wrong, or PDFium can't open the file, `damage.blood` takes over:

1. `pdf_rescue.blood` lists all objects that are left, also those in compressed streams, and works out the pages.
2. It writes a new list of pages and table of contents after the old file, with what `lost_fonts.blood` makes for fonts that are
   lost: a font that maps codes to letters.
3. PDFium reads both files. The new one is used only if it gives more letters, so the rescue can't make a result shorter.
   The exception is a file with a PDF attached that isn't compressed: PDFium may have read that one, so the new one is used if
   the two differ.
4. Each page is followed to the objects that it uses. Pages that reach a damaged or lost one get a warning.

   Damage in a change that was saved later, whose older version is still there, gets a warning for the whole file.

A stream may have its length in an object of its own, which often comes later in the file. Where that length shows that a
stream ends elsewhere than at the first `endstream`, as with an attached PDF, the file is read a second time with the right one.
Of two objects with one number, the one that a table of contents names counts, unless no table comes after the other.
Where only a few pages are asked for, only the streams of those are unpacked (`checked_pages`).

The files may be made to do harm. Everything that is unpacked or looked at again counts towards a limit.

When you change this:

- A sound file may get no warning and no other output. After a change to `pdf_scan.blood`, try it on many real files.
  `bp dump FILE --damage` shows what the check finds.
- Whatever opens a document again has to rebuild it too (`rescued_input`, `is_rebuilt`).
- `DAMAGED_EXIT` in `program/commands.blood` is the exit code for a file that was read with warnings.

## Our own PDF reader
`src/reader` reads a page's text without PDFium. `--pdf-reader auto`, the default, and `--pdf-reader blood` use it, and
`--pdf-reader pdfium` doesn't.
It gives exactly what PDFium gives, to the last bit of each number, and refuses a page that it doesn't understand in full. So
nothing after it has to know which of the two read a page. PDFium takes the angle of slanted text from `atan2f` of the C library, and those round the last
digit in different ways, which can change the order of the text. `system_angle.blood` finds out which way this machine's goes, by asking it for some angles, and
does the same. If it is none of the known ways, as on a Mac, slanted text and text that runs to the left are left to PDFium.

1. `own_parse.blood` goes through the pages that are asked for, and `own_reader.blood` reads one: an `OwnDocument` doesn't
   change once it is open, and each `OwnWorker` keeps what it reads to itself, so that a page gives the same whatever was read
   before. So from 8 pages on, two workers read in tasks, 4 pages at a time. More would be faster, but take more memory than PDFium. A `ParseSession` keeps the open
   file (`OwnFile`) for its next batch, unless the file was changed since. `pdf_file.blood` finds the objects by the file's table of contents and unpacks what it needs.
2. `page_commands.blood` runs the commands of a page and notes what they draw: text with its font and place, paths and pictures.
   Nothing is painted.
3. `document_fonts.blood` opens each font once. It says which character a code stands for, how wide it is and which box its glyph has.
4. `text_page.blood` puts the characters in PDFium's order, and `own_covered.blood` has it take in the signs drawn as part of a neighbour. From there `own_letters.blood` hands them to `extract.blood`, which works as
   it does with PDFium. What that file and its helpers ask PDFium for goes through the service `PdfiumText` (`pdfium_text.blood`), since
   PDFium may only be used by one task. For our letters its layer is `Nobody`: they bring all answers, and a question would
   mean that the page is refused.
5. `own_page.blood` and the files it names answer what else a parse asks: size, labels, bookmarks, links, tags, lines and pictures.
   `own_complexity.blood` says whether the page needs OCR.

Whatever isn't understood is a `Refusal` (`reader_types.blood` lists the reasons), never a guess. A refusal costs only time, but a
wrong result without notice is the worst that can happen here. Refused are:

- the whole file, if it is damaged, encrypted in a way or with a password that PDFium doesn't open, or larger than 1 GB. As our reader holds the file in memory, `auto` leaves one to PDFium that has more than 8 MB without its pictures (`MOST_SHARED_FILE_BYTES`), but for a light one (below), or of more than 256 MB if its bytes are in memory anyway, or if a database of glyph shapes is in use
- a page with vertical text, or with fonts that rely on ready-made maps for Chinese, Japanese and Korean
- a page with a font that isn't in the file, if it isn't sure which font of PDFium or of this machine stands in for it
- on a Mac, a page whose text would depend on whether Apple's CoreGraphics can open one of its Type 1 fonts, which can't be known here:
  PDFium finds some glyphs in another way then, mostly the space of a font that has none (`SimpleFont.see` works out both)
- a page with form fields that show text, and for `--complexity` and OCR one with next to no text and an annotation that may show some
- a page whose text, lines or shapes have a colour that isn't understood, such as one given with an unusual or damaged colour profile
- anything over a limit, as files may be made to do harm

Of a file of more than 8 MB, `held_file.blood` leaves out the bytes of pictures while it reads it, as our reader never looks into them. It keeps
where they were (`FileCut`), since a PDF names its objects by their place in the file. A page that would need such bytes after all is refused, and
so are all after it.

A file of 8 to 32 MB is light if it has a page for each 40,000 bytes and is mostly text, as long manuals are. PDFium keeps much of what it reads of
those, so our reader takes no more memory with the whole file, and less than half the processor time. `is_light_file` in `own_parse.blood` tells
that from 32 parts of 32 KB, before anything large is held: in a part with text an object ends every few KB, and no picture begins. Only then the file is read,
and the number of its pages checked. One worker reads a light file, and it forgets fonts and all else that it keeps after every 128 pages. After a change to these numbers, measure
the peak memory with both readers, on papers with pictures, maps and scans too.

Where fewer than 100 pages are asked for, our reader first holds only the objects of such a file, with no streams but those that have objects in
them (`hold_objects`), and then reads the streams that the pages use into it (`has_sound_pages`), up to 1 MB. The time and memory for a few pages
then depend on those pages, not on the file. If their streams are larger, as with very detailed drawings, PDFium reads the pages of such a
file. In a file of any size, streams larger than that are looked into beside the reading (`LargeStreams`), as unpacking them first would take time.

With `auto`, PDFium then opens the file and reads the pages that are left. With `blood` that is an error, which names the first such
page and the reason. `own_reader_lacks` says which options need PDFium for every page, such as those for annotations, form fields and
screenshots: `auto` leaves such a parse to PDFium, and `blood` refuses it. Pages that need OCR are always drawn by PDFium, and only those.
Otherwise PDFium isn't even loaded.

After a change here, run `compare_readers.py` and `fuzz_reader.py` ([docs/checks.md](docs/checks.md#our-own-pdf-reader-against-pdfium)).

## Office files without a PDF
A Word, RTF, Excel, OpenDocument, PowerPoint or CSV file takes none of these steps. `office_direct.blood` decides that, and has LibreOffice make a
PDF if the file can't be read. These files have no pages and no places in points, so everything that needs those goes the long way.
Their JSON has the text of each page without text items. `parse_session.blood` keeps such a parse and hands out its pages in batches.

1. `zip_package.blood` finds the parts in the ZIP file, checks them and limits what they may unpack to. `xml_scan.blood` walks
   through their XML without a tree. `office_document.blood` has what Office formats share: relations between parts, and escaping.
   What a file names or numbers itself, such as links, styles and cells, is kept in `BTreeMap` and `BTreeSet`. `Map` and `Set`
   have no secret, so a file could be made whose names all collide there, and 1 MB took a minute. `check_docs.py` looks for them.
2. `workbook.blood` reads the list of sheets, then each sheet. `sheet_cells.blood` turns its XML into cells of 16 bytes that
   point into one long text; a large sheet is unpacked and read a megabyte at a time. `number_format.blood` writes numbers
   and dates as Excel shows them.
   At the first formula without a saved result, reading stops, and `formula_results.blood` works out all such formulas of the
   workbook, or none. It looks through the formulas first, so that one with an unknown function or name costs little time. Then
   `held_cells.blood` holds the values of all cells, 16 bytes each, `formula_syntax.blood` reads a formula,
   `formula_values.blood` and `formula_functions.blood` work it out, and give up wherever Excel and LibreOffice may differ. Then
   the sheets are read again as always, and the results put in the place of the formulas. A workbook without such formulas does
   none of this.
3. `sheet_layout.blood` drops what doesn't show and finds the tables: cells between empty rows, and the tables that
   Excel itself knows. `sheet_text.blood` writes them. `drawing_text.blood` reads text boxes, pictures and charts.
   `old_workbook.blood` reads the records of an `.xls` file into the same cells, from a stream that `compound_file.blood` finds,
   and `open_sheets.blood` those of an OpenDocument spreadsheet, which has the text that each cell shows.
4. A Word document is written while its text is walked through once, by `word_document.blood`. `word_styles.blood` knows what
   styles say about it and counts its lists. `word_line.blood` holds the paragraph that is read and writes it as Markdown,
   `office_blocks.blood` puts paragraphs, lists and tables one after the other, and `office_math.blood` turns equations into LaTeX.
   `rtf_document.blood` writes an RTF file as the parts of a Word document, in memory, and has the same reader read them.
   `old_word.blood` does the same with a `.doc` file, with the writer of `rtf_document.blood`, and `open_text.blood` with an OpenDocument text (`.odt`).
   `code_pages.blood` has the letters of old encodings for them.
5. `delimited_text.blood` reads CSV and TSV files. It goes through the file twice, for the shape of the tables and to write them, so the
   values take no memory.
6. `slides.blood` reads a presentation slide by slide, with the same writer. `slide_looks.blood` knows what layouts and masters
   say about bullets and places, `slide_order.blood` decides which shape comes first, and `chart_data.blood` makes tables of charts.
   `old_slides.blood` writes a `.ppt` file as the parts of such a presentation, in memory, and has the same reader read them.
   `open_slides.blood` does so with an OpenDocument presentation (`.odp`).

None of this needs PDFium, files or other services: it goes from bytes to text.

## Where to look

| For | Files |
|:---|:---|
| Types and options | `types.blood`, `config.blood`, `errors.blood`, `page_limit.blood` |
| The command line | `program/main.blood`, `program/commands.blood`, `program/arguments.blood`, `batch_output.blood`, `program/batch_ahead.blood` with `program/batch_memory.c` for the files that `batch-parse` reads at once, `program/batch_jobs.blood` for `--jobs` |
| Opening a PDF with PDFium | `pdf_input.blood`, `pdf_page.blood`, `page.blood`, `page_tree.blood`. `pdf_save.blood` and `acroform_repair.blood` make copies in memory of files that are encrypted or whose form is broken |
| Our own PDF reader | `own_parse.blood` and `own_reader.blood` run it. `program/page_order_dump.blood` checks that the order of the pages doesn't matter. `held_file.blood` reads a large file without its pictures. `pdf_file.blood` finds the objects and pages of a file, with `pdf_objects.blood` for values, `long_dictionaries.blood` for those with thousands of names, `pdf_streams.blood` for packed streams and `decryption.blood` for encrypted files, `page_commands.blood` runs a page's commands, with `page_forms.blood`, `inline_images.blood`, `inline_fax.blood`, `drawn_paths.blood`, `drawn_colors.blood`, and its table `cmyk_colors.blood`. `shadings.blood` says which shadings PDFium draws, and `mesh_shading.blood` how large those are whose colours lie on a mesh. `file_spaces.blood` has the colour spaces that a file describes, with `color_functions.blood` for inks and `icc_profiles.blood`, which makes sRGB of the colours of a profile as Little CMS does in PDFium. `document_fonts.blood` opens the fonts, and `reader_types.blood` has what goes from one to the next |
| Text of our own PDF reader | `text_page.blood` puts the characters of a page in PDFium's order, with `letter_tables.blood` for what a letter is, the table `letter_ways.blood` for right-to-left text and `content_marks.blood` for what marked content says it stands for. `own_letters.blood` has what the layout asks about letters, and `system_angle.blood` gives angles as the C library does |
| Fonts of our own PDF reader | `font_program.blood` reads a font that a PDF brings along, with `type1_program.blood`, `cff_program.blood`, `charstrings.blood`, `truetype_program.blood`, `sfnt_maps.blood` and the table `font_names.blood`. `simple_fonts.blood` has fonts with one byte per code, with `font_encodings.blood` and its table `encoding_tables.blood`, `two_byte_fonts.blood` those with two, with the lists of Chinese, Japanese and Korean characters in `asian_letters.blood`, and `type3_fonts.blood` those drawn by commands. `to_unicode.blood` reads their maps to characters. `font_values.blood` refuses a font with values of other kinds than they should be, which PDFium takes for something here and not there. `program/fonts_dump.blood` says what was found, and `program/font_answers.blood` whether PDFium answers the same |
| What our reader finds besides text | `own_page.blood` says which of PDFium's calls a parse makes and what answers them here, with the page's place on screen and its form fields. `own_document.blood` has labels and the document's facts, `own_outline.blood` bookmarks, `own_links.blood` links, `own_tags.blood` the structure of tagged files, `own_drawn.blood` lines and pictures, `own_complexity.blood` whether a page needs OCR. `value_rules.blood` and `value_trees.blood` take values and lists as PDFium does. `program/page_facts_dump.blood` and `program/drawn_by_pdfium.blood` compare all that with PDFium |
| Fonts that a PDF only names | `standard_font_use.blood` finds the font that PDFium takes instead. One that is installed on this machine, such as Arial, is found and read by `installed_fonts.blood`. One of PDFium's own is given by `built_in_font.blood` as if it were in the PDF, from the names, widths and boxes in `standard_fonts.blood`. Where it isn't sure which PDFium takes, the page is left to it |
| PDFium's C functions | Declared in `pdfium.blood` and nowhere else. The files that read pages call them through its layer `Pdfium` |
| Fonts and characters | `letter_source.blood`, `pdfium_text.blood`, `extend_run.blood`, `pdf_fonts.blood`, `font_cmap.blood`, `glyph_*.blood`, `char_rules.blood`, `unicode.blood`, `geometry.blood` |
| Links and underlines, bookmarks, tags of a PDF | `decorations.blood`, `outline.blood`, `struct_nodes.blood` |
| Layout, besides the steps above | `rotation.blood`, `gutter.blood`, `figure_cluster.blood`, `projected_lines.blood`, `text_styles.blood` |
| Cuts that LiteParse doesn't have | `prose_gutter.blood` (columns of prose in a part of a region), `signatures.blood` (signature blocks side by side), `panels.blood` (panels of a slide), `twin_columns.blood` (columns that each hold tables). `xy_cut.blood` tries them. What they all ask of the texts is found once, in `cut_text.blood`. At its end, `stream_order.blood` puts columns that the cuts tore in the order in which the page draws them. Their tests are in `reading_order_tests.blood` and `twin_columns_tests.blood` |
| The stored text of scans | `scan_text.blood`, ours, keeps the lines that were stored together. `xy_cut.blood` then takes the order from `stream_order.blood` instead of cutting the page |
| Lines with wide spaces | `loose_lines.blood`, ours, joins the pieces of a justified line |
| Math set by TeX | `tex_*.blood` |
| Right-to-left text | `bidi.blood`, `run_order.blood`, `actual_text.blood`, `visual_order.blood` |
| Annotations, forms, images, metadata | `page_extras.blood`, `annotations.blood`, `form_fields.blood`, `images.blood`, `vector_graphics.blood`, `structure_tree.blood`, `document_metadata.blood` |
| Office files read directly | `word_*.blood`, `slide*.blood`, `chart_data.blood`, `office_math.blood`, `workbook.blood`, `sheet_*.blood`, `number_format.blood`, `formula_*.blood`, `held_cells.blood`, with `office_*.blood` and `zip_package.blood` |
| Pictures of pages | `page_render.blood`, `screenshots.blood`, `solid_rects.blood`, `despeckle.blood`, `png.blood` |
| Damaged files | `damage.blood`, `pdf_scan.blood`, `pdf_rescue.blood`, `lost_fonts.blood`, and `sound_pages.blood` where a few pages are asked for |
| Pages that PDFium can't draw for OCR | `page_drawing.blood`, `program/draw_guard.blood` |
| Limits on time and memory | `program/limits.blood` and `program/limits.c`, which looks at both from a thread of its own. It starts the program again in the same place (`program/draw_guard.c`) to go on after a document that was stopped |
| Memory that goes back to the system during OCR, and PDFium's at once | `program/large_blocks.c`, called in `program/draw_guard.blood` |
| Why a page needs OCR | `page_complexity.blood`, `garbled_text.blood`, `layout_complexity.blood` |
| OCR engines | `ocr_tesseract.blood` with `tesseract.blood`, `ocr_server.blood` with `ocr_response.blood` and `request_pace.blood`, ours: how many pages a server gets at once (`native/heap.c` has large blocks of memory given back meanwhile), `ocr_nano.blood` with `nano_*.blood` |
| What OCR read | `ocr_results.blood`, `ocr_deskew.blood`, `ocr_json.blood`, `ocr_cache.blood`, ours: the folder of `--ocr-cache` |
| Markdown text | `inline.blood`, `paragraphs.blood`, `headings.blood`, `lists.blood`, `running_lines.blood`, `horizontal_rules.blood`, `code_*.blood`, `typewritten.blood` |
| Paragraphs, titles and lists | `text_blocks.blood`, ours: cuts the lines of a region into parts first and then tells what each part is. `paragraph_ends.blood` says whether a line starts something new and `title_signs.blood` whether a part is a title, each by some forty facts that small decision trees weigh (`paragraph_trees.blood`, `title_trees.blood`). `paragraph_signals.blood` prints those facts for `scripts/train_paragraph_ends.py`, which learns the trees |
| Blocks of a page | `block_types.blood`, `block_passes.blood` |
| Charts, before any table | `charts.blood`, ours: numbers in even steps with a grid line or mark at each are an axis. The words of the chart become lines of text, and its lines and words are taken off the page for all later steps |
| Tables without drawn lines | `text_tables.blood`, `table_cells.blood`, `table_tracks.blood`, `table_merge.blood`, `table_runs.blood`, `description_lists.blood`, `cross_region.blood` |
| Tables of numbers, on the whole page | `number_tables.blood`, which isn't from LiteParse. `page_blocks.blood` runs it before the rules for the other two |
| Tables of text, by the space between columns | `aligned_tables.blood`, ours too, after the tables of numbers |
| Tables with drawn lines | `ruled_*.blood`, `rule_segments.blood`, `table_grid.blood`, `merged_cells.blood` |
| Tables in a closed grid, on the whole page | `closed_grids.blood`, ours: one box is one cell. `page_blocks.blood` lets no other table take text from them |
| Tables with a line after every row, on the whole page | `ruled_rows.blood`, ours: the text between two lines is one row. It makes a grid that `closed_grids.blood` checks and writes |
| Tables whose lines down are drawn anew for each row, on the whole page | `stepped_tables.blood`, ours: where all lines down break at one height, a row ends. `page_blocks.blood` takes these out first and puts a mark in their place, so nothing later reads or repairs them |
| Headings of tables of numbers | `table_headings.blood`, ours: after all tables are found it cuts the lines above the numbers into runs of words and gives each its columns, by one least cost |
| Tables of text, read again as a whole | `whole_tables.blood`, ours: takes the region of a table that was found, with the lines and tables around it that belong to it, and looks for the rows and columns that cost least. It replaces what was found only where that is clearly better and no text gets lost |
| Tables that none of these has found | `leftover_tables.blood`, ours: runs of lines with several parts are read with the least cost of `whole_tables.blood`, and what looks like running text, a list, an index or a chart is left out. LiteParse's steps for tables run only on what is left after that, on turned pages, and with `--old-tables` |
| The last rows of our tables | `table_ends.blood`, ours: a row right below with a cell in each column, at the same edges, or a line that goes on with a sentence of the last row |
| Drawn tables of whose text ours lack a good part | `take_better_grids` in `page_blocks.blood`: LiteParse's grid takes their place |
| Column names set sideways | `turned_headers.blood`, ours: they go above their columns in the tables of our own finders, which read only level text |
| Repairs to tables found either way | `table_cleanup.blood`, `table_split.blood`, `table_decorations.blood`, and of our own `table_joins.blood`, which joins cut tables and writes charts as text, `side_tables.blood`, which parts tables that stand side by side, and `table_repairs.blood`, which parts rows that share their cells and takes in names beside a table |
| Running text that was taken for a table | `running_text.blood`, ours |
| Links in cells | `cell_links.blood`, ours |
| Layout blocks, `--extract-blocks` | `layout_blocks.blood`, and `model_text_blocks.blood` for those a table model finds |
| The table model | `table_net*.blood`, `table_image_net.blood`, `table_pages.blood`, `table_features.blood`, `table_signals.blood`, `table_units.blood`, `table_groups.blood`, `drawn_rules.blood`, `grid_lattice.blood`, `matrices.blood`, `model_*.blood` |
| ONNX Runtime | `onnx_runtime.blood` says what it does, `program/onnx_library.blood` loads and calls it |
| Python and Node packages | `packages`, `program/serve.blood`, `program/caller_watch.blood`, `library_json.blood`, `parse_session.blood` |
| The server for AI agents | `program/mcp_server.blood` has the tools and answers the client, with Blood's packages `mcp` and `mcp.stdio` for the protocol. `program/mcp_folders.blood` says which files may be read, with `program/mcp_files.c` for what only macOS tells. `program/mcp_reader.blood` has a copy of the program with `serve` read them, so that a crash, a limit or a cancelled call ends only the copy. `program/mcp_text.blood` cuts long texts into parts and finds words, and `program/mcp_search.blood` looks for them in all documents of a folder |
| The WebAssembly package | `packages/wasm`, `wasm/wasm.blood`, `outside_ocr.blood` |
| Use from another Blood project | `library.blood`, with a guide and a sample in `packages/blood` |
| Written by a script, never by hand | `tables.blood`, `bidi_tables.blood`, `file_signatures.blood`, `tessdata_files.blood`, `language_words.blood`, `cmyk_colors.blood`, `standard_fonts.blood`, `encoding_tables.blood`, `paragraph_trees.blood`, `title_trees.blood` |

`x_tests.blood` mostly has the tests of `x.blood`. `*_dump.blood` files, mostly in
`program`, and `signals.blood`, print the state between
two steps for the checks in `scripts`, which compare it with LiteParse's. [docs/checks.md](docs/checks.md) lists them.

## Rules that hold everywhere
- **The same input gives the same output.** The checks compare byte for byte.
- **Layout knows nothing of PDFium.** Its types stay in the reading steps.
- **What reaches outside is a layer.** PDFium, Tesseract, ONNX Runtime, the network and the disk are passed in with `needs`, so
  tests can put something else in their place.

[AGENTS.md](AGENTS.md) has more: what PDFium asks of its callers, and how to handle files from strangers.
