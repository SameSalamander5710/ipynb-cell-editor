#!/usr/bin/env python3
"""Build and execute a deliberately broken notebook, using nb_tool.py to author it.

Usage:  python tests/fixtures/build_failing_notebook.py OUT.ipynb

Needs jupyter (nbconvert + ipykernel); nb_tool.py itself does not. Execution
uses --allow-errors, so the kernel keeps going after a failure and the file
ends up with real tracebacks in it, exactly as a user's notebook would.

tests/fixtures/failing-run.ipynb is a committed copy of the result, so the
normal test run does not need jupyter. Regenerate it with this script.
"""

import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "skills" / "ipynb-cell-editor" / "scripts" / "nb_tool.py"

# (cell type, source). The comment on each code cell says what it should produce.
CELLS = [
    ("markdown", "# Revenue report\nDeliberately broken: used to test error handling in nb_tool.py."),
    # [1] ok, stdout
    ("code", "rows = [{'region': 'north', 'revenue': 120}, {'region': 'south', 'reveneu': 80}]\nprint('loaded', len(rows), 'rows')"),
    # [2] ok, stderr warning
    ("code", "import warnings\nwarnings.warn('legacy column names in use')\nprint('checked columns')"),
    # [3] ROOT CAUSE: KeyError (typo in the data above), so `total` is never defined
    ("code", "total = sum(r['revenue'] for r in rows)\nprint(total)"),
    # [4] CASCADE: NameError because [3] failed
    ("code", "average = total / len(rows)\nprint(average)"),
    # [5] SyntaxError
    ("code", "values = [1, 2, 3\nprint(values)"),
    # [6] ModuleNotFoundError
    ("code", "import definitely_not_installed_pkg"),
    # [7] multi-line error message
    ("code", "raise ValueError('first line of the problem\\nsecond line with detail\\nthird line')"),
    # [8] ok, progress bar drawn with carriage returns
    ("code", "import sys, time\nfor i in range(0, 101, 20):\n    sys.stdout.write(f'\\rprogress {i:3d}%')\n    sys.stdout.flush()\nprint()\nprint('progress done')"),
    # [9] ok, rich outputs only (PNG + HTML) next to their text/plain form
    ("code", "import struct, zlib\nfrom IPython.display import Image, HTML, display\ndef png(w, h):\n    raw = b''.join(b'\\x00' + bytes((x * 7 + y) % 256 for x in range(w * 3)) for y in range(h))\n    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))\n    return b'\\x89PNG\\r\\n\\x1a\\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')\ndisplay(Image(data=png(200, 200)))\ndisplay(HTML('<table>' + ''.join(f'<tr><td>{i}</td><td>row</td></tr>' for i in range(200)) + '</table>'))"),
    # [10] 600 lines on stdout, THEN a crash: the error must survive truncation
    ("code", "for i in range(600):\n    print(f'epoch {i}: loss={1 / (i + 1):.5f}')\nraise RuntimeError('training diverged')"),
    # [11] long traceback: 30 nested calls
    ("code", "def descend(n):\n    if n == 0:\n        return {}['missing']\n    return descend(n - 1)\ndescend(30)"),
    # [12] ok, runs fine AFTER the failures (allow-errors keeps going)
    ("code", "print('still alive')\n2 + 2"),
]


def main() -> None:
    out = Path(sys.argv[1])
    if out.exists():
        out.unlink()
    nb_tool = [sys.executable, str(TOOL), str(out)]
    subprocess.run(nb_tool + ["init"], check=True, capture_output=True)
    for ctype, src in CELLS:
        subprocess.run(nb_tool + ["append", "--type", ctype, "--stdin"], input=src, text=True, check=True, capture_output=True)
    subprocess.run(
        [sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute",
         "--allow-errors", "--inplace", str(out)],
        check=True, capture_output=True,
    )
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
