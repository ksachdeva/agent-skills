# Where state belongs

Put each piece of state with the code that **mutates** it. Other surfaces get a read-only projection or a message. Most cross-pane bugs come from two widgets that each think they own the same value.

## Contents
- Choose an ownership shape
- Identity, not index
- Drafts and editing lifetime
- Several documents or results
- Reactives: when and how

## Choose an ownership shape

| Situation | Shape | Stops fitting when |
| --- | --- | --- |
| One surface changes the content; others show it (an outline of a document, a tree and an editor over one catalog) | **One model, many projections.** The owner regenerates projections. Siblings never query each other to rebuild the model. | A second surface needs to *edit* it. |
| Two editors show the same data (a form and a raw text view) | **Shared core value plus private extras.** Compare the shared projection by equality, and keep surface-only details (spelling, disabled rows) local. Mark the origin of each edit so hydration does not echo back. | A third surface can write. Revisit ownership then. |
| Many documents, one visible at a time, and each heavy to mount | **One live widget, per-document state records** (text, selection, scroll, undo) saved and restored when switching. | Interaction state is hard to capture, or several must be visible at once. |
| Several results the user flips between | **One mounted pane per result** (dynamic `TabbedContent` keyed by a stable pane ID). Each keeps its own cursor and scroll. | Memory, or a large number of panes. Then mount lazily on first activation. |
| Independent sessions that keep working in the background | **Separate screens or modes**, each owning its widget tree and work. Share only summary metadata. | A "tab" that only swaps a record in an identical view. Use per-record state instead. |

Navigation history belongs to whatever moves Back and Forward, usually the reader or viewer. A sidebar that lists the history is a projection. A bookmark list it fully manages can own its own CRUD.

## Identity, not index

Carry the **record ID** (or the model object) through messages and list options. Do not use a row index. Lists re-sort, filter, and refresh.

```python
OptionList(*[Option(rec.title, id=rec.id) for rec in records])
# DataTable: table.add_row(*cells, key=rec.id); later table.get_row_index(rec.id)
```

When rebuilding a list after a refresh, restore the highlight by ID: `option_list.highlighted = option_list.get_option_index(saved_id)`. Fall back to a sensible neighbor if the record is gone.

## Drafts and editing lifetime

Separate three things: **which record** is loaded, **how long an edit lives**, and **how often outside updates arrive**.

- Hidden branches of a form (for example a `ContentSwitcher` between body types) may keep the user's experiments while the same record stays open. Reset them when a *different* record loads. Serialize only the visible branch.
- External refreshes (file watchers, live data) must not overwrite a field the user is editing. Defer the population until the field loses focus or the edit is committed, and show that newer data is waiting.
- Keep undo history with the owner of the session, not with a transient modal.

## Several documents or results

When a result or document is updated by a stream of snapshots, keep the **outer identity stable** (one keyed widget per item) and update interactive children in place. Recomposing an item resets child focus, scroll, and manual expand or collapse choices. If the user can override something, such as a collapsed disclosure, store that override at the owner and reapply it. Do not let the next snapshot silently undo it.

Viewport, logical selection, and keyboard focus are three different states. Decide what each transition changes, for example whether "jump to end" resumes following new output, and test the *next update*, not just the key press.

## Reactives: when and how

- Use `reactive` for state that should trigger a refresh or a `watch_*` side effect. Use `var` when you need a watcher but no repaint.
- Watchers run synchronously on assignment (after validation). Keep them small: update projections and post messages. Do not do I/O in a watcher. Start a worker instead.
- For mutable containers (lists, dicts), reassign the value or call `self.mutate_reactive(Cls.attr)` after an in-place change. Otherwise watchers do not fire.
- `data_bind()` passes a parent reactive down to a child reactive one way. It suits pure projections. For anything the child edits, use messages back to the owner.
