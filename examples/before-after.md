# Before / after: one notebook, two ways to read it

This page shows what an AI agent sees when it reads a realistic executed notebook the raw way, and what it sees with `ipynb-cell-editor`. Every command and number below was run against [`sales-analysis.ipynb`](sales-analysis.ipynb), which is in this folder, so you can repeat all of it.

## The example notebook

`sales-analysis.ipynb` is a synthetic notebook with 12 cells (8 code, 4 markdown) and the outputs you would normally find after running it: five matplotlib figures and one 300-row HTML table.

It is not meant to be re-run. The figures are random scatter plots (10 x 6 inches at 130 dpi), and the code cells call helper functions that are not defined. It exists only to be a realistically heavy file. It is valid nbformat 4.5, checked with `nbformat` 5.11.1.

| Index | Type     | Source                               | Stored output          | Cell size (bytes) |
| ----: | -------- | ------------------------------------ | ---------------------- | ----------------: |
| 0     | markdown | `# Sales analysis`                   | none                   | 110               |
| 1     | code     | `import pandas as pd` ...            | none                   | 152               |
| 2     | code     | `df = pd.read_csv('sales.csv')` ...  | none                   | 139               |
| 3     | code     | `df.head(300)`                       | HTML table, 300 rows   | 15,738            |
| 4     | markdown | `## Distributions`                   | none                   | 84                |
| 5     | code     | `plot_distribution(df, 'revenue')`   | PNG figure             | 399,169           |
| 6     | code     | `plot_distribution(df, 'units')`     | PNG figure             | 414,891           |
| 7     | markdown | `## Relationships`                   | none                   | 84                |
| 8     | code     | `plot_scatter(df, 'price', 'units')` | PNG figure             | 407,395           |
| 9     | code     | `plot_scatter(df, 'price', 'revenue')` | PNG figure           | 406,657           |
| 10    | code     | `plot_heatmap(df.corr())`            | PNG figure             | 430,500           |
| 11    | markdown | `## Conclusions` ...                 | none                   | 124               |

Cell sizes are the compact JSON size of each cell. They add up to 2,075,043 bytes. The file itself is 2,076,248 bytes; the difference is notebook metadata and JSON indentation.

Where those bytes live:

| Part of the file                  | Size (bytes) | Share of file |
| --------------------------------- | -----------: | ------------: |
| 5 PNG figures (base64)            | 2,057,982    | 99.1%         |
| 1 HTML table                      | 15,631       | 0.8%          |
| Source text of all 12 cells       | 442          | 0.02%         |

The part an agent actually needs to read and edit, the source code, is a tiny fraction of the file.

## Before: reading the raw file

```bash
stat -c %s examples/sales-analysis.ipynb
```
```
2076248
```

The file is about 2 MB, but only 200 lines long. That matters because the five figures are stored on five single lines of 398,954 to 430,294 characters each, and the table is one line of 15,518 characters. A tool that reads "the first 100 lines" or "lines 50 to 80" can still return hundreds of thousands of characters.

This is what one of those lines looks like (cut to 150 characters here; the real line continues for about 400,000 more):

```bash
grep -n '"image/png"' examples/sales-analysis.ipynb | head -1 | cut -c1-150
```
```
78:      "image/png": "iVBORw0KGgoAAAANSUhEUgAABRQAAAMMCAYAAAAisyskAAAAOnRFWHRTb2Z0d2FyZQBNYXRwbG90bGliIHZlcnNpb24zLjExLjIsIGh0dHBzOi8vbWF0cGxvdGxpYi5
```

The table is no better. Its first 210 characters:

```bash
sed -n 49p examples/sales-analysis.ipynb | cut -c1-210
```
```
       "<table><thead><tr><th>id</th><th>value</th><th>group</th></tr></thead><tbody><tr><td>0</td><td>0.00</td><td>group_0</td></tr><tr><td>1</td><td>1.50</td><td>group_1</td></tr><tr><td>2</td><td>3.00</td><t
```

So `cat examples/sales-analysis.ipynb` puts 2,076,248 characters in front of the model. At the usual rough rule of 4 characters per token that is over 500,000 tokens, and base64 usually tokenizes worse than that. It is more than most context windows can hold, and none of it helps with editing a cell.

## After: reading with the tool

The commands below assume you are in the repository root:

```bash
NB=examples/sales-analysis.ipynb
TOOL=skills/ipynb-cell-editor/scripts/nb_tool.py
```

### `list`: the whole notebook in 12 lines

```bash
python3 $TOOL $NB list
```
```
[0] markdown (id=5d191af6, outputs=-): # Sales analysis \n Exploratory notebook.
[1] code     (id=0dcb2193, outputs=0): import pandas as pd \n import matplotlib.pyplot as plt
[2] code     (id=0d34f668, outputs=0): df = pd.read_csv('sales.csv') \n df.shape
[3] code     (id=b39ae196, outputs=1): df.head(300)
[4] markdown (id=28214cfe, outputs=-): ## Distributions
[5] code     (id=af524c39, outputs=1): plot_distribution(df, 'revenue')
[6] code     (id=13ac20ce, outputs=1): plot_distribution(df, 'units')
[7] markdown (id=817f4e6b, outputs=-): ## Relationships
[8] code     (id=e887b918, outputs=1): plot_scatter(df, 'price', 'units')
[9] code     (id=5e317aa0, outputs=1): plot_scatter(df, 'price', 'revenue')
[10] code     (id=93731fbd, outputs=1): plot_heatmap(df.corr())
[11] markdown (id=8a110a9b, outputs=-): ## Conclusions \n Revenue tracks units more than price.
```

That is 872 characters. The agent still learns everything it needs to navigate: which cells exist, their types, whether each code cell has stored output (`outputs=1`), and a preview of the source. In `list`, `outputs=-` means the cell is not a code cell.

### `read`: only the source you ask for

```bash
python3 $TOOL $NB read --index 5
```
```
plot_distribution(df, 'revenue')
```

```bash
python3 $TOOL $NB read --type markdown
```
```
# Sales analysis
Exploratory notebook.

# ----------------------------------------

## Distributions

# ----------------------------------------

## Relationships

# ----------------------------------------

## Conclusions
Revenue tracks units more than price.
```

`read --type code` returns the source of the eight code cells (579 characters) in the same format, and plain `read` returns every cell (885 characters). The stored outputs are never printed.

### Size of each approach

| Command                                   | Characters returned | Compared with the raw file |
| ----------------------------------------- | ------------------: | -------------------------: |
| `cat sales-analysis.ipynb`                | 2,076,248           | 1x                         |
| `nb_tool.py ... read` (all cells)         | 885                 | about 2,300x smaller       |
| `nb_tool.py ... list`                     | 872                 | about 2,400x smaller       |
| `nb_tool.py ... read --type code`         | 579                 | about 3,600x smaller       |
| `nb_tool.py ... read --type markdown`     | 261                 | about 8,000x smaller       |
| `nb_tool.py ... read --index 5`           | 33                  | about 63,000x smaller      |

Character counts are the same as byte counts here because the output is plain ASCII.

## Editing

This session uses a copy so the example file stays untouched:

```bash
cp $NB /tmp/work.ipynb
```

1. Change the revenue plot call (cell 5):

   ```bash
   python3 $TOOL /tmp/work.ipynb edit --index 5 --content "plot_distribution(df, 'revenue', bins=40)"
   ```
   ```
   Updated cell [5] in /tmp/work.ipynb
   ```

2. Add a heading before it. This pushes the cell to index 6:

   ```bash
   python3 $TOOL /tmp/work.ipynb insert --index 5 --type markdown --content "### Revenue distribution"
   ```
   ```
   Inserted markdown cell at index [5] in /tmp/work.ipynb
   ```

3. Append a multi-line markdown cell from stdin:

   ```bash
   python3 $TOOL /tmp/work.ipynb append --type markdown --stdin << 'EOF'
   ## Next steps
   - Segment by region
   - Add a time-series view
   EOF
   ```
   ```
   Appended markdown cell at index [13] in /tmp/work.ipynb
   ```

4. Delete that appended cell again:

   ```bash
   python3 $TOOL /tmp/work.ipynb delete --index 13
   ```
   ```
   Deleted markdown cell [13] from /tmp/work.ipynb
   ```

5. Check the result:

   ```bash
   python3 $TOOL /tmp/work.ipynb list
   ```
   ```
   [0] markdown (id=5d191af6, outputs=-): # Sales analysis \n Exploratory notebook.
   [1] code     (id=0dcb2193, outputs=0): import pandas as pd \n import matplotlib.pyplot as plt
   [2] code     (id=0d34f668, outputs=0): df = pd.read_csv('sales.csv') \n df.shape
   [3] code     (id=b39ae196, outputs=1): df.head(300)
   [4] markdown (id=28214cfe, outputs=-): ## Distributions
   [5] markdown (id=aeb90756, outputs=-): ### Revenue distribution
   [6] code     (id=af524c39, outputs=1): plot_distribution(df, 'revenue', bins=40)
   [7] code     (id=13ac20ce, outputs=1): plot_distribution(df, 'units')
   [8] markdown (id=817f4e6b, outputs=-): ## Relationships
   [9] code     (id=e887b918, outputs=1): plot_scatter(df, 'price', 'units')
   [10] code     (id=5e317aa0, outputs=1): plot_scatter(df, 'price', 'revenue')
   [11] code     (id=93731fbd, outputs=1): plot_heatmap(df.corr())
   [12] markdown (id=8a110a9b, outputs=-): ## Conclusions \n Revenue tracks units more than price.
   ```

What to notice:

- The new heading has its own fresh ID (`aeb90756`), and every existing cell keeps its original ID.
- All the figures and the table survived the edits. Each code cell that had one output still has `outputs=1`.
- **The edited cell (now `[6]`) still says `outputs=1`.** `edit` changes only the source, so that cell's stored figure is the old one. An agent should tell the user that the output is stale, or re-execute the notebook.
- The file went from 2,076,248 to 2,077,129 bytes. The tool saves with 2-space JSON indentation, and this example file was saved with 1-space indentation, so part of that difference is reformatting.
- The result is still a valid notebook (`nbformat` 5.11.1 reports nbformat 4.5).

## Clearing outputs

```bash
cp $NB /tmp/clear.ipynb
python3 $TOOL /tmp/clear.ipynb clear-outputs
```
```
Cleared all code outputs in /tmp/clear.ipynb
```

| | Size (bytes) |
| --- | ---: |
| Before | 2,076,248 |
| After  | 2,584 |

`list` now shows `outputs=0` on every code cell. This cannot be undone, and regenerating outputs can be slow, so the skill tells agents to run it when the user asks or the project expects clean notebooks in git.

## Repeating the measurements

From the repository root:

```bash
# file size and line count
stat -c %s examples/sales-analysis.ipynb
wc -l < examples/sales-analysis.ipynb

# length of each image line, in characters
grep '"image/png"' examples/sales-analysis.ipynb | awk '{print length($0)}'

# size of each command's output
python3 skills/ipynb-cell-editor/scripts/nb_tool.py examples/sales-analysis.ipynb list | wc -c
python3 skills/ipynb-cell-editor/scripts/nb_tool.py examples/sales-analysis.ipynb read | wc -c

# bytes per cell and per output (compact JSON)
python3 - <<'PY'
import json
nb = json.load(open("examples/sales-analysis.ipynb", encoding="utf-8"))
compact = lambda x: len(json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode())
for i, c in enumerate(nb["cells"]):
    print(i, c["cell_type"], "source:", compact(c["source"]), "outputs:", compact(c.get("outputs", [])))
PY
```

On macOS, `stat -c %s` becomes `stat -f %z`. The cell IDs in the outputs above match the committed notebook; a notebook you generate yourself will get different IDs.
