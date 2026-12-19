#!/usr/bin/env python3
"""Zero-dependency CLI tool for manipulating Jupyter Notebook (.ipynb) files."""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from pathlib import Path


def format_source(text: str) -> list[str]:
    """Convert a string into the nbformat list-of-lines representation."""
    if not text:
        return []
    lines = text.splitlines()
    return [line + "\n" for line in lines[:-1]] + [lines[-1]]


def new_nb() -> dict:
    """Return an empty, valid nbformat 4.5 notebook."""
    return {
        "cells": [],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def load_nb(path: Path) -> dict:
    """Load a notebook, handling files that exist but are not yet valid.

    A blank file (e.g. an empty file renamed to .ipynb, or one created with
    `touch` / `New-Item`) is treated as an empty notebook; the next save turns
    it into a valid one. Anything else that is not a notebook (invalid JSON,
    wrong top-level shape) gives a one-line error and the file is left alone.
    """
    if not path.exists():
        sys.exit(f"Error: File '{path}' not found.")
    if path.is_dir():
        sys.exit(f"Error: '{path}' is a directory, not a notebook file.")

    data = path.read_bytes()
    # PowerShell's `echo "" > file` writes UTF-16 with a BOM; other tools add a UTF-8 BOM.
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError:
        sys.exit(f"Error: '{path}' is not a text file (cannot decode as {encoding}), so it is not a notebook.")

    if not text.strip():
        print(
            f"Note: '{path}' is empty, so it is not a valid notebook yet. "
            "Treating it as an empty notebook; the first write will initialize it.",
            file=sys.stderr,
        )
        return new_nb()

    try:
        nb = json.loads(text)
    except json.JSONDecodeError as e:
        sys.exit(
            f"Error: '{path}' is not valid JSON ({e.msg} at line {e.lineno}, column {e.colno}), "
            "so it is not a valid notebook. The file was not modified."
        )
    if not isinstance(nb, dict) or not isinstance(nb.get("cells", []), list):
        sys.exit(
            f"Error: '{path}' is valid JSON but not a notebook "
            "(expected an object with a 'cells' list). The file was not modified."
        )
    return nb


def check_index(index: int, cells: list) -> None:
    if not cells:
        sys.exit("Error: The notebook has no cells.")
    if not (0 <= index < len(cells)):
        sys.exit(f"Error: Index {index} out of range (0..{len(cells) - 1}).")


def save_nb(path: Path, nb: dict) -> None:
    # Fill in any top-level keys a hand-made or partial file lacks.
    defaults = new_nb()
    for key in ("metadata", "nbformat", "nbformat_minor"):
        nb.setdefault(key, defaults[key])
    nb.setdefault("cells", [])
    with path.open("w", encoding="utf-8") as f:
        json.dump(nb, f, indent=2, ensure_ascii=False)
        f.write("\n")


def get_content(args) -> str:
    if getattr(args, "stdin", False):
        return sys.stdin.read()
    if getattr(args, "file", None):
        return Path(args.file).read_text(encoding="utf-8")
    if getattr(args, "content", None) is not None:
        return args.content
    sys.exit("Error: Provide content via --content, --file, or --stdin.")


def make_cell(cell_type: str, source_text: str) -> dict:
    cell = {
        "cell_type": cell_type,
        "id": uuid.uuid4().hex[:8],
        "metadata": {},
        "source": format_source(source_text),
    }
    if cell_type == "code":
        cell["execution_count"] = None
        cell["outputs"] = []
    return cell


def set_cell_type(cell: dict, cell_type: str) -> None:
    """Change a cell's type and keep code-only fields consistent."""
    cell["cell_type"] = cell_type
    if cell_type == "code":
        cell.setdefault("execution_count", None)
        cell.setdefault("outputs", [])
    else:
        cell.pop("execution_count", None)
        cell.pop("outputs", None)


def cmd_init(args):
    path = Path(args.notebook)
    save_nb(path, new_nb())
    print(f"Initialized empty notebook at {path}")


def cmd_list(args):
    nb = load_nb(Path(args.notebook))
    cells = nb.get("cells", [])
    if not cells:
        print("(empty notebook)")
        return
    failed = []
    for i, c in enumerate(cells):
        ctype = c.get("cell_type", "unknown")
        cid = c.get("id", "-")
        src = "".join(c.get("source", [])).strip().replace("\n", " \\n ")
        preview = (src[:70] + "...") if len(src) > 70 else src
        out_count = len(c.get("outputs") or []) if ctype == "code" else "-"
        meta = f"id={cid}, outputs={out_count}"
        err = first_error_name(c) if ctype == "code" else None
        if err:
            meta += f", ERROR={err}"
            failed.append(i)
        print(f"[{i}] {ctype:<8} ({meta}): {preview}")
    if failed:
        print(f"! {len(failed)} cell(s) have a stored error: {failed}. Show them with: read-outputs --errors-only")


def cmd_read(args):
    nb = load_nb(Path(args.notebook))
    cells = nb.get("cells", [])
    if args.index is not None:
        check_index(args.index, cells)
        print("".join(cells[args.index].get("source", [])))
        return

    filtered = [
        c for c in cells if args.type is None or c.get("cell_type") == args.type
    ]
    sep = "\n\n# " + "-" * 40 + "\n\n"
    print(sep.join("".join(c.get("source", [])) for c in filtered))


# --------------------------------------------------------------------------
# Reading stored cell outputs
#
# Only text is ever printed. Images, HTML and every other rich MIME type are
# replaced by a one-line placeholder, so a plot or a big table cannot flood the
# caller's context.
# --------------------------------------------------------------------------

DEFAULT_MAX_CHARS = 2000

# CSI sequences (colors, cursor moves) and OSC sequences (terminal hyperlinks).
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")


def as_text(value) -> str:
    """nbformat stores text either as one string or as a list of lines."""
    if isinstance(value, list):
        return "".join(str(v) for v in value)
    return "" if value is None else str(value)


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def collapse_carriage_returns(text: str) -> str:
    """Keep only the final state of each line, like a terminal would.

    Progress bars (tqdm and friends) rewrite one line many times with `\\r`.
    Stored as-is, a single bar can be thousands of characters.
    """
    lines = text.split("\n")
    return "\n".join(line.rstrip("\r").split("\r")[-1] for line in lines)


def truncate(text: str, max_chars: int, head_fraction: float = 0.5) -> str:
    """Cut text to about max_chars, keeping the start and the end.

    The end matters most for tracebacks (the actual error) and for logs (the
    final result), so both ends are kept and the middle is dropped.
    head_fraction is the share of the budget given to the start.
    max_chars == 0 means no limit.
    """
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    head_n = int(max_chars * head_fraction)
    head, tail = text[:head_n], text[len(text) - (max_chars - head_n):]
    # Cut between lines where possible, so no line is sliced in half.
    if "\n" in head:
        head = head[: head.rindex("\n")]
    if "\n" in tail:
        tail = tail[tail.index("\n") + 1:]
    omitted = len(text) - len(head) - len(tail)
    return f"{head}\n[... {omitted} characters truncated ...]\n{tail}"


def human_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n / (1024 * 1024):.1f} MB"


def payload_size(value) -> int:
    if isinstance(value, (str, list)):
        return len(as_text(value))
    return len(json.dumps(value, ensure_ascii=False))


def merge_streams(outputs: list) -> list:
    """Join consecutive stream outputs with the same name (stdout/stderr).

    Jupyter usually does this itself, but notebooks written by other tools
    often store one output per print() call.
    """
    merged: list = []
    for out in outputs:
        if not isinstance(out, dict):
            continue
        prev = merged[-1] if merged else None
        if (
            out.get("output_type") == "stream"
            and prev is not None
            and prev.get("output_type") == "stream"
            and prev.get("name") == out.get("name")
        ):
            prev["text"] = as_text(prev.get("text")) + as_text(out.get("text"))
        else:
            merged.append(dict(out))
    return merged


def clean_block(text: str, max_chars: int, head_fraction: float = 0.5) -> str:
    return truncate(strip_ansi(text).rstrip(), max_chars, head_fraction)


# A traceback frame that lives in the notebook itself (the user's own code), in
# the formats used by current and older IPython / ipykernel releases.
CELL_FRAME_RE = re.compile(
    r"^\s*(Cell In ?\[\d+\]|Input In \[\d+\]|<ipython-input-\d+|\S*ipykernel_\d+/\d+\.py)",
    re.MULTILINE,
)


def trim_traceback(text: str, max_chars: int) -> str:
    """Shorten a traceback, protecting the frames from the notebook's own cells.

    A long library traceback (pandas, sklearn, torch) buries the one frame the
    reader can act on, the line of the user's own cell, in the middle, where a
    plain head/tail cut would remove it. So when the text is over budget and
    contains notebook-cell frames, those blocks and the final block (the
    exception line) are always kept. The remaining budget goes to the library
    blocks closest to the error, and the rest are replaced by a marker.
    Whatever still does not fit is cut head/tail, favouring the end.
    """
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    blocks = text.split("\n\n")
    last = len(blocks) - 1
    protected = {i for i, b in enumerate(blocks) if CELL_FRAME_RE.search(b)}
    if protected:
        protected.add(last)

        def render(chosen: set) -> str:
            out, skipped = [], 0
            for i, block in enumerate(blocks):
                if i in chosen:
                    if skipped:
                        out.append(f"[... {skipped} library traceback block(s) omitted ...]")
                        skipped = 0
                    out.append(block)
                else:
                    skipped += 1
            if skipped:
                out.append(f"[... {skipped} library traceback block(s) omitted ...]")
            return "\n\n".join(out)

        chosen, added = set(protected), []
        budget = max_chars - sum(len(blocks[i]) + 2 for i in chosen)
        for i in range(last, -1, -1):  # nearest the error first
            if i not in chosen and len(blocks[i]) + 2 <= budget:
                chosen.add(i)
                added.append(i)
                budget -= len(blocks[i]) + 2
        text = render(chosen)
        while added and len(text) > max_chars:  # the omitted-markers took some room
            chosen.discard(added.pop())
            text = render(chosen)
    return truncate(text, max_chars, 0.25)


def error_outputs(cell: dict) -> list:
    return [
        o for o in cell.get("outputs") or []
        if isinstance(o, dict) and o.get("output_type") == "error"
    ]


def first_error_name(cell: dict):
    """Exception class name of the cell's stored error, or None."""
    errs = error_outputs(cell)
    return (as_text(errs[0].get("ename")) or "Error") if errs else None


def format_output(out: dict, max_chars: int) -> str:
    """Render one output as a short header line plus its text, or placeholders."""
    otype = out.get("output_type")

    if otype == "stream":
        text = collapse_carriage_returns(strip_ansi(as_text(out.get("text"))))
        return f"--- stream ({out.get('name', 'stdout')}) ---\n{clean_block(text, max_chars)}"

    if otype == "error":
        ename = as_text(out.get("ename")) or "Error"
        evalue = strip_ansi(as_text(out.get("evalue")))
        first, *more = evalue.splitlines() or [""]
        # Keep the header on one line; a multi-line message is in the body.
        label = f"{ename}: {first}" if first else ename
        if more:
            label += f" (+{len(more)} more lines)"
        header = f"--- error: {truncate(label, max_chars)} ---"
        # A traceback's last frames and final line matter most: favour the tail.
        trace = trim_traceback(strip_ansi("\n".join(as_text(t) for t in out.get("traceback") or [])).rstrip(), max_chars)
        if not trace and more:
            trace = clean_block(evalue, max_chars)
        return f"{header}\n{trace}" if trace else header

    if otype in ("execute_result", "display_data"):
        count = out.get("execution_count")
        header = f"--- {otype}" + (f" (Out[{count}])" if otype == "execute_result" and count is not None else "") + " ---"
        data = out.get("data")
        data = data if isinstance(data, dict) else {}
        lines = []
        has_plain = "text/plain" in data
        if has_plain:
            lines.append(clean_block(as_text(data["text/plain"]), max_chars))
        for mime, value in data.items():
            if mime == "text/plain":
                continue
            note = f"[Omitted {mime} output (~{human_size(payload_size(value))})"
            if mime == "text/html" and has_plain:
                note += " - use text/plain"
            elif not has_plain:
                note += "; no text/plain available"
            lines.append(note + "]")
        if not lines:
            lines.append("(no data)")
        return header + "\n" + "\n".join(lines)

    return f"--- {otype or 'unknown'} ---\n[Omitted output of unrecognized type]"


def format_cell_outputs(index: int, cell: dict, max_chars: int, errors_only: bool = False) -> str:
    outputs = error_outputs(cell) if errors_only else merge_streams(cell.get("outputs") or [])
    count = cell.get("execution_count")
    header = f"=== Cell [{index}] (id={cell.get('id', '-')}, execution_count={count if count is not None else '-'}) ==="
    if not outputs:
        note = "(no stored outputs; the cell has not been run, or its outputs were cleared)" if count is None else "(no stored outputs)"
        return f"{header}\n{note}"
    return header + "\n" + "\n".join(format_output(o, max_chars) for o in outputs)


def cmd_read_outputs(args):
    if args.max_chars < 0:
        sys.exit("Error: --max-chars must be 0 (no limit) or a positive number.")
    nb = load_nb(Path(args.notebook))
    cells = nb.get("cells", [])

    if args.index is not None:
        check_index(args.index, cells)
        cell = cells[args.index]
        if cell.get("cell_type") != "code":
            print(f"Cell [{args.index}] is a {cell.get('cell_type', 'unknown')} cell; only code cells have outputs.")
        elif args.errors_only and not error_outputs(cell):
            print(f"Cell [{args.index}] has no stored error.")
        else:
            print(format_cell_outputs(args.index, cell, args.max_chars, args.errors_only))
        return

    def selected(c: dict) -> bool:
        if c.get("cell_type") != "code":
            return False
        return bool(error_outputs(c)) if args.errors_only else bool(c.get("outputs"))

    blocks = [
        format_cell_outputs(i, c, args.max_chars, args.errors_only)
        for i, c in enumerate(cells)
        if selected(c)
    ]
    if blocks:
        print("\n\n".join(blocks))
    else:
        print("(no stored errors in any code cell)" if args.errors_only else "(no stored outputs in any code cell)")


def cmd_edit(args):
    path = Path(args.notebook)
    nb = load_nb(path)
    cells = nb.get("cells", [])
    check_index(args.index, cells)
    content = get_content(args)
    cells[args.index]["source"] = format_source(content)
    if args.type:
        set_cell_type(cells[args.index], args.type)
    save_nb(path, nb)
    print(f"Updated cell [{args.index}] in {path}")


def cmd_append(args):
    path = Path(args.notebook)
    nb = load_nb(path)
    content = get_content(args)
    nb.setdefault("cells", []).append(make_cell(args.type, content))
    save_nb(path, nb)
    print(f"Appended {args.type} cell at index [{len(nb['cells']) - 1}] in {path}")


def cmd_insert(args):
    path = Path(args.notebook)
    nb = load_nb(path)
    cells = nb.setdefault("cells", [])
    content = get_content(args)
    idx = max(0, min(args.index, len(cells)))
    cells.insert(idx, make_cell(args.type, content))
    save_nb(path, nb)
    print(f"Inserted {args.type} cell at index [{idx}] in {path}")


def cmd_delete(args):
    path = Path(args.notebook)
    nb = load_nb(path)
    cells = nb.get("cells", [])
    check_index(args.index, cells)
    removed = cells.pop(args.index)
    save_nb(path, nb)
    print(f"Deleted {removed.get('cell_type')} cell [{args.index}] from {path}")


def cmd_clear_outputs(args):
    path = Path(args.notebook)
    nb = load_nb(path)
    for c in nb.get("cells", []):
        if c.get("cell_type") == "code":
            c["outputs"] = []
            c["execution_count"] = None
    save_nb(path, nb)
    print(f"Cleared all code outputs in {path}")


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="Manipulate Jupyter Notebook (.ipynb) cells.")
    parser.add_argument("notebook", help="Path to the .ipynb file")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Create a new empty notebook")
    p_init.set_defaults(func=cmd_init)

    p_list = sub.add_parser("list", help="List all cells with index and preview")
    p_list.set_defaults(func=cmd_list)

    p_read = sub.add_parser("read", help="Read cell contents")
    p_read.add_argument("--index", type=int, help="Read a single cell by index")
    p_read.add_argument("--type", choices=["code", "markdown", "raw"], help="Filter by cell type")
    p_read.set_defaults(func=cmd_read)

    p_out = sub.add_parser(
        "read-outputs",
        help="Print stored outputs as text (images and HTML are omitted)",
    )
    p_out.add_argument("--index", type=int, help="Read outputs of a single cell (default: all code cells with outputs)")
    p_out.add_argument(
        "--max-chars",
        type=int,
        default=DEFAULT_MAX_CHARS,
        help=f"Truncate each output to about this many characters; 0 = no limit (default: {DEFAULT_MAX_CHARS})",
    )
    p_out.add_argument(
        "--errors-only",
        action="store_true",
        help="Show only error outputs (name, message, traceback); skip prints and results",
    )
    p_out.set_defaults(func=cmd_read_outputs)

    for name, fn, has_idx in [
        ("edit", cmd_edit, True),
        ("append", cmd_append, False),
        ("insert", cmd_insert, True),
    ]:
        p = sub.add_parser(name, help=f"{name.capitalize()} a cell")
        if has_idx:
            p.add_argument("--index", type=int, required=True, help="Target cell index")
        p.add_argument(
            "--type",
            choices=["code", "markdown", "raw"],
            default="code" if name != "edit" else None,
            help="Cell type",
        )
        p.add_argument("--content", help="Cell source string")
        p.add_argument("--file", help="Read cell source from a file")
        p.add_argument("--stdin", action="store_true", help="Read cell source from stdin")
        p.set_defaults(func=fn)

    p_del = sub.add_parser("delete", help="Delete a cell by index")
    p_del.add_argument("--index", type=int, required=True, help="Cell index to delete")
    p_del.set_defaults(func=cmd_delete)

    p_clr = sub.add_parser("clear-outputs", help="Clear all execution outputs")
    p_clr.set_defaults(func=cmd_clear_outputs)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()