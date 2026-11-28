"""Keyboard-first master/detail workspace (verified on Textual 8.2.8).

Shows: screen-as-mediator, stable record IDs, latest-only results with a
generation check, a status row that keeps old data readable, distinct
empty / failed / loading states, reserved focus borders, and a narrow layout.

Run: python workspace.py
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import DataTable, Footer, Input, OptionList, Static
from textual.widgets.option_list import Option


@dataclass(frozen=True)
class Source:
    id: str
    name: str


SOURCES = [
    Source("api", "api-gateway"),
    Source("db", "postgres"),
    Source("empty", "idle-worker"),
    Source("bad", "broken-feed"),
]


async def fetch_rows(source_id: str, query: str) -> list[tuple[str, str, str]]:
    """Stand-in for slow I/O. Keep domain work free of widgets."""
    await asyncio.sleep(0.3)
    if source_id == "bad":
        raise ConnectionError("feed unreachable (timeout after 5s)")
    if source_id == "empty":
        return []
    rows = [(f"{i:02}:00", "WARN" if i % 3 == 0 else "INFO", f"{source_id} event {i}") for i in range(12)]
    return [r for r in rows if query.lower() in r[2].lower()]


class SourceList(OptionList):
    """Owns nothing but selection; reports the record ID, not the row index."""

    class Chosen(Message):
        def __init__(self, source_id: str) -> None:
            self.source_id = source_id
            super().__init__()

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        if event.option.id:
            self.post_message(self.Chosen(event.option.id))


class Workspace(App[None]):
    CSS = """
    Screen { layout: vertical; }
    #body { height: 1fr; }
    #sources { width: 24; height: 1fr; border: round $panel; }
    #results-pane { width: 1fr; border: round $panel; }
    #sources:focus, #results-pane:focus-within { border: round $accent; }
    #search { border: none; height: 1; padding: 0 1; background: $boost; }
    #status { height: 1; padding: 0 1; color: $text-muted; }
    #status.-error { color: $text-error; text-style: bold; }
    #empty { height: 1fr; content-align: center middle; color: $text-muted; display: none; }
    #results { height: 1fr; }
    Screen.-narrow #sources { width: 16; }
    Screen.-short #status { display: none; }
    """

    BINDINGS = [
        Binding("slash", "focus_search", "Filter"),
        Binding("r", "reload", "Reload"),
        Binding("escape", "unwind", "Back", show=False),
    ]

    # Public breakpoints toggle classes on the Screen as the terminal resizes.
    HORIZONTAL_BREAKPOINTS = [(0, "-narrow"), (70, "-wide")]
    VERTICAL_BREAKPOINTS = [(0, "-short"), (12, "-tall")]

    source_id: reactive[str | None] = reactive(None)
    generation = 0

    def compose(self) -> ComposeResult:
        with Horizontal(id="body"):
            yield SourceList(*[Option(s.name, id=s.id) for s in SOURCES], id="sources")
            with Vertical(id="results-pane"):
                yield Input(placeholder="/ filter events", id="search")
                yield Static("Pick a source", id="status")
                yield DataTable(id="results", cursor_type="row", zebra_stripes=True)
                yield Static("", id="empty")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#sources").border_title = "Sources"
        self.query_one("#results-pane").border_title = "Events"
        self.query_one(DataTable).add_columns("Time", "Level", "Message")
        self.query_one("#sources", OptionList).focus()

    @on(SourceList.Chosen)
    def choose(self, event: SourceList.Chosen) -> None:
        self.source_id = event.source_id

    def watch_source_id(self) -> None:
        self.action_reload()

    @on(Input.Changed, "#search")
    def filter_changed(self) -> None:
        self.action_reload()

    def action_reload(self) -> None:
        if self.source_id is None:
            return
        self.generation += 1
        query = self.query_one("#search", Input).value
        self.set_status(f"Loading {self.source_id}…  (previous results shown)")
        self.load(self.generation, self.source_id, query)

    @work(exclusive=True, group="load")
    async def load(self, generation: int, source_id: str, query: str) -> None:
        try:
            rows = await fetch_rows(source_id, query)
        except Exception as error:  # noqa: BLE001 - surface any failure to the user
            if generation == self.generation:
                self.set_status(f"✗ {source_id}: {error}  · r to retry", error=True)
            return
        # Cancellation stops awaits, but freshness is checked where results land.
        if generation != self.generation:
            return
        self.show_rows(source_id, query, rows)

    def show_rows(self, source_id: str, query: str, rows: list[tuple[str, str, str]]) -> None:
        table = self.query_one(DataTable)
        empty = self.query_one("#empty", Static)
        table.clear()
        for row in rows:
            table.add_row(*row)
        has_rows = bool(rows)
        table.display = has_rows
        empty.display = not has_rows
        if not has_rows:
            hint = f'No events match "{query}". Esc clears the filter.' if query else "This source has no events yet."
            empty.update(hint)
        self.set_status(f"{source_id} · {len(rows)} events" + (f' · filter "{query}"' if query else ""))

    def set_status(self, text: str, error: bool = False) -> None:
        status = self.query_one("#status", Static)
        status.update(text)
        status.set_class(error, "-error")

    def action_focus_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_unwind(self) -> None:
        """Escape peels one layer at a time: clear filter, then return to sources."""
        search = self.query_one("#search", Input)
        if search.has_focus and search.value:
            search.value = ""
        else:
            self.query_one("#sources", OptionList).focus()


if __name__ == "__main__":
    Workspace().run()
