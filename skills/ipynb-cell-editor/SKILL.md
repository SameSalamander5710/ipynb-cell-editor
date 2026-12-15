---
name: ipynb-cell-editor
description: Zero-dependency CLI for reading, inspecting, editing, inserting, appending, deleting, and clearing cells in Jupyter Notebook (.ipynb) files without loading bloated base64 outputs into context. Use whenever working with .ipynb files.
---

# ipynb Cell Editor

> **Note:** The examples below use `python3`, but some systems (e.g., Windows) only have `python` on PATH. Use whichever interpreter is available — `python` or `python3`.

`.ipynb` files are standard JSON documents containing a `"cells"` array. **Never read a `.ipynb` file raw with `cat` or `read_file`** if it has executed outputs—embedded base64 images and HTML tables will overflow your context window.

Use the bundled helper script `scripts/nb_tool.py` (located in this skill's directory) for all notebook operations. It uses only the Python standard library (`json`, `uuid`, `argparse`) and automatically handles `nbformat >= 4.5` cell IDs and proper newline formatting.

## Usage

Replace `<SKILL_DIR>` with the path to this skill folder (e.g., `.opencode/skills/ipynb-cell-editor`).

### 1. Inspect & Read Cells

**List all cells with index, type, ID, and preview:**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb list
```

**Read a specific cell by index:**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read --index 0
```

**Read all code cells or all markdown cells:**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read --type code
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb read --type markdown
```

### 2. Edit, Append, Insert, and Delete Cells

**Edit an existing cell (pass content via `--content` or `--file`):**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb edit --index 0 --content "x = 10
print(x)"
```
Or from a temporary file / stdin (best for multi-line code with quotes):
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb edit --index 0 --stdin << 'EOF'
def greet(name):
    return f"Hello, {name}!"

print(greet("World"))
EOF
```

**Append a new cell (`--type code` or `--type markdown`):**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb append --type code --stdin << 'EOF'
import pandas as pd
df = pd.DataFrame({"a": [1, 2, 3]})
df.head()
EOF
```

**Insert a cell at a specific index:**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb insert --index 1 --type markdown --content "## Data Cleaning"
```

**Delete a cell by index:**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb delete --index 2
```

### 3. Maintenance & Execution

**Clear all cell outputs and reset execution counts:**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py notebook.ipynb clear-outputs
```

**Create a brand-new empty notebook:**
```bash
python3 <SKILL_DIR>/scripts/nb_tool.py new_notebook.ipynb init
```

**Execute the notebook in-place (requires `jupyter` / `nbconvert`):**
```bash
jupyter nbconvert --to notebook --execute --inplace notebook.ipynb
```

## Best Practices
1. **Always `list` first:** Run `list` before editing or deleting so you target the exact right cell index.
2. **Prefer `--stdin` with `<< 'EOF'`:** When writing multi-line Python code, heredocs prevent bash quote-escaping bugs.
3. **Keep notebooks clean:** Run `clear-outputs` before committing `.ipynb` files to Git unless outputs are specifically requested.
