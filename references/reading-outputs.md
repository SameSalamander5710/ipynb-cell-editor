
## Reading outputs

`read-outputs` lets the agent see what a cell printed or why it failed, without the plots and tables that make notebooks huge. It prints only text:

- `print()` output and warnings, labelled stdout or stderr
- errors: exception name, message, and the traceback with ANSI colour codes removed
- the `text/plain` form of results and displays (DataFrame summaries, variable values)

Images, HTML, widgets, and any other rich format become a one-line placeholder with a size. Long outputs keep their start and end and drop the middle, cut between lines. Progress bars that redraw one line hundreds of times are collapsed to their last state.

On the example notebook (about 2 MB), `read-outputs --index 5` returns 131 characters:

```
=== Cell [5] (id=af524c39, execution_count=4) ===
--- display_data ---
<Figure size 1300x780>
[Omitted image/png output (~390 KB)]
```

### Finding what failed

Any cell whose stored output is an error is marked in `list` (`ERROR=KeyError` above), with a footer that names the next command. `read-outputs --errors-only` then shows only the failures: one header line per error, then the traceback, with no prints, results, or placeholders. The last cell of the example notebook is a real pandas `KeyError`; with a 1,000-character limit the output is:

```
=== Cell [12] (id=6e1956f2, execution_count=9) ===
--- error: KeyError: 'unit' ---
[... 7 library traceback block(s) omitted ...]

KeyError                                  Traceback (most recent call last)
Cell In[9], line 1
----> 1 df['revenue_per_unit'] = df['revenue'] / df['unit']
      2 df['revenue_per_unit'].describe()

[... 1 library traceback block(s) omitted ...]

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

A traceback over the limit keeps the frames from the notebook's own cells (`Cell In[9]`, with the failing line) and the final exception line, then as many library frames as fit, nearest the error first. A plain head-and-tail cut would remove the user's frame first, because it sits between the library frames.

When several cells fail, the one that ran first (lowest `execution_count`) is usually the cause; a later `NameError` is often just a consequence. After an `edit`, the `ERROR=` marker stays until the notebook is re-run, because `edit` does not touch outputs.