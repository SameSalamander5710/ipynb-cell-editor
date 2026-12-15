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


if __name__ == "__main__":
    unittest.main()
