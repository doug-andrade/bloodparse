#!/usr/bin/env python3
"""Runs one Python tool on files, for scripts/compare_python_tools.py, which starts this with the Python of that tool's environment.

    python_tool.py TOOL FILE                     prints the file as Markdown
    python_tool.py TOOL --batch FOLDER OUT       a folder in one go, with the tool's own way for that
    python_tool.py TOOL --loop ROUNDS FILE...    prints milliseconds per file and round, without the start of Python and the tool

Each tool is called as its own README says, with default options but for what its name here says."""
import json, os, pathlib, sys, time


def make(tool):
    """A function from a path to Markdown."""
    if tool.startswith("bloodparse"):
        from bloodparse import LiteParse
        # one program that stays, as its README says for many files
        parser = LiteParse(output_format="markdown", image_mode="off", quiet=True, pool_size=1, ocr_enabled=tool == "bloodparse")
        return lambda path: parser.parse(path).text
    if tool.startswith("pymupdf4llm"):
        import pymupdf4llm
        if tool == "pymupdf4llm-no-layout":
            pymupdf4llm.use_layout(False)
        return pymupdf4llm.to_markdown
    from markitdown import MarkItDown
    converter = MarkItDown(enable_plugins=False)
    return lambda path: converter.convert(path).markdown


def main():
    # PyMuPDF writes messages to standard output, which would count as text of the page
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    tool, *rest = sys.argv[1:]
    if rest[0] == "--batch":
        make(tool)  # this sets its layout model, for its processes too
        import pymupdf4llm
        results = pymupdf4llm.convert_batch(sorted(map(str, pathlib.Path(rest[1]).glob("*.pdf"))), out_dir=rest[2])
        if failed := [f"{result.input}: {result.error}" for result in results if not result.success]:
            sys.exit("\n".join(failed))
    elif rest[0] == "--loop":
        convert, files = make(tool), rest[2:]
        convert(files[0])  # what a tool loads at its first file isn't counted
        times = {file: [] for file in files}
        for _ in range(int(rest[1])):
            for file in files:
                start = time.perf_counter()
                try:
                    convert(file)
                except Exception as error:  # counted where the text is scored
                    print(f"{file}: {error!r}", file=sys.stderr)
                times[file].append((time.perf_counter() - start) * 1000)
        out.write(json.dumps(times))
    else:
        out.write(make(tool)(rest[0]))
    out.flush()


if __name__ == "__main__":
    main()
