"""Pilot checks for workspace.py: run with `python -m pytest test_workspace.py`.

Template for grading any Textual app: drive real keys, wait for a condition
(not a fixed sleep) when work is async, assert where the *next* key lands,
and repeat key checks at a cramped size and after a live resize.
"""

import asyncio

import pytest
from textual.widgets import DataTable, Input, OptionList, Static
from workspace import Workspace


async def wait_for(pilot, predicate, seconds=3.0):
    """Poll after each refresh until predicate() is true; fail with context."""
    try:
        async with asyncio.timeout(seconds):
            while not predicate():
                await pilot.pause(0.05)
    except TimeoutError:
        raise AssertionError("condition not reached before timeout") from None


def status(app) -> str:
    return str(app.query_one("#status", Static).render())


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(100, 30), (60, 16)])
async def test_keyboard_flow(size):
    app = Workspace()
    async with app.run_test(size=size) as pilot:
        assert isinstance(app.focused, OptionList)
        await wait_for(pilot, lambda: "12 events" in status(app))  # first source loads on mount
        table = app.query_one(DataTable)
        assert table.row_count == 12 and table.region.height > 2, "rows must be visible, not just present"

        await pilot.press("slash", *"event 1")
        search = app.query_one("#search", Input)
        assert app.focused is search and search.value == "event 1"
        await wait_for(pilot, lambda: "filter" in status(app))

        await pilot.press("escape")  # first Escape clears filter, keeps focus
        assert search.value == "" and app.focused is search
        await pilot.press("escape")  # second returns to sources
        assert isinstance(app.focused, OptionList)


@pytest.mark.asyncio
async def test_empty_and_error_states_are_distinct():
    app = Workspace()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("down", "down")  # idle-worker (empty)
        await wait_for(pilot, lambda: "0 events" in status(app))
        empty = app.query_one("#empty", Static)
        assert empty.display and "no events yet" in str(empty.render())

        await pilot.press("down")  # broken-feed
        await wait_for(pilot, lambda: "✗" in status(app))
        assert app.query_one("#status").has_class("-error") and "retry" in status(app)
        assert "timeout" in status(app)  # the real cause, not just "failed"


@pytest.mark.asyncio
async def test_stale_result_never_lands():
    app = Workspace()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("down", "down")  # db then idle-worker before db finishes
        await wait_for(pilot, lambda: "events" in status(app) and "Loading" not in status(app))
        await pilot.pause(0.5)  # give any superseded load time to (wrongly) land
        assert status(app).startswith("empty"), status(app)


@pytest.mark.asyncio
async def test_live_resize_keeps_focus_and_content():
    app = Workspace()
    async with app.run_test(size=(100, 30)) as pilot:
        await wait_for(pilot, lambda: "12 events" in status(app))
        await pilot.press("tab")
        focused = app.focused
        await pilot.resize_terminal(56, 14)
        await pilot.pause()
        assert app.screen.has_class("-narrow") and app.focused is focused
        assert app.query_one(DataTable).region.height >= 1
        app.theme = "textual-light"  # check a light theme renders without errors
        await pilot.pause()
        app.save_screenshot("narrow-light.svg", path=".")
