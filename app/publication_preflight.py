from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.figure_engine import FigureSpec, get_journal_preset

try:
    from PIL import Image
except ImportError:  # pragma: no cover - Pillow is a project dependency.
    Image = None


@dataclass(frozen=True)
class PreflightFinding:
    check_id: str
    severity: str
    message: str
    recommendation: str
    evidence: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PreflightReport:
    score: int
    verdict: str
    findings: tuple[PreflightFinding, ...]
    passed_checks: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "verdict": self.verdict,
            "findings": [finding.to_dict() for finding in self.findings],
            "passed_checks": list(self.passed_checks),
        }


def _is_blank(value: str | None) -> bool:
    return value is None or not value.strip()


def _resolve(path: str | Path, root: Path | None) -> Path:
    candidate = Path(path)
    if candidate.is_absolute() or root is None:
        return candidate
    return root / candidate


def _svg_contains_raster(svg_path: Path) -> bool:
    try:
        text = svg_path.read_text(encoding="utf-8", errors="ignore").lower()
    except OSError:
        return False
    return "<image" in text or "data:image/" in text


def _svg_declared_size_inches(svg_path: Path) -> tuple[float, float] | None:
    try:
        text = svg_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    match = re.search(r"<svg[^>]*\bwidth=\"([0-9.]+)(pt|in)\"[^>]*\bheight=\"([0-9.]+)(pt|in)\"", text)
    if not match:
        return None
    width = float(match.group(1))
    width_unit = match.group(2)
    height = float(match.group(3))
    height_unit = match.group(4)
    if width_unit == "pt":
        width /= 72
    if height_unit == "pt":
        height /= 72
    return width, height


def _label_declares_units(label: str) -> bool:
    normalized = label.strip().lower()
    unitless_terms = ("count", "probability", "ratio", "share", "percent", "fraction", "score", "index")
    categorical_terms = ("supplement", "condition", "group", "treatment", "tension", "state", "category")
    return "(" in label or any(term in normalized for term in unitless_terms + categorical_terms)


def _stat_layer_needs_p_value(method: str) -> bool:
    normalized = method.lower()
    return any(term in normalized for term in ("test", "anova", "log-rank", "logrank"))


def _raster_size(path: Path) -> tuple[int, int] | None:
    if Image is None:
        return None
    try:
        with Image.open(path) as image:
            return image.size
    except OSError:
        return None


def run_publication_preflight(
    figure_spec: FigureSpec,
    *,
    asset_paths: dict[str, str | Path],
    root: Path | None = None,
) -> PreflightReport:
    preset = get_journal_preset(figure_spec.preset_key)
    findings: list[PreflightFinding] = []
    passed: list[str] = []

    if not figure_spec.panels:
        findings.append(
            PreflightFinding(
                "figure.panels.present",
                "critical",
                "Figure has no panels.",
                "Add at least one panel with data and axis metadata before export.",
            )
        )
    else:
        passed.append("figure.panels.present")

    labels = [panel.label for panel in figure_spec.panels]
    if len(labels) != len(set(labels)):
        findings.append(
            PreflightFinding(
                "figure.panel_labels.unique",
                "error",
                "Panel labels are not unique.",
                "Use one clear label per panel, such as A, B, C, and D.",
                ", ".join(labels),
            )
        )
    else:
        passed.append("figure.panel_labels.unique")

    for panel in figure_spec.panels:
        if _is_blank(panel.title):
            findings.append(
                PreflightFinding(
                    "panel.title.present",
                    "error",
                    f"Panel {panel.label} is missing a title.",
                    "Give every panel a concise biological readout title.",
                    panel.key,
                )
            )
        if _is_blank(panel.x_label) or _is_blank(panel.y_label):
            findings.append(
                PreflightFinding(
                    "panel.axes.labeled",
                    "error",
                    f"Panel {panel.label} is missing an x or y axis label.",
                    "Add axis labels with units where relevant.",
                    panel.key,
                )
            )
        else:
            for axis_name, label in {"x": panel.x_label, "y": panel.y_label}.items():
                if not _label_declares_units(label):
                    findings.append(
                        PreflightFinding(
                            "panel.axes.units_declared",
                            "warning",
                            f"Panel {panel.label} {axis_name}-axis label does not declare units or unitless semantics.",
                            "Add units in parentheses or use an explicit unitless label such as count or probability.",
                            label,
                        )
                    )
        if not panel.data_layers:
            findings.append(
                PreflightFinding(
                    "panel.data_layers.present",
                    "error",
                    f"Panel {panel.label} has no data-layer metadata.",
                    "Attach the plotted source data columns and replicate semantics.",
                    panel.key,
                )
            )
        else:
            for layer in panel.data_layers:
                if layer.n is None or layer.n <= 0:
                    findings.append(
                        PreflightFinding(
                            "panel.data_layers.n_present",
                            "error",
                            f"Panel {panel.label} data layer is missing a positive n value.",
                            "Record replicate counts so the exported figure can be defended in manuscript review.",
                            layer.key,
                        )
                    )
        if not panel.statistical_layers:
            findings.append(
                PreflightFinding(
                    "panel.stats.present",
                    "warning",
                    f"Panel {panel.label} has no statistical-layer metadata.",
                    "Record the statistical method or explicitly mark the panel as descriptive.",
                    panel.key,
                )
            )
        else:
            for layer in panel.statistical_layers:
                if _stat_layer_needs_p_value(layer.method) and _is_blank(layer.p_value):
                    findings.append(
                        PreflightFinding(
                            "panel.stats.p_value_traceable",
                            "warning",
                            f"Panel {panel.label} statistical layer lacks a traceable p value.",
                            "Store the reported p value in the figure contract or mark the panel as descriptive.",
                            layer.method,
                        )
                    )

    if preset.base_font_size < 7 or preset.tick_font_size < 6:
        findings.append(
            PreflightFinding(
                "preset.font_size.readable",
                "error",
                "Preset font sizes are below manuscript readability targets.",
                "Use at least 7 pt base text and 6 pt tick labels for submitted figures.",
                preset.key,
            )
        )
    else:
        passed.append("preset.font_size.readable")

    if preset.marker_size < 22:
        findings.append(
            PreflightFinding(
                "preset.marker_size.visible",
                "warning",
                "Preset marker size may be hard to read after journal scaling.",
                "Increase raw-point markers or use a larger one-column preset.",
                str(preset.marker_size),
            )
        )
    else:
        passed.append("preset.marker_size.visible")

    required_formats = figure_spec.export_formats or preset.export_formats
    for ext in required_formats:
        asset = asset_paths.get(ext)
        if asset is None:
            findings.append(
                PreflightFinding(
                    "export.asset.present",
                    "error",
                    f"Missing {ext.upper()} export.",
                    "Render every format required by the selected journal preset.",
                    ext,
                )
            )
            continue
        path = _resolve(asset, root)
        if not path.exists() or path.stat().st_size == 0:
            findings.append(
                PreflightFinding(
                    "export.asset.nonempty",
                    "error",
                    f"{ext.upper()} export is missing or empty.",
                    "Regenerate the export bundle before manuscript handoff.",
                    str(path),
                )
            )
        else:
            passed.append(f"export.{ext}.nonempty")

    svg_asset = asset_paths.get("svg")
    if svg_asset:
        svg_path = _resolve(svg_asset, root)
        if svg_path.exists() and _svg_contains_raster(svg_path):
            findings.append(
                PreflightFinding(
                    "export.svg.vector_native",
                    "critical",
                    "SVG contains embedded raster imagery.",
                    "Rebuild the figure from vector plotting primitives instead of screenshots or PNG panels.",
                    str(svg_path),
                )
            )
        elif svg_path.exists():
            passed.append("export.svg.vector_native")
            declared_size = _svg_declared_size_inches(svg_path)
            if declared_size is None:
                findings.append(
                    PreflightFinding(
                        "export.svg.dimensions_declared",
                        "warning",
                        "SVG does not expose parseable physical dimensions.",
                        "Preserve the journal preset canvas size during vector export.",
                        str(svg_path),
                    )
                )
            else:
                width_delta = abs(declared_size[0] - preset.width_in)
                height_delta = abs(declared_size[1] - preset.height_in)
                if width_delta > 0.02 or height_delta > 0.02:
                    findings.append(
                        PreflightFinding(
                            "export.svg.dimensions_match_preset",
                            "error",
                            "SVG physical dimensions do not match the selected journal preset.",
                            "Export without tight bounding-box resizing when a journal preset is active.",
                            f"{declared_size[0]:.2f} x {declared_size[1]:.2f} in",
                        )
                    )
                else:
                    passed.append("export.svg.dimensions_match_preset")

    for ext in ("png", "tiff"):
        asset = asset_paths.get(ext)
        if not asset:
            continue
        path = _resolve(asset, root)
        if not path.exists():
            continue
        size = _raster_size(path)
        if size is None:
            findings.append(
                PreflightFinding(
                    f"export.{ext}.dimensions_readable",
                    "error",
                    f"{ext.upper()} dimensions could not be inspected.",
                    "Regenerate the raster export and ensure the file is readable by standard image tools.",
                    str(path),
                )
            )
            continue
        expected = (round(preset.width_in * preset.raster_dpi), round(preset.height_in * preset.raster_dpi))
        if abs(size[0] - expected[0]) > 3 or abs(size[1] - expected[1]) > 3:
            findings.append(
                PreflightFinding(
                    f"export.{ext}.dimensions_match_preset",
                    "error",
                    f"{ext.upper()} pixel dimensions do not match the selected journal preset.",
                    "Preserve the preset physical size and raster DPI during export.",
                    f"{size[0]} x {size[1]} px, expected {expected[0]} x {expected[1]} px",
                )
            )
        else:
            passed.append(f"export.{ext}.dimensions_match_preset")

    for rel_path in figure_spec.source_data_paths:
        source_path = _resolve(rel_path, root)
        if not source_path.exists() or source_path.stat().st_size == 0:
            findings.append(
                PreflightFinding(
                    "source_data.present",
                    "error",
                    "Source data file is missing from the figure contract.",
                    "Include every plotted data source in the manuscript bundle.",
                    str(source_path),
                )
            )
    if figure_spec.source_data_paths and not any(f.check_id == "source_data.present" for f in findings):
        passed.append("source_data.present")

    severity_cost = {"critical": 35, "error": 20, "warning": 8, "info": 2}
    score = max(0, 100 - sum(severity_cost.get(finding.severity, 5) for finding in findings))
    verdict = "pass"
    if any(finding.severity == "critical" for finding in findings):
        verdict = "blocker"
    elif any(finding.severity == "error" for finding in findings):
        verdict = "needs_revision"
    elif any(finding.severity == "warning" for finding in findings):
        verdict = "minor_revision"

    return PreflightReport(score=score, verdict=verdict, findings=tuple(findings), passed_checks=tuple(sorted(set(passed))))


def write_preflight_report(path: Path, report: PreflightReport) -> None:
    path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
