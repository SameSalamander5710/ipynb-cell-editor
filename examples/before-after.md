# Before / after: one notebook, two ways to read it

This page shows what an AI agent sees when it reads a realistic executed notebook the raw way, and what it sees with `ipynb-cell-editor`. Every command and number below was run against [`sales-analysis.ipynb`](sales-analysis.ipynb), which is in this folder, so you can repeat all of it.

## The example notebook

`sales-analysis.ipynb` is a synthetic notebook with 13 cells (9 code, 4 markdown) and the outputs you would normally find after running it: five matplotlib figures, one 300-row HTML table, and a failed last cell.

It is not meant to be re-run. The figures are random scatter plots (10 x 6 inches at 130 dpi), and the code cells call helper functions that are not defined. It exists only to be a realistically heavy file. The one exception to "synthetic" is the error in the last cell: `df['revenue'] / df['unit']` raises `KeyError: 'unit'` (the column is `units`), and that traceback was captured from a real kernel run (IPython, pandas 3) of the line against a small DataFrame. It has genuine ANSI colouring and genuine pandas frames, with the notebook's own `Cell In[9]` frame in the middle. It is valid nbformat 4.5, checked with `nbformat` 5.11.1.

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
| 12    | code     | `df['revenue_per_unit'] = ...`       | `KeyError` traceback   | 5,696             |

Cell sizes are the compact JSON size of each cell. They add up to 2,080,739 bytes. The file itself is 2,082,141 bytes; the difference is notebook metadata and JSON indentation.

Where those bytes live:

| Part of the file                  | Size (bytes) | Share of file |
| --------------------------------- | -----------: | ------------: |
| 5 PNG figures (base64)            | 2,057,982    | 98.8%         |
| 1 HTML table                      | 15,631       | 0.8%          |
| 1 error traceback                 | 5,512        | 0.3%          |
| Source text of all 13 cells       | 535          | 0.03%         |

The part an agent actually needs to read and edit, the source code, is a tiny fraction of the file.

## Before: reading the raw file

```bash
stat -c %s examples/sales-analysis.ipynb
```
```
2082141
```

The file is about 2 MB, but only 233 lines long. That matters because the five figures are stored on five single lines of 398,954 to 430,294 characters each, and the table is one line of 15,518 characters. A tool that reads "the first 100 lines" or "lines 50 to 80" can still return hundreds of thousands of characters.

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

So `cat examples/sales-analysis.ipynb` puts 2,082,141 characters in front of the model. At the usual rough rule of 4 characters per token that is over 500,000 tokens, and base64 usually tokenizes worse than that. It is more than most context windows can hold, and none of it helps with editing a cell.

## After: reading with the tool

The commands below assume you are in the repository root:

```bash
NB=examples/sales-analysis.ipynb
TOOL=skills/ipynb-cell-editor/scripts/nb_tool.py
```

### `list`: the whole notebook in 14 lines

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
[12] code     (id=6e1956f2, outputs=1, ERROR=KeyError): df['revenue_per_unit'] = df['revenue'] / df['unit'] \n df['revenue_per...
! 1 cell(s) have a stored error: [12]. Show them with: read-outputs --errors-only
```

That is 1,084 characters. The agent still learns everything it needs to navigate: which cells exist, their types, whether each code cell has stored output (`outputs=1`), and a preview of the source. In `list`, `outputs=-` means the cell is not a code cell.

Cell [12] is flagged `ERROR=KeyError`: its stored output is an error. The footer repeats the cell indexes and names the next command to run, so an agent that has never seen the flag still knows where to go. Only stored errors get a marker. A cell that wrote a warning to stderr is not flagged, and a notebook without stored errors lists exactly as it did before.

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

`read --type code` returns the source of the nine code cells (710 characters) in the same format, and plain `read` returns every cell (1,016 characters). `read` never prints stored outputs; `read-outputs` below does.

### `read-outputs`: the text of the outputs, nothing else

```bash
python3 $TOOL $NB read-outputs --index 5
```
```
=== Cell [5] (id=af524c39, execution_count=4) ===
--- display_data ---
<Figure size 1300x780>
[Omitted image/png output (~390 KB)]
```

That is 131 characters standing in for a cell that stores about 399,000 characters of base64. Cell 3 shows the same for the HTML table: the `text/plain` form (`<300 rows>`) is printed and the markup is replaced by `[Omitted text/html output (~15 KB) - use text/plain]`. Plain `read-outputs` with no index returns all seven outputs in 2,858 characters; most of that is the traceback in the failed cell.

### `read-outputs --errors-only`: just the failure

```bash
python3 $TOOL $NB read-outputs --errors-only
```
```
=== Cell [12] (id=6e1956f2, execution_count=9) ===
--- error: KeyError: 'unit' ---
[... 2 library traceback block(s) omitted ...]

File pandas/_libs/index.pyx:201, in pandas._libs.index.IndexEngine.get_loc()
--> 201 'Could not get source, probably due dynamically evaluated source code.'

File pandas/_libs/hashtable_class_helper.pxi:7726, in pandas._libs.hashtable.PyObjectHashTable.get_item()
-> 7726 'Could not get source, probably due dynamically evaluated source code.'

File pandas/_libs/hashtable_class_helper.pxi:7734, in pandas._libs.hashtable.PyObjectHashTable.get_item()
-> 7734 'Could not get source, probably due dynamically evaluated source code.'

KeyError: 'unit'

The above exception was the direct cause of the following exception:

KeyError                                  Traceback (most recent call last)
Cell In[9], line 1
----> 1 df['revenue_per_unit'] = df['revenue'] / df['unit']
      2 df['revenue_per_unit'].describe()

File ~/.venv/lib/python3.12/site-packages/pandas/core/frame.py:4330, in DataFrame.__getitem__(self, key)
   4326 
   4327         if is_single_key:
   4328             if self.columns.nlevels > 1:
   4329                 return self._getitem_multilevel(key)
-> 4330             indexer = self.columns.get_loc(key)
   4331             if is_integer(indexer):
   4332                 indexer = [indexer]  # type: ignore[assignment]
   4333         else:

File ~/.venv/lib/python3.12/site-packages/pandas/core/indexes/base.py:3823, in Index.get_loc(self, key)
   3818     if isinstance(casted_key, slice) or (
   3819         isinstance(casted_key, abc.Iterable)
   3820         and any(isinstance(x, slice) for x in casted_key)
   3821     ):
   3822         raise InvalidIndexError(key) from err
-> 3823     raise KeyError(key) from err
   3824 except TypeError:
   3825     # If we have a listlike key, _check_indexing_error will raise
   3826     #  InvalidIndexError. Otherwise we fall through and re-raise
   3827     #  the TypeError.
   3828     self._check_indexing_error(key)

KeyError: 'unit'
```

The header is always one line: the exception, its message, and `(+N more lines)` when the message spans several. The ANSI colour codes in the stored traceback are gone. Prints, results, and placeholders are left out, so on a notebook with many outputs this is the cheapest way to see what broke. The command exits 0 whether or not it finds errors.

The pandas traceback is 2,431 characters with no limit, and the line that matters, the notebook's own `Cell In[9], line 1` frame, is in the middle of it. When a traceback is over `--max-chars`, the frames from the notebook's cells and the final exception line are always kept, and the library frames nearest the error are kept next while they fit. The outermost library frames are replaced by a count (`[... 2 library traceback block(s) omitted ...]` above). A plain head-and-tail cut would drop the user's own frame first, because it sits in the middle.

| `--max-chars` | Characters returned | What is left |
| ------------: | ------------------: | ------------ |
| 0 (no limit)  | 2,514               | everything |
| 2000 (default) | 2,050             | the 2 outermost library blocks dropped |
| 1000          | 1,025             | your frame, the final line, and the library frames nearest the error |
| 300           | 352               | your frame and the final line only |

At 300 the whole output is:

```
=== Cell [12] (id=6e1956f2, execution_count=9) ===
--- error: KeyError: 'unit' ---
[... 7 library traceback block(s) omitted ...]

[... 77 characters truncated ...]
Cell In[9], line 1
----> 1 df['revenue_per_unit'] = df['revenue'] / df['unit']
      2 df['revenue_per_unit'].describe()

[... 2 library traceback block(s) omitted ...]

KeyError: 'unit'
```

This notebook has no printed text, stderr output, or progress bars. Those cases, including a real kernel run with 7 different failures, a cascade, a `SyntaxError`, and a cell that prints 600 lines and then crashes, are covered by the tests: see [`tests/test_nb_tool.py`](../tests/test_nb_tool.py) and [`tests/fixtures/`](../tests/fixtures).

### Size of each approach

| Command                                     | Characters returned | Compared with the raw file |
| ------------------------------------------- | ------------------: | -------------------------: |
| `cat sales-analysis.ipynb`                  | 2,082,141           | 1x                         |
| `nb_tool.py ... read-outputs` (all cells)   | 2,858               | about 730x smaller         |
| `nb_tool.py ... read-outputs --errors-only` | 2,050               | about 1,000x smaller       |
| `nb_tool.py ... list`                       | 1,084               | about 1,900x smaller       |
| `nb_tool.py ... read` (all cells)           | 1,016               | about 2,000x smaller       |
| `nb_tool.py ... read --type code`           | 710                 | about 2,900x smaller       |
| `nb_tool.py ... read --type markdown`       | 261                 | about 8,000x smaller       |
| `nb_tool.py ... read-outputs --index 5`     | 131                 | about 16,000x smaller      |
| `nb_tool.py ... read --index 5`             | 33                  | about 63,000x smaller      |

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
   Appended markdown cell at index [14] in /tmp/work.ipynb
   ```

4. Delete that appended cell again:

   ```bash
   python3 $TOOL /tmp/work.ipynb delete --index 14
   ```
   ```
   Deleted markdown cell [14] from /tmp/work.ipynb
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
   [5] markdown (id=f1131c36, outputs=-): ### Revenue distribution
   [6] code     (id=af524c39, outputs=1): plot_distribution(df, 'revenue', bins=40)
   [7] code     (id=13ac20ce, outputs=1): plot_distribution(df, 'units')
   [8] markdown (id=817f4e6b, outputs=-): ## Relationships
   [9] code     (id=e887b918, outputs=1): plot_scatter(df, 'price', 'units')
   [10] code     (id=5e317aa0, outputs=1): plot_scatter(df, 'price', 'revenue')
   [11] code     (id=93731fbd, outputs=1): plot_heatmap(df.corr())
   [12] markdown (id=8a110a9b, outputs=-): ## Conclusions \n Revenue tracks units more than price.
   [13] code     (id=6e1956f2, outputs=1, ERROR=KeyError): df['revenue_per_unit'] = df['revenue'] / df['unit'] \n df['revenue_per...
   ! 1 cell(s) have a stored error: [13]. Show them with: read-outputs --errors-only
   ```

What to notice:

- The new heading has its own fresh ID (`f1131c36`; yours will differ), and every existing cell keeps its original ID.
- The failing cell moved from `[12]` to `[13]` because of the insert, and it kept its `ERROR=KeyError` marker and its traceback. Always `list` again after changing the structure.
- All the figures and the table survived the edits. Each code cell that had one output still has `outputs=1`.
- **The edited cell (now `[6]`) still says `outputs=1`.** `edit` changes only the source, so that cell's stored figure is the old one. An agent should tell the user that the output is stale, or re-execute the notebook.
- The file went from 2,082,141 to 2,083,175 bytes. The tool saves with 2-space JSON indentation, and this example file was saved with 1-space indentation, so part of that difference is reformatting.
- The result is still a valid notebook (`nbformat` 5.11.1 reports nbformat 4.5).

## Debugging a failed cell

This is the flow the skill teaches, on a copy:

```bash
cp $NB /tmp/debug.ipynb
```

1. `list` shows `ERROR=KeyError` on cell 12 (see above), and `read-outputs --errors-only` shows the traceback. The failing line is `df['revenue'] / df['unit']`, and the final line says `KeyError: 'unit'`. The column is named `units`.

2. Fix the source:

   ```bash
   python3 $TOOL /tmp/debug.ipynb edit --index 12 --stdin << 'EOF'
   df['revenue_per_unit'] = df['revenue'] / df['units']
   df['revenue_per_unit'].describe()
   EOF
   ```
   ```
   Updated cell [12] in /tmp/debug.ipynb
   ```

3. `list` again:

   ```bash
   python3 $TOOL /tmp/debug.ipynb list | tail -3
   ```
   ```
   [11] markdown (id=8a110a9b, outputs=-): ## Conclusions \n Revenue tracks units more than price.
   [12] code     (id=6e1956f2, outputs=1, ERROR=KeyError): df['revenue_per_unit'] = df['revenue'] / df['units'] \n df['revenue_pe...
   ! 1 cell(s) have a stored error: [12]. Show them with: read-outputs --errors-only
   ```

   **The marker is still there.** `edit` changes only the source, so the stored error from the last run is still in the file. A marker describes the last run, not the current source. The agent should say the fix has not been run yet, and the notebook has to be re-executed (`jupyter nbconvert --to notebook --execute --allow-errors --inplace`) to refresh it. `clear-outputs` also removes the marker, along with every other output.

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
| Before | 2,082,141 |
| After  | 2,857 |

`list` now shows `outputs=0` on every code cell, and the `ERROR=` marker is gone. This cannot be undone, and regenerating outputs can be slow, so the skill tells agents to run it when the user asks or the project expects clean notebooks in git.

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
python3 skills/ipynb-cell-editor/scripts/nb_tool.py examples/sales-analysis.ipynb read-outputs | wc -c
python3 skills/ipynb-cell-editor/scripts/nb_tool.py examples/sales-analysis.ipynb read-outputs --errors-only | wc -c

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

To see the same error recognition on a notebook executed by a real kernel, with seven different failures, run the tests. They use the committed `tests/fixtures/failing-run.ipynb`, and if `nbconvert` and `ipykernel` are installed they also execute `tests/fixtures/build_failing_notebook.py` for a fresh run:

```bash
python -m unittest discover -s tests -v
```
