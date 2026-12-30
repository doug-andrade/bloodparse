"""bloodparse: text, layout, tables and Markdown from PDF and Office files.

The names, options and results are those of LiteParse's Python package, so
``from bloodparse import LiteParse`` can take the place of its import.
``LiteParse`` is another name of the class ``BloodParse``.
"""

TYPE_CHECKING = False  # type checkers take it for the one of typing, which takes long to load
if TYPE_CHECKING:  # what type checkers see
    from .parser import BloodParse as BloodParse, LiteParse as LiteParse
    from .search import search_items as search_items
    from .types import (
        AnnotationRect as AnnotationRect,
        DocumentAnnotation as DocumentAnnotation,
        DocumentMetadata as DocumentMetadata,
        ExtractedImage as ExtractedImage,
        FormField as FormField,
        ImageRect as ImageRect,
        LayoutBlock as LayoutBlock,
        LayoutCell as LayoutCell,
        LayoutComplexityStats as LayoutComplexityStats,
        LiteParseConfig as LiteParseConfig,
        OutlineTarget as OutlineTarget,
        PageComplexityStats as PageComplexityStats,
        PageError as PageError,
        ParseWarning as ParseWarning,
        ParseBatch as ParseBatch,
        ParseError as ParseError,
        ParseResult as ParseResult,
        ParseTimeoutError as ParseTimeoutError,
        ParsedPage as ParsedPage,
        ScreenshotRect as ScreenshotRect,
        ScreenshotResult as ScreenshotResult,
        StructureTree as StructureTree,
        StructureTreeElement as StructureTreeElement,
        TextItem as TextItem,
        VectorGraphics as VectorGraphics,
        VectorLine as VectorLine,
        VectorShape as VectorShape,
        WordBox as WordBox,
        XfaPacket as XfaPacket,
    )

    __version__: str

# Looked up when first used, as in LiteParse packages/python/liteparse/__init__.py, so that the command line starts fast.
_DISTRIBUTION = "bloodparse"

_LAZY = {
    "BloodParse": ".parser",
    "LiteParse": ".parser",
    "search_items": ".search",
    "AnnotationRect": ".types",
    "DocumentAnnotation": ".types",
    "LayoutBlock": ".types",
    "LayoutCell": ".types",
    "FormField": ".types",
    "StructureTree": ".types",
    "StructureTreeElement": ".types",
    "ExtractedImage": ".types",
    "ImageRect": ".types",
    "LayoutComplexityStats": ".types",
    "LiteParseConfig": ".types",
    "PageComplexityStats": ".types",
    "PageError": ".types",
    "ParseWarning": ".types",
    "OutlineTarget": ".types",
    "ParseResult": ".types",
    "ParseBatch": ".types",
    "DocumentMetadata": ".types",
    "XfaPacket": ".types",
    "ParsedPage": ".types",
    "TextItem": ".types",
    "WordBox": ".types",
    "ScreenshotRect": ".types",
    "ScreenshotResult": ".types",
    "ParseError": ".types",
    "ParseTimeoutError": ".types",
    "VectorGraphics": ".types",
    "VectorLine": ".types",
    "VectorShape": ".types",
}


def __getattr__(name: str) -> object:
    value: object
    if name == "__version__":
        from importlib.metadata import PackageNotFoundError, version

        try:
            value = version(_DISTRIBUTION)
        except PackageNotFoundError:  # source tree without installed dist metadata
            value = "0.0.0+unknown"
    else:
        module = _LAZY.get(name)
        if module is None:
            raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
        from importlib import import_module

        value = getattr(import_module(module, __name__), name)
    globals()[name] = value  # cache: __getattr__ only fires on the first miss
    return value


def __dir__() -> "list[str]":
    return sorted(set(globals()) | set(_LAZY) | {"__version__"})


__all__ = [
    "BloodParse",
    "LiteParse",
    "AnnotationRect",
    "DocumentAnnotation",
    "LayoutBlock",
    "LayoutCell",
    "FormField",
    "StructureTree",
    "StructureTreeElement",
    "LiteParseConfig",
    "ParseResult",
    "OutlineTarget",
    "PageError",
    "ParseWarning",
    "ParseBatch",
    "DocumentMetadata",
    "XfaPacket",
    "ParsedPage",
    "TextItem",
    "WordBox",
    "ScreenshotRect",
    "ScreenshotResult",
    "PageComplexityStats",
    "LayoutComplexityStats",
    "ExtractedImage",
    "ImageRect",
    "ParseError",
    "ParseTimeoutError",
    "search_items",
    "VectorGraphics",
    "VectorLine",
    "VectorShape",
]
