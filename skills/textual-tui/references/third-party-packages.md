# Third-party packages: use before building

Check this table before writing a custom widget. Each package is used by a well-regarded Textual app, is maintained by that app's authors or by Textualize, and was verified on Textual 8.2.8. A dependency still has a cost (install size, version coupling, license), so prefer the built-in widget when it covers the need, and pin the version you tested.

| Need | Built-in first | Reach for | When it pays off |
| --- | --- | --- | --- |
| Tables with tens of thousands of rows or columnar data (Arrow, DataFrames, query results) | `DataTable` | `textual-fastdatatable` | Large results. 100k rows mounted in about 0.06 s vs. 2.8 s with `DataTable.add_rows` (mount time only). |
| A code editor with open/save, completion, path entry | `TextArea(language=...)` | `textual-textarea` (`TextEditor`, `PathInput`) | The editor is a primary surface, not a single field |
| Dropdown completion in an `Input` | `Input(suggester=...)` (inline only) | `textual-autocomplete` | The user picks from many candidates while typing |
| Show a diff | none | `textual-diff-view` | Reviewing edits. **AGPL-3.0**: check the license fits your distribution. |
| Syntax highlighting in `TextArea` | — | `pip install "textual[syntax]"` | Always, when you set `language=`. Without the extra the text is shown without highlighting. |
| Run the app in a browser | — | `textual-serve` | Sharing or remote access |
| Faster geometry with no code change | — | `textual-speedups` | Large layouts. Textual picks it up automatically; `TEXTUAL_SPEEDUPS=0` disables it. No license declared, so check before depending on it. |
| Visual regression tests | Pilot asserts + `save_screenshot` | `pytest-textual-snapshot` (`snap_compare`) | After the design settles |
| Console, live CSS, key inspection | — | `textual-dev` | Debugging (see testing-debugging.md) |

## Minimal usage (verified on 8.2.8)

```python
from textual_fastdatatable import DataTable, ArrowBackend
table = DataTable(data=[("id", "name"), *rows])           # first row = headers
table = DataTable(backend=ArrowBackend.from_records(rows)) # no header row; columns auto-named
# cursor: table.cursor_coordinate.row
```
Build the backend in your data layer and hand it to the widget, so non-UI code does not import widgets.

```python
from textual_autocomplete import AutoComplete
def compose(self):
    yield Input(id="assignee")
    yield AutoComplete("#assignee", candidates=names)   # list[str] or a callable for live candidates
```
It is designed for `Input`. Adapting it to `TextArea` needs private hooks and intercepting keys before the text area handles them; avoid that unless you must.

```python
from textual_textarea import TextEditor
TextEditor(text=source, language="python", use_system_clipboard=False)  # False in tests; read .text
```

```python
from textual_diff_view import DiffView
DiffView("a.py", "b.py", before, after, split=True)    # or: await DiffView.load(path_a, path_b)
```

```python
from textual_serve.server import Server
Server("python app.py").serve()
```

## Don't

- Add a package for something a built-in widget already does adequately (a 200-row table, single-line completion where `suggester` is enough).
- Leave the version unpinned. These packages track Textual closely; pin the pair you tested.
- Assume a package works on your Textual version. Install it beside your pinned Textual and check that pip did not change the Textual version.
