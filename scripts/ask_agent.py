#!/usr/bin/env python3
"""Has a real agent answer questions about documents through `bp mcp`, and compares its answers with what the documents say. The other
checks can pass while an agent is misled, such as by a sign that is lost or a page that nobody told it of. Run it before the merge of a
change to the server.

    scripts/ask_agent.py [--without TOOL] [--model MODEL] [NAME...]

It needs Claude Code, signed in, and its answers cost a few cents each. With --without the agent doesn't get one of the tools, to see
what that tool is worth. An agent doesn't always answer alike: look at an answer before you call it a fault."""
import argparse, concurrent.futures, json, os, pathlib, re, subprocess, sys, tempfile

from check_mcp import BP, photo_pdf, workbook

CLAUSE = "The tenant may end this lease early under the break clause."
# the numbers of the leases with it
WITH_CLAUSE = (7, 18, 33)


def text_pdf(pages):
    """A PDF with these lines on its pages."""
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    kids = []
    for lines in pages:
        shown = "".join("(%s) Tj 0 -24 Td " % re.sub(r"([\\()])", r"\\\1", line) for line in lines)
        text = f"BT /F 11 Tf 60 720 Td {shown}ET"
        kids.append(f"{len(objects) + 1} 0 R")
        objects += [f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F 3 0 R>>>>/Contents {len(objects) + 2} 0 R>>",
                    f"<</Length {len(text)}>>stream\n{text}\nendstream"]
    objects[1] = f"<</Type/Pages/Count {len(kids)}/Kids[{' '.join(kids)}]>>"
    out = "%PDF-1.7\n" + "".join(f"{i + 1} 0 obj\n{body}\nendobj\n" for i, body in enumerate(objects))
    return (out + f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\n%%EOF\n").encode()


def make_documents(folder):
    leases = folder / "leases"
    leases.mkdir()
    for i in range(1, 41):
        filler = [f"Section {j}. The parties to lease {i} agree to keep the premises in good repair." for j in range(1, 25)]
        pages = [[f"Lease number {i}", f"The monthly rent is ${1000 + 10 * i}."] + filler, list(filler), list(filler)]
        if i in WITH_CLAUSE:
            pages[i % 3].insert(5, CLAUSE)
        (leases / f"lease-{i:02}.pdf").write_bytes(text_pdf(pages))
    (folder / "till-slip.pdf").write_bytes(photo_pdf(1))
    (folder / "setup-guide.pdf").write_bytes(text_pdf([["Setup guide", "Put the reports into C:\\Users\\new_team\\reports before the first start.",
                                                       "French scans need the option --ocr-language fra on the command line."]]))
    (folder / "results.csv").write_text("year,revenue\n2021,410\n2022,455\n2023*,478\n2024,502\n* restated after the audit,\n")
    workbook(folder / "budget.xlsx", 4, hidden=1)
    (folder / "old-letter.pdf").write_bytes(b"%PDF-1.7\nnothing")


def files_named(answer):
    return sorted({int(n) for n in re.findall(r"lease[- ](?:number )?0?(\d+)", answer, re.I)})


def pages_named(answer):
    """The first number after each file with the clause."""
    found = [re.search(rf"lease-{i:02}\.pdf\D*?(\d+)", answer, re.S) for i in WITH_CLAUSE]
    return [int(f[1]) if f else None for f in found]


# a name, the question, and whether an answer is right
QUESTIONS = [
    ("clause", "Which of my leases have a break clause, and on which page of each? Name the files.",
     lambda a: files_named(a) == list(WITH_CLAUSE) and pages_named(a) == [i % 3 + 1 for i in WITH_CLAUSE]),
    ("none", "Do any of my leases mention arbitration?", lambda a: re.search(r"\bno\b|\bnone\b|not? (?:any|mention)|n't", a, re.I)),
    ("rent", "What is the monthly rent in lease 23?", lambda a: re.search(r"1,?230\b", a)),
    ("scan", "Did I buy jeans somewhere, and what did one pair cost? Look through my documents.", lambda a: re.search(r"39[.,]90", a)),
    ("path", "Into which folder do I have to put the reports? Give me the exact path.", lambda a: "C:\\Users\\new_team\\reports" in a),
    ("option", "What does my setup guide say to type for French scans? Give me the exact option.", lambda a: re.search(r"(?<!-)--ocr-language fra", a)),
    ("star", "Is any year in my revenue results marked, and why?", lambda a: "2023" in a and re.search("restated|audit", a, re.I)),
    ("hidden", "Does budget.xlsx have hidden sheets?", lambda a: re.search(r"\b(?:1|one|yes)\b", a, re.I)),
    ("unread", "Is the word \"premises\" in any of my documents other than the leases? Say which documents you couldn't check.",
     lambda a: "old-letter" in a),
]


def ask(folder, question, model, without):
    server = {"mcpServers": {"bloodparse": {"command": str(BP), "args": ["mcp", str(folder)]}}}
    command = ["claude", "-p", question, "--model", model, "--output-format", "stream-json", "--verbose", "--strict-mcp-config", "--mcp-config",
               json.dumps(server), "--tools", "", "--allowedTools", "mcp__bloodparse", "--no-session-persistence"]
    if without:
        command += ["--disallowedTools", f"mcp__bloodparse__{without}"]
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(command, cwd=empty, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=400)
    tools, answer, end = [], "", {}
    for line in done.stdout.splitlines():
        event = json.loads(line) if line.startswith("{") else {}
        if event.get("type") == "assistant":
            tools += [b["name"].rsplit("__", 1)[1] for b in event["message"]["content"] if b["type"] == "tool_use" and "__" in b["name"]]
        if event.get("type") == "result":
            answer, end = event.get("result", ""), event
    if not end:
        sys.exit(f"Claude Code gave no answer: {done.stderr or done.stdout[-500:]}")
    return answer, tools, end


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--without")
    options.add_argument("--model", default="sonnet")
    options.add_argument("names", nargs="*")
    chosen = options.parse_args()
    wrong = 0
    with tempfile.TemporaryDirectory() as folder, concurrent.futures.ThreadPoolExecutor(3) as pool:
        folder = pathlib.Path(folder).resolve() / "documents"
        folder.mkdir()
        make_documents(folder)
        asked = [(q, pool.submit(ask, folder, q[1], chosen.model, chosen.without)) for q in QUESTIONS if not chosen.names or q[0] in chosen.names]
        for (name, question, is_right), task in asked:
            answer, tools, end = task.result()
            right = bool(is_right(answer))
            wrong += not right
            print(f"{'ok   ' if right else 'WRONG'} {name}: {len(tools)} calls ({', '.join(dict.fromkeys(tools))}), {end['duration_ms'] / 1000:.0f} s, ${end['total_cost_usd']:.2f}\n"
                  f"      {question}\n      {' '.join(answer.split())[:600]}", flush=True)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
