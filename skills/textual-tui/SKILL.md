---
name: textual-tui
description: Design, build, extend, debug, and test Python terminal UIs with Textual (textual.app, widgets, TCSS, workers, screens, Pilot). Use this whenever the user is working on a Textual app or asks for a Python TUI, terminal dashboard, keyboard-first workspace, or multi-pane terminal tool, including when they are adding a feature to an existing Textual app, fixing focus, key binding, layout, resize, or theme problems, making a slow or janky TUI responsive, or writing run_test/Pilot tests, even if they do not say "Textual" explicitly.
compatibility: Verified against Textual 8.2.8 (Python 3.12+). Examples need only `textual`; tests need `pytest` and `pytest-asyncio`.
---

# Textual TUI

Build Textual apps that look deliberate, stay responsive, and make the *next* feature easy. Built-in widgets usually suffice. Write custom code only when a concrete need is unmet, and keep it local.

## Workflow

### 1. Before writing code, settle four things

Write them down in a short comment or in your reply. They drive every later choice.

1. **Primary reading surface.** What does the user spend most of their time reading or comparing? That surface gets the most space and the clearest framing.
2. **Strongest cue.** Which action or status must never be missed, such as the focused pane, a failed request, or the selected record? Give it a bounded slot that survives truncation.
3. **Size budget.** Comfortable size (for example 120×35) and cramped size (for example 60×16 or 80×24). Decide which elements yield first, and keep at least one useful content row visible beyond the headings and controls.
4. **State owners.** For each piece of state (records, selection, drafts, in-flight work), decide which object changes it. Other widgets get a projection or a message. Do not let them reach across the tree.

### 2. Choose the structure by decision

Read only the reference that matches the decision you face. Some apply to almost every real app; read them before writing the code they govern, not after a bug appears:

- The app has **tabs, a `ContentSwitcher`, modals, or loads content after mount** → read `keyboard-focus.md` first. Programmatic pane switches plus focus are the most common timing bug.
- The app shows a **`DataTable`** → read the table section of `visual-design.md` and the cursor section of `theming-rendering.md`.
- You **register a custom theme** → read `theming-rendering.md`.

| Decision | Reference |
| --- | --- |
| Where state lives, identity vs. index, drafts, and several documents or results | [references/state-ownership.md](references/state-ownership.md) |
| How sibling panes talk, and where a new feature plugs in | [references/pane-communication.md](references/pane-communication.md) |
| Slow I/O, workers, stale results, loading vs. status rows, burst updates | [references/background-work.md](references/background-work.md) |
| Bindings, focus order and return, Escape, modals, palettes and pickers, switching tabs or panes and focusing inside them | [references/keyboard-focus.md](references/keyboard-focus.md) |
| Hierarchy, borders, density, narrow and short sizes, empty, busy, and error states, DataTable column widths | [references/visual-design.md](references/visual-design.md) |
| Theme variables, contrast, Rich renderables, custom widgets, custom themes and the DataTable cursor, theme changes | [references/theming-rendering.md](references/theming-rendering.md) |
| Pilot tests, resize checks, screenshots (including SVG → PNG for review), dev console, perf diagnosis | [references/testing-debugging.md](references/testing-debugging.md) |
| About to build a custom widget for large tables, a code editor, dropdown completion, diffs, syntax highlighting, or browser serving | [references/third-party-packages.md](references/third-party-packages.md) |

[examples/workspace.py](examples/workspace.py) is a small, complete, runnable app that applies most of these decisions. [examples/test_workspace.py](examples/test_workspace.py) shows how to test it. Read both before scaffolding a new app or screen, and copy patterns from them rather than inventing scaffolding.

**Redesigning an existing app's look?** Restructure the hierarchy (what is framed, what is the reading surface, where status and actions live) before touching colors. Palette or spacing passes on a weak structure rarely satisfy the user.

### 3. Build with these defaults

- **Composition:** `compose()` with standard containers (`Horizontal`, `Vertical`, `VerticalScroll`, `Grid`) and built-in widgets. Put styles in `CSS`/`CSS_PATH` using theme variables (`$primary`, `$panel`, `$text-muted`, `$error`, …), not hard-coded colors.
- **Sizing:** `1fr` for the primary surface; fixed `height: 1` for status, hint, and toolbar rows. Give any `TabbedContent` that shares a bounded container with fixed rows `height: 1fr`, because its default `auto` height clips siblings. Use `HORIZONTAL_BREAKPOINTS`/`VERTICAL_BREAKPOINTS` to switch density by class instead of writing resize handlers.
- **Messages up, methods down.** A child posts a typed `Message` that carries a record ID. The screen or app mediates and calls methods or sets reactives on other children.
- **Background work:** `@work(exclusive=True, group=...)` for I/O. Check freshness (generation or request ID) where results are applied. Never block the event loop.
- **Live or frequent updates:** never `clear()` and re-add rows per update, even when the order changes; a rebuild costs time on every message and resets the cursor and scroll the user relies on. Record updates as they arrive, then flush on a short timer (`set_interval`) inside `batch_update()`: `update_cell(row_key, col_key, value)` for changed rows, `add_row(..., key=...)`/`remove_row` for new or gone ones, then `table.sort(...)` if the order matters, and restore the cursor by row key (`move_cursor(row=table.get_row_index(key))`).
- **Keys:** `BINDINGS` with short descriptions so `Footer` documents them. Make Escape back out one layer at a time. After a modal or picker closes, focus returns to the widget that opened it; keep that unless the opener is gone, and test where the next key lands from each place the modal can be opened.
- **States:** design idle, loading, empty-success, failed, and stale or previous as visibly different states. Each says what happened and what to do next. A failure message carries the real cause from the exception, not just "failed", because the cause is what tells the user whether retrying will help: `self.set_status(f"✗ {name}: {error} · r to retry", error=True)` (see `examples/workspace.py`).
- **Cramped size:** the primary list or table keeps at least three visible rows; secondary panes (detail, history) shrink, stack below, or move behind a key first.
- **Density:** fill the comfortable size with information, not padding. A primary list or table at 120 columns should show the fields the user compares (ID, title, plus status, severity, owner, age as short columns), and let breakpoints drop the secondary columns at narrow widths. Large empty areas at the comfortable size mean the primary surface is under-used.

Avoid abstraction the app does not yet need, such as plugin registries, base classes for a single subclass, or a global event bus. Add a seam when a second real variant appears.

### 4. Verify behavior, not just that it runs

Spend verification where bugs actually hide. The essential checks catch most real defects; do them every time, in the tests you ship rather than in throwaway scripts.

**Essential** (in your `run_test()` + `Pilot` tests; template: [examples/test_workspace.py](examples/test_workspace.py)):

- The main keyboard path end to end with real key presses, including where the **next** keystroke lands after each transition (modal close, picker commit, Escape).
- Async results through a polled condition, not a fixed sleep. Make the fake backend controllable so a test can finish an older request *after* a newer one and assert that the newer result stays.
- One test at the cramped size, plus a live `pilot.resize_terminal(...)` that asserts the focused widget, any open picker, and the status row are inside the visible screen region.
- Failed and empty states: assert that the cause and the recovery key are on screen.

**Then look once:** render a text dump at the comfortable and cramped sizes (see [testing-debugging.md](references/testing-debugging.md#look-at-the-rendered-output)) and check hierarchy, the focus cue, clipped labels, and unused space.

**Optional** (do it when the app has the matching risk): a light-theme render or a live theme switch when you use Rich markup, colors in Python, or custom render code; SVG screenshots when judging color; a loop-gap heartbeat when there is a fast feed or heavy formatting. Say which claims you verified headlessly and which need a real terminal (key delivery, paint timing).

### 5. When extending an existing app

Read its state owners and message flow first. Reuse its patterns and existing panes. Add the new view at the mediator, keep the existing bindings working, and extend the existing tests rather than replacing them. Confirm that the extension does not hide essential status or controls at the cramped size.
