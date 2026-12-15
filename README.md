# ipynb-cell-editor

An agent skill that lets AI coding assistants work with Jupyter Notebook (`.ipynb`) files
without flooding their context window. Executed notebooks often contain megabytes of base64
images and HTML tables; reading them raw with `cat` wastes tokens or breaks the session.

The skill bundles `nb_tool.py`, a single-file helper that uses only the Python standard
library (Python 3.8+, no `pip install` needed). It can:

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

Cell content can be passed with `--content`, `--file`, or `--stdin`.

## Repository layout

```
skills/
└── ipynb-cell-editor/
    ├── SKILL.md              # instructions the agent reads
    └── scripts/nb_tool.py    # the helper CLI
tests/test_nb_tool.py         # unit tests
```

## Installation

Copy the `skills/ipynb-cell-editor` folder into your agent's skills directory.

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

**Skills CLI** (if you use it)

```bash
npx skills add SameSalamander5710/ipynb-cell-editor
```

## Using the script directly

```bash
python3 skills/ipynb-cell-editor/scripts/nb_tool.py my.ipynb list
python3 skills/ipynb-cell-editor/scripts/nb_tool.py my.ipynb read --index 0
python3 skills/ipynb-cell-editor/scripts/nb_tool.py my.ipynb append --type code --stdin <<'PY'
print("hello")
PY
```

On Windows, use `python` instead of `python3`.

## Development

```bash
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
