# Figure Engine

AssayAtlas treats figure quality as a product contract, not a visual afterthought. The figure engine foundation has three responsibilities:

- describe the scientific figure in a renderer-neutral `FigureSpec`,
- apply journal-aware export presets before rendering,
- and run deterministic publication preflight before a figure is allowed to call itself manuscript-ready.

## FigureSpec

`app/figure_engine.py` defines the first version of the figure contract. It captures:

- figure title, slug, manuscript role, scientific question, and source-data links,
- panel labels, titles, plot types, axis labels, and legends,
- data layers with source file, plotted columns, group column, `n`, units, replicate type, and role,
- statistical layers with method, comparisons, correction, assumptions, p value, and effect-size metadata,
- and rendering notes that survive future renderer swaps.

The contract intentionally avoids Matplotlib-only concepts. A future renderer can consume the same `FigureSpec` and still understand the scientific graph-stat-data relationship.

## Journal Presets

Journal presets are enforceable export constraints, not cosmetic labels. A preset controls:

- physical width and height,
- raster DPI,
- base, axis, tick, title, and panel-label font sizes,
- line width, marker size, and margin safety,
- export formats,
- and color-policy guidance.

The current preset library includes Nature-style one-column, Nature-style wide-panel, Nature-style two-column, Cell-style full-width, and lab-meeting slide exports.

## Preflight

`app/publication_preflight.py` runs deterministic checks before AI review. It currently verifies:

- figure panels exist and have unique labels,
- every panel has titles, axis labels, data-layer metadata, and statistical-layer metadata,
- preset fonts and markers meet readability thresholds,
- required export assets exist and are non-empty,
- SVG exports do not embed raster images,
- and source-data files are included.

The preflight report is saved beside export assets as `publication-preflight.json`. The render contract is saved as `render-manifest.json`.

## Current Implementation

All 20 generated tutorial/workspace figures now write a `FigureSpec`, render manifest, and deterministic publication preflight report. Standard single-panel figures use the Nature-style wide-panel preset, fixed physical dimensions, editable SVG/PDF text, source-data references, and vector-safe heatmap rendering. The publication figure board adds the richer reference implementation: four source-data panels composed from vector primitives rather than embedded PNG screenshots.

This is the bar for future high-value figure types: editable SVG/PDF output, source data attached, statistical metadata visible to the export system, and deterministic checks before AI suggestions.
