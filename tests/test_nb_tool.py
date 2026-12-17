"""Smoke tests for nb_tool.py. Run: python -m unittest discover -s tests -v"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "ipynb-cell-editor" / "scripts" / "nb_tool.py"


def run(nb, *args, stdin=None, check=True):
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(nb), *args],
        input=stdin, capture_output=True, text=True, encoding="utf-8",
    )
    if check and proc.returncode != 0:
        raise AssertionError(f"exit {proc.returncode}\nstdout: {proc.stdout}\nstderr: {proc.stderr}")
    return proc


class NbToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.nb = Path(self.tmp.name) / "t.ipynb"
        run(self.nb, "init")

    def tearDown(self):
        self.tmp.cleanup()

    def cells(self):
        return json.loads(self.nb.read_text(encoding="utf-8"))["cells"]

    def test_init_is_valid_nbformat(self):
        nb = json.loads(self.nb.read_text(encoding="utf-8"))
        self.assertEqual((nb["nbformat"], nb["nbformat_minor"]), (4, 5))
        self.assertEqual(nb["cells"], [])

    def test_append_and_read(self):
        run(self.nb, "append", "--type", "code", "--stdin", stdin="x = 1\nprint(x)\n")
        run(self.nb, "append", "--type", "markdown", "--content", "# Title")
        self.assertEqual(len(self.cells()), 2)
        self.assertEqual(run(self.nb, "read", "--index", "0").stdout.strip(), "x = 1\nprint(x)")
        self.assertIn("# Title", run(self.nb, "read", "--type", "markdown").stdout)

    def test_cells_have_unique_ids(self):
        for i in range(20):
            run(self.nb, "append", "--content", f"a = {i}")
        ids = [c["id"] for c in self.cells()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_insert_edit_delete(self):
        run(self.nb, "append", "--content", "a")
        run(self.nb, "append", "--content", "c")
        run(self.nb, "insert", "--index", "1", "--type", "markdown", "--content", "b")
        self.assertEqual(["".join(c["source"]) for c in self.cells()], ["a", "b", "c"])
        run(self.nb, "edit", "--index", "2", "--content", "C")
        run(self.nb, "delete", "--index", "0")
        self.assertEqual(["".join(c["source"]) for c in self.cells()], ["b", "C"])

    def test_edit_type_change_keeps_fields_consistent(self):
        run(self.nb, "append", "--type", "code", "--content", "1+1")
        run(self.nb, "edit", "--index", "0", "--type", "markdown", "--content", "text")
        cell = self.cells()[0]
        self.assertEqual(cell["cell_type"], "markdown")
        self.assertNotIn("outputs", cell)
        self.assertNotIn("execution_count", cell)
        run(self.nb, "edit", "--index", "0", "--type", "code", "--content", "1+1")
        cell = self.cells()[0]
        self.assertEqual(cell["outputs"], [])
        self.assertIsNone(cell["execution_count"])

    def test_clear_outputs(self):
        run(self.nb, "append", "--content", "print(1)")
        nb = json.loads(self.nb.read_text(encoding="utf-8"))
        nb["cells"][0]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["1\n"]}]
        nb["cells"][0]["execution_count"] = 3
        self.nb.write_text(json.dumps(nb), encoding="utf-8")
        run(self.nb, "clear-outputs")
        self.assertEqual(self.cells()[0]["outputs"], [])
        self.assertIsNone(self.cells()[0]["execution_count"])

    def test_list_shows_output_counts(self):
        run(self.nb, "append", "--content", "print(1)")
        out = run(self.nb, "list").stdout
        self.assertIn("[0] code", out)
        self.assertIn("outputs=0", out)

    def test_unicode_roundtrip(self):
        run(self.nb, "append", "--type", "markdown", "--stdin", stdin="Grüße — 日本語 ✓")
        self.assertEqual(run(self.nb, "read", "--index", "0").stdout.strip(), "Grüße — 日本語 ✓")

    def test_out_of_range_errors(self):
        self.assertNotEqual(run(self.nb, "read", "--index", "5", check=False).returncode, 0)
        self.assertNotEqual(run(self.nb, "delete", "--index", "0", check=False).returncode, 0)

    def test_missing_file_errors(self):
        proc = run(Path(self.tmp.name) / "nope.ipynb", "list", check=False)
        self.assertNotEqual(proc.returncode, 0)


class BlankOrInvalidFileTests(unittest.TestCase):
    """Files that exist with an .ipynb name but are not (yet) valid notebooks."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.nb = Path(self.tmp.name) / "blank.ipynb"

    def tearDown(self):
        self.tmp.cleanup()

    def assertNoTraceback(self, proc):
        self.assertNotIn("Traceback", proc.stderr)

    def test_empty_file_list_and_read(self):
        self.nb.write_bytes(b"")
        proc = run(self.nb, "list")
        self.assertIn("(empty notebook)", proc.stdout)
        self.assertNoTraceback(proc)
        proc = run(self.nb, "read")
        self.assertNoTraceback(proc)
        # read-only commands must not modify the file
        self.assertEqual(self.nb.read_bytes(), b"")

    def test_whitespace_only_file(self):
        self.nb.write_text("  \n\n", encoding="utf-8")
        self.assertIn("(empty notebook)", run(self.nb, "list").stdout)

    def test_empty_file_append_initializes_valid_notebook(self):
        self.nb.write_bytes(b"")
        run(self.nb, "append", "--content", "x = 1")
        nb = json.loads(self.nb.read_text(encoding="utf-8"))
        self.assertEqual((nb["nbformat"], nb["nbformat_minor"]), (4, 5))
        self.assertEqual(len(nb["cells"]), 1)
        self.assertIn("kernelspec", nb["metadata"])

    def test_empty_file_insert_and_init(self):
        self.nb.write_bytes(b"")
        run(self.nb, "insert", "--index", "0", "--content", "a")
        self.assertEqual(len(json.loads(self.nb.read_text(encoding="utf-8"))["cells"]), 1)
        self.nb.write_bytes(b"")
        run(self.nb, "init")
        self.assertEqual(json.loads(self.nb.read_text(encoding="utf-8"))["cells"], [])

    def test_empty_file_index_commands_report_no_cells(self):
        self.nb.write_bytes(b"")
        for cmd in (("read", "--index", "0"), ("delete", "--index", "0"), ("edit", "--index", "0", "--content", "x")):
            proc = run(self.nb, *cmd, check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("no cells", proc.stderr)
            self.assertNoTraceback(proc)
        self.assertEqual(self.nb.read_bytes(), b"")

    def test_utf16_bom_blank_file(self):
        # What PowerShell's `echo "" > file.ipynb` produces.
        self.nb.write_bytes("\n".encode("utf-16"))
        self.assertIn("(empty notebook)", run(self.nb, "list").stdout)
        run(self.nb, "append", "--content", "x")
        self.assertEqual(len(json.loads(self.nb.read_text(encoding="utf-8"))["cells"]), 1)

    def test_utf8_bom_notebook(self):
        self.nb.write_bytes(b"\xef\xbb\xbf" + json.dumps({"cells": [], "nbformat": 4, "nbformat_minor": 5, "metadata": {}}).encode())
        self.assertIn("(empty notebook)", run(self.nb, "list").stdout)

    def test_minimal_json_object_gets_defaults_on_save(self):
        self.nb.write_text("{}", encoding="utf-8")
        run(self.nb, "append", "--content", "x")
        nb = json.loads(self.nb.read_text(encoding="utf-8"))
        self.assertEqual(nb["nbformat"], 4)
        self.assertIn("metadata", nb)
        self.assertEqual(len(nb["cells"]), 1)

    def test_invalid_json_errors_cleanly_and_is_not_overwritten(self):
        garbage = "this is not json"
        self.nb.write_text(garbage, encoding="utf-8")
        for cmd in (("list",), ("read",), ("append", "--content", "x")):
            proc = run(self.nb, *cmd, check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("not valid JSON", proc.stderr)
            self.assertNoTraceback(proc)
        self.assertEqual(self.nb.read_text(encoding="utf-8"), garbage)

    def test_wrong_json_shape_errors_cleanly(self):
        for payload in ("[]", "42", '{"cells": "nope"}'):
            self.nb.write_text(payload, encoding="utf-8")
            proc = run(self.nb, "list", check=False)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("not a notebook", proc.stderr)
            self.assertNoTraceback(proc)
            self.assertEqual(self.nb.read_text(encoding="utf-8"), payload)

    def test_binary_file_errors_cleanly(self):
        self.nb.write_bytes(b"\x80\x81\x82\xff\xfe\x00")
        proc = run(self.nb, "list", check=False)
        self.assertNotEqual(proc.returncode, 0)
        self.assertNoTraceback(proc)

    def test_directory_errors_cleanly(self):
        self.nb.mkdir()
        proc = run(self.nb, "list", check=False)
        self.assertNotEqual(proc.returncode, 0)
        self.assertNoTraceback(proc)


if __name__ == "__main__":
    unittest.main()
