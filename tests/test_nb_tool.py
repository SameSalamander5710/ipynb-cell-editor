"""Smoke tests for nb_tool.py. Run: python -m unittest discover -s tests -v"""

import importlib.util
import json
import re
import shutil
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


EXAMPLE_NB = Path(__file__).resolve().parents[1] / "examples" / "sales-analysis.ipynb"
BASE64_MARKER = "iVBORw0KGgo"  # start of every base64-encoded PNG


def code_cell(outputs, execution_count=1, source="x"):
    return {
        "cell_type": "code", "id": "c1", "metadata": {}, "source": [source],
        "execution_count": execution_count, "outputs": outputs,
    }


class ReadOutputsTests(unittest.TestCase):
    """`read-outputs` prints stored outputs as text and never leaks images or HTML."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.nb = Path(self.tmp.name) / "o.ipynb"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, *cells):
        nb = {"cells": list(cells), "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
        self.nb.write_text(json.dumps(nb), encoding="utf-8")

    def read(self, *args, **kw):
        return run(self.nb, "read-outputs", *args, **kw)

    def test_stream_as_list_and_string_with_stderr_label(self):
        self.write(code_cell([
            {"output_type": "stream", "name": "stdout", "text": ["hello\n", "world\n"]},
            {"output_type": "stream", "name": "stderr", "text": "careful\n"},
        ]))
        out = self.read("--index", "0").stdout
        self.assertIn("--- stream (stdout) ---\nhello\nworld", out)
        self.assertIn("--- stream (stderr) ---\ncareful", out)

    def test_consecutive_streams_are_merged(self):
        self.write(code_cell([
            {"output_type": "stream", "name": "stdout", "text": "a\n"},
            {"output_type": "stream", "name": "stdout", "text": "b\n"},
        ]))
        out = self.read("--index", "0").stdout
        self.assertEqual(out.count("--- stream"), 1)
        self.assertIn("a\nb", out)

    def test_error_shows_name_value_and_strips_ansi(self):
        tb = [
            "\x1b[0;31m---------------------------------------------------------------------------\x1b[0m",
            "\x1b[0;31mZeroDivisionError\x1b[0m                         Traceback (most recent call last)",
            "Cell \x1b[0;32mIn[1], line 1\x1b[0m\n\x1b[0;31mZeroDivisionError\x1b[0m: division by zero",
        ]
        self.write(code_cell([
            {"output_type": "error", "ename": "ZeroDivisionError", "evalue": "division by zero", "traceback": tb},
        ]))
        out = self.read("--index", "0").stdout
        self.assertIn("--- error: ZeroDivisionError: division by zero ---", out)
        self.assertIn("Traceback (most recent call last)", out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("[0;31m", out)

    def test_execute_result_text_plain_and_html_omitted(self):
        self.write(code_cell([{
            "output_type": "execute_result", "execution_count": 7, "metadata": {},
            "data": {"text/html": "<table><tr><td>SECRET_MARKUP</td></tr></table>", "text/plain": ["   a  b\n", "0  1  2"]},
        }], execution_count=7))
        out = self.read("--index", "0").stdout
        self.assertIn("--- execute_result (Out[7]) ---", out)
        self.assertIn("   a  b\n0  1  2", out)
        self.assertIn("[Omitted text/html output", out)
        self.assertIn("use text/plain", out)
        self.assertNotIn("SECRET_MARKUP", out)

    def test_images_and_unknown_mime_types_are_omitted(self):
        blob = BASE64_MARKER + "A" * 5000
        self.write(code_cell([{
            "output_type": "display_data", "metadata": {},
            "data": {
                "image/png": blob, "image/jpeg": "/9j/" + "B" * 100, "image/svg+xml": "<svg>SVG_BODY</svg>",
                "application/vnd.plotly.v1+json": {"data": [{"x": [1, 2, 3], "name": "PLOTLY_BODY"}]},
                "text/plain": "<Figure size 640x480>",
            },
        }]))
        out = self.read("--index", "0").stdout
        self.assertIn("<Figure size 640x480>", out)
        for mime in ("image/png", "image/jpeg", "image/svg+xml", "application/vnd.plotly.v1+json"):
            self.assertIn(f"[Omitted {mime} output", out)
        for leaked in (BASE64_MARKER, "SVG_BODY", "PLOTLY_BODY"):
            self.assertNotIn(leaked, out)
        self.assertIn("5 KB", out)  # size hint so the caller knows a big plot exists

    def test_html_only_output_says_no_text_plain(self):
        self.write(code_cell([{
            "output_type": "display_data", "metadata": {}, "data": {"text/html": "<b>hi</b>"},
        }]))
        out = self.read("--index", "0").stdout
        self.assertIn("no text/plain available", out)
        self.assertNotIn("<b>", out)

    def test_truncation_keeps_head_and_tail(self):
        text = "HEAD" + "x" * 5000 + "TAIL"
        self.write(code_cell([{"output_type": "stream", "name": "stdout", "text": text}]))
        out = self.read("--index", "0", "--max-chars", "100").stdout
        self.assertIn("HEAD", out)
        self.assertIn("TAIL", out)
        self.assertIn("[... 4908 characters truncated ...]", out)
        self.assertLess(len(out), 400)

    def test_truncation_cuts_between_lines_not_through_them(self):
        lines = [f"step {i:04d}: value={i * 3}" for i in range(400)]
        self.write(code_cell([{"output_type": "stream", "name": "stdout", "text": "\n".join(lines) + "\n"}]))
        out = self.read("--index", "0", "--max-chars", "300").stdout
        body = out.split(" ---\n", 1)[1].splitlines()
        marker = [l for l in body if "characters truncated" in l]
        self.assertEqual(len(marker), 1)
        for line in body:
            self.assertTrue(line in lines or line == marker[0], line)  # no half-lines
        self.assertEqual(body[0], lines[0])
        self.assertEqual(body[-1], lines[-1])
        self.assertLessEqual(len("\n".join(body)) - len(marker[0]), 300)

    def test_default_limit_is_2000_and_zero_means_unlimited(self):
        text = "y" * 5000
        self.write(code_cell([{"output_type": "stream", "name": "stdout", "text": text}]))
        default = self.read("--index", "0").stdout
        self.assertIn("[... 3000 characters truncated ...]", default)
        unlimited = self.read("--index", "0", "--max-chars", "0").stdout
        self.assertIn(text, unlimited)
        self.assertNotIn("truncated", unlimited)

    def test_error_traceback_truncation_keeps_final_line(self):
        tb = ["frame\n" * 2000 + "ValueError: the real problem"]
        self.write(code_cell([{"output_type": "error", "ename": "ValueError", "evalue": "the real problem", "traceback": tb}]))
        out = self.read("--index", "0", "--max-chars", "200").stdout
        self.assertIn("ValueError: the real problem", out.splitlines()[-1])

    def test_negative_max_chars_is_an_error(self):
        self.write(code_cell([]))
        proc = self.read("--max-chars", "-5", check=False)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--max-chars", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_progress_bar_carriage_returns_collapse(self):
        bar = "".join(f"\r {i:3d}%|{'#' * (i // 10)}" for i in range(0, 101, 5)) + "\n"
        self.write(code_cell([{"output_type": "stream", "name": "stderr", "text": bar + "done\r\n"}]))
        out = self.read("--index", "0").stdout
        self.assertIn("100%|##########", out)
        self.assertNotIn("\r", out)
        self.assertNotIn("  5%", out)
        self.assertIn("done", out)

    def test_all_cells_mode_skips_markdown_and_empty_cells(self):
        md = {"cell_type": "markdown", "id": "m", "metadata": {}, "source": ["# t"]}
        self.write(
            md,
            code_cell([], execution_count=None),
            code_cell([{"output_type": "stream", "name": "stdout", "text": "one\n"}], execution_count=2),
            code_cell([{"output_type": "stream", "name": "stdout", "text": "two\n"}], execution_count=3),
        )
        out = self.read().stdout
        self.assertIn("=== Cell [2]", out)
        self.assertIn("=== Cell [3]", out)
        self.assertNotIn("=== Cell [0]", out)
        self.assertNotIn("=== Cell [1]", out)
        self.assertIn("one", out)
        self.assertIn("two", out)

    def test_all_cells_mode_with_no_outputs(self):
        self.write(code_cell([], execution_count=None))
        self.assertIn("no stored outputs in any code cell", self.read().stdout)

    def test_single_cell_without_outputs_explains_why(self):
        self.write(code_cell([], execution_count=None), code_cell([], execution_count=4))
        self.assertIn("has not been run", self.read("--index", "0").stdout)
        out = self.read("--index", "1").stdout
        self.assertIn("(no stored outputs)", out)
        self.assertNotIn("has not been run", out)

    def test_markdown_cell_index_is_not_an_error(self):
        self.write({"cell_type": "markdown", "id": "m", "metadata": {}, "source": ["# t"]})
        proc = self.read("--index", "0")
        self.assertIn("markdown cell", proc.stdout)

    def test_out_of_range_and_empty_notebook(self):
        self.write(code_cell([]))
        self.assertNotEqual(self.read("--index", "3", check=False).returncode, 0)
        self.nb.write_bytes(b"")
        proc = self.read()
        self.assertIn("no stored outputs", proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)
        proc = self.read("--index", "0", check=False)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("no cells", proc.stderr)

    def test_malformed_outputs_do_not_crash(self):
        self.write(code_cell([
            "not a dict",
            {"output_type": "display_data"},                      # no data key
            {"output_type": "execute_result", "data": None},      # data is null
            {"output_type": "error"},                             # no fields at all
            {"output_type": "something_new", "data": {"x": 1}},   # future output type
            {"output_type": "stream"},                            # no text
        ]))
        proc = self.read("--index", "0")
        self.assertNotIn("Traceback", proc.stderr)
        self.assertIn("unrecognized type", proc.stdout)


    def _trace_notebook(self, blocks):
        tb = "\n\n".join(blocks)
        self.write(code_cell([{"output_type": "error", "ename": "TypeError", "evalue": "bad operand", "traceback": [tb]}]))

    def test_traceback_keeps_notebook_frame_buried_in_library_frames(self):
        lib = lambda n: f"File /site-packages/lib/mod{n}.py:{n}, in func{n}()\n" + "".join(f"   {n}{k} code line {k}\n" for k in range(12))
        blocks = [lib(n) for n in range(30)] + ["Cell In[5], line 2\n----> 2 result = my_function(data)\n"] + [lib(n) for n in range(30, 60)] + ["TypeError: bad operand"]
        self._trace_notebook(blocks)
        for limit in ("3000", "1000", "400"):
            with self.subTest(max_chars=limit):
                out = self.read("--index", "0", "--max-chars", limit).stdout
                self.assertIn("Cell In[5], line 2", out)
                self.assertIn("result = my_function(data)", out)  # the user's own line
                self.assertTrue(out.rstrip().endswith("TypeError: bad operand"))
                self.assertIn("library traceback block(s) omitted", out)
        # No limit: nothing is dropped.
        full = self.read("--index", "0", "--max-chars", "0").stdout
        self.assertNotIn("omitted", full)
        self.assertIn("mod0.py", full)
        self.assertIn("mod59.py", full)

    def test_traceback_drops_only_as_much_as_needed(self):
        lib = lambda n: f"File /site-packages/lib/mod{n}.py:{n}, in func{n}()\n" + "x" * 200
        blocks = [lib(n) for n in range(10)] + ["Cell In[2], line 1\n----> 1 boom()"] + [lib(n) for n in range(10, 12)] + ["ValueError: x"]
        self._trace_notebook(blocks)
        out = self.read("--index", "0", "--max-chars", "2000").stdout
        self.assertIn("mod11.py", out)  # the library frames nearest the error are kept while they fit
        self.assertNotIn("mod0.py", out)  # the outermost are dropped first
        self.assertIn("boom()", out)

    def test_notebook_frame_formats_from_other_ipython_versions_are_protected(self):
        for marker in ("Cell In [7], line 1", "Input In [7], in <cell line: 1>()", "<ipython-input-7-abc123> in <module>",
                       "/tmp/ipykernel_4242/1234567890.py in <module>"):
            with self.subTest(marker=marker):
                pad = ["File /site-packages/x.py, in f()\n" + "y" * 300 for _ in range(20)]
                self._trace_notebook(pad + [marker + "\n----> 1 mine()"] + pad + ["KeyError: 'k'"])
                out = self.read("--index", "0", "--max-chars", "600").stdout
                self.assertIn("mine()", out)
                self.assertTrue(out.rstrip().endswith("KeyError: 'k'"))

    def test_traceback_without_notebook_frames_falls_back_to_head_and_tail(self):
        blocks = [f"File /site-packages/x.py:{n}, in f()\n" + "z" * 150 for n in range(40)] + ["OSError: disk"]
        self._trace_notebook(blocks)
        out = self.read("--index", "0", "--max-chars", "500").stdout
        self.assertIn("characters truncated", out)
        self.assertTrue(out.rstrip().endswith("OSError: disk"))

    def test_does_not_modify_the_notebook(self):
        self.write(code_cell([{"output_type": "stream", "name": "stdout", "text": "hi\n"}]))
        before = self.nb.read_bytes()
        self.read()
        self.read("--index", "0")
        self.assertEqual(self.nb.read_bytes(), before)

    def test_example_notebook_is_small_and_has_no_base64(self):
        full = run(EXAMPLE_NB, "read-outputs").stdout
        self.assertLess(len(full), 3500)  # the notebook itself is about 2 MB
        self.assertNotIn(BASE64_MARKER, full)
        self.assertNotIn("<table", full)
        self.assertIn("<Figure size", full)
        self.assertIn("<300 rows>", full)
        self.assertIn("KeyError: 'unit'", full)


FIXTURES = Path(__file__).resolve().parent / "fixtures"
FAILING_RUN = FIXTURES / "failing-run.ipynb"
BUILD_SCRIPT = FIXTURES / "build_failing_notebook.py"

# Cell index -> (exception name, final line of the printed error).
# These come from deliberately broken cells in build_failing_notebook.py:
#   3 is the root cause (typo'd key), 4 is a NameError that cascades from it.
EXPECTED_ERRORS = {
    3: ("KeyError", "KeyError: 'revenue'"),
    4: ("NameError", "NameError: name 'total' is not defined"),
    5: ("SyntaxError", "SyntaxError: '[' was never closed"),
    6: ("ModuleNotFoundError", "ModuleNotFoundError: No module named 'definitely_not_installed_pkg'"),
    7: ("ValueError", "third line"),  # message spans three lines
    10: ("RuntimeError", "RuntimeError: training diverged"),  # after 600 printed lines
    11: ("KeyError", "KeyError: 'missing'"),  # 30 frames deep
}
CLEAN_CODE_CELLS = [1, 2, 8, 9, 12]  # cell 2 writes a warning to stderr but does not fail


def list_errors(list_stdout):
    """Parse `list` output into {index: exception name} for cells flagged ERROR=."""
    found = {}
    for m in re.finditer(r"^\[(\d+)\] .*?\bERROR=(\w+)", list_stdout, re.M):
        found[int(m.group(1))] = m.group(2)
    return found


class ErrorRecognitionTests:
    """Shared checks. Subclasses set self.nb to a notebook produced by a REAL kernel run."""

    nb = None

    def ro(self, *args, check=True):
        return run(self.nb, "read-outputs", *args, check=check)

    def test_list_flags_exactly_the_failing_cells(self):
        out = run(self.nb, "list").stdout
        self.assertEqual(list_errors(out), {i: name for i, (name, _) in EXPECTED_ERRORS.items()})
        for i in CLEAN_CODE_CELLS + [0]:
            line = next(l for l in out.splitlines() if l.startswith(f"[{i}] "))
            self.assertNotIn("ERROR", line)
        self.assertIn(f"! {len(EXPECTED_ERRORS)} cell(s) have a stored error: {sorted(EXPECTED_ERRORS)}", out)
        self.assertIn("read-outputs --errors-only", out)

    def test_errors_only_returns_exactly_the_failing_cells(self):
        out = self.ro("--errors-only").stdout
        headers = re.findall(r"^=== Cell \[(\d+)\]", out, re.M)
        self.assertEqual([int(h) for h in headers], sorted(EXPECTED_ERRORS))
        self.assertEqual(out.count("--- error:"), len(EXPECTED_ERRORS))
        # nothing but errors: no prints, no results, no placeholders, no terminal noise
        for noise in ("--- stream", "--- display_data", "--- execute_result", "epoch 0: loss", "progress", "still alive",
                      "Omitted", "\x1b", "\r", "[0;3", "[39m"):
            self.assertNotIn(noise, out)

    def test_each_error_is_recognizable_with_its_final_line(self):
        for index, (ename, last_line) in EXPECTED_ERRORS.items():
            for limit in ("2000", "300"):  # default, and tight enough to force truncation on the deep stack
                with self.subTest(cell=index, max_chars=limit):
                    out = self.ro("--index", str(index), "--errors-only", "--max-chars", limit).stdout
                    lines = out.rstrip("\n").splitlines()
                    self.assertTrue(lines[0].startswith(f"=== Cell [{index}] "))
                    self.assertTrue(lines[1].startswith(f"--- error: {ename}"), lines[1])
                    self.assertTrue(lines[1].endswith(" ---"), lines[1])  # header is always ONE line
                    self.assertEqual(lines[-1], last_line)

    def test_multiline_message_keeps_a_one_line_header(self):
        out = self.ro("--index", "7", "--errors-only").stdout
        self.assertIn("--- error: ValueError: first line of the problem (+2 more lines) ---", out)
        self.assertIn("second line with detail", out)  # full message is still in the body

    def test_flood_then_crash(self):
        everything = self.ro("--index", "10").stdout
        self.assertIn("epoch 0:", everything)
        self.assertIn("characters truncated", everything)  # 600 printed lines were cut
        self.assertTrue(everything.rstrip().endswith("RuntimeError: training diverged"))
        only = self.ro("--index", "10", "--errors-only").stdout
        self.assertNotIn("epoch 0: loss", only)  # the printed lines are gone (the cell's source echoed in the traceback is fine)
        self.assertLess(len(only), len(everything) // 2)

    def test_traceback_truncation_favours_the_tail(self):
        out = self.ro("--index", "11", "--errors-only", "--max-chars", "800").stdout
        before, marker, after = out.partition("characters truncated")
        self.assertTrue(marker)
        self.assertGreater(len(after), 2 * len(before.split("--- error:")[1]))
        self.assertTrue(out.rstrip().endswith("KeyError: 'missing'"))

    def test_cascade_is_visible_in_order(self):
        out = self.ro("--errors-only").stdout
        root, cascade = out.index("=== Cell [3]"), out.index("=== Cell [4]")
        self.assertLess(root, cascade)
        self.assertIn("name 'total' is not defined", out[cascade:])  # the NameError names what cell 3 failed to define

    def test_clean_cells_report_no_error_even_with_stderr_warning(self):
        for i in CLEAN_CODE_CELLS:
            out = self.ro("--index", str(i), "--errors-only").stdout
            self.assertEqual(out.strip(), f"Cell [{i}] has no stored error.")
        self.assertIn("UserWarning: legacy column names in use", self.ro("--index", "2").stdout)  # still visible without the flag

    def test_markdown_cell_with_errors_only(self):
        self.assertIn("markdown cell", self.ro("--index", "0", "--errors-only").stdout)

    def test_plain_read_outputs_on_a_real_run_has_no_rich_payload(self):
        out = self.ro().stdout
        self.assertNotIn(BASE64_MARKER, out)
        self.assertNotIn("<table", out)
        self.assertNotIn("\x1b", out)
        self.assertNotIn("\r", out)
        self.assertIn("[Omitted image/png output", out)
        self.assertIn("[Omitted text/html output", out)
        self.assertIn("progress 100%", out)  # tqdm-style redraws collapsed to the final state
        self.assertNotIn("progress  20%", out)
        self.assertIn("still alive", out)  # the cell after the failures ran, and is visible


class RealRunErrorTests(ErrorRecognitionTests, unittest.TestCase):
    """The committed notebook, executed once by a real kernel (no jupyter needed to run these)."""

    nb = FAILING_RUN

    def test_fixture_really_came_from_a_kernel(self):
        nb = json.loads(FAILING_RUN.read_text(encoding="utf-8"))
        errs = [o for c in nb["cells"] for o in c.get("outputs", []) if o["output_type"] == "error"]
        self.assertEqual(len(errs), len(EXPECTED_ERRORS))
        self.assertTrue(any("\x1b[" in "".join(e["traceback"]) for e in errs))  # genuine ANSI tracebacks

    def test_no_errors_notebook_has_no_markers_and_says_so(self):
        # The example notebook without its failing last cell: lots of outputs, none of them errors.
        with tempfile.TemporaryDirectory() as tmp:
            nb = Path(tmp) / "no-errors.ipynb"
            shutil.copy(EXAMPLE_NB, nb)
            run(nb, "delete", "--index", "12")
            out = run(nb, "list").stdout
            self.assertNotIn("ERROR", out)
            self.assertNotIn("!", out)
            self.assertIn("outputs=1", out)  # it does have outputs, just no errors
            self.assertIn("(no stored errors in any code cell)", run(nb, "read-outputs", "--errors-only").stdout)
            self.assertIn("has no stored error", run(nb, "read-outputs", "--index", "3", "--errors-only").stdout)

    def test_error_marker_is_stale_after_edit_until_outputs_are_cleared(self):
        with tempfile.TemporaryDirectory() as tmp:
            nb = Path(tmp) / "copy.ipynb"
            shutil.copy(FAILING_RUN, nb)
            run(nb, "edit", "--index", "3", "--content", "total = 200\nprint(total)")  # the "fix"
            self.assertIn(3, list_errors(run(nb, "list").stdout))  # old output is still stored
            run(nb, "clear-outputs")
            out = run(nb, "list").stdout
            self.assertEqual(list_errors(out), {})
            self.assertNotIn("!", out)


    # --- the example notebook: one real pandas KeyError captured from a kernel run -----------------

    def test_example_notebook_flags_its_failing_cell(self):
        out = run(EXAMPLE_NB, "list").stdout
        self.assertEqual(list_errors(out), {12: "KeyError"})
        self.assertIn("! 1 cell(s) have a stored error: [12]", out)
        self.assertEqual(out.count("ERROR"), 1)  # none of the 8 cells with plots/tables is flagged

    def test_example_notebook_errors_only_is_just_the_failure(self):
        out = run(EXAMPLE_NB, "read-outputs", "--errors-only").stdout
        self.assertEqual(re.findall(r"^=== Cell \[(\d+)\]", out, re.M), ["12"])
        self.assertIn("--- error: KeyError: 'unit' ---", out)
        self.assertIn("Cell In[9], line 1", out)  # the user's own frame
        self.assertIn("df['revenue'] / df['unit']", out)  # the line that failed
        self.assertTrue(out.rstrip().endswith("KeyError: 'unit'"))
        for noise in ("<Figure", "<300 rows>", "Omitted", "\x1b"):
            self.assertNotIn(noise, out)

    def test_example_notebook_user_frame_survives_every_budget(self):
        # The pandas traceback is about 2.4k characters with the user's frame in the middle.
        for limit in ("0", "2000", "1000", "600", "300"):
            with self.subTest(max_chars=limit):
                out = run(EXAMPLE_NB, "read-outputs", "--index", "12", "--max-chars", limit).stdout
                self.assertIn("Cell In[9], line 1", out)
                self.assertIn("df['revenue'] / df['unit']", out)
                self.assertTrue(out.rstrip().endswith("KeyError: 'unit'"))
        self.assertNotIn("omitted", run(EXAMPLE_NB, "read-outputs", "--index", "12", "--max-chars", "0").stdout)
        self.assertIn("library traceback block(s) omitted", run(EXAMPLE_NB, "read-outputs", "--index", "12", "--max-chars", "1000").stdout)

    def test_example_notebook_error_is_a_real_kernel_traceback(self):
        nb = json.loads(EXAMPLE_NB.read_text(encoding="utf-8"))
        err = nb["cells"][12]["outputs"][0]
        self.assertEqual((err["output_type"], err["ename"], err["evalue"]), ("error", "KeyError", "'unit'"))
        self.assertIn("\x1b[", "".join(err["traceback"]))  # genuine ANSI colouring
        self.assertIn("site-packages/pandas/", "".join(err["traceback"]))  # genuine library frames
        self.assertEqual(nb["cells"][12]["execution_count"], 9)

    def test_errors_only_does_not_modify_the_notebook(self):
        before = FAILING_RUN.read_bytes()
        self.ro("--errors-only")
        self.assertEqual(FAILING_RUN.read_bytes(), before)


def _jupyter_available():
    return all(importlib.util.find_spec(m) for m in ("nbconvert", "ipykernel", "jupyter_core"))


@unittest.skipUnless(_jupyter_available(), "needs nbconvert and ipykernel (pip install nbconvert ipykernel)")
class LiveKernelErrorTests(ErrorRecognitionTests, unittest.TestCase):
    """Break a notebook on purpose, execute it for real, and check the tool reads the result.

    Same checks as above, but against a fresh run, so a change in how the installed
    IPython formats tracebacks is caught too. Skipped when jupyter is not installed.
    """

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.nb = Path(cls.tmp.name) / "live.ipynb"
        subprocess.run([sys.executable, str(BUILD_SCRIPT), str(cls.nb)], check=True, capture_output=True, timeout=300)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
