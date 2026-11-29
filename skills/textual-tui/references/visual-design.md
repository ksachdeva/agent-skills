# Visual design and density

Start from the four decisions in SKILL.md (reading surface, strongest cue, size budget, owners). Visual choices follow from them.

## Contents
- Frame what the user moves between
- Hierarchy without boxes
- Budget width and height
- Keep essential cues where truncation can't reach
- Make every state distinct
- Review checklist

## Frame what the user moves between

- **Frame persistent tools the user repeatedly crosses between** (editor, results, catalog): aligned one-cell `round` or `solid` borders with the title in the stroke (`border_title`) and secondary metadata in `border_subtitle`. Dim unfocused frames (`$panel`) and brighten the focused one (`$accent`), keeping titles legible in both.
- **Do not frame continuous reading content.** For transcripts, documents, and logs, use unboxed text, a tinted band (`background: $boost`) or a hanging glyph to mark turns, and indentation for secondary material. Reserve frames for interactive boundaries or scrollable exceptions.
- **A frame only earns removal if another focus cue remains.** If you strip inner borders, give one container ownership of the focus frame and verify that keyboard entry shows it.
- One accent color for focus and the primary action. Use semantic colors (`$success`, `$warning`, `$error`) only for status, never decoration.

## Hierarchy without boxes

- Tables: bold headers, **right-aligned numbers**, muted units (`1.2 s` with `s` dim), `zebra_stripes` for wide rows. Show type or kind as a short muted suffix rather than a column of noise.
- Text roles: `$text` for content, `$text-muted` for supporting detail only, `text-style: bold` for the one thing to read first. Muted text must never be the only home for something the user needs next.
- Spacing: `padding: 0 1` inside panes is usually enough. Vertical gaps cost real rows. Treat them as a height budget, and drop them under `-short`.
- Keep headers and chrome minimal. A `Header` is optional when the window title or the pane titles already orient the user. `Footer` is worth its row in keyboard-first apps.

## Budget width and height

Count the real cost: borders (2), padding, scrollbar gutter, margins. Example: a 44-column sidebar in an 80-column terminal can leave about 24 columns of prose.

- Use breakpoint classes for density, not resize handlers:
  ```python
  HORIZONTAL_BREAKPOINTS = [(0, "-narrow"), (90, "-wide")]
  VERTICAL_BREAKPOINTS = [(0, "-short"), (24, "-tall")]
  ```
  ```css
  Screen.-narrow #sidebar { width: 18; }
  Screen.-short .pane { border: none; }     /* compact mode */
  Screen.-short #hint { display: none; }
  ```
- In compact mode, removing frames, outer padding, and tab underlines can roughly double the visible rows. If status lived in a `border_title` or `border_subtitle`, give it an **inline home** too, or it disappears with the frame.
- **Side panels:** dock when side-by-side reference is worth the width. Overlay (`layer`, or toggle `display`) when navigation is brief and the reading position matters. A focused-pane zoom or a sidebar toggle hands the decision to the user.
- **Height:** a two-row tab bar on a 16-row screen can eat most of the data. Keep at least one useful content row visible beyond headings and controls at the cramped size. `TabbedContent` in a bounded container needs `height: 1fr`. Fixed rows (status, toolbar) are `height: 1` siblings.
- Choose form orientation separately from density. Side-by-side panes may want Name / Value stacked to keep the fields wide enough.
- **Use the comfortable width.** Density is a budget in both directions: at 120×35 a list that shows only titles in a 40-column pane next to a mostly empty detail wastes the screen. Add the columns the user compares (status, severity, owner, age) as short, right-aligned or muted fields, and drop them by breakpoint class at narrow widths rather than designing only for the cramped size.
- Reserve a dedicated row for contextual help that changes while typing, so the layout does not bounce.
- **Docked widgets do not count toward `height: auto`.** A container holding only a docked button collapses to zero height. To push one action to the right of a row, use a `width: 1fr` spacer between the widgets instead of `dock`.

## Tables: DataTable widths and cursor

- `DataTable` columns never share leftover width (there is no `1fr` column). With auto widths, one long cell creates a horizontal scrollbar at the cramped width. Compute widths yourself: measure each column's natural width (header and cells), then grow the last column to fill `table.scrollable_content_region.width` or shrink the widest columns down to a minimum. Add columns with `add_column(label, width=...)`, make cells `Text(..., no_wrap=True, overflow="ellipsis")`, and recompute when that width changes (after a resize, and once the table is first shown: a table in a hidden pane measures 0 wide).
- Drop secondary columns below a width threshold rather than squeezing every column to a few characters; show the dropped facts in the detail area.
- Keep at least three data rows visible at the cramped size. A detail area under a table gets `max-height` as a percentage (for example `45%`), and its contents should be compact (one line per item). Offer the full detail in a dialog on Enter.

## Keep essential cues where truncation can't reach

- Put critical status in a **bounded slot or at the start** of a label (`✗ 404 Not Found · /users`), not after a variable-length name.
- Test the **longest realistic label** (long paths, long titles, `Run Selection` vs `Run`) at the cramped width.
- Pair color with a word or glyph (`✓ 200`, `✗ failed`, `● live`). Color only aids scanning.

## Make every state distinct

| State | Show |
| --- | --- |
| Idle / first run | An invitation: what to do first and the key (`Pick a source · / to filter`) |
| Loading | What is running and whether the shown data is previous (`Loading… (previous results shown)`) |
| Success, empty | Structure plus outcome (`0 rows · query ok`, keep headers), with the reason and next action if filtered (`No matches for "x". Esc clears`) |
| Failed | Short **actual** cause from the error (`✗ comments: timeout after 2s · r retry`, not `✗ failed`), what is still valid, and the recovery key, **near the trigger or the content**. Put a long traceback in a scrollable region or behind a key. |
| Historical / stale | A label in place (`History · 2026-11-03 14:02`, `Previous · retry failed`). Disable live-only controls. |

Do not show active-looking actions (Delete, Rename) for content that isn't there. Show validation errors where the user typed and keep the typed value. After transient notifications (`notify`) expire, the screen alone should still explain the state.

Allocate banners (history, offline, read-only) as fixed `height: 1` rows above a `1fr` region, so they do not push controls off-screen.

## Review checklist

Render the populated app at the comfortable and cramped sizes, after a live resize, and in a light and a dark theme:

1. Can you tell in one glance what is focused and where the primary content is?
2. Is at least one useful content row visible at the cramped size? Are the focused control and its result visible together?
3. Did any label, badge, button, or status clip? Check the longest real value.
4. Are idle, loading, empty, failed, and historical visibly different, each with a next action?
5. Does every colored cue also carry a word or glyph, and is it readable in the light theme?
