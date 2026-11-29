# Testing and debugging

## Contents
- Pilot tests that prove behavior
- Look at the rendered output
- Debug an interaction
- Diagnose slowness

## Pilot tests that prove behavior

`App.run_test(size=(w, h))` gives a headless app and a `Pilot`. With `pytest-asyncio`, mark tests `@pytest.mark.asyncio`. A complete template is in [../examples/test_workspace.py](../examples/test_workspace.py).

```python
async with app.run_test(size=(100, 30)) as pilot:
    await pilot.press("slash", *"error", "enter")   # real key routing, not direct handler calls
    await pilot.pause()                              # let queued messages, including focus, settle
    assert app.focused is app.query_one("#results")
    await pilot.resize_terminal(60, 16)              # live resize
    await pilot.pause()
```

- **Assert where the next key lands**, not only `app.focused`: press a key and check which widget changed.
- **Wait for conditions, not durations.** Poll after `pilot.pause(0.05)` until a status or row count appears, with a timeout. Or make the fake backend controllable (an `asyncio.Event`) so the test decides when work finishes.
- **Inject the backend.** Pass a fake fetch or stream function to the app's constructor so tests can make it slow, empty, failing, or bursty.
- **Test stale results:** start A, start B, let A finish last, and assert that B's result is shown.
- **Size matrix:** parametrize over a comfortable and a cramped size, and do one live resize while a pane or picker is open. Assert that the regions you need are visible (`widget.region` intersects `screen.region`, height ≥ 1), not just present in the DOM.
- **State matrix:** render empty, failed, and loading. Assert that the message and the recovery key are on screen.
- **Themes:** set `app.theme = "textual-light"` in one test and render.
- `pilot.click("#id")` exists for mouse paths. Keep keyboard paths primary.
- Snapshot testing (`pytest-textual-snapshot`, `snap_compare`) catches visual regressions once the design is settled.
- **Load the real stylesheet in test apps.** A minimal `App` that pushes your screen without `CSS_PATH` lays out with default styles, so region and visibility assertions pass or fail for the wrong reasons. Point `CSS_PATH` at the absolute path of the app's `.tcss`.
- **Annotations are evaluated at runtime.** Textual inspects the signature of callbacks passed to `call_after_refresh`/`call_later` and of message handlers. A type imported only under `TYPE_CHECKING` and used in such a signature raises `NameError` when the callback runs. Import it at runtime.
- **Type narrowing in tests:** after `assert isinstance(app.focused, X)`, mypy keeps the narrowed type, and a later `assert app.focused is y` fails type checking as a "non-overlapping identity check". Read focus through a small helper function that returns `Widget | None`.
- Focus and timing bugs can pass in isolation and fail in the full run. After changing focus logic, run the suite several times with the project's runner.

## Look at the rendered output

Text dump of the screen, for quick review in a terminal or a log:

```python
for strip in app.screen._compositor.render_strips():   # private, but handy for a review
    print(strip.text)
```

Public alternatives: `app.save_screenshot("shot.svg")` or `app.export_screenshot()` (SVG) inside `run_test`. Open the SVG in a browser to judge colors and focus.

When no browser is available (for example, an agent that can only view raster images), convert the SVG to PNG with `resvg-py`, which needs no system libraries. The SVG asks for Fira Code; substitute a monospace font that is installed:

```python
import resvg_py   # uvx --with resvg-py python to_png.py
data = svg_path.read_text().replace("Fira Code", "DejaVu Sans Mono")
png = resvg_py.svg_to_bytes(svg_string=data, font_dirs=["/usr/share/fonts/truetype/dejavu"],
                            monospace_family="DejaVu Sans Mono")
svg_path.with_suffix(".png").write_bytes(bytes(png))
```

Keep a small render script that builds the app with fake data and saves the comfortable, cramped, and narrow sizes in a light and a dark theme, then look at every image after each visual change.

Review each shot against the checklist in [visual-design.md](visual-design.md#review-checklist). A test that passes with the key path working can still hide a picker offscreen, a clipped status, or an unreadable light-theme badge.

**Headless limits:** Pilot injects keys after terminal decoding and does not measure paint. Verify in a real terminal (`python app.py`, or `textual run --dev app.py`) when a claim depends on terminal key delivery (Alt and Ctrl combos, `textual keys` shows what arrives), real paint timing, or mouse and terminal quirks. State which claims you verified only headlessly.

## Debug an interaction

Loop: **reproduce → trace the key, action, and state change → fix the owner of the transition → prove the next user action with a test.**

1. Record the size, active screen, initial focus, exact keys, and expected vs. actual result.
2. Run with the dev console (`pip install textual-dev`). In two terminals:
   ```sh
   textual console -v          # -v shows key and event routing; -x EVENT filters noise
   textual run --dev app.py
   ```
   `self.log(...)` / `from textual import log` and `print` appear in the console. Log the action received, the focused widget ID, the target's `disabled`/`display`/`focusable`, and both sides of any worker or message handoff.
3. With `CSS_PATH = "app.tcss"` and `--dev`, edits to the external TCSS reload live. Isolate layout bugs at the reported size.
4. Common causes: focus requested before the pane was enabled; a later queued handler moving focus again; a binding shadowed by the focused widget; a priority binding consuming a key; `auto` height pushing siblings out; an exclusive worker group shared by unrelated jobs.
5. Write a Pilot test that fails before the fix and passes after.

## Diagnose slowness

Measure first, and label anything unmeasured as a hypothesis.

- **Is the loop blocked?** Run a `set_interval(0.05, ...)` heartbeat that records the gap between ticks. Gaps well above the interval (around 100 ms is a common rule of thumb, not a measured limit) suggest blocking work on the loop. Move it to a worker.
- **Too many updates?** Count messages and refreshes per second during the burst. Coalesce with a buffer and a timer flush, or with `batch_update()`.
- **Expensive paint?** Time `render()`/`render_line()`. Check for one widget per row where a virtualized widget would do, and for recomposition of large subtrees on each update.
- Report first-paint, worst stall, and total completion separately. Chunking often improves the first number and worsens the third.
