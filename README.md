# ipynb-cell-editor

An agent skill that lets AI coding assistants read and edit Jupyter notebook (`.ipynb`) cells **without flooding their context window**. It bundles `nb_tool.py`, a single-file Python CLI with no dependencies beyond the standard library.

Works with Claude Code, OpenCode, Claude.ai and any other agent that supports the `SKILL.md` format.

## Why

An executed notebook stores every plot as base64 and every table as HTML, all inside one JSON file. When an agent runs `cat` on it, the context window fills with data it can't use. This skill teaches the agent to work cell by cell instead.

## Before / after

Measured on an example notebook with 12 cells (5 matplotlib figures and one 300-row HTML table):

| | Raw `cat notebook.ipynb` | `nb_tool.py notebook.ipynb list` |
| --- | --- | --- |
| Output size | **2,076,248 characters** (about 2 MB) | **872 characters** |
| What the agent sees | Base64 image data and HTML table markup | One line per cell: index, type, ID, output count, preview |

With `list`, the agent sees this:

```
[0] markdown (id=5d191af6, outputs=-): # Sales analysis \n Exploratory notebook.
[1] code     (id=0dcb2193, outputs=0): import pandas as pd \n import matplotlib.pyplot as plt
[2] code     (id=0d34f668, outputs=0): df = pd.read_csv('sales.csv') \n df.shape
[3] code     (id=b39ae196, outputs=1): df.head(300)
[5] code     (id=af524c39, outputs=1): plot_distribution(df, 'revenue')
...
```

It then reads only the cell it needs: `read --index 5` returns 33 characters. `clear-outputs` shrinks the example file from 2.1 MB to 2.5 KB, which keeps git diffs small.

The example notebook is in [`examples/`](examples/sales-analysis.ipynb). [`examples/before-after.md`](examples/before-after.md) has the exact commands, a per-cell size breakdown, and a full editing session.

## What it can do

| Command         | What it does                                              |
| --------------- | --------------------------------------------------------- |
| `init`          | Create a new empty notebook                               |
| `list`          | Show every cell: index, type, ID, output count, preview   |
| `read`          | Print one cell (`--index`) or all cells of a `--type`     |
| `edit`          | Replace a cell's source (and optionally change its type)  |
| `append`        | Add a cell at the end                                     |
| `insert`        | Add a cell at a given index                               |
| `delete`        | Remove a cell                                             |
| `clear-outputs` | Strip all outputs and execution counts                    |

Cell content can be passed with `--content`, `--file`, or `--stdin`. The script needs Python 3.9 or newer. New cells get unique IDs, so the notebooks stay valid for nbformat 4.5.

## Installation

### Quick install (skills CLI)

Run this from your project root:

```bash
npx skills add SameSalamander5710/ipynb-cell-editor
```

Update later with `npx skills update`. The skills CLI sends anonymous install telemetry; set `DISABLE_TELEMETRY=1` to opt out.

### Manual install

Clone the repo, then copy the skill folder into your agent's skills directory:

```bash
git clone https://github.com/SameSalamander5710/ipynb-cell-editor
cd ipynb-cell-editor
```

**Claude Code**

```bash
# for all projects
mkdir -p ~/.claude/skills && cp -r skills/ipynb-cell-editor ~/.claude/skills/
# or for one project
mkdir -p .claude/skills && cp -r skills/ipynb-cell-editor .claude/skills/
```

**OpenCode**

```bash
# for one project
mkdir -p .opencode/skills && cp -r skills/ipynb-cell-editor .opencode/skills/
# or for all projects
mkdir -p ~/.config/opencode/skills && cp -r skills/ipynb-cell-editor ~/.config/opencode/skills/
```

**Claude.ai / Claude Desktop** (Settings → Capabilities → Skills → Upload)

The upload zip must have the skill folder at its root:

```bash
cd skills && zip -r ipynb-cell-editor.zip ipynb-cell-editor
```

## Usage

Once installed, the agent uses the skill whenever a task involves an `.ipynb` file. You can ask in plain language:

```
Summarize what each cell in analysis.ipynb does
Add a markdown heading before cell 3
Fix the bug in the data-loading cell
Clear the outputs before I commit
Create a new notebook that loads sales.csv and plots revenue by month
```

You can also run the script yourself:

```bash
python3 skills/ipynb-cell-editor/scripts/nb_tool.py my.ipynb list
python3 skills/ipynb-cell-editor/scripts/nb_tool.py my.ipynb read --index 0
python3 skills/ipynb-cell-editor/scripts/nb_tool.py my.ipynb append --type code --stdin <<'PY'
print("hello")
PY
```

On Windows, use `python` instead of `python3`.

## Scope and limits

Built for: reading, inspecting and editing the cells of notebook files from an AI agent, with minimal context use.

Not built for:

- **Running code.** The script doesn't manage a kernel. To execute a notebook, use `jupyter nbconvert --to notebook --execute --inplace notebook.ipynb`.
- **Viewing outputs.** `list` shows how many outputs a cell has, and `read` prints only cell source. To see plots and tables, open the notebook in Jupyter.
- **Undo.** Edits are saved straight to the file, so work in a git repo.
- **Notebook formats older than nbformat 4.**

Three things to know when editing:

- Cells are addressed by index, and indexes shift after an `insert` or `delete`. Run `list` again before the next edit.
- `edit` changes a cell's source only. The cell keeps its old outputs, which are now stale, until you re-execute the notebook or run `clear-outputs`.
- Saving rewrites the file with 2-space JSON indentation. The first save of a notebook formatted differently can produce a larger git diff.

## Repository layout

```
skills/
└── ipynb-cell-editor/
    ├── SKILL.md              # instructions the agent reads
    └── scripts/nb_tool.py    # the helper CLI
examples/
├── sales-analysis.ipynb      # executed example notebook (about 2 MB)
└── before-after.md           # exact commands and measurements
tests/test_nb_tool.py         # unit tests
```

## Development

```bash
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
