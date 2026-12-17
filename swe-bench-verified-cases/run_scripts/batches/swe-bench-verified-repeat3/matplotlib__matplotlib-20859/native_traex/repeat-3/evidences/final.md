Fix complete. Summary:

## Root cause
`FigureBase.legend` (inherited by `SubFigure`) passed the `SubFigure` as the legend parent, but `Legend.__init__` only accepted `Axes` or `Figure`, raising `TypeError: Legend needs either Axes or Figure as parent`.

## Change
`lib/matplotlib/legend.py`:
- Import `FigureBase` instead of `Figure` in `Legend.__init__` (kept local to avoid circular imports).
- Accept `isinstance(parent, FigureBase)`, which covers both `Figure` and `SubFigure`.
- Updated the error message to `"Legend needs either Axes or FigureBase as parent"` and the `parent` docstring to include `.SubFigure`.

No other changes were needed: `SubFigure` already provides `bbox`, `transSubfigure`, `canvas`, `legends`, and `axes`, so anchoring, drawing, and removal all work through the inherited `FigureBase.legend` path.

## Verification
- The exact issue repro now creates and draws a legend.
- Legends are anchored inside their own subfigure bbox (not the whole figure), including nested subfigures, explicit handles/labels, `bbox_to_anchor`, `constrained_layout`, `savefig`, and `legend.remove()`.
- Regular `fig.legend()` / `ax.legend()` behavior unchanged; a `SubFigure` legend's `.figure` matches the convention used by other artists in a subfigure.
- Test suites: `test_legend.py` 79 passed / 19 skipped; `test_figure.py` 88 passed / 13 skipped; `test_subplots.py` 28 passed / 2 skipped.