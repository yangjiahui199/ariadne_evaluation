The fix is complete. Summary:

## Change

`lib/matplotlib/legend.py` — `Legend.__init__` now accepts any `FigureBase` (which includes `SubFigure`) as a legend parent, not just `Figure`:

- Import `FigureBase` instead of `Figure` in the local (circular-import-safe) import.
- Change the parent type check from `isinstance(parent, Figure)` to `isinstance(parent, FigureBase)`.
- Update the `TypeError` message to `"Legend needs either Axes or FigureBase as parent"`.

Since `FigureBase.legend` already uses `self.transSubfigure`, `self.axes` (local axes for a `SubFigure`), and appends to `self.legends`, this makes `subfig.legend()` work end-to-end: handle auto-detection, explicit handles/labels, positioning (`loc`, `bbox_to_anchor`), drawing, `get_window_extent`, draggability, nested subfigures, removal, and saving with `bbox_inches='tight'`.

## Verification

- Original reproduction now succeeds (`subfig.legend()` creates a legend parented to the `SubFigure` and draws correctly).
- `.swe-bench/run-tests` → **79 passed, 19 skipped** (skips are PDF/SVG comparison and TeX environment limitations).
- `lib/matplotlib/tests/test_figure.py` → **88 passed, 13 skipped**.
- Manual smoke tests for nested subfigures, explicit handles/labels, empty axes, `loc` tuples, draggable legends, and tight-bbox saving all passed.

Only `lib/matplotlib/legend.py` was modified; the changes are left in the working tree.