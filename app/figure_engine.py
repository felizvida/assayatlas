from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

try:
    from PIL import Image
except ImportError:  # pragma: no cover - Pillow is a project dependency.
    Image = None


@dataclass(frozen=True)
class JournalPreset:
    key: str
    label: str
    description: str
    width_in: float
    height_in: float
    dpi: int
    raster_dpi: int
    font_family: str
    base_font_size: float
    title_font_size: float
    axis_label_font_size: float
    tick_font_size: float
    panel_label_font_size: float
    line_width: float
    axis_line_width: float
    marker_size: float
    margin_in: float
    export_formats: tuple[str, ...]
    color_policy: str

    @property
    def size_inches(self) -> tuple[float, float]:
        return (self.width_in, self.height_in)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["export_formats"] = list(self.export_formats)
        return payload


JOURNAL_PRESETS: dict[str, JournalPreset] = {
    "nature_one_column": JournalPreset(
        key="nature_one_column",
        label="Nature-style single column",
        description="Compact one-column manuscript figure with editable vector text.",
        width_in=3.5,
        height_in=2.8,
        dpi=600,
        raster_dpi=600,
        font_family="DejaVu Sans",
        base_font_size=7.5,
        title_font_size=8.2,
        axis_label_font_size=7.4,
        tick_font_size=6.7,
        panel_label_font_size=10.5,
        line_width=1.05,
        axis_line_width=0.75,
        marker_size=28,
        margin_in=0.06,
        export_formats=("svg", "pdf", "png", "tiff"),
        color_policy="Colorblind-aware, no low-contrast pastel-only encodings.",
    ),
    "nature_wide_panel": JournalPreset(
        key="nature_wide_panel",
        label="Nature-style wide panel",
        description="Two-column-compatible single-panel figure with editable vector text.",
        width_in=7.2,
        height_in=5.0,
        dpi=600,
        raster_dpi=600,
        font_family="DejaVu Sans",
        base_font_size=8.0,
        title_font_size=8.8,
        axis_label_font_size=7.8,
        tick_font_size=7.0,
        panel_label_font_size=10.5,
        line_width=1.15,
        axis_line_width=0.82,
        marker_size=30,
        margin_in=0.07,
        export_formats=("svg", "pdf", "png", "tiff"),
        color_policy="Colorblind-aware with direct labels or legends.",
    ),
    "nature_two_column": JournalPreset(
        key="nature_two_column",
        label="Nature-style two column",
        description="Two-column manuscript figure for multi-panel assay boards.",
        width_in=7.2,
        height_in=6.8,
        dpi=600,
        raster_dpi=600,
        font_family="DejaVu Sans",
        base_font_size=8.0,
        title_font_size=8.8,
        axis_label_font_size=7.8,
        tick_font_size=7.0,
        panel_label_font_size=10.5,
        line_width=1.15,
        axis_line_width=0.82,
        marker_size=30,
        margin_in=0.07,
        export_formats=("svg", "pdf", "png", "tiff"),
        color_policy="Colorblind-aware with direct labels or legends.",
    ),
    "cell_full_width": JournalPreset(
        key="cell_full_width",
        label="Cell-style full width",
        description="Wider full-width figure with slightly more generous label spacing.",
        width_in=7.5,
        height_in=7.0,
        dpi=600,
        raster_dpi=600,
        font_family="DejaVu Sans",
        base_font_size=8.2,
        title_font_size=9.0,
        axis_label_font_size=8.0,
        tick_font_size=7.1,
        panel_label_font_size=12.5,
        line_width=1.2,
        axis_line_width=0.85,
        marker_size=31,
        margin_in=0.08,
        export_formats=("svg", "pdf", "png", "tiff"),
        color_policy="Colorblind-aware with manuscript-safe saturation.",
    ),
    "lab_meeting_slide": JournalPreset(
        key="lab_meeting_slide",
        label="Lab meeting slide",
        description="Presentation-friendly export that preserves publication defaults.",
        width_in=10.0,
        height_in=5.8,
        dpi=300,
        raster_dpi=300,
        font_family="DejaVu Sans",
        base_font_size=11.0,
        title_font_size=13.0,
        axis_label_font_size=10.8,
        tick_font_size=9.4,
        panel_label_font_size=15.0,
        line_width=1.45,
        axis_line_width=1.0,
        marker_size=42,
        margin_in=0.09,
        export_formats=("svg", "pdf", "png"),
        color_policy="Readable from a projector while staying manuscript-compatible.",
    ),
}

DEFAULT_JOURNAL_PRESET = "nature_two_column"


def get_journal_preset(key: str = DEFAULT_JOURNAL_PRESET) -> JournalPreset:
    try:
        return JOURNAL_PRESETS[key]
    except KeyError as exc:
        available = ", ".join(sorted(JOURNAL_PRESETS))
        raise ValueError(f"Unknown journal preset '{key}'. Available presets: {available}") from exc


@dataclass(frozen=True)
class DataLayerSpec:
    key: str
    label: str
    source: str
    x: str | None = None
    y: str | None = None
    group: str | None = None
    units: dict[str, str] = field(default_factory=dict)
    n: int | None = None
    replicate_type: str = "biological"
    role: str = "raw data"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class StatisticalLayerSpec:
    method: str
    comparisons: tuple[str, ...] = ()
    alpha: float = 0.05
    correction: str | None = None
    effect_size: str | None = None
    p_value: str | None = None
    assumptions: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["comparisons"] = list(self.comparisons)
        payload["assumptions"] = list(self.assumptions)
        return payload


@dataclass(frozen=True)
class PanelSpec:
    key: str
    label: str
    title: str
    plot_type: str
    x_label: str
    y_label: str
    data_layers: tuple[DataLayerSpec, ...]
    statistical_layers: tuple[StatisticalLayerSpec, ...] = ()
    annotations: tuple[str, ...] = ()
    legend: str | None = None
    source_data_paths: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "title": self.title,
            "plot_type": self.plot_type,
            "x_label": self.x_label,
            "y_label": self.y_label,
            "data_layers": [layer.to_dict() for layer in self.data_layers],
            "statistical_layers": [layer.to_dict() for layer in self.statistical_layers],
            "annotations": list(self.annotations),
            "legend": self.legend,
            "source_data_paths": list(self.source_data_paths),
        }


@dataclass(frozen=True)
class FigureSpec:
    slug: str
    title: str
    preset_key: str
    panels: tuple[PanelSpec, ...]
    source_data_paths: tuple[str, ...]
    export_formats: tuple[str, ...] | None = None
    manuscript_role: str = "primary figure"
    scientific_question: str = ""
    rendering_notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        preset = get_journal_preset(self.preset_key)
        return {
            "slug": self.slug,
            "title": self.title,
            "preset_key": self.preset_key,
            "preset": preset.to_dict(),
            "manuscript_role": self.manuscript_role,
            "scientific_question": self.scientific_question,
            "panels": [panel.to_dict() for panel in self.panels],
            "source_data_paths": list(self.source_data_paths),
            "export_formats": list(self.export_formats or preset.export_formats),
            "rendering_notes": list(self.rendering_notes),
        }


def apply_matplotlib_publication_defaults(plt_module: Any, preset: JournalPreset) -> None:
    plt_module.rcParams.update(
        {
            "font.family": preset.font_family,
            "font.size": preset.base_font_size,
            "axes.titlesize": preset.title_font_size,
            "axes.labelsize": preset.axis_label_font_size,
            "xtick.labelsize": preset.tick_font_size,
            "ytick.labelsize": preset.tick_font_size,
            "axes.linewidth": preset.axis_line_width,
            "lines.linewidth": preset.line_width,
            "legend.fontsize": max(preset.tick_font_size, 6.0),
            "savefig.dpi": preset.dpi,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def _verify_raster_export(path: Path) -> None:
    if Image is None:
        return
    try:
        with Image.open(path) as image:
            image.verify()
    except OSError as exc:
        raise RuntimeError(f"Raster export is not readable by standard image tooling: {path}") from exc


def export_matplotlib_figure(
    fig: Any,
    *,
    chart_path: Path,
    export_dir: Path,
    preset: JournalPreset,
    figure_spec: FigureSpec | None = None,
    formats: tuple[str, ...] | None = None,
    preview_dpi: int = 260,
    write_manifest: bool = True,
    manifest_root: Path | None = None,
    preserve_dimensions: bool = True,
) -> dict[str, str]:
    export_dir.mkdir(parents=True, exist_ok=True)
    chart_path.parent.mkdir(parents=True, exist_ok=True)
    formats = formats or preset.export_formats
    stem = chart_path.stem

    bbox_inches = None if preserve_dimensions else "tight"
    pad_inches = None if preserve_dimensions else preset.margin_in

    fig.savefig(chart_path, dpi=preview_dpi, bbox_inches=bbox_inches, pad_inches=pad_inches)
    assets: dict[str, str] = {}
    for ext in formats:
        target = export_dir / f"{stem}.{ext}"
        if ext in {"svg", "pdf"}:
            fig.savefig(target, bbox_inches=bbox_inches, pad_inches=pad_inches)
        elif ext == "tiff":
            fig.savefig(
                target,
                dpi=preset.raster_dpi,
                bbox_inches=bbox_inches,
                pad_inches=pad_inches,
                pil_kwargs={"compression": "tiff_lzw"},
            )
            _verify_raster_export(target)
        else:
            fig.savefig(target, dpi=preset.raster_dpi, bbox_inches=bbox_inches, pad_inches=pad_inches)
            _verify_raster_export(target)
        assets[ext] = str(target)

    if write_manifest:
        def manifest_path(path: str) -> str:
            if manifest_root is None:
                return path
            try:
                return str(Path(path).resolve().relative_to(manifest_root.resolve()))
            except ValueError:
                return path

        manifest = {
            "renderer": "matplotlib",
            "renderer_contract": "assayatlas.figure_spec.v1",
            "preset": preset.to_dict(),
            "figure_spec": figure_spec.to_dict() if figure_spec else None,
            "assets": {key: manifest_path(value) for key, value in assets.items()},
            "vector_text_policy": "SVG text remains editable; PDF embeds TrueType-compatible text.",
        }
        (export_dir / "render-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return assets
