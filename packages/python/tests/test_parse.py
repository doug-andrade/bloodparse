"""What the class LiteParse gives for documents of which fixtures has LiteParse's output."""

import asyncio
import copy
import dataclasses
import json
import os
import pickle
import subprocess
import sys
import warnings
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest

import bloodparse
from bloodparse import AnnotationRect, LayoutBlock, LayoutCell, LiteParse, ParsedPage, ParseError, ParseResult, ParseWarning, TextItem
from bloodparse._f32 import f32
from conftest import FIXTURES, processes_of_mac

QUIET = dict(ocr_enabled=False, quiet=True)
PDFS = sorted((FIXTURES / "pdf").glob("*.pdf"))
NAMES = [pdf.stem for pdf in PDFS]


def children():
    """The programs that still run, or that nobody waited for."""
    if sys.platform == "darwin":  # where one that has ended has no name
        mine = [entry for entry in processes_of_mac().values() if entry[0] == str(os.getpid())]
        return [name for _, state, name in mine if name == "bloodparse" or state == "Z"]
    lines = subprocess.run(["ps", "-o", "comm=", "--ppid", str(os.getpid())], capture_output=True, text=True).stdout
    return [line for line in lines.splitlines() if "bloodparse" in line]


@pytest.mark.parametrize("pdf", PDFS, ids=NAMES)
def test_pages_are_those_of_liteparse(pdf):
    expected = json.loads(pdf.parents[1].joinpath("expected", f"{pdf.stem}.json").read_text())
    result = LiteParse(**QUIET).parse(pdf)
    assert isinstance(result, ParseResult)
    assert result.total_pages == expected["total_pages"]
    assert result.num_pages == len(expected["pages"])
    for page, theirs in zip(result.pages, expected["pages"]):
        assert (page.page_num, page.width, page.height, page.text) == (
            theirs["page"], f32(theirs["width"]), f32(theirs["height"]), theirs["text"])
        for item, there in zip(page.text_items, theirs["text_items"], strict=True):
            assert isinstance(item, TextItem)
            for name, value in there.items():
                if name != "confidence":
                    assert getattr(item, name) == (f32(value) if isinstance(value, float) else value)
        assert result.get_page(page.page_num) is page
    assert result.get_page(999) is None


@pytest.mark.parametrize("pdf", PDFS, ids=NAMES)
@pytest.mark.parametrize("output_format, extension", [("text", "txt"), ("markdown", "md"), ("md", "md")])
def test_text_is_that_of_liteparse(pdf, output_format, extension):
    expected = pdf.parents[1] / "expected" / f"{pdf.stem}.{extension}"
    text = LiteParse(**QUIET, output_format=output_format, old_paragraphs=True).parse(str(pdf)).text
    # the command line of LiteParse adds the end of the line, and a line for each page to its text
    if extension == "md":
        assert text.rstrip("\n") == expected.read_text().rstrip("\n")
    else:
        assert all(line in expected.read_text() for line in text.split("\n"))


def test_bytes_and_async_give_the_same(sample_pdf):
    parser = LiteParse(**QUIET)
    expected = parser.parse(sample_pdf)
    assert parser.parse(sample_pdf.read_bytes()) == expected
    assert asyncio.run(parser.aparse(sample_pdf)) == expected


def test_text_items_are_read_when_asked_for(sample_pdf):
    parser = LiteParse(**QUIET, output_format="markdown")
    expected = parser.parse(sample_pdf)
    assert [item.text for item in expected.pages[0].text_items[0].words]
    unread = lambda: parser.parse(sample_pdf).pages[0]
    page = expected.pages[0]
    for other in [unread(), copy.copy(unread()), copy.deepcopy(unread()), pickle.loads(pickle.dumps(unread()))]:
        assert other == page
        assert type(other) is ParsedPage and type(other.text_items) is list
    assert repr(unread()) == repr(page)
    assert vars(unread()) == vars(page) and list(vars(unread())) == [field.name for field in dataclasses.fields(page)]
    assert dataclasses.asdict(unread()) == dataclasses.asdict(page)
    assert dataclasses.replace(unread(), text="") == dataclasses.replace(page, text="")
    # also with threads, and after a change
    page = unread()
    with ThreadPoolExecutor(8) as threads:
        lists = list(threads.map(lambda _: page.text_items, range(50)))
    assert all(items is lists[0] for items in lists)
    page.text_items.pop()
    assert page.text_items is lists[0] and page != expected.pages[0]
    page = unread()
    page.text_items = []
    assert page.text_items == vars(page)["text_items"] == []
    page = unread()
    del page.text_items
    assert not hasattr(page, "text_items") and not hasattr(ParsedPage, "text_items")
    assert ParsedPage(1, 2.0, 3.0, "").text_items == []


def test_page_options(pdfs):
    outline = pdfs / "outline.pdf"
    assert [page.page_num for page in LiteParse(**QUIET, target_pages="2").parse(outline).pages] == [2]
    assert LiteParse(**QUIET, max_pages=1).parse(outline).num_pages == 1


def test_images_and_screenshots():
    pdf = FIXTURES / "extras" / "mixed_1.pdf"
    options = dict(extract_images=True, extract_screenshots=True, dpi=50)
    result = LiteParse(**QUIET, **options).parse(pdf)
    assert [image.duplicate_of for image in result.images] == [None, "p1_1"]
    # a duplicate has the bytes of the original
    assert result.images[0].bytes == result.images[1].bytes
    pictures = [image.bytes for image in result.images] + [shot.image_bytes for shot in result.screenshots]
    assert len(result.screenshots) == result.num_pages
    assert all(picture.startswith(b"\x89PNG") and picture.endswith(b"IEND\xaeB`\x82") for picture in pictures)


def test_screenshot(pdfs):
    parser = LiteParse(quiet=True, dpi=72)
    outline = pdfs / "outline.pdf"
    shots = parser.screenshot(outline)
    assert [shot.page_num for shot in shots] == [1, 2]
    assert all(shot.image_bytes.startswith(b"\x89PNG") for shot in shots)
    assert parser.screenshot(str(outline), page_numbers=[2]) == shots[1:]


@pytest.mark.parametrize("pdf", PDFS, ids=NAMES)
def test_complexity_is_that_of_liteparse(pdf):
    expected = json.loads((FIXTURES / "complexity" / f"{pdf.stem}.json").read_text())
    for page, theirs in zip(LiteParse(quiet=True).is_complex(pdf), expected, strict=True):
        assert (page.page_number, page.needs_ocr, page.reasons, page.text_coverage) == (
            theirs["page_number"], theirs["needs_ocr"], theirs["reasons"], f32(theirs["text_coverage"]))
        assert page.layout.column_count == theirs["layout"]["column_count"]


def test_batches(pdfs):
    parser = LiteParse(**QUIET)
    batches = list(parser.parse_batches(pdfs / "outline.pdf", batch_size=1))
    assert [(batch.start_page, batch.end_page, batch.total_pages) for batch in batches] == [(1, 1, 2), (2, 2, 2)]
    pages = [page for batch in batches for page in batch.result.pages]
    assert [page.text for page in pages] == [page.text for page in parser.parse(pdfs / "outline.pdf").pages]
    assert len(list(parser.parse_batches(pdfs / "outline.pdf"))) == 1


def test_a_damaged_file_has_warnings(pdfs):
    whole = (pdfs / "outline.pdf").read_bytes()
    parser = LiteParse(**QUIET)
    assert parser.parse(whole).warnings == []
    cut = whole[: whole.index(b"9 0 obj")]
    result = parser.parse(cut)
    assert [page.text.strip() for page in result.pages] == ["First page", ""]
    assert result.warnings == [ParseWarning(message="the file is damaged, so text may be missing or wrong", page_num=2)]
    batches = list(parser.parse_batches(cut, batch_size=1))
    assert [batch.result.warnings for batch in batches] == [[], result.warnings]


def test_a_document_longer_than_the_limit_has_a_warning():
    pages = 1002
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Kids [{' '.join(f'{n + 3} 0 R' for n in range(pages))}] /Count {pages} >>"]
    objects += ["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 99 99] >>"] * pages
    data, places = b"%PDF-1.7\n", []
    for number, text in enumerate(objects, 1):
        places.append(len(data))
        data += f"{number} 0 obj\n{text}\nendobj\n".encode()
    table = "".join(f"{place:010} 00000 n \n" for place in places)
    data += (f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}"
             f"trailer\n<< /Root 1 0 R /Size {len(objects) + 1} >>\nstartxref\n{len(data)}\n%%EOF\n").encode()
    result = LiteParse(**QUIET).parse(data)
    assert (len(result.pages), result.total_pages) == (1000, pages)
    assert [warning.page_num for warning in result.warnings] == [None]
    assert result.warnings[0].message.startswith("only the first 1000 of 1002 pages were read. --max-pages 1002 ")
    assert LiteParse(**QUIET, max_pages=pages).parse(data).warnings == []


def test_batches_report_errors_when_called(sample_pdf):
    with pytest.raises(ParseError, match="cannot be combined with target_pages"):
        LiteParse(**QUIET, target_pages="1").parse_batches(sample_pdf)
    with pytest.raises(ParseError, match="batch size must be at least 1"):
        LiteParse(**QUIET).parse_batches(sample_pdf, batch_size=0)
    with pytest.raises(FileNotFoundError):
        LiteParse(**QUIET).parse_batches("/nonexistent/file.pdf")


@pytest.mark.parametrize("steps", [0, 1])
def test_dropped_batches_leave_no_program(pdfs, steps):
    batches = LiteParse(**QUIET).parse_batches(pdfs / "outline.pdf", batch_size=1)
    for _ in range(steps):
        next(batches)
    assert len(children()) == 1
    del batches
    assert children() == []


def test_directory_is_rejected_before_starting_a_worker(tmp_path, monkeypatch):
    def unexpected_worker(*args, **kwargs):
        pytest.fail("a directory should not reach the engine")

    monkeypatch.setattr(subprocess, "Popen", unexpected_worker)
    parser = LiteParse(**QUIET)
    for call in (parser.parse, parser.parse_batches, parser.is_complex, parser.screenshot):
        with pytest.raises(ParseError, match="Expected a document, got a directory") as error:
            call(tmp_path)
        assert str(tmp_path) in str(error.value)


def test_paths_that_lead_nowhere_are_not_found(tmp_path):
    loop = tmp_path / "loop"
    loop.symlink_to(loop)
    for path in (loop, tmp_path / "gone.pdf", "null\0character.pdf"):
        with pytest.raises(FileNotFoundError, match="File not found"):
            LiteParse(**QUIET).parse(path)


def test_errors(tmp_path):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4 not actually a pdf")
    parser = LiteParse(**QUIET)
    for call in (parser.parse, parser.is_complex, parser.screenshot):
        with pytest.raises(FileNotFoundError, match="File not found: /nonexistent/file.pdf"):
            call("/nonexistent/file.pdf")
        with pytest.raises(ParseError):
            call(broken)
    assert children() == []


def test_blocks_only_when_asked_for(sample_pdf):
    assert LiteParse(**QUIET).parse(sample_pdf).pages[0].blocks is None
    page = LiteParse(**QUIET, extract_blocks=True).parse(sample_pdf).pages[0]
    assert page.blocks
    for block in page.blocks:
        assert isinstance(block, LayoutBlock) and isinstance(block.bbox, AnnotationRect)
        assert all(0 <= i < len(page.text_items) for i in block.text_item_indices)
    title = page.blocks[1]
    assert title.kind == "heading" and title.level == 1 and title.bold is False


def test_blocks_of_a_table():
    pdf = FIXTURES / "ruled_tables/made_up_tables.pdf"
    pages = LiteParse(**QUIET, extract_blocks=True).parse(pdf).pages
    tables = [b for page in pages for b in page.blocks or [] if b.kind in ("table", "merged_table")]
    assert tables
    cells = [cell for table in tables for row in table.rows or [] for cell in row]
    assert cells and all(isinstance(cell, LayoutCell) for cell in cells)
    assert any(cell.colspan and cell.colspan > 1 for cell in cells)
    assert any(table.header_rows is not None for table in tables if table.kind == "merged_table")


def test_the_server_gets_the_options(never_answers):
    """That OCR options arrive is checked in full by scripts/compare_packages.py."""
    options, scan = never_answers
    result = LiteParse(**options, target_pages="1", ocr_enabled=False).parse(scan)
    assert result.num_pages == 1


@pytest.mark.parametrize(
    "options, error, message",
    [
        ({"output_format": "yaml"}, ValueError, "invalid output_format: yaml"),
        ({"ocr_backend": "x"}, ValueError, 'unknown OCR backend "x"'),
        ({"max_pages": "3"}, TypeError, "max_pages"),
        ({"max_pages": -1}, OverflowError, "max_pages"),
        ({"quiet": 1}, TypeError, "quiet"),
        ({"dpi": float("inf")}, ValueError, "dpi.*inf is not a finite number"),
        ({"crop_box": (0, float("nan"), 0, 0)}, ValueError, "crop_box.*nan is not a finite number"),
        ({"password": 1}, TypeError, "password"),
        ({"unknown": 1}, TypeError, "unknown"),
    ],
)
def test_wrong_options(options, error, message):
    with pytest.raises(error, match=message):
        LiteParse(**options)


def test_config():
    config = LiteParse().get_config()
    assert (config.ocr_language, config.ocr_backend, config.dpi, config.max_pages) == ("auto", "tesseract", 150, 1000)
    assert config.num_workers >= 1
    given = dict(
        output_format="md", dpi=100.1, crop_box=(0.1, 0, 0, 0.5), page_orientation_corrections=[(1, 90)],
        ocr_server_headers={"A": "b"}, ocr_page_request_fields={2: {"c": "d"}}, image_mode="none")
    config = LiteParse(**given).get_config()
    assert config.output_format == "markdown"
    assert config.image_mode == "off"
    assert config.dpi == f32(100.1)
    assert config.crop_box == (f32(0.1), 0, 0, 0.5)
    assert config.page_orientation_corrections == [(1, 90)]
    assert config.ocr_server_headers == {"A": "b"}
    assert config.ocr_page_request_fields == {2: {"c": "d"}}


def test_command_line(sample_pdf):
    run = [sys.executable, "-m", "bloodparse"]
    done = subprocess.run([*run, "parse", sample_pdf, "--no-ocr", "-q", "--format", "markdown"], capture_output=True)
    assert (done.returncode, done.stdout) == (0, (FIXTURES / "paragraphs" / "sample.md").read_bytes())
    assert subprocess.run([*run, "parse", "missing.pdf"], capture_output=True).returncode == 1


def test_every_name_can_be_imported():
    for name in bloodparse.__all__:
        assert getattr(bloodparse, name) is not None
    assert bloodparse.__version__
    with pytest.raises(AttributeError):
        bloodparse.wrong


def test_liteparse_is_another_name():
    assert bloodparse.LiteParse is bloodparse.BloodParse
    assert repr(bloodparse.BloodParse()) == "BloodParse()"


@pytest.mark.parametrize("name", ["jpeg_color.jpg", "gif_plain.gif", "svg_shapes.svg"])
def test_picture_files(pdfs, name):
    picture = pdfs.parent / "pictures" / name
    parser = LiteParse(ocr_enabled=False, quiet=True)
    assert parser.parse(picture).num_pages == 1
    assert parser.parse(picture.read_bytes()).num_pages == 1
    assert len(parser.screenshot(picture)) == 1


def test_excel_files_without_libreoffice(tmp_path, monkeypatch):
    # no LibreOffice to be found
    monkeypatch.setenv("PATH", str(tmp_path))
    relation = "<Relationships><Relationship Id='1' Type='x/{}' Target='{}'/></Relationships>"
    cell = "<worksheet><sheetData><row><c><v>1.50</v></c><c t='str'><v>a|b</v></c></row></sheetData></worksheet>"
    file = tmp_path / "small.xlsx"
    with zipfile.ZipFile(file, "w") as z:
        z.writestr("_rels/.rels", relation.format("officeDocument", "xl/workbook.xml"))
        z.writestr("xl/workbook.xml", "<workbook xmlns:r='r'><sheets><sheet name='Costs' r:id='1'/></sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", relation.format("worksheet", "s.xml"))
        z.writestr("xl/s.xml", cell)
    result = LiteParse(output_format="markdown", quiet=True, office_reader="direct").parse(file)
    assert result.text == "## Costs\n\n| 1.5 | a\\|b |\n|---|---|\n"
    assert result.pages[0].page_label == "Costs" and result.num_pages == 1
    with pytest.raises(ValueError):
        LiteParse(office_reader="excel")

    # JSON, the default, has the text of a page without places
    parser = LiteParse(quiet=True)
    for source in (file, file.read_bytes()):
        result = parser.parse(source)
        page = result.pages[0]
        assert result.text == page.text == "Costs\n\n1.5\ta|b\n" and result.num_pages == result.total_pages == 1
        assert (page.page_num, page.page_label, page.width, page.height, page.text_items, page.markdown) == (1, "Costs", 0, 0, [], "")
        batches = list(parser.parse_batches(source, batch_size=1))
        assert [(b.start_page, b.end_page, b.result) for b in batches] == [(1, 1, result)]
        assert not result.has_places
    with LiteParse(quiet=True, pool_size=1) as pool:
        assert pool.parse(file) == result

    # who looks for places is told that there are none, and who only takes the text isn't
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = parser.parse(file)
        assert pickle.loads(pickle.dumps(result)) == copy.deepcopy(result) == result and "Costs" in repr(result)
        page = LiteParse(quiet=True, office_reader="direct").parse(file).pages[0]
        assert [item.x for item in page.text_items] == []
    for look in (len, bool, list, lambda items: [item.x for item in items], lambda items: items[:3]):
        with pytest.warns(UserWarning, match='office_reader="libreoffice"') as found:
            assert not look(result.pages[0].text_items)
        assert found[0].filename == __file__
    # to write it all out looks into the items too
    with pytest.warns(UserWarning):
        assert json.loads(json.dumps(result.pages[0].__dict__))["text_items"] == []
    with pytest.warns(UserWarning), pytest.raises(ValueError):
        max(item.x for item in result.pages[0].text_items)
    with pytest.raises(ParseError, match="an option about pages needs LibreOffice, so office_reader can't be direct"):
        LiteParse(quiet=True, office_reader="direct", extract_blocks=True).parse(file)


def test_the_language_data_for_ocr():
    assert LiteParse().get_config().ocr_data == "best"
    assert LiteParse(ocr_data="fast").get_config().ocr_data == "fast"
    with pytest.raises(ValueError, match="invalid ocr_data: small"):
        LiteParse(ocr_data="small")


def test_a_folder_that_keeps_what_ocr_read(pdfs, tmp_path):
    assert LiteParse().get_config().ocr_cache is None
    folder = tmp_path / "read"
    parser = LiteParse(quiet=True, ocr_enabled=False, ocr_cache=folder)
    assert parser.get_config().ocr_cache == str(folder)
    parser.parse(pdfs / "sample.pdf")
    # without OCR there is nothing to keep
    assert not folder.exists()


def test_the_reader_of_pdfs(pdfs):
    def read(name, reader, **options):
        parser = LiteParse(ocr_enabled=False, quiet=True, include_complexity=True, pdf_reader=reader, **options)
        return parser.parse(pdfs / f"{name}.pdf")

    # our own reader reads the files in `alone` without PDFium. On a Mac it leaves slanted text to it, and everywhere the form
    alone = ["sample"] if sys.platform == "darwin" else ["sample", "diagonal_column"]
    for name in ["sample", "diagonal_column", "filled_acroform"]:
        assert read(name, "auto") == read(name, "pdfium")
    for name in alone:
        assert read(name, "blood") == read(name, "pdfium")
    with pytest.raises(ParseError, match="own PDF reader can't read page 1"):
        read("filled_acroform", "blood")
    with pytest.raises(ParseError, match="needs PDFium, so pdf_reader can't be blood"):
        read("diagonal_column", "blood", extract_annotations=True)
    with pytest.raises(ValueError):
        LiteParse(pdf_reader="mupdf")


def test_svg_files_show_other_files_only_when_allowed(pdfs, tmp_path):
    start = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30">'
    svg = tmp_path / "linked.svg"
    svg.write_text(f'{start}<image href="{pdfs.parent}/pictures/jpeg_color.jpg" width="40" height="30"/></svg>')
    empty = tmp_path / "empty.svg"
    empty.write_text(f"{start}</svg>")
    drawn = lambda file, **options: LiteParse(quiet=True, **options).screenshot(file)[0].image_bytes
    blank = drawn(empty)
    shown = drawn(svg, svg_linked_pictures=True)
    assert drawn(svg) == drawn(svg, svg_linked_pictures=False) == blank != shown
    for allowed, expected in [(False, blank), (True, shown)]:
        parser = LiteParse(ocr_enabled=False, quiet=True, extract_screenshots=True, svg_linked_pictures=allowed)
        assert parser.get_config().svg_linked_pictures is allowed
        for file in [svg, svg.read_bytes()]:
            batch, = parser.parse_batches(file)
            for result in [parser.parse(file), batch.result]:
                assert result.screenshots[0].image_bytes == expected


def test_installed_ocria_nano_is_the_default(tmp_path, monkeypatch, sample_pdf):
    monkeypatch.setenv("LITEPARSE_MODEL_DIR", str(tmp_path))
    monkeypatch.setenv("ORT_DYLIB_PATH", str(tmp_path / "missing.so"))
    height = LiteParse(quiet=True).screenshot(sample_pdf)[0].height
    (tmp_path / "ocria-nano").mkdir()
    (tmp_path / "ocria-nano" / "det.onnx").touch()
    config = LiteParse().get_config()
    assert (config.ocr_backend, config.dpi) == ("ocria-nano", 250)
    # the program goes by the same
    assert LiteParse(quiet=True).screenshot(sample_pdf)[0].height == pytest.approx(height * 250 / 150, abs=1)
    assert LiteParse(ocr_backend="tesseract").get_config().dpi == 150


def test_ocria_nano_without_models(tmp_path, monkeypatch, sample_pdf):
    monkeypatch.setenv("LITEPARSE_MODEL_DIR", str(tmp_path))
    with pytest.raises(ParseError, match="ocria-nano models not found"):
        LiteParse(ocr_backend="ocria-nano", ocr_enabled=True, quiet=True).parse(sample_pdf)


def test_the_old_way_to_find_tables(pdfs):
    def read(**options):
        parser = LiteParse(ocr_enabled=False, quiet=True, output_format="markdown", **options)
        return parser.parse(pdfs.parent / "text_tables" / "borderless_tables.pdf").text

    assert read() == read(old_tables=False) != read(old_tables=True)


def test_the_old_way_to_cut_text_into_paragraphs(pdfs):
    def count(**options):
        parser = LiteParse(ocr_enabled=False, quiet=True, output_format="markdown", **options)
        return parser.parse(pdfs / "sample.pdf").text.count("\n\n")

    assert count() == count(old_paragraphs=False) > count(old_paragraphs=True)
