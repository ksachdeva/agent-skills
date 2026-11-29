# Keyboard, focus, and discovery

## Bindings

- Declare `BINDINGS` on the widget or screen whose context they belong to. Bindings on a focused widget take precedence over its ancestors. Keep app-level bindings for truly global actions (quit, help, palette, theme).
- Give bindings short descriptions so `Footer` documents what works *here*. Hide noise with `show=False`. Keep the footer to the handful of actions the user needs next.
- Single-letter bindings are fine in lists and tables. When an `Input`/`TextArea` is focused, printable keys type into it, so text-entry contexts need modifier or function keys.
- `priority=True` only for keys that must work everywhere (for example Ctrl+Q). Priority bindings pre-empt the focused widget, including text inputs.
- Command palette (`ctrl+p` by default): register commands with a `Provider` for discoverability of actions without a key. Disable it (`ENABLE_COMMAND_PALETTE = False`) in very small apps where it adds noise.

## Focus

- **Make the focused pane obvious.** `:focus` / `:focus-within` change the border color or title weight. Reserve the cells: give the unfocused state a same-width border (`border: round $panel` → `round $accent`, or `border: blank` → `heavy`) so focus never shifts the layout. `scrollbar-gutter: stable` does the same for scrollbars.
- `can_focus=False` on mouse-only affordances (a Send button next to a URL input) keeps them out of the Tab order.
- Set the initial focus in `on_mount` (or `AUTO_FOCUS` on a screen). Check that the **first keyboard entry** into each pane shows both the frame and a cursor.
- **`widget.focus()` is deferred.** It runs after pending messages. A request made while the target or an ancestor is `disabled` (or `loading`) is silently dropped. Reveal and enable first, then focus. If the reveal completes later, use `self.call_after_refresh(widget.focus)`. `display: none` hides a widget but does not by itself prevent focus.
- **One owner decides the focus destination.** When a pane closes for different reasons (Escape, selection committed, toggled), the handler for that *intent* sets focus once. A queued `Hidden` message handler that also moves focus will override it. Test the settled focus after `await pilot.pause()`.
- **`AUTO_FOCUS = None` on a screen means "inherit the app's"**, and the app default focuses the first focusable widget (often a tab bar). Use `AUTO_FOCUS = ""` to turn it off when the screen focuses its content after loading.

## Switching panes: TabbedContent and ContentSwitcher

Verified on Textual 8.2.8. Switching a pane while the focused widget sits in the pane being hidden is the most common source of focus that lands somewhere surprising, or flickers back:

- A widget in a pane that is not shown yet will not take focus; `focus()` on it is dropped.
- Hiding a focused widget later triggers Textual's focus reset (`_on_hide` → `blur` → `_reset_focus`), which picks a replacement *after* your own `focus()` call.
- Focusing a widget inside a `TabPane` posts `TabPane.Focused`, and `TabbedContent` then **sets `active` to that pane**. A stale focus event from the old pane can switch the tab back.

Reliable sequence when switching programmatically and moving focus into the new pane:

```python
def show_tab(self, tab: str, target: Widget | None = None) -> None:
    tabs = self.query_one(TabbedContent)
    if tabs.active == tab:
        self.call_after_refresh(self._focus_in, tab, target)
        return
    self.screen.set_focus(None)          # nothing focused in the pane about to hide
    self._pending = (tab, target)
    tabs.active = tab

@on(TabbedContent.TabActivated)
def _activated(self, event: TabbedContent.TabActivated) -> None:
    if self._pending and self._pending[0] == event.pane.id:
        tab, target = self._pending
        self._pending = None
        self.call_after_refresh(self._focus_in, tab, target)
```

Do not assign `tabs.active` directly from a handler and then call `focus()` in the same turn. The same rules apply to a `ContentSwitcher` you drive yourself. These bugs are timing-dependent: run the focus tests several times, under the project's normal test runner, before trusting a pass.

## Escape unwinds one layer at a time

Escape should back out in order: clear the filter, close the picker or overlay, return to the main pane. Each press does one visible thing. Never quit the app from Escape.

## Modals and results

```python
class Confirm(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Cancel")]
    def action_cancel(self) -> None:
        self.dismiss(False)        # not app.pop_screen(): that leaves waiters pending

def delete(self) -> None:
    def done(ok: bool | None) -> None:
        if ok:
            ...   # remove the record; the list keeps focus because it opened the dialog
    self.push_screen(Confirm(), done)
```

- **Let Textual return focus.** When a modal is dismissed, focus goes back to the widget that had it when the modal opened (verified on 8.2.8). The user opened the dialog from somewhere and expects to land there again, so do not override this with a fixed target such as "always the list". Move focus yourself only when the opener no longer exists or no longer makes sense (its record was deleted, the pane was hidden, the action switched views), and then choose the nearest sensible place.

- Type the result (`ModalScreen[T]`) and make Cancel a real result (`None`/`False`). `push_screen_wait` must run inside a worker.
- Put the **safe choice first and focused** in destructive confirms. Allow arrow keys between buttons.
- Keep dialogs bounded: title, short cause, actions. Wrap or scroll long details (paths, tracebacks) in their own region so the buttons stay on screen at 60×20.

## Choosing a discovery surface

| User intent | Surface |
| --- | --- |
| Already knows the destination | Command bar or omnibox: path, URL, or alias, all going through the same actions as shortcuts |
| Wants a control visible on screen | Spatial jump: overlay key badges on laid-out widgets, then focus the choice |
| Looking for a saved object by name | Palette over domain records (`CommandPalette` provider or a filtered `OptionList` modal) reusing the normal open action |
| Something inside the active result | Contextual picker that captures the target when opened and **rechecks it when committing** |
| Inserting a suggestion while typing | In-flow picker *between* the transcript and the editor (an `Input` + `OptionList`). Selecting inserts without submitting. Tie the result to the draft revision. |

Pickers attached to an editor near the bottom of a short terminal can have focus while being offscreen. Budget their height together with the editor's, and test at the cramped height that the query and at least one option are **visible**.
