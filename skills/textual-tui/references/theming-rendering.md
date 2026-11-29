# Theming, contrast, and custom rendering

## Use theme variables everywhere

Style with Textual's semantic variables so every built-in and custom theme works:

- Surfaces: `$background`, `$surface`, `$panel`, `$boost` (a translucent lift)
- Accents: `$primary`, `$secondary`, `$accent`
- Status: `$success`, `$warning`, `$error`
- Text roles: `$text`, `$text-muted`, `$text-disabled`, `$text-primary`, `$text-warning`, `$text-error`, …
- Variants: `$primary-lighten-1`, `$error-darken-2`, `$primary-muted`, `$foreground-muted`, …

Set the theme with `self.theme = "textual-light"` (the old `App.dark` is gone). Register a custom theme with `self.register_theme(Theme(name=..., primary=..., ...))`. Check `self.current_theme.dark` when you need to know whether the theme is light or dark.

## Foreground and background are a pair

A role name alone does not guarantee contrast. In a measured 8.2.8 check, `$text-warning` on a `$warning` fill was about 1.2–2.2:1 (unreadable) across Dark, Light, and Nord, while `color: auto` on the same fill was 10.7:1 or better. `$text-warning` on `$surface` dropped to about 3:1 in Light.

- **Filled badge or pill:** `background: $warning; color: auto;` (auto picks black or white for contrast), or a deliberately paired foreground.
- **Status text on a surface:** a `$text-*` role on `$surface`/`$panel`. Then inspect it in a light theme.
- Never hard-code a color like `yellow` for a state. It can be about 1:1 on a light background.
- Very subtle surface tints (2–3 RGB steps) do not separate regions on their own. Add alignment, a label, or a border.

## Rich renderables and custom widgets

- Prefer `Static`/`Label` with `Content` or markup that uses theme variables: `Content.from_markup("[$accent]GET[/] /users")` or the markup string `"[$text-success]✓[/] done"`. These resolve against the current theme.
- When you must build Rich `Text`/`Style` objects with concrete colors (a highlighter, a syntax token map), **derive them from `self.app.current_theme`** and rebuild on theme change. Rich spans already mounted keep their old colors otherwise:
  ```python
  def on_mount(self) -> None:
      self.watch(self.app, "theme", self.restyle, init=False)
  def restyle(self, _theme: str) -> None:
      self.refresh_labels()   # regenerate captured Rich labels from current_theme
  ```
- Map domain tokens (HTTP method, log level, SQL type) to **one semantic role each**, with a fallback to a standard role, and use that mapping in every renderer (tree labels, tables, option lists, TCSS classes). Keep the text readable without the color.
- A custom widget should start as `render()` returning `Content`/a string, sized by CSS. Override `render_line()` (a Line API with `Strip`s) only when profiling shows that rendering many rows is the bottleneck, as in a virtualized custom list or grid.
- Animate small things on their own timer (`set_interval`) and refresh only the widget that changed (`self.refresh()`), not the screen.

## Custom themes and the DataTable cursor

- A custom `Theme` sets `block-cursor-foreground` / `block-cursor-background` (directly or by default). The focused `DataTable` cursor uses those, so a dark cursor foreground on a tinted row can make the selected row unreadable. Set the cursor explicitly: `#table:focus > .datatable--cursor { background: $primary-muted; color: $text; }`, and the same for the unfocused cursor.
- By default the cursor's CSS color overrides colored cells (status badges lose their color on the selected row). Pass `cursor_foreground_priority="renderable"` to keep the renderable's colors and use the CSS color only for plain text.
- Check custom themes for the variables that built-in widgets rely on (`footer-key-foreground`, `border`, `border-blurred`, scrollbar colors) and set them in `Theme.variables` when the defaults clash.

## Theme-change checklist

Switch the theme while the app runs (`ctrl+p` → "Theme", or `app.theme = ...` in a test) and check custom Rich labels, badges, selected or focused rows, and the command palette. Then repeat the visual review in one light and one dark theme.
