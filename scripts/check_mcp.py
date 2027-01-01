#!/usr/bin/env python3
"""Checks `bp mcp`, the server for AI agents (program/mcp_server.blood), as a client does: over stdin and stdout, in each version of
the protocol. Also which files it gives out, and what it does when a document crashes or never ends, or when a call is cancelled.
Works on Linux and macOS, and needs no package of Python."""
import base64, json, os, pathlib, re, signal, struct, subprocess, sys, tempfile, time, zipfile, zlib

from check_draw_guard import BP, made_pdf

NEW, OLD = "2026-07-28", ("2025-11-25", "2025-06-18")
META = {"io.modelcontextprotocol/protocolVersion": NEW, "io.modelcontextprotocol/clientInfo": {"name": "check", "version": "1"},
        "io.modelcontextprotocol/clientCapabilities": {}}
TOOLS = ["list_documents", "search_folder", "read_document", "search_document", "page_image"]
OUTSIDE = "is not in a folder that this server may read"


class Server:
    """`bp mcp`, and a client that says hello in the way of `version`."""

    def __init__(self, *arguments, version=NEW, cwd=None, **variables):
        self.process = subprocess.Popen([BP, "mcp", *map(str, arguments)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, cwd=cwd, env={**os.environ, **variables})
        self.version, self.last = version, 0
        if version == NEW:
            self.hello = self.ask("server/discover", {})["result"]
            assert NEW in self.hello["supportedVersions"], self.hello
        else:
            self.hello = self.ask("initialize", {"protocolVersion": version, "capabilities": {}, "clientInfo": {"name": "check", "version": "1"}})["result"]
            assert self.hello["protocolVersion"] == version, self.hello
            self.tell("notifications/initialized", {})

    def write(self, message):
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
        self.process.stdin.flush()

    def tell(self, method, params):
        self.write({"method": method, "params": params})

    def start(self, method, params):
        self.last += 1
        self.write({"id": self.last, "method": method, "params": {**params, "_meta": META} if self.version == NEW else params})
        return self.last

    def answer(self):
        line = self.process.stdout.readline()
        assert line, f"the server ended: {self.process.stderr.read().decode()}"
        return json.loads(line)

    def ask(self, method, params):
        number, found = self.start(method, params), self.answer()
        assert found["id"] == number, found
        return found

    def start_call(self, name, **arguments):
        return self.start("tools/call", {"name": name, "arguments": arguments})

    def call(self, name, **arguments):
        """The blocks of an answer that isn't an error."""
        found = self.ask("tools/call", {"name": name, "arguments": arguments})["result"]
        assert not found.get("isError"), found
        return found["content"]

    def text(self, name, **arguments):
        return "\n".join(block["text"] for block in self.call(name, **arguments))

    def refusal(self, name, **arguments):
        found = self.ask("tools/call", {"name": name, "arguments": arguments})["result"]
        assert found.get("isError") and len(found["content"]) == 1, found
        return found["content"][0]["text"]

    def copies(self):
        """The process ids of the copies that read documents."""
        listed = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout.split("\n")
        return [int(line.split()[0]) for line in listed if line and line.split()[1] == str(self.process.pid)]

    def end(self):
        copies, begin = self.copies(), time.time()
        self.process.stdin.close()
        assert self.process.wait(10) == 0 and time.time() - begin < 1, "the server didn't end at once"
        while any(is_running(pid) for pid in copies):
            assert time.time() - begin < 5, "a copy goes on without its server"
            time.sleep(0.05)
        return self.process.stderr.read().decode()


def is_running(pid):
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return state != "" and state[0] not in "ZX"  # it has ended, and is being removed


def photo_pdf(pages, text_pages=0):
    """Every page is the photo of a receipt, after some pages of text with the same line at the top."""
    data = (pathlib.Path(BP).parent / "fixtures" / "pdf" / "receipt_scan.pdf").read_bytes()
    photo = data[data.index(b"stream\n") + 7:data.index(b"endstream")].hex()
    return pictures_pdf(pages, "/Width 600/Height 600/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter[/ASCIIHexDecode/DCTDecode]", photo, 288, 288, text_pages)


def photo_pdf(pages, text_pages=0):
    """Every page is the photo of a receipt, after some pages of text with the same line at the top."""
    data = (pathlib.Path(BP).parent / "fixtures" / "pdf" / "receipt_scan.pdf").read_bytes()
    photo = data[data.index(b"stream\n") + 7:data.index(b"endstream")].hex()
    return pictures_pdf(pages, "/Width 600/Height 600/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter[/ASCIIHexDecode/DCTDecode]", photo, 288, 288, text_pages)


def scanned_pdf(pages):
    """Every page is a picture of noise, as a bad scan is."""
    noise = "".join(f"{(i * 2654435761 >> 13) & 255:02x}" for i in range(60 * 80))
    return pictures_pdf(pages, "/Width 60/Height 80/ColorSpace/DeviceGray/BitsPerComponent 8/Filter/ASCIIHexDecode", noise, 600, 800)


def pictures_pdf(pages, picture, data, width, height, text_pages=0):
    """Shows the same picture on every page, after the pages of text."""
    draw = f"q {width} 0 0 {height} 0 0 cm /I Do Q"
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "",
               f"<</Type/XObject/Subtype/Image{picture}/Length {len(data) + 1}>>stream\n{data}>\nendstream",
               f"<</Length {len(draw)}>>stream\n{draw}\nendstream"]
    objects += [f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 {width} {height}]/Resources<</XObject<</I 3 0 R>>>>/Contents 4 0 R>>"] * pages
    kids = [5 + i for i in range(pages)]
    for i in range(1, text_pages + 1):
        # enough words that no OCR is needed
        lines = "".join(f" 0 -{40 if j == 1 else 14} Td (Line {j} of text page {i} is long enough to be read as text) Tj" for j in range(1, 15))
        text = f"BT /F 9 Tf 20 {height - 20} Td (Running header of the report) Tj{lines} ET"
        kids.insert(i - 1, len(objects) + 1)
        objects += [f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 {width} {height}]/Resources<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>/Contents {len(objects) + 2} 0 R>>",
                    f"<</Length {len(text)}>>stream\n{text}\nendstream"]
    objects[1] = f"<</Type/Pages/Count {len(kids)}/Kids[{' '.join(f'{kid} 0 R' for kid in kids)}]>>"
    out = "%PDF-1.7\n" + "".join(f"{i + 1} 0 obj\n{body}\nendobj\n" for i, body in enumerate(objects))
    return (out + f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\n%%EOF\n").encode()


def noise_png(width, height):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + os.urandom(width * 3) for _ in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 1)) + chunk(b"IEND", b"")


def workbook(path, sheets, hidden=0):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types xmlns='http://schemas.openxmlformats.org/package/2006/content-types'/>")
        z.writestr("_rels/.rels", "<Relationships xmlns='http://schemas.openxmlformats.org/package/2006/relationships'><Relationship Id='r1' Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument' Target='xl/workbook.xml'/></Relationships>")
        z.writestr("xl/workbook.xml", "<workbook xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main' xmlns:r='http://schemas.openxmlformats.org/officeDocument/2006/relationships'><sheets>" + "".join(f"<sheet name='S{i}' sheetId='{i}' {'state=\"hidden\" ' if i <= hidden else ''}r:id='r{i}'/>" for i in range(1, sheets + 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", "<Relationships xmlns='http://schemas.openxmlformats.org/package/2006/relationships'>" + "".join(f"<Relationship Id='r{i}' Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet' Target='worksheets/sheet{i}.xml'/>" for i in range(1, sheets + 1)) + "</Relationships>")
        for i in range(1, sheets + 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", f"<worksheet xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'><sheetData><row r='1'><c r='A1' t='inlineStr'><is><t>Sheet {i} total</t></is></c><c r='B1'><v>{i * 111}</v></c></row></sheetData></worksheet>")


def make_files(folder):
    """The documents in `docs`, and beside it what mustn't be read."""
    docs = folder / "docs"
    (docs / "sub" / "deep").mkdir(parents=True)
    (docs / ".hidden").mkdir()
    (folder / "docs-private").mkdir()
    (docs / "plain.pdf").write_bytes(made_pdf(["text"] * 3))
    (docs / "endless.pdf").write_bytes(made_pdf(["text", "endless"]))
    (docs / "long.pdf").write_bytes(made_pdf(["text"] * 1005))
    (docs / "scans.pdf").write_bytes(scanned_pdf(25))
    (docs / "sub" / "deep" / "table.csv").write_text("fruit,count\napple,3\n")
    (docs / "lines.csv").write_text("name,number\n" + "".join(f"row é {i},{i * 7}\n" for i in range(6000)))
    workbook(docs / "book.xlsx", 3)
    (docs / "notes.txt").write_text("not a document")
    (docs / "broken.pdf").write_bytes(b"%PDF-1.7\nnothing")
    for secret in (folder / "secret.pdf", folder / "docs-private" / "secret.pdf", docs / ".hidden" / "secret.pdf", docs / ".secret.pdf"):
        secret.write_bytes(made_pdf(["text"]))
    (docs / "way_out.pdf").symlink_to(folder / "secret.pdf")
    (docs / "to_hidden.pdf").symlink_to(docs / ".hidden" / "secret.pdf")
    (docs / "out").symlink_to(folder / "docs-private")
    (docs / "round").symlink_to(docs)
    (docs / "to_plain.pdf").symlink_to(docs / "plain.pdf")
    os.mkfifo(docs / "pipe.pdf")
    return docs


def check_versions(docs):
    for version in (NEW, *OLD):
        server = Server(docs, version=version)
        assert "Markdown" in server.hello["instructions"], server.hello
        tools = server.ask("tools/list", {})["result"]["tools"]
        assert [t["name"] for t in tools] == TOOLS and all(t["annotations"]["readOnlyHint"] for t in tools), tools
        assert "Page 2 says line 19" in server.text("read_document", path="plain.pdf")
        found = server.ask("tools/call", {"name": "write_document", "arguments": {}})
        assert found["error"]["code"] == -32602, found
        # nothing but answers may be on stdout, and the server has nothing to say about ordinary documents
        assert server.end() == "", version


def check_reading(docs):
    server = Server(docs)
    text = server.text("read_document", path=str(docs / "plain.pdf"))
    assert text.count("<!-- page ") == 3 and "says line" in text, text
    assert server.text("read_document", path="plain.pdf", pages="2") .count("<!-- page ") == 1
    assert "none of these pages: it has 3" in server.text("read_document", path="plain.pdf", pages="8")
    assert "\"pages\" is such as" in server.refusal("read_document", path="plain.pdf", pages="two")
    assert "Sheet 3 total" in server.text("read_document", path="book.xlsx")
    sheet = server.text("read_document", path="book.xlsx", pages="2")
    assert "Sheet 2 total" in sheet and "222" in sheet and "Sheet 1" not in sheet, sheet
    assert "apple" in server.text("read_document", path="sub/deep/table.csv")
    # what is hidden is said, whether it is read or searched
    workbook(docs / "hidden.xlsx", 3, hidden=2)
    for tool, more in (("read_document", {}), ("search_document", {"query": "total"}), ("search_document", {"query": "Sheet 1"})):
        said = server.text(tool, path="hidden.xlsx", **more)
        assert "Note: 2 hidden sheets were left out, and this server can't show them." in said and "Sheet 1" not in said, said
    assert "hidden" not in server.text("read_document", path="book.xlsx")
    # the number of pages
    assert "The document has 3 pages." in server.text("read_document", path="plain.pdf", pages="2")
    assert "The document has" not in server.text("read_document", path="plain.pdf")
    assert " of 1005" in server.call("read_document", path="long.pdf")[1]["text"]
    assert "All 3 pages were searched." in server.text("search_document", path="plain.pdf", query="unicorn")

    # a long one in parts: together they are the whole, and nothing is cut inside a character
    start, parts = 0, []
    while True:
        blocks = server.call("read_document", path="lines.csv", start=start)
        assert len(blocks[0]["text"].encode()) <= 40000, "a part is too long"
        parts.append(blocks[0]["text"])
        note = blocks[1]["text"]
        if "This is the end." in note:
            break
        start = int(note.split('"start": ')[1].split(".")[0])
    whole = "".join(parts)
    assert len(parts) > 2 and all(f"row é {i} |" in whole and whole.count(f"row é {i} |") == 1 for i in range(6000)), len(parts)

    found = server.text("search_document", path="lines.csv", query="ROW É 5123")
    assert found.startswith("Found in 1 place") and "row é 5123" in found, found
    start = int(found.split("start ")[1].split(":")[0])
    assert server.call("read_document", path="lines.csv", start=start)[0]["text"].startswith("| row é 5123 |")
    found = server.text("search_document", path="plain.pdf", query="page 2  says")
    assert "- page 2, start " in found and "Page 2 says line" in found, found
    # words that go on in the next line, here on the next page
    found = server.text("search_document", path="plain.pdf", query="line 19 of its own text Page 3 says line 1 ")
    assert found.startswith("Found in 1 place:\n- page 2, start "), found
    assert server.text("search_document", path="plain.pdf", query="unicorn").startswith("Nothing found.")
    assert "no words" in server.refusal("search_document", path="plain.pdf", query=" ")

    long = server.text("search_document", path="long.pdf", query="Page 998 says")
    assert "- page 998, " in long and 'Only the first 999 of 1005 pages were read. For others, give "pages", such as "1000-1005".' in long, long
    assert "- page 1004, " in server.text("search_document", path="long.pdf", query="Page 1004 says", pages="1000-1005")
    assert '"pages": "1000-1005" in read_document too' in server.text("search_document", path="long.pdf", query="Page 1004 says", pages="1000-1005")

    image = server.call("page_image", path="plain.pdf", page=2)[0]
    data = base64.b64decode(image["data"])
    assert image["mimeType"] == "image/png" and data[:4] == b"\x89PNG" and struct.unpack(">II", data[16:24]) == (1000, 1333), image["mimeType"]
    # sizes that need more than one drawing, and one that no drawing suits
    for width, height in ((14400, 14400), (200000, 200000), (5000, 700)):
        (docs / "sized.pdf").write_bytes(made_pdf(["text"]).replace(b"[0 0 600 800]", b"[0 0 %d %d]" % (width, height)))
        data = base64.b64decode(server.call("page_image", path="sized.pdf", page=1)[0]["data"])
        assert 1900 < max(struct.unpack(">II", data[16:24])) <= 2000, (width, height, data[16:24])
    (docs / "sized.pdf").write_bytes(made_pdf(["text"]).replace(b"[0 0 600 800]", b"[0 0 14400 1]"))
    assert server.refusal("page_image", path="sized.pdf", page=1)
    (docs / "noise.png").write_bytes(noise_png(1500, 1500))
    data = base64.b64decode(server.call("page_image", path="noise.png", page=1)[0]["data"])
    assert 1000000 < len(data) <= 3500000, len(data)
    assert "out of range" in server.refusal("page_image", path="plain.pdf", page=9)
    assert "PDFs and pictures only" in server.refusal("page_image", path="book.xlsx", page=1)
    assert "\"path\"" in server.refusal("read_document")
    server.refusal("read_document", path="broken.pdf")
    # a file that changed is read again
    (docs / "sub" / "deep" / "table.csv").write_text("fruit,count\npear,44\n")
    assert "pear" in server.text("read_document", path="sub/deep/table.csv")
    server.end()


def check_files(folder, docs):
    server = Server(docs)
    listed = server.text("list_documents").split("\n")
    names = [line.rsplit(" (", 1)[0] for line in listed]
    wanted = ["book.xlsx", "broken.pdf", "endless.pdf", "lines.csv", "long.pdf", "plain.pdf", "scans.pdf", "to_plain.pdf", "sub/deep/table.csv"]
    assert sorted(names) == sorted(str(docs.resolve() / n) for n in wanted), listed
    assert server.text("list_documents", folder="sub").count("\n") == 0
    for folder_name in ("..", "/", "out", ".hidden"):
        assert OUTSIDE in server.refusal("list_documents", folder=folder_name), folder_name
    assert "Page 1" in server.text("read_document", path="to_plain.pdf")
    assert "Page 1" in server.text("read_document", path="sub/../plain.pdf")
    # what is outside isn't told by whether a path through it works
    (docs / "two\nlines.pdf").write_bytes(made_pdf(["text"]))
    for through in ("../docs-private", "../nothing", ".hidden", ".nothing", "/root", "/nothing"):
        back = f"{through}/..{docs}/plain.pdf" if through[0] == "/" else f"{through}/{'../docs/' if '/' in through else '../'}plain.pdf"
        assert "Page 1" in server.text("read_document", path=back), back
    assert "two" not in server.text("list_documents")
    outside = ["../secret.pdf", str(folder / "secret.pdf"), str(folder / "nothing.pdf"), "way_out.pdf", "out/secret.pdf", "../docs-private/secret.pdf",
               ".secret.pdf", "\u200c.secret.pdf", "\ufeff.hidden/secret.pdf", ".hidden/secret.pdf", "to_hidden.pdf", "sub/../../secret.pdf", "nothing/../../secret.pdf", "plain.pdf/../../secret.pdf", "/etc/passwd", "/etc/nothing"]
    for name in outside:
        for tool, more in (("read_document", {}), ("search_document", {"query": "says"}), ("page_image", {"page": 1})):
            said = server.refusal(tool, path=name, **more)
            assert said.startswith(f"{name} {OUTSIDE}"), said
    assert server.refusal("read_document", path="nothing.pdf") == "file not found: nothing.pdf"
    assert "not a document" in server.refusal("read_document", path="notes.txt")
    assert "not an ordinary file" in server.refusal("read_document", path="pipe.pdf")
    assert "is a folder" in server.refusal("read_document", path="sub")
    assert "not found" in server.refusal("read_document", path="https://example.com/a.pdf")
    server.end()

    if sys.platform == "darwin":
        check_mac_names(folder, docs)
        check_mac_disk(folder)

    # without a folder it is the one that the server was started in, but never everything
    server = Server(cwd=docs / "sub", HOME=str(folder))
    assert "apple" in server.text("read_document", path="deep/table.csv")
    assert OUTSIDE in server.refusal("read_document", path=str(docs / "plain.pdf"))
    server.end()
    for where, home in (("/", folder), (docs, docs)):
        done = subprocess.run([BP, "mcp"], cwd=where, env={**os.environ, "HOME": str(home)}, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        assert done.returncode == 2 and "name the folders" in done.stderr and done.stdout == "", done
    done = subprocess.run([BP, "mcp", str(folder / "nothing")], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    assert done.returncode == 1 and "no such folder" in done.stderr, done
    # two folders
    server = Server(docs / "sub", folder / "docs-private")
    assert "Page 1" in server.text("read_document", path="secret.pdf")
    assert len(server.text("list_documents").split("\n")) == 2
    server.end()


def check_mac_names(folder, docs):
    """Folders by other letters than they have on the disk, and those that the Finder hides."""
    other = docs.parent / "DOCS"
    accents = [folder / "Me\u0301moires", folder / "M\u00e9moires"]
    accents[0].mkdir()
    (accents[0] / "a.pdf").write_bytes(made_pdf(["text"]))
    if other.exists():
        for named, asked in ((docs, other), (other, docs), accents, accents[::-1]):
            server = Server(named)
            file = "a.pdf" if asked in accents else "plain.pdf"
            assert "Page 1" in server.text("read_document", path=str(asked / file)), (named, asked)
            assert OUTSIDE in server.refusal("read_document", path=str(folder / "DOCS-PRIVATE" / "secret.pdf"))
            assert OUTSIDE in server.refusal("read_document", path=str(folder / "SECRET.pdf"))
            if asked not in accents:
                assert OUTSIDE in server.refusal("read_document", path=str(asked / ".HIDDEN" / "secret.pdf"))
                assert "apple" in server.text("read_document", path="SUB/Deep/table.csv")
            server.end()
        done = subprocess.run([BP, "mcp"], cwd=docs, env={**os.environ, "HOME": str(other)}, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        assert done.returncode == 2, done
    library = docs / "Library"
    (library / "in").mkdir(parents=True)
    for path in (library / "in" / "a.pdf", docs / "flagged.pdf"):
        path.write_bytes(made_pdf(["text"]))
    for path in (library, docs / "flagged.pdf"):
        subprocess.run(["chflags", "hidden", str(path)], check=True)
    server = Server(docs)
    for path in ("Library/in/a.pdf", "flagged.pdf", "Library/nothing.pdf"):
        assert OUTSIDE in server.refusal("read_document", path=path), path
    assert OUTSIDE in server.refusal("list_documents", folder="Library")
    listed = server.text("list_documents")
    assert "Library" not in listed and "flagged" not in listed, listed
    server.end()
    # one that is named is meant
    server = Server(library)
    assert "Page 1" in server.text("read_document", path="in/a.pdf")
    server.end()


def check_mac_disk(folder):
    """An older kind of disk of Macs, which finds a name also with characters in it that show nothing."""
    disk = folder / "disk"
    disk.mkdir()
    subprocess.run(["hdiutil", "create", "-quiet", "-size", "20m", "-fs", "HFS+", "-volname", "check", str(folder / "disk.dmg")], check=True)
    subprocess.run(["hdiutil", "attach", "-quiet", "-nobrowse", "-mountpoint", str(disk), str(folder / "disk.dmg")], check=True)
    try:
        for name in (".secret.pdf", "plain.pdf"):
            (disk / name).write_bytes(made_pdf(["text"]))
        server = Server(disk)
        assert "Page 1" in server.text("read_document", path="plain.pdf")
        for unseen in "\u200c\u200d\ufeff\u200e\u202a\u206a":
            assert OUTSIDE in server.refusal("read_document", path=f"{unseen}.secret.pdf"), hex(ord(unseen))
        server.end()
    finally:
        subprocess.run(["hdiutil", "detach", "-quiet", "-force", str(disk)], check=True)


def check_quotes(folder):
    """What a search shows has to stand in the document just so, as an agent passes it on: a lost sign makes another formula, path or
    option of it. Words from all over real documents are looked for, and read again where the search says that they are."""
    docs = folder / "quotes"
    docs.mkdir()
    fixtures = pathlib.Path(BP).parent / "fixtures"
    for file in sorted(f for f in fixtures.rglob("*") if f.suffix in (".pdf", ".docx", ".xlsx", ".pptx", ".csv")):
        (docs / f"{len(list(docs.iterdir()))}-{file.name}").symlink_to(file)
    # signs that Markdown or a search could lose
    (docs / "signs.csv").write_text("what,sign\npath,C:\\Users\\new_folder\\*.pdf\nproduct,5 * 3 is 15\npower,2**10\ncode,`a_b` != c\noption,--ocr-language\n")
    server = Server("--no-ocr", fixtures, docs)
    wrong, tried = [], 0
    for file in sorted(docs.iterdir()):
        found = server.ask("tools/call", {"name": "read_document", "arguments": {"path": str(file.resolve())}})["result"]
        if found.get("isError"):
            continue
        text = found["content"][0]["text"]
        if text.startswith("No text was found."):
            continue
        lines = [line for line in text.split("\n") if len(line.split()) > 2 and not line.startswith("<!-- page ")]
        # those with odd signs, and some others
        chosen = [line for line in lines if re.search(r"[\\\\*`_$]", line)][:6] + lines[::max(1, len(lines) // 6)]
        for line in chosen:
            words = line.split()
            query = " ".join(words[len(words) // 3:][:6])
            # rules and empty cells have no words
            if not re.search(r"\w", query):
                continue
            tried += 1
            said = server.text("search_document", path=str(file.resolve()), query=query)
            places = re.findall(r"^- (?:page (\d+), )?start (\d+): …?(.*?)…?$", said, re.M)
            plain = " ".join(re.sub(r"<!-- page \d+ -->", "", text).split())
            if not places:
                wrong.append((file.name, query, "not found"))
            for page, start, shown in places:
                if " ".join(shown.split()) not in plain and len(found["content"]) == 1:
                    wrong.append((file.name, query, shown))
    server.end()
    assert tried > 100, tried
    assert not wrong, f"{len(wrong)} of {tried}: {wrong[:12]}"


def check_folder_search(folder):
    """A search over a folder finds what the documents one by one have, and says what it didn't look at."""
    docs = folder / "many"
    (docs / "in" / "side").mkdir(parents=True)
    (docs / ".hidden").mkdir()
    (docs / "a.pdf").write_bytes(made_pdf(["text"] * 5))
    (docs / "in" / "b.csv").write_text("fruit,count\nPear says 2*,3\n")
    workbook(docs / "in" / "side" / "c.xlsx", 3, hidden=1)
    (docs / "scan.pdf").write_bytes(photo_pdf(3))
    (docs / "mixed.pdf").write_bytes(photo_pdf(2, text_pages=1))
    (docs / "photo.png").write_bytes(noise_png(20, 20))
    (docs / "broken.pdf").write_bytes(b"%PDF-1.7\nnothing")
    for secret in (docs / ".hidden" / "a.pdf", docs / ".a.pdf", folder / "a.pdf"):
        secret.write_bytes(made_pdf(["text"]))
    (docs / "way_out.pdf").symlink_to(folder / "a.pdf")
    server = Server(docs)
    said = server.text("search_folder", query="SAYS")
    assert said.startswith("Found in 2 of the 7 documents:\n\na.pdf: 10 places, 95 times in all\n- page 1: Page 1 says line 1") and said.count("\n- page ") == 3, said
    assert "\n\nin/b.csv: 1 place\n- start " in said and "| Pear says 2* | 3 |" in said, said
    assert "not searched. To search them, use search_document on each of: mixed.pdf (2 pages); photo.png; scan.pdf (3 pages)." in said, said
    assert "couldn't be read: broken.pdf (" in said and "in/side/c.xlsx: 1 hidden sheet was left out, and this server can't show them." in said, said
    # names and places lead on to the other tools
    start = int(said.split("in/b.csv: 1 place\n- start ")[1].split(":")[0])
    assert "Pear says" in server.text("read_document", path="in/b.csv", start=start).split("\n")[0]
    said = server.text("search_folder", query="sheet 3", folder="in")
    assert said.startswith("Found in 1 of the 2 documents:\n\nin/side/c.xlsx: 1 place\n- page 2, start "), said
    assert "Sheet 3 total" in server.text("read_document", path="in/side/c.xlsx", pages="2")
    start = int(said.split("start ")[1].split(":")[0])
    assert "Sheet 3 total" in server.text("read_document", path="in/side/c.xlsx", start=start).split("\n")[0]
    assert server.text("search_folder", query="unicorn", folder="in/side").startswith("Nothing found in the only document.")
    assert server.text("search_folder", query="total", folder="in/side").startswith("Found in the only document:\n\nin/side/c.xlsx: ")
    assert server.text("search_folder", query="says", start=6).startswith("Nothing found in document 7 of 7.")
    assert "no words" in server.refusal("search_folder", query="**") and "2000 bytes" in server.refusal("search_folder", query="a " * 1000)
    assert "too large: there are 7" in server.refusal("search_folder", query="says", start=7)
    for outside in ("..", "/", ".hidden", str(folder)):
        assert OUTSIDE in server.refusal("search_folder", query="says", folder=outside)
    # what is damaged is said, with the right page: the first two are lost here, and then the second
    three = made_pdf(["text"] * 3)
    (folder / "odd").mkdir()
    (folder / "odd" / "last.pdf").write_bytes(three.replace(b"/Type/Page/", b"/Type/Pagf/", 2))
    cut = three.index(b"/Type/Page/", three.index(b"/Type/Page/") + 1)
    (folder / "odd" / "middle.pdf").write_bytes(three[:cut] + b"/Type/Pagf/" + three[cut + 11:])
    # a scan that is stored in strips
    (folder / "odd" / "strips.pdf").write_bytes(photo_pdf(1).replace(b"q 288 0 0 288 0 0 cm /I Do Q", b" ".join(b"q 270 0 0 30 9 %d cm /I Do Q" % (9 + 34 * i) for i in range(8))))
    for i in range(90):
        (folder / "odd" / f"photo{i}.png").write_bytes(noise_png(20, 20))
    odd = Server(folder / "odd")
    said = odd.text("search_folder", query="Page 3 says line 1 ")
    assert "last.pdf: 2 places, 11 times in all\n- page 3: " in said and "middle.pdf: 2 places, 11 times in all\n- page 3: " in said, said
    assert "last.pdf: page 1: " in said and "middle.pdf: page 2: " in said, said
    named, start = [], 0
    while start is not None:
        said = odd.text("search_folder", query="unicorn", start=start)
        named += re.findall(r"photo\d+\.png|strips\.pdf \(1 page\)", said.split("search_document on each of: ")[1].split("\n")[0])
        more = re.search(r'"start": (\d+)\.', said)
        start = int(more[1]) if more else None
    assert len(named) == len(set(named)) == 91 and "strips.pdf (1 page)" in named, named
    odd.end()
    blind = Server("--no-ocr", folder / "odd")
    assert "started without OCR" in blind.text("search_folder", query="unicorn")
    for name in ("strips.pdf", "photo1.png"):
        for tool, more in (("search_document", {"query": "jeans"}), ("read_document", {})):
            assert "Not read: 1 page that is a scan or picture" in blind.text(tool, path=name, **more), (name, tool)
    assert "Not read" not in blind.text("read_document", path="middle.pdf")
    blind.end()
    # what was read before is kept meanwhile, as OCR takes long
    server.text("read_document", path="scan.pdf")
    server.text("search_folder", query="says")
    begin = time.time()
    assert "PDK" in server.text("read_document", path="scan.pdf", pages="2") and time.time() - begin < 0.2
    server.end()

    # more than fits in an answer: the parts have every document once
    lots = folder / "lots"
    lots.mkdir()
    for i in range(400):
        (lots / f"{i:03}.csv").write_text("name\n" + f"needle {i} {'x' * 300}\n" * 4)
    server = Server(lots)
    names, start, answers = [], 0, 0
    while start is not None:
        said = server.text("search_folder", query="needle", start=start)
        assert len(said) < 22000, len(said)
        names += re.findall(r"^(\d+)\.csv: 4 places$", said, re.M)
        more = re.search(r'"start": (\d+)\.', said)
        start, answers = int(more[1]) if more else None, answers + 1
    assert names == [f"{i:03}" for i in range(400)] and answers > 3, (len(names), answers)
    server.end()

    # a crash costs one document, and a cancelled search ends
    long = folder / "slow"
    long.mkdir()
    for i in range(30):
        (long / f"{i:02}.pdf").write_bytes(made_pdf(["text"] * 1000))
    server = Server(long)
    server.start_call("search_folder", query="page 700 says line 1 ")
    time.sleep(1)
    os.kill(server.copies()[0], signal.SIGKILL)
    said = server.answer()["result"]["content"][0]["text"]
    assert said.startswith("Found in 29 of the 30 documents:") and "ended early" in said and "only the first 999 of 1000 pages were searched" in said, said
    endless = server.start_call("search_folder", query="says")
    after = server.start_call("read_document", path="00.pdf", pages="3")
    time.sleep(1)
    server.tell("notifications/cancelled", {"requestId": endless, "reason": "check"})
    begin = time.time()
    assert server.answer()["id"] == after and time.time() - begin < 2
    server.end()
    # two folders: the names are whole paths
    server = Server(docs / "in", lots)
    assert f"{docs.resolve()}/in/b.csv: 1 place" in server.text("search_folder", query="pear")
    server.end()


def check_scans(docs):
    server = Server(docs)
    said = server.text("read_document", path="scans.pdf")
    assert 'Only pages 1 to 20 of 25 were read, as many pages are scans, which take long. For others, give "pages", such as "21-25".' in said, said
    assert said.count("<!-- page ") == 20, said
    assert "2000 bytes" in server.refusal("search_document", path="scans.pdf", query="a " * 1000)
    assert server.text("search_document", path="scans.pdf", query="unicorn").startswith("Nothing found.")
    # a real one: each page is read by OCR once, however it is asked for
    (docs / "receipts.pdf").write_bytes(photo_pdf(4))
    begin = time.time()
    whole = server.call("read_document", path="receipts.pdf")[0]["text"]
    first = time.time() - begin
    assert whole.count("PDK") == 4 and "39,90" in whole, whole
    begin = time.time()
    some = server.text("read_document", path="receipts.pdf", pages="2-3")
    assert server.text("search_document", path="receipts.pdf", query="Jeans PDK", pages="4").startswith("Found in 1 place:\n- start ")
    again = time.time() - begin
    assert again < first / 5, f"{first:.2f} s, then {again:.2f} s"
    assert some.count("<!-- page ") == 2 and "The document has 4 pages." in some, some
    assert some.split("<!-- page 3 -->")[0].strip() == whole[whole.index("<!-- page 2 -->"):whole.index("<!-- page 3 -->")].strip()
    # a place found in the whole text stays where it is, also after some pages were read by themselves
    (docs / "mixed.pdf").write_bytes(photo_pdf(9, text_pages=4))
    place = server.text("search_document", path="mixed.pdf", query="Line 3 of text page 4").split("start ")[1].split(":")[0]
    there = server.text("read_document", path="mixed.pdf", start=int(place))
    assert there.startswith("Line 3 of text page 4") or "Line 3 of text page 4" in there.split("\n\n")[0], there
    for pages in ("3-9", "12", "4"):
        server.text("read_document", path="mixed.pdf", pages=pages)
    assert server.text("read_document", path="mixed.pdf", start=int(place)) == there
    # and is read again where the file has changed
    (docs / "receipts.pdf").write_bytes(photo_pdf(1) + b"\n")
    assert server.text("read_document", path="receipts.pdf").count("PDK") == 1
    server.end()
    server = Server("--no-ocr", docs)
    assert "Only pages" not in server.text("read_document", path="scans.pdf")
    server.end()


def check_trouble(docs):
    server = Server(docs, "--timeout", "2")
    begin = time.time()
    assert "takes longer than 2 s" in server.refusal("read_document", path="endless.pdf") and time.time() - begin < 6
    assert "Page 1" in server.text("read_document", path="plain.pdf")
    server.end()

    server = Server(docs)
    assert "Page 1" in server.text("read_document", path="plain.pdf")
    first = server.copies()
    assert len(first) == 1, first
    # a crash
    server.start_call("read_document", path="endless.pdf")
    time.sleep(1)
    os.kill(server.copies()[0], signal.SIGKILL)
    found = server.answer()["result"]
    assert found["isError"] and "ended early" in found["content"][0]["text"], found
    assert "Page 1" in server.text("search_document", path="plain.pdf", query="says line 19") and server.copies() != first
    # a cancelled call gets no answer, and what waited behind it is carried out at once; so is a waiting call left out
    for _ in range(3):
        endless = server.start_call("read_document", path="endless.pdf")
        dropped = server.start_call("read_document", path="lines.csv")
        after = server.start_call("read_document", path="plain.pdf", pages="3")
        time.sleep(0.5)
        begin = time.time()
        # the server answers others while it reads
        ping = server.start("server/discover", {})
        assert server.answer()["id"] == ping and time.time() - begin < 0.3
        for number in (dropped, endless):
            server.tell("notifications/cancelled", {"requestId": number, "reason": "check"})
        found = server.answer()
        assert found["id"] == after and "Page 3" in found["result"]["content"][0]["text"] and time.time() - begin < 2, found
    # the client goes away in the middle of a call
    server.start_call("read_document", path="endless.pdf")
    time.sleep(0.5)
    server.end()
    # and without a word
    server = Server(docs)
    server.start_call("read_document", path="endless.pdf")
    time.sleep(0.5)
    copies = server.copies()
    server.process.kill()
    server.process.wait()
    time.sleep(1.5)
    assert len(copies) == 1 and not is_running(copies[0]), "a copy goes on after its server was killed"


def check_nonsense(docs):
    server = Server(docs)
    for line in (b"nonsense\n", b"[]\n", b"{}\n", b"\xff\xfe\n", b'{"jsonrpc":"2.0","id":77}\n', b'{"jsonrpc":"2.0","id":78,"method":"tools/call"}\n'):
        server.process.stdin.write(line)
        server.process.stdin.flush()
    server.process.stdin.write(b'{"jsonrpc":"2.0","id":79,"method":"' + b"x" * 3000000 + b'"}\n')
    after = server.start_call("read_document", path="plain.pdf")
    while True:
        found = server.answer()
        if found.get("id") == after:
            break
        assert "error" in found, found
    assert "Page 1" in found["result"]["content"][0]["text"]
    for wrong in ({"path": 5}, {"path": "plain.pdf", "start": -1}, {"path": "plain.pdf", "pages": 3}, {"path": "a\0b"}):
        found = server.ask("tools/call", {"name": "read_document", "arguments": wrong})
        assert "error" in found or found["result"]["isError"], found
    assert "ends before" in server.text("read_document", path="plain.pdf", start=2**63)
    server.end()


def main():
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder).resolve()
        docs = make_files(folder)
        for name, check in (("each version of the protocol", lambda: check_versions(docs)), ("which files are given out", lambda: check_files(folder, docs)),
                            ("reading, searching and pictures", lambda: check_reading(docs)), ("scans", lambda: check_scans(docs)),
                            ("searching a folder", lambda: check_folder_search(folder)),
                            ("quotes from real documents", lambda: check_quotes(folder)),
                            ("limits, crashes and cancelled calls", lambda: check_trouble(docs)), ("nonsense", lambda: check_nonsense(docs))):
            begin = time.time()
            check()
            print(f"ok   {name} ({time.time() - begin:.1f} s)", flush=True)


if __name__ == "__main__":
    main()
