#!/usr/bin/env python3
"""Zero-dependency CLI tool for manipulating Jupyter Notebook (.ipynb) files."""

from __future__ import annotations

import argparse
import json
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
    for i, c in enumerate(cells):
        ctype = c.get("cell_type", "unknown")
        cid = c.get("id", "-")
        src = "".join(c.get("source", [])).strip().replace("\n", " \\n ")
        preview = (src[:70] + "...") if len(src) > 70 else src
        out_count = len(c.get("outputs", [])) if ctype == "code" else "-"
        print(f"[{i}] {ctype:<8} (id={cid}, outputs={out_count}): {preview}")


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