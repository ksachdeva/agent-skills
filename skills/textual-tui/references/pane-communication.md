# How panes communicate and where new features plug in

## Default: the screen mediates

Siblings do not import or query each other. A child **posts a typed message upward**. The screen (or app) handles it and **calls methods or sets reactives downward** on the other children.

```python
class ResultList(Widget):
    class Opened(Message):
        def __init__(self, record_id: str) -> None:
            self.record_id = record_id
            super().__init__()

class MainScreen(Screen):
    @on(ResultList.Opened)
    def open_record(self, event: ResultList.Opened) -> None:
        self.query_one(DetailPane).show(self.store.get(event.record_id))
```

Why: a new pane, such as a second result view, is then a new child plus one handler on the mediator. Neither sibling has to be rewritten. Use `@on(Message, "#selector")` to scope a handler to one child when several children emit the same message.

- Call `event.stop()` when a widget fully handles its own message and ancestors should not react again.
- Messages carry **IDs or immutable snapshots**, not live widgets. A receiver that holds a widget reference outlives that widget's mount.
- For one-to-many broadcasts to transient listeners (for example "environment changed"), a `Signal` works. Unsubscribe in `on_unmount`, because removed subscribers otherwise linger until the next publish.

## Route keyboard commands through actions

Shortcuts, the command palette, buttons, and typed commands should call the **same action** (`action_open`, `action_reload`). Then remapping a key or adding a palette entry never forks the behavior.

```python
BINDINGS = [Binding("ctrl+o", "open_location", "Open", id="open")]  # id lets users remap via keymap
```

Add `Binding(..., id=...)` when users may remap keys. `App.set_keymap({"open": "f3"})` applies to widgets mounted later too. Give each priority level its own ID, because mixed priorities cannot share one.

## Give the next feature a narrow seam

- **Direct action first.** For a one-off feature, write a method on the mediator. Add a protocol, capability, or registry only when two real variants share the same interaction (for example several result-card kinds that all support copy and expand).
- **Capability seam.** When variants do exist, let the item *declare* what it supports (`can_copy`, `actions() -> list[...]`). The existing workspace keeps ownership of focus, cursor, and confirmation. Extensions should never look up distant screen widgets.
- **Content plus provenance together.** If a result pane can show live, cached, and historical data, deliver one object such as `Result(source="history", at=..., body=...)`. Do not make callers set a label before updating a reactive. Disable controls that only make sense for live data, and label historical output in place.
- **Share domain logic, decide separately where it runs.** Formatting and serialization that a CLI and the TUI share should be plain functions with tests. Calling them from the UI still blocks the loop unless they run in a worker.

## Overloaded keys

When one key means different things in different contexts (Enter submits vs. inserts a newline; Enter selects in an open dropdown), decide **before dispatch**. Use `check_action()` on the owner to enable or disable an action (return `None` to show it greyed out in the footer), and call `self.refresh_bindings()` when the condition changes. Do not add a priority binding that consumes the key and does nothing. Test both meanings with the actual focused widget, and check that the footer hint matches.
