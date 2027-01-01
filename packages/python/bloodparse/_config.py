"""The options as the program takes them, and as ``get_config`` shows them. The checks are those of LiteParse
crates/liteparse-python/src/lib.rs."""

import math
import operator
import os
import sys
from typing import Any, Callable, Dict

from ._f32 import f32
from .types import LiteParseConfig

_U32 = 2**32 - 1
_U64 = 2**64 - 1

#: What LiteParse's configuration starts from, as the program names it.
_DEFAULTS: Dict[str, Any] = {
    "ocr_language": "auto",
    "ocr_enabled": True,
    "ocr_server_url": None,
    "ocr_server_headers": {},
    "ocr_request_fields": {},
    "ocr_page_request_fields": {},
    "tessdata_path": None,
    "ocr_data": "best",
    "ocr_cache": None,
    "ocr_backend": None,
    "max_pages": 1000,
    "target_pages": None,
    "extract_screenshots": False,
    "continue_on_page_error": False,
    "dpi": None,
    "output_format": "json",
    "preserve_very_small_text": False,
    "password": None,
    "quiet": False,
    "num_workers": None,
    "image_mode": "placeholder",
    "extract_images": False,
    "image_output_dir": None,
    "extract_links": True,
    "keep_headers_footers": False,
    "table_model": None,
    "keep_clipped_text": False,
    "normalize_punctuation": True,
    "extract_annotations": False,
    "extract_form_fields": False,
    "extract_structure_tree": False,
    "extract_blocks": False,
    "extract_xfa_packets": False,
    "extract_document_metadata": False,
    "extract_content_bounds": False,
    "detect_screenshot_rects": False,
    "render_form_fields": False,
    "ocr_failure_fatal": True,
    "ocr_despeckle_scans": True,
    "ocr_hedge_delays_ms": [],
    "emit_word_boxes": False,
    "extract_text_metadata": False,
    "crop_box": None,
    "skip_diagonal_text": False,
    "page_orientation_corrections": [],
    "include_complexity": False,
    "extract_vector_graphics": False,
    "svg_linked_pictures": False,
    "office_reader": "auto",
    "include_hidden_cells": False,
    "pdf_reader": "auto",
    "old_tables": False,
    "old_paragraphs": False,
}


def _bool(value: Any) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"expected a bool, not {type(value).__name__}")
    return value


def _str(value: Any) -> str:
    if not isinstance(value, str):
        raise TypeError(f"expected a str, not {type(value).__name__}")
    return value


def _path(value: Any) -> str:
    return str(value)


def _int(limit: int) -> Callable[[Any], int]:
    def check(value: Any) -> int:
        if not hasattr(value, "__index__"):
            raise TypeError(f"expected an int, not {type(value).__name__}")
        number = operator.index(value)
        if not 0 <= number <= limit:
            raise OverflowError(f"{number} is not between 0 and {limit}")
        return number

    return check


class _NotFinite(ValueError):
    pass


def _float(value: Any) -> float:
    if isinstance(value, (str, bytes)):
        raise TypeError(f"expected a number, not {type(value).__name__}")
    number = f32(float(value))
    if not math.isfinite(number):
        raise _NotFinite(f"{value} is not a finite number")
    return number


def _str_dict(value: Any) -> Dict[str, str]:
    return {_str(k): _str(v) for k, v in dict(value).items()}


def _output_format(value: Any) -> str:
    if value not in ("json", "text", "markdown", "md"):
        raise ValueError(
            f"invalid output_format: {value} (expected 'json', 'text', or 'markdown')"
        )
    return "markdown" if value == "md" else value


def _ocr_backend(value: Any) -> str:
    name = _str(value).lower()
    if name not in ("tesseract", "ocria-nano", "ocria_nano"):
        raise ValueError(
            f'unknown OCR backend "{name}" (expected tesseract or ocria-nano)'
        )
    return name.replace("_", "-")


def _image_mode(value: Any) -> str:
    if value in ("off", "none"):
        return "off"
    return "embed" if value == "embed" else "placeholder"


def _ocr_data(value: Any) -> str:
    if value not in ("best", "fast"):
        raise ValueError(f"invalid ocr_data: {value} (expected 'best' or 'fast')")
    return str(value)


def _office_reader(value: Any) -> str:
    if value not in ("auto", "direct", "libreoffice"):
        raise ValueError(
            f"invalid office_reader: {value} (expected 'auto', 'direct', or 'libreoffice')"
        )
    return str(value)


def _pdf_reader(value: Any) -> str:
    if value not in ("pdfium", "auto", "blood"):
        raise ValueError(f"invalid pdf_reader: {value} (expected 'pdfium', 'auto', or 'blood')")
    return str(value)


def _crop_box(value: Any) -> Dict[str, float]:
    top, right, bottom, left = map(_float, value)
    return {"top": top, "right": right, "bottom": bottom, "left": left}


def _corrections(value: Any) -> Any:
    page_number, degrees = _int(_U32), _int(2**16 - 1)
    return [{"page": page_number(p), "angle": degrees(a)} for p, a in value]


_CHECKS: Dict[str, Callable[[Any], Any]] = {
    "ocr_server_headers": _str_dict,
    "ocr_request_fields": _str_dict,
    "ocr_page_request_fields": lambda value: {
        _int(_U32)(page): _str_dict(fields) for page, fields in dict(value).items()
    },
    "ocr_backend": _ocr_backend,
    "ocr_cache": _path,
    "max_pages": _int(_U64),
    "dpi": _float,
    "output_format": _output_format,
    "num_workers": _int(_U64),
    "image_mode": _image_mode,
    "image_output_dir": _path,
    "table_model": _path,
    "ocr_hedge_delays_ms": lambda value: [_int(_U64)(delay) for delay in value],
    "crop_box": _crop_box,
    "ocr_data": _ocr_data,
    "office_reader": _office_reader,
    "pdf_reader": _pdf_reader,
    "page_orientation_corrections": _corrections,
}


def _default_num_workers() -> int:
    # macOS can't bind a process to some of the processors
    count = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    return max(count - 1, 1)


def resolve_config(options: Dict[str, Any]) -> Dict[str, Any]:
    """The program's configuration with the ``options`` that aren't ``None``."""
    config = dict(_DEFAULTS)
    for name, value in options.items():
        if value is None:
            continue
        plain: Callable[[Any], Any] = _str
        if isinstance(_DEFAULTS[name], bool):
            plain = _bool
        check = _CHECKS.get(name, plain)
        try:
            config[name] = check(value)
        except TypeError as e:
            raise TypeError(f"argument '{name}': {e}") from None
        except _NotFinite as e:
            raise ValueError(f"argument '{name}': {e}") from None
        except OverflowError as e:
            raise OverflowError(f"argument '{name}': {e}") from None
    if config["num_workers"] is None:
        config["num_workers"] = _default_num_workers()
    config["ocr_server_headers"] = [
        {"name": k, "value": v} for k, v in config["ocr_server_headers"].items()
    ]
    return config


def _is_nano_installed() -> bool:
    """Whether a parse uses ocria-nano unless told otherwise: ``is_nano_installed`` of ocr_nano.blood."""
    folder = os.environ.get("LITEPARSE_MODEL_DIR")
    if folder is None:
        if "HOME" not in os.environ:
            return False
        folder = os.path.join(os.environ["HOME"], ".cache/liteparse/models")
    models = os.path.join(folder, "ocria-nano")
    library = "libonnxruntime.dylib" if sys.platform == "darwin" else "libonnxruntime.so"
    return os.path.isfile(os.path.join(models, "det.onnx")) and (
        "ORT_DYLIB_PATH" in os.environ
        or os.path.isfile(os.path.join(models, "runtime", library))
    )


def public_config(config: Dict[str, Any]) -> LiteParseConfig:
    """The configuration as LiteParse's ``get_config`` gives it."""
    shown = {name: value for name, value in config.items() if name != "render_form_fields"}
    headers = {h["name"]: h["value"] for h in config["ocr_server_headers"]}
    shown["ocr_server_headers"] = headers or None
    shown["ocr_request_fields"] = dict(config["ocr_request_fields"])
    shown["ocr_page_request_fields"] = {
        page: dict(fields) for page, fields in config["ocr_page_request_fields"].items()
    }
    shown["ocr_backend"] = config["ocr_backend"] or (
        "ocria-nano" if _is_nano_installed() else "tesseract"
    )
    if config["dpi"] is None:
        nano = shown["ocr_backend"] == "ocria-nano" and config["ocr_server_url"] is None
        shown["dpi"] = 250.0 if nano else 150.0
    shown["ocr_hedge_delays_ms"] = list(config["ocr_hedge_delays_ms"])
    if config["crop_box"] is not None:
        shown["crop_box"] = tuple(config["crop_box"].values())
    shown["page_orientation_corrections"] = [
        (c["page"], c["angle"]) for c in config["page_orientation_corrections"]
    ]
    return LiteParseConfig(**shown)
