"""Turns answers of the program, which library_json.blood writes, into the types of this package."""

import json
import warnings
from functools import partial
from typing import Any, Dict, Iterator, List, Optional

from ._f32 import f32_of
from .types import (
    AnnotationRect,
    DocumentAnnotation,
    DocumentMetadata,
    ExtractedImage,
    FormField,
    ImageRect,
    LayoutBlock,
    LayoutCell,
    LayoutComplexityStats,
    OutlineTarget,
    PageComplexityStats,
    PageError,
    ParseWarning,
    ParsedPage,
    ParseResult,
    ScreenshotRect,
    ScreenshotResult,
    StructureTree,
    StructureTreeElement,
    TextItem,
    VectorGraphics,
    VectorLine,
    VectorShape,
    WordBox,
    XfaPacket,
    _Unread,
)

Json = Dict[str, Any]


class Files:
    """The pictures and text items of an answer, which follow each other without a gap."""

    def __init__(self, data: memoryview):
        self._data = data
        self._start = 0

    def take(self, size: int) -> bytes:
        end = self._start + size
        data = bytes(self._data[self._start : end])
        self._start = end
        return data


class _NoTextItems(List[TextItem]):
    """The empty ``text_items`` of a file that has no places. Whoever looks for words in it is told why there are none."""

    @staticmethod
    def _warn() -> None:
        warnings.warn(
            "This Office file was read without LibreOffice, so its pages have text but no text_items. If you need the place of "
            'each word, use BloodParse(office_reader="libreoffice"). With office_reader="direct" this warning doesn\'t come.',
            stacklevel=3,
        )

    def __iter__(self) -> Iterator[TextItem]:
        self._warn()
        return super().__iter__()

    def __len__(self) -> int:
        self._warn()
        return super().__len__()

    def __getitem__(self, index: Any) -> Any:
        self._warn()
        return super().__getitem__(index)

    def __reduce__(self) -> Any:
        # to copy or send a result isn't to look for words
        return (_NoTextItems, ())


def _tuple(rect: Json) -> Any:
    return (rect["x"], rect["y"], rect["width"], rect["height"])


def _rect(rect: Optional[Json]) -> Optional[AnnotationRect]:
    return None if rect is None else AnnotationRect(**rect)


def _text_item(item: Json) -> TextItem:
    words = item.pop("words", None)
    result = TextItem(**item)
    if words:
        result.words = [WordBox(**word) for word in words]
    return result


def _annotation(annotation: Json) -> DocumentAnnotation:
    rect = _rect(annotation.pop("rect", None))
    quadpoints = [AnnotationRect(**r) for r in annotation.pop("quadpoint_rects", [])]
    return DocumentAnnotation(**annotation, rect=rect, quadpoint_rects=quadpoints)


def _form_field(field: Json) -> FormField:
    return FormField(rect=_rect(field.pop("rect", None)), **field)


def _structure_element(element: Json) -> StructureTreeElement:
    children = [_structure_element(child) for child in element.pop("children")]
    annotations = [_annotation(a) for a in element.pop("annotations")]
    return StructureTreeElement(**element, children=children, annotations=annotations)


def _vector_graphics(graphics: Json) -> VectorGraphics:
    return VectorGraphics(
        shapes=[
            VectorShape(
                bbox=_tuple(shape["bbox"]),
                stroke=shape["stroke"],
                stroke_color=shape.get("stroke_color"),
                fill=shape["fill"],
                fill_color=shape.get("fill_color"),
                has_curve=shape["has_curve"],
            )
            for shape in graphics["shapes"]
        ],
        lines=[
            VectorLine(
                x1=line["x1"],
                y1=line["y1"],
                x2=line["x2"],
                y2=line["y2"],
                stroke=line["stroke"],
                stroke_width=line.get("stroke_width"),
                stroke_color=line.get("stroke_color"),
                fill=line["fill"],
                fill_color=line.get("fill_color"),
            )
            for line in graphics["lines"]
        ],
        figures=[_tuple(figure) for figure in graphics.get("figures", [])],
    )


def _cells(row: List[Json]) -> List[LayoutCell]:
    return [LayoutCell(bbox=_rect(cell.pop("bbox", None)), **cell) for cell in row]


def _block(block: Json) -> LayoutBlock:
    if "header" in block:
        block["header"] = _cells(block["header"])
    if "rows" in block:
        block["rows"] = [_cells(row) for row in block["rows"]]
    return LayoutBlock(bbox=_rect(block.pop("bbox", None)), **block)


def page_complexity(stats: Json) -> PageComplexityStats:
    layout = stats.pop("layout", None)
    return PageComplexityStats(
        **stats, layout=None if layout is None else LayoutComplexityStats(**layout)
    )


def _text_items(data: bytes) -> List[TextItem]:
    return [_text_item(item) for item in json.loads(data, parse_float=f32_of)]


def _page(page: Json, files: Files) -> ParsedPage:
    # as JSON they take a tenth of the memory, and most callers only want the text
    items: Any = _Unread(partial(_text_items, files.take(page["text_items_size"])))
    result = ParsedPage(
        page_num=page["page_num"],
        width=page["width"],
        height=page["height"],
        text=page["text"],
        markdown=page["markdown"],
        page_label=page.get("page_label"),
        text_items=items,
    )
    if "complexity" in page:
        result.complexity = page_complexity(page["complexity"])
    if "vector_graphics" in page:
        result.vector_graphics = _vector_graphics(page["vector_graphics"])
    if "annotations" in page:
        result.annotations = [_annotation(a) for a in page["annotations"]]
    if "form_fields" in page:
        result.form_fields = [_form_field(f) for f in page["form_fields"]]
    if "structure_tree" in page:
        roots = page["structure_tree"]["roots"]
        result.structure_tree = StructureTree([_structure_element(e) for e in roots])
    if "blocks" in page:
        result.blocks = [_block(block) for block in page["blocks"]]
    if "content_bounds" in page:
        result.content_bounds = _tuple(page["content_bounds"])
    return result


def screenshots(shots: List[Json], files: Files) -> List[ScreenshotResult]:
    return [
        ScreenshotResult(
            page_num=shot["page_num"],
            width=shot["width"],
            height=shot["height"],
            image_bytes=files.take(shot["size"]),
            is_solid_fill=shot["is_solid_fill"],
            rects=[ScreenshotRect(**rect) for rect in shot["rects"]],
        )
        for shot in shots
    ]


def parse_result(result: Json, data: memoryview, office_reader: str = "auto") -> ParseResult:
    """``office_reader`` is that of the configuration: who chose ``direct`` knows that it gives no places."""
    files = Files(data)
    images: List[ExtractedImage] = []
    by_id: Dict[str, bytes] = {}
    for image in result["images"]:
        # the bytes of a duplicate are only sent once
        original = by_id.get(image.get("duplicate_of", ""))
        picture = files.take(image["size"]) if original is None else original
        by_id[image["id"]] = picture
        images.append(
            ExtractedImage(
                id=image["id"],
                name=image["name"],
                path=image.get("path"),
                page=image["page"],
                bbox=ImageRect(**image["bbox"]),
                width=image["width"],
                height=image["height"],
                rotation=image["rotation"],
                format=image["format"],
                bytes=picture,
                duplicate_of=image.get("duplicate_of"),
            )
        )
    doc_meta = result.get("doc_meta")
    xfa_packets = result.get("xfa_packets")
    shots = screenshots(result["screenshots"], files)
    pages = [_page(page, files) for page in result["pages"]]
    has_places = result.get("has_places", True)
    if not has_places and office_reader != "direct":
        for page in pages:
            page.text_items = _NoTextItems()
    return ParseResult(
        pages=pages,
        text=result["text"],
        total_pages=result["total_pages"],
        images=images,
        screenshots=shots,
        image_error_count=result["image_error_count"],
        page_errors=[PageError(**error) for error in result["page_errors"]],
        warnings=[ParseWarning(**warning) for warning in result["warnings"]],
        form_type=result.get("form_type"),
        creator=result.get("creator"),
        producer=result.get("producer"),
        doc_meta=None if doc_meta is None else DocumentMetadata(**doc_meta),
        xfa_packets=(
            None
            if xfa_packets is None
            else [
                XfaPacket(
                    index=packet["index"],
                    name=packet.get("name"),
                    content_length=packet["content_length"],
                    content=packet.get("content"),
                )
                for packet in xfa_packets
            ]
        ),
        outline=[OutlineTarget(**entry) for entry in result["outline"]],
        has_places=has_places,
    )
