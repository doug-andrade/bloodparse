#!/usr/bin/env python3
"""Runs calls of a Python package with LiteParse's interface and prints what they give, for compare_packages.py.

  dump_package.py FOLDER PACKAGE <CASES >RESULTS     one JSON value a line, both ways"""
import dataclasses, hashlib, importlib, json, pathlib, sys
from types import SimpleNamespace

sys.path[0] = sys.argv[1]
package = importlib.import_module(sys.argv[2])


def describe(value):
    """With the name of each class, a digest in place of bytes, and numbers as Python writes them."""
    if isinstance(value, bytes):
        return f"bytes {len(value)} {hashlib.sha256(value).hexdigest()}"
    if dataclasses.is_dataclass(value):
        fields = {f.name: describe(getattr(value, f.name)) for f in dataclasses.fields(value)}
        # LiteParse has no such field, and all it gives has places
        if fields.get("has_places") == "True":
            del fields["has_places"]
        return {"class": type(value).__name__, **fields}
    if isinstance(value, dict):
        return {str(key): describe(value[key]) for key in sorted(value)}
    if isinstance(value, tuple):
        return {"tuple": [describe(entry) for entry in value]}
    if isinstance(value, list):
        return [describe(entry) for entry in value]
    return repr(value)


def python_options(options):
    """With tuples and numbers where JSON has lists and text."""
    options = dict(options)
    if "crop_box" in options:
        options["crop_box"] = tuple(options["crop_box"])
    if "page_orientation_corrections" in options:
        options["page_orientation_corrections"] = [tuple(pair) for pair in options["page_orientation_corrections"]]
    if "ocr_page_request_fields" in options:
        options["ocr_page_request_fields"] = {int(k): v for k, v in options["ocr_page_request_fields"].items()}
    return options


def run(call, options=None, file=None, bytes=False, argument=None):
    if call == "search":
        items = [package.TextItem(**item) for item in argument["items"]]
        return package.search_items(items, argument["phrase"], case_sensitive=argument["case_sensitive"])
    with package.LiteParse(**python_options(options)) as parser:
        if call == "config":
            if sys.argv[2] == "liteparse":
                # its get_config fails: keep_clipped_text is missing from its native class
                native = parser._native.config
                known = {name: getattr(native, name) for name in dir(native) if not name.startswith("_")}
                parser._native = SimpleNamespace(config=SimpleNamespace(**{"keep_clipped_text": False, **known}))
            return parser.get_config()
        document = pathlib.Path(file).read_bytes() if bytes else file
        result = getattr(parser, call)(document, **(argument or {}))
        return list(result) if call == "parse_batches" else result


for line in sys.stdin:
    try:
        out = {"result": describe(run(**json.loads(line)))}
    except Exception as e:
        out = {"error": f"{type(e).__name__}: {e}"}
    print(json.dumps(out), flush=True)
