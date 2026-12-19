---
name: ipynb-cell-editor
description: Read, inspect, and edit Jupyter notebook (.ipynb) cells with a zero-dependency Python CLI, so huge embedded outputs (base64 plots, HTML tables) never enter your context. Use this skill whenever a task involves a .ipynb file - listing or summarizing cells, checking what a cell printed, finding which cells failed and why, fixing or rewriting a cell, adding, inserting, or deleting cells, creating a new notebook, or clearing outputs - even if the user only says "notebook" or "the Jupyter file". Use it instead of cat, read_file, grep, or hand-editing the raw JSON.
---

# ipynb Cell Editor

A `.ipynb` file is JSON, and an executed notebook stores every plot (as base64) and every table (as HTML) inside it. One file can reach several megabytes, and most of that sits on a handful of very long lines, so even tools that read "the first N lines" can flood your context. `scripts/nb_tool.py` works on cells instead: it shows short previews, returns only the source you ask for, and can show stored outputs as plain text with images and HTML left out. It uses only the Python standard library.

Do not open a `.ipynb` with `cat`, `read_file`, or a text search, and do not patch its JSON with a generic find-and-replace tool. You cannot tell how large the outputs are until it is too late, and a bad edit can corrupt the file.

## Running the tool

```bash
python3 <SKILL_DIR>/scripts/nb_tool.py <notebook.ipynb> <command> [options]
```

`<SKILL_DIR>` is the folder that contains this SKILL.md (for example `.claude/skills/ipynb-cell-editor` or `.opencode/skills/ipynb-cell-editor`). Use `python` if `python3` is not on PATH, which is common on Windows.

## Workflow

1. `list` to see every cell. A cell whose last run failed is marked `ERROR=<ExceptionName>`.
2. `read --index N` for the cells you need.
3. `read-outputs --index N` when you need to know what a cell printed or returned. If `list` flagged an error, use `read-outputs --errors-only` instead (see "Debugging a failed run").
4. Change cells with `edit`, `insert`, `append`, or `delete`.
5. `list` again to confirm, because indexes shift after an insert or delete.

## Commands

**Inspect** (read-only)

```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb list                  # [index] type (id, output count, ERROR=name if it failed): preview
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read --index 3        # source of one cell
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read --type code      # source of all code cells (also: markdown, raw)
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read                  # source of every cell, with a divider between them
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read-outputs --index 3 # stored outputs of one cell, as text
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read-outputs          # every code cell that has outputs
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read-outputs --errors-only   # only the failures: name, message, traceback
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read-outputs --index 3 --max-chars 500   # tighter limit (0 = no limit)
```

`read` prints cell source only, never stored outputs. In `list`, `outputs=N` is how many outputs a code cell holds, and `-` means the cell is not a code cell.

`read-outputs` prints what the cell stored the last time it ran:

- `print()` output and warnings (`stream`, labelled stdout or stderr).
- Errors: the exception name and message, then the traceback with colour codes removed.
- The `text/plain` form of results and displays, such as a DataFrame summary, a variable's value, or `<Figure size 1300x780>`.

Everything else is replaced by a one-line placeholder with its size, for example `[Omitted image/png output (~390 KB)]` or `[Omitted text/html output (~15 KB) - use text/plain]`. That covers images, HTML tables, widgets, and any other rich format. Each output is capped at 2,000 characters by default. When one is longer, the start and the end are kept and the middle is cut with a `[... N characters truncated ...]` marker, so you still see the final error line or the final result. Raise `--max-chars` only when the cut part matters.

With no `--index`, `read-outputs` covers every code cell that has outputs, so on a long notebook prefer `--index` (or `--errors-only`). Without `--errors-only` the output of a failed cell also includes whatever it printed before it failed.

**Debugging a failed run**

1. `list`. Failed cells carry `ERROR=KeyError` (or whichever exception) and a footer line names their indexes. No marker means no stored error. A warning on stderr is not an error and is not flagged.
2. `read-outputs --errors-only` gives every failure in one call: a one-line header (`--- error: KeyError: 'unit' ---`), then the traceback. It leaves out prints, results, and placeholders. Add `--index N` for one cell.
3. Start with the failed cell that ran first (lowest `execution_count`, shown in each header). Later errors are often consequences: a `NameError` for a variable the failed cell never defined disappears when the first cell is fixed. Do not fix cascades one by one.
4. `read --index N` for that cell's source, then `edit` it.
5. Re-run the notebook and `list` again to confirm the marker is gone. To get every failure from one run, execute with `jupyter nbconvert --to notebook --execute --allow-errors --inplace notebook.ipynb`. Without `--allow-errors` the run stops at the first error and the traceback is not saved to the file.

A long traceback is shortened to the limit, but the frames from the notebook's own cells (`Cell In[9], line 1`, with the failing line) and the final exception line are always kept. Library frames nearest the error are kept next, and the outermost are replaced by `[... N library traceback block(s) omitted ...]`. For an exception message that spans several lines, the header shows the first line and `(+N more lines)`; the full message is in the body.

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
- **Editing does not refresh outputs.** `edit` changes the source only. The cell keeps its old output and execution count, which are now stale, and `read-outputs` will show that old output. Tell the user, or re-execute the notebook if they want fresh results.
- **`ERROR=` markers go stale like any output.** Fixing a cell with `edit` does not touch its stored error, so `list` still flags it until the notebook is re-run or `clear-outputs` is used. A marker is a statement about the last run, not about the current source. Do not tell the user a cell is still broken just because the marker is there; say it has not been re-run.
- **`--errors-only` never fails the command.** It exits 0 whether or not it finds errors. An empty result is the message `(no stored errors in any code cell)`, not a signal that the notebook was run successfully: it may never have been run.
- **Outputs are a snapshot of the last run.** `read-outputs` cannot tell you whether the output matches the current source. A cell with no stored output either has not been run or was cleared; to get fresh output, re-execute the notebook.
- **You cannot see plots.** `read-outputs` gives only the text form of an image, often just `<Figure size ...>`. If the user asks what a chart shows, say you cannot see it, or compute the numbers behind it in a script. Do not try to decode the image data from the JSON.
- **Use `read-outputs`, not the raw JSON, for outputs.** Reading the stored output by any other route puts the base64 and HTML back into your context.
- **Execution refills the file.** After `nbconvert --execute --inplace`, the notebook is large again. Keep using `list` and `read`.
- **`clear-outputs` cannot be undone.** Outputs can be slow to regenerate. Run it when the user asks, or when the project clearly expects clean notebooks in git. Otherwise offer it and wait.
- **Shell quoting.** Inside double quotes, the shell expands `$` and backticks before the tool sees them. Use `--stdin` with a quoted `'EOF'` for code that contains them.
- **PowerShell has no `<< 'EOF'` heredoc.** Write the code to a temporary file and use `--file` there.
- **Saving reformats the JSON** with 2-space indentation. The first edit of a notebook saved with different formatting can produce a larger git diff, so mention it if the user cares about diffs.
