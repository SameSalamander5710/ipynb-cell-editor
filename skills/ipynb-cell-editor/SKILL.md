---
name: ipynb-cell-editor
description: Read, inspect, and edit Jupyter notebook (.ipynb) cells with a zero-dependency Python CLI, so huge embedded outputs (base64 plots, HTML tables) never enter your context. Use this skill whenever a task involves a .ipynb file - listing or summarizing cells, fixing or rewriting a cell, adding, inserting, or deleting cells, creating a new notebook, or clearing outputs - even if the user only says "notebook" or "the Jupyter file". Use it instead of cat, read_file, grep, or hand-editing the raw JSON.
---

# ipynb Cell Editor

A `.ipynb` file is JSON, and an executed notebook stores every plot (as base64) and every table (as HTML) inside it. One file can reach several megabytes, and most of that sits on a handful of very long lines, so even tools that read "the first N lines" can flood your context. `scripts/nb_tool.py` works on cells instead: it shows short previews and returns only the source you ask for. It uses only the Python standard library.

Do not open a `.ipynb` with `cat`, `read_file`, or a text search, and do not patch its JSON with a generic find-and-replace tool. You cannot tell how large the outputs are until it is too late, and a bad edit can corrupt the file.

## Running the tool

```bash
python3 <SKILL_DIR>/scripts/nb_tool.py <notebook.ipynb> <command> [options]
```

`<SKILL_DIR>` is the folder that contains this SKILL.md (for example `.claude/skills/ipynb-cell-editor` or `.opencode/skills/ipynb-cell-editor`). Use `python` if `python3` is not on PATH, which is common on Windows.

## Workflow

1. `list` to see every cell.
2. `read --index N` for the cells you need.
3. Change cells with `edit`, `insert`, `append`, or `delete`.
4. `list` again to confirm, because indexes shift after an insert or delete.

## Commands

**Inspect** (read-only)

```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb list                  # [index] type (id, output count): preview
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read --index 3        # source of one cell
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read --type code      # source of all code cells (also: markdown, raw)
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read                  # source of every cell, with a divider between them
```

`read` prints cell source only, never stored outputs. In `list`, `outputs=N` is how many outputs a code cell holds, and `-` means the cell is not a code cell.

**Change cells.** Give the source with `--stdin` (best for multi-line code), `--file`, or `--content`.

```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb edit --index 0 --stdin << 'EOF'
def greet(name):
    return f"Hello, {name}!"
EOF

python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb append --type markdown --content "## Results"
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb insert --index 1 --type code --content "import pandas as pd"
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb delete --index 2
```

`--type` accepts `code`, `markdown`, or `raw`. `append` and `insert` default to `code`. `edit` keeps the cell's current type unless you pass `--type`. An `insert` index past the end adds the cell at the end.

**Maintain**

```bash
python3 <SKILL_DIR>/scripts/nb_tool.py new.ipynb init                       # create an empty notebook
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb clear-outputs         # remove all outputs and reset execution counts
jupyter nbconvert --to notebook --execute --inplace notebook.ipynb   # run it (needs jupyter)
```

## Gotchas

- **Blank or invalid `.ipynb` files.** An empty (or whitespace-only) file, such as one created with `touch` or renamed to `.ipynb`, is not a valid notebook yet. The tool treats it as an empty notebook: `list` and `read` report that it is empty and change nothing, and the first `append` or `insert` (or `init`) turns it into a valid notebook. If the file has content that is not valid notebook JSON, the tool reports an error and leaves the file untouched. Tell the user rather than overwriting it with `init`.
- **Indexes shift.** After an insert or delete, run `list` again. When deleting several cells, go from the highest index down.
- **Editing does not refresh outputs.** `edit` changes the source only. The cell keeps its old output and execution count, which are now stale. Tell the user, or re-execute the notebook if they want fresh results.
- **You cannot see outputs with this tool.** To learn what a cell produces, run its code yourself in a script or a fresh kernel. Do not try to read the stored output from the JSON.
- **Execution refills the file.** After `nbconvert --execute --inplace`, the notebook is large again. Keep using `list` and `read`.
- **`clear-outputs` cannot be undone.** Outputs can be slow to regenerate. Run it when the user asks, or when the project clearly expects clean notebooks in git. Otherwise offer it and wait.
- **Shell quoting.** Inside double quotes, the shell expands `$` and backticks before the tool sees them. Use `--stdin` with a quoted `'EOF'` for code that contains them.
- **PowerShell has no `<< 'EOF'` heredoc.** Write the code to a temporary file and use `--file` there.
- **Saving reformats the JSON** with 2-space indentation. The first edit of a notebook saved with different formatting can produce a larger git diff, so mention it if the user cares about diffs.
