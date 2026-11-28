# Background work, stale results, and in-flight state

## Never block the event loop

Anything that can take more than a few tens of milliseconds (a rule of thumb, not a measured limit) (network, disk, subprocess, parsing a big file, heavy formatting) runs in a worker. A blocked loop freezes keys, paints, and animations together.

```python
@work(exclusive=True, group="search")          # async I/O
async def search(self, generation: int, query: str) -> None: ...

@work(thread=True, exclusive=True, group="export")  # blocking library calls
def export(self, generation: int, snapshot: Rows) -> None:
    ...
    self.call_from_thread(self.export_done, generation, path)
```

- `exclusive=True` cancels earlier workers in the **same group on the same node**. Unrelated jobs need different `group=` names, or they cancel each other.
- **Cancellation does not guarantee freshness.** A cancelled coroutine stops at its next `await`, but a thread worker keeps running until it checks `get_current_worker().is_cancelled`, and messages it already posted still arrive. Check freshness **where results are applied**:

```python
def action_run(self) -> None:
    self.generation += 1
    self.search(self.generation, self.query_one(Input).value)

async def search(self, generation, query):
    rows = await backend.search(query)
    if generation != self.generation:   # superseded; drop silently
        return
    self.show(rows)
```

- Pass workers an **immutable snapshot** of their inputs (the query string, a tuple of rows), not live widgets.
- Handle failure inside the worker, or in `on_worker_state_changed`, and show it in the UI. An unhandled worker error exits the app by default (`exit_on_error=True`).
- Work owned by a screen is cancelled when the screen is removed. App-owned workers are not. When a closing surface has pending work or waiters, settle them explicitly.

## Decide what stays usable during work

| User need during refresh | Pattern |
| --- | --- |
| Old content is meaningless until new arrives | `widget.loading = True`. Note that it **covers the border and title too** and removes focus from the covered widget. Put the border and title on a parent container and set `loading` on the inner widget. |
| Old content stays readable or usable | A **status row sibling** (`height: 1`) that says what is running (`Loading postgres… (previous results shown)`). Keep the data widget and its focus untouched. |
| Long multi-phase work | Progress next to the trigger (`ProgressBar`, a phase label) plus the current attempt's outcome. A failed retry must not leave the old success looking current: `Previous response · retry failed`. |

Make every in-flight state end in a visible outcome: success with counts, empty with a reason, failed with the cause and a key to retry, or cancelled.

## Frequent updates and large data

Keep **fetch, update, and paint costs** separate and measure each one:

- **Fetch:** cap or page at the source. A display cap does not reduce the cost of fetching.
- **Update:** coalesce bursts. Buffer incoming chunks and flush on a timer (for example `set_interval(1/15, self.flush)`; the rate is a starting point, so tune it by measuring) or batch with `with self.app.batch_update():`. For streaming Markdown, `Markdown.get_stream()` batches appends. Await `stream.stop()` before relying on the final content.
- **Paint:** prefer widgets that virtualize (`DataTable`, `RichLog`, `Log`, `OptionList`) over mounting one widget per row. For a tree with thousands of nodes, add children in chunks from the worker side only if measurement shows that the first paint matters more than total time. Chunking improves first-paint latency but costs total time.
- Animations (spinners, busy indicators) should run on their own small timer, independent of the data stream, and should not touch large widgets.

To diagnose slowness, **measure before explaining**: time the handler, count the messages per second, and compare keystroke-to-paint with and without the burst. See [testing-debugging.md](testing-debugging.md#diagnose-slowness). Label anything unmeasured as a hypothesis.
