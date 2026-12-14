# Magik Text Cleanup

Extract this folder into ComfyUI/custom_nodes/ and restart ComfyUI.
Find **Magik Text Cleanup** under **adaptiveprompts/processing**.

Cleans a prompt string through a fixed pipeline: LoRA tags, newlines, empty comma
sections, stray brackets, duplicate tags, then whitespace. Feed it any STRING source
(CLIP Text Encode, a prompt node) and read the cleaned `STRING` output.

- **string** (STRING): text to clean.
- **cleanup_commas** (boolean, default on): removes leading/trailing commas and
  collapses empty `,,` sections.
- **cleanup_whitespace** (boolean, default on): strips edges, collapses runs of
  spaces/tabs, normalizes spacing after commas to `", "`.
- **remove_lora_tags** (boolean, default off): deletes `<lora:...>` tags entirely.
- **cleanup_newlines** (combo `false` / `space` / `comma`, default `false`): replaces
  `\n` with a space or `", "`.
- **remove_empty_lines** (boolean, default off): drops blank lines.
- **fix_brackets** (combo `false` / `(parenthesis)` / `[brackets]` / `([both])`,
  default `([both])`): removes only unpaired brackets/parentheses; valid pairs stay.
- **remove_duplicates** (boolean, default off): case-insensitive duplicate-tag removal
  on comma-separated tags. `tag`, `(tag)`, `[tag]` and `(tag:1.2)` count as the same
  tag; the first position is kept and filled with the highest-weight variant
  (`(x)` = 1.1, `[x]` ≈ 0.91, `(x:w)` = w; nested wrappers multiply, `((x))` = 1.21).
  Commas inside `(...)`/`[...]` and backslash-escaped characters do not split tags.

Stage order is: LoRA tags → newlines → empty lines → commas → brackets → duplicates →
whitespace. New inputs must stay at the end of the input list so saved V1 workflows
(positional widget values) keep loading. Backend-only: no frontend JavaScript.

No extra dependencies.
