#!/usr/bin/env python3
"""Tests check_pages.py and judge_pages.py: a fact must fail on each way of reading a page wrongly that it is for."""
import argparse
import contextlib
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

import check_pages
import judge_pages
from check_pages import KINDS, ROOT, Page, holds, read_facts

RIGHT = """# Welding rules

Glasses are needed for *all* work[<sup>1</sup>](#a). A mask is not.

The second paragraph.

| Thickness | Current (A) | Current (A) |
|---|---|---|
|  | Low | High |
| 3/8 inch | 150 | 275.5 |
| 1/2 inch | -20 | $1,300 |

**Exceptions**

Nothing else follows ........ 17
"""


def says(markdown, fact):
    kind, *parts = fact.split(" | ")
    return holds(Page(markdown), kind, parts)


class Facts(unittest.TestCase):
    def test_what_a_right_page_says(self):
        for fact in ("has | Glasses are needed for ALL work", "lacks | gloves", "once | The second paragraph.", "order | Glasses | mask | 1/2 inch | follows",
                     "same | Glasses | A mask is not.", "break | A mask is not. | The second paragraph.", "heading | Welding rules", "heading | Exceptions",
                     "notheading | Glasses", "row | ⅜ inch | 150 | 275.5", "row | 1/2... | $1,300", "header | Thickness | Current (A)", "header | Low | High",
                     "cell | High | 1/2 inch | $1,300", "cell | Current (A) | 3/8 inch | 150", "notintable | The second paragraph.", "has | follows 17"):
            self.assertTrue(says(RIGHT, fact), fact)

    def test_what_it_does_not_say(self):
        for fact in ("has | Glasses are needed for some work", "lacks | mask", "order | mask | Glasses", "same | Glasses | The second paragraph.",
                     "heading | The second paragraph.", "notheading | Welding rules", "row | 3/8 inch | 1/2 inch", "row | 275.5 | 150", "row | 1/2 inch | 20",
                     "row | 1/2 inch | 1,300", "header | 3/8 inch | 1300", "cell | Low | 1/2 inch | $1,300", "notintable | 1/2 inch", "notables"):
            self.assertFalse(says(RIGHT, fact), fact)

    def test_running_text_torn_into_a_table(self):
        torn = "| the | following federally managed | spe- |\n|---|---|---|\n| cies that are | native to | the Gulf |\n"
        self.assertFalse(says(torn, "notintable | federally managed species that"))
        self.assertFalse(says(torn, "notables"))
        self.assertTrue(says("the following federally managed species that are native", "notintable | federally managed species that"))

    def test_table_as_loose_text_and_twice(self):
        self.assertFalse(says("Code Type of service F Scheduled Cargo.", "row | F | Scheduled Cargo."))
        self.assertFalse(says(RIGHT + "\n" + RIGHT, "once | 3/8 inch"))

    def test_paragraphs_joined_or_cut(self):
        self.assertFalse(says("First ends. Second begins.", "break | First ends. | Second begins."))
        self.assertFalse(says("First ends.", "break | First ends. | Second begins."), "a lost paragraph is no break")
        self.assertFalse(says("One sen-\n\ntence.", "same | One | tence."))

    def test_torn_text_does_not_pass(self):
        cut = "# You were a partner with net earn-\n\nings from self-employment.\n\nA word.\n\nYou were paid."
        self.assertFalse(says(cut, "has | partner with net earnings"))
        self.assertFalse(says(cut, "break | ings from self-employment. | You were paid."), "another paragraph stands between")
        self.assertFalse(says(cut, "break | You were paid. | A word."), "the wrong order")
        two_columns = "| The unfinished | | NOES-223 |\n|---|---|---|\n| business is the demand | Adams | Mrvan |\n"
        self.assertFalse(says(two_columns, "notintable | The unfinished business is the demand"), "another column between")
        self.assertFalse(says("Something else.", "notintable | The unfinished business"), "lost text")
        self.assertFalse(says("", "notables"), "an empty page")

    def test_titles_and_column_names(self):
        swallowed = "# Scope. " + "This part applies to all vessels in the Gulf and to their owners. " * 2
        self.assertFalse(says(swallowed, "heading | Scope."))
        self.assertFalse(says(swallowed, "notheading | This part applies"))
        table = "| Name | Age |\n|---|---|\n| Ann | 5 |\n| Bo | 6 |\n| Cy | 7 |\n"
        self.assertTrue(says(table, "header | Name | Age"))
        self.assertFalse(says(table, "header | Bo | 6"))

    def test_signs_and_small_numbers(self):
        for degree in "°◦º˚":
            self.assertTrue(says(f"| 1 | 27{degree}58.0' |\n|---|---|\n", "row | 1 | 27°58.0′"))
        for right in ("1½", "1 1/2", "1<sup>1/2</sup>", "1 1⁄2"):
            self.assertTrue(says(right, "has | 1½"), right)
        for wrong in ("11/2", "11⁄2"):
            self.assertFalse(says(wrong, "has | 1½"), wrong)
        self.assertTrue(says("10<sup>2</sup>", "has | 10²"))
        self.assertFalse(says("102", "has | 10²"))

    def test_a_program_that_fails_is_no_worse_program(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            (folder / "facts.txt").write_text("== a.pdf\nhas | one\n== b.pdf\nhas | one\n")
            for name in ("a.pdf", "b.pdf", "good", "bad"):
                (folder / name).write_text("")

            def check(*answers):
                texts = dict(zip([(p, f) for p in ("good", "bad") for f in ("a.pdf", "b.pdf")], answers))
                with mock.patch.object(check_pages, "read", lambda program, file, options: texts[str(program), file.name]), \
                        mock.patch("sys.argv", ["check_pages.py", str(folder), "--bp", "good", "--against", "bad"]), \
                        contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as end:
                    check_pages.main()
                return end.exception.code
            self.assertFalse(check("one", "one", "one", "one"))
            self.assertIn("fails on every page", check("one", "one", None, None))
            self.assertIn("fails on every page", check(None, None, "one", "one"))
            self.assertIn("prints nothing", check("one", "one", "", "\n"))
            self.assertEqual(check("one", None, "one", "one"), True)
            with self.assertRaises(SystemExit):
                check_pages.read(folder / "missing", folder / "a.pdf", [])

    def test_merged_cells_count_wherever_they_stand(self):
        table = ("<table><tr><th rowspan=2>Name</th><th colspan=2>2024</th></tr><tr><th>Q1</th><th>Q2</th></tr>"
                 "<tr><td>Rent</td><td>5</td><td>6</td></tr></table>")
        self.assertTrue(says(table, "cell | 2024 | Rent | 6"))
        self.assertTrue(says(table, "header | Name | Q1 | Q2"))
        self.assertFalse(says(table, "cell | Q1 | Rent | 6"))

    def test_the_file_of_facts(self):
        facts = read_facts(ROOT / "pages")
        self.assertEqual({file.name for file, _, _ in facts}, {f.name for f in (ROOT / "pages").glob("*.pdf")})
        with tempfile.TemporaryDirectory() as folder:
            for wrong in ("== a.pdf\nhsa | text", "== a.pdf\nrow | alone", "has | no page before it", "== a.pdf\ncell | a | b"):
                (pathlib.Path(folder) / "facts.txt").write_text(wrong)
                with self.assertRaises(SystemExit):
                    read_facts(pathlib.Path(folder))
        self.assertTrue(all(kind in __import__("check_pages").__doc__ for kind in KINDS))


class Judging(unittest.TestCase):
    def test_signs(self):
        self.assertFalse(any(judge_pages.signs(RIGHT, RIGHT).values()))
        loose = RIGHT.replace("| 3/8 inch | 150 | 275.5 |\n| 1/2 inch | -20 | $1,300 |\n", "")
        self.assertEqual(judge_pages.signs(RIGHT, loose)["rows gone"], 2)
        self.assertGreater(judge_pages.signs(RIGHT, loose)["words gone"], 0)
        text = "Only the vessels that are in the Gulf may go to it."
        self.assertGreater(judge_pages.signs(text, "| Only the vessels that | are in the Gulf |\n|---|---|\n| may go | to it. |")["text in a table"], 5)
        self.assertGreater(judge_pages.signs("one two three four five six", "four five six one two three")["order"], 0)
        self.assertEqual(judge_pages.signs("# A title", "A title")["titles"], 1)

    def judged(self, folder, set_name, verdict):
        """The verdicts of a set with one page, after a judge gave this one."""
        pages = pathlib.Path(folder) / set_name
        pages.mkdir()
        out = pathlib.Path(folder) / "out"
        out.mkdir()
        (out / "key.json").write_text(json.dumps({"001": {"name": "a", "set": str(pages), "outputs": {"new": "12"}, "sides": ["new"]}}))
        (out / "verdicts.tsv").write_text(judge_pages.RULES + f"number\ta\tb\twhy\n001\t{verdict}\t-\ta table is torn\n")
        with contextlib.redirect_stdout(io.StringIO()):
            judge_pages.add(argparse.Namespace(out=out))
        return (pages / "judged.jsonl").read_text()

    def test_verdicts_are_kept_for_the_output(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(json.loads(self.judged(folder, "open", "serious")), {"name": "a", "output": "12", "verdict": "serious", "why": "a table is torn"})

    def test_pages_set_aside_keep_their_reasons_to_themselves(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotIn("torn", self.judged(folder, "held", "small"))

    def test_a_set_judged_for_two_programs(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            (folder / "open").mkdir()
            (folder / "open/pages.tsv").write_text("name\tfile\tpage\tkind\na\ta.pdf\t1\tweb\nb\tb.pdf\t1\tweb\n")
            texts = {"old": ["before", "same"], "new": ["after", "same"]}
            with mock.patch.object(judge_pages, "outputs", lambda folder, pages, program: texts[program]), \
                    mock.patch.object(judge_pages, "picture"), contextlib.redirect_stdout(io.StringIO()) as said:
                case = argparse.Namespace(folder=folder / "open", bp="new", against="old", out=folder / "out", seed=1)
                judge_pages.judge_set(case)
                keys = json.loads((folder / "out/key.json").read_text())
                verdict = {"old": "right", "new": "small"}
                lines = [f"{n}\t" + "\t".join([verdict[s] for s in k["sides"]] if k["name"] == "a" else ["right", "-"]) + "\twhy" for n, k in keys.items()]
                (folder / "out/verdicts.tsv").write_text("\n".join(lines))
                judge_pages.add(argparse.Namespace(out=folder / "out"))
                judge_pages.score(argparse.Namespace(folder=folder / "open", programs=["old", "new"]))
                case.out = folder / "again"
                judge_pages.judge_set(case)
            self.assertIn("the second reads 0 pages better and 1 worse\n  a: right to small", said.getvalue())
            self.assertIn("0 pages to judge", said.getvalue())

    def test_unknown_verdicts_are_refused(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(SystemExit):
            self.judged(folder, "open", "")

    def test_a_verdict_left_out_is_refused(self):
        with tempfile.TemporaryDirectory() as out:
            out = pathlib.Path(out)
            case = {"file": "a.pdf", "page": 1, "why": "random", "outputs": {"old": "1", "new": "2"}, "sides": ["old", "new"]}
            (out / "key.json").write_text(json.dumps({"001": case, "002": case}))
            for lines in ("001\tright\tright\t\n", "001\tright\tright\t\n" * 2, "001\tright\tright\t\n003\tright\tright\t\n"):
                (out / "verdicts.tsv").write_text(lines)
                with self.assertRaises(SystemExit):
                    judge_pages.add(argparse.Namespace(out=out))

    def test_a_set_needs_the_names_of_its_columns(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            for text in ("", "a\ta.pdf\t1\tweb\n", "name\tfile\tpage\tkind\na\ta.pdf\t1\n"):
                (folder / "pages.tsv").write_text(text)
                with self.assertRaises(SystemExit):
                    judge_pages.read_set(folder)

    def test_a_program_that_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            for name in ("held", "open"):
                (folder / name).mkdir()
                (folder / name / "pages.tsv").write_text("name\tfile\tpage\tkind\nfirst\ta.pdf\t1\tweb\npage-b\tb.pdf\t1\tweb\n")
            texts = {("old", "a.pdf"): "one", ("old", "b.pdf"): "two", ("new", "a.pdf"): "one", ("half", "a.pdf"): "one",
                     ("empty", "a.pdf"): "", ("empty", "b.pdf"): "\n"}
            with mock.patch.object(judge_pages, "run", lambda program, file, *options: texts.get((program, file.name))), mock.patch.object(judge_pages, "picture"):
                for name in ("held", "open"):
                    with contextlib.redirect_stdout(io.StringIO()) as said:
                        self.assertTrue(judge_pages.score(argparse.Namespace(folder=folder / name, programs=["old", "half"])))
                        self.assertTrue(judge_pages.judge_set(argparse.Namespace(folder=folder / name, bp="half", against=None, out=folder / name / "out", seed=1)))
                    self.assertIn("can't read 1 pages", said.getvalue())
                    self.assertEqual("page-b" in said.getvalue(), name == "open")
                    self.assertEqual(len(json.loads((folder / name / "out/key.json").read_text())), 1, "an empty output isn't to be judged")
                    for silent in ("broken", "empty"):
                        with self.assertRaises(SystemExit):
                            judge_pages.score(argparse.Namespace(folder=folder / name, programs=["old", silent]))
                files = [folder / "a.pdf", folder / "b.pdf"]
                change = lambda old, new, out: judge_pages.changed(argparse.Namespace(old=old, new=new, out=folder / out, files=files, ocr=False, pick=4, seed=1))
                with mock.patch.object(judge_pages.concurrent.futures, "ProcessPoolExecutor", judge_pages.concurrent.futures.ThreadPoolExecutor), \
                        contextlib.redirect_stdout(io.StringIO()) as said:
                    self.assertTrue(change("old", "half", "1"))
                    self.assertIn("b.pdf: FAIL the new program can't read it", said.getvalue())
                    self.assertFalse(change("half", "old", "2"))
                    for pair in (("old", "broken"), ("broken", "old"), ("empty", "old")):
                        with self.assertRaises(SystemExit):
                            change(*pair, "3")


if __name__ == "__main__":
    unittest.main()
