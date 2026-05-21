from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app.figure_engine import DataLayerSpec, FigureSpec, PanelSpec, StatisticalLayerSpec, get_journal_preset
from app.publication_preflight import run_publication_preflight


class FigureEngineTest(unittest.TestCase):
    def make_spec(self, source_path: str) -> FigureSpec:
        return FigureSpec(
            slug="demo-board",
            title="Demo publication board",
            preset_key="nature_two_column",
            source_data_paths=(source_path,),
            panels=(
                PanelSpec(
                    key="panel-a",
                    label="A",
                    title="Dose response",
                    plot_type="raw-point summary",
                    x_label="Dose (uM)",
                    y_label="Response (a.u.)",
                    source_data_paths=(source_path,),
                    data_layers=(
                        DataLayerSpec(
                            key="layer-a",
                            label="Biological replicates",
                            source=Path(source_path).name,
                            x="dose",
                            y="response",
                            group="treatment",
                            n=12,
                        ),
                    ),
                    statistical_layers=(
                        StatisticalLayerSpec(
                            method="Welch t test",
                            comparisons=("treated versus control",),
                            effect_size="mean difference",
                            p_value="0.040",
                        ),
                    ),
                ),
            ),
        )

    def test_journal_preset_exposes_real_export_constraints(self) -> None:
        preset = get_journal_preset("nature_two_column")
        self.assertEqual(preset.width_in, 7.2)
        self.assertIn("svg", preset.export_formats)
        self.assertGreaterEqual(preset.tick_font_size, 6)
        self.assertEqual(preset.to_dict()["key"], "nature_two_column")

    def test_figure_spec_serializes_scientific_layers(self) -> None:
        spec = self.make_spec("source.csv")
        payload = spec.to_dict()
        self.assertEqual(payload["preset_key"], "nature_two_column")
        self.assertEqual(payload["panels"][0]["data_layers"][0]["replicate_type"], "biological")
        self.assertEqual(payload["panels"][0]["statistical_layers"][0]["method"], "Welch t test")

    def test_preflight_passes_vector_native_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.csv"
            source.write_text("dose,response\n0,1\n1,2\n", encoding="utf-8")
            assets = {}
            preset = get_journal_preset("nature_two_column")
            for ext in ("svg", "pdf", "png", "tiff"):
                path = root / f"figure.{ext}"
                if ext == "svg":
                    path.write_text('<svg width="7.2in" height="6.8in"><text>A</text><path d="M 0 0 L 1 1"/></svg>', encoding="utf-8")
                elif ext in {"png", "tiff"}:
                    image = Image.new("RGB", (round(preset.width_in * preset.raster_dpi), round(preset.height_in * preset.raster_dpi)), "white")
                    image.save(path)
                else:
                    path.write_bytes(b"asset")
                assets[ext] = path

            report = run_publication_preflight(self.make_spec(str(source)), asset_paths=assets)

        self.assertEqual(report.verdict, "pass")
        self.assertIn("export.svg.vector_native", report.passed_checks)

    def test_preflight_blocks_rasterized_svg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.csv"
            source.write_text("dose,response\n0,1\n1,2\n", encoding="utf-8")
            assets = {}
            preset = get_journal_preset("nature_two_column")
            for ext in ("svg", "pdf", "png", "tiff"):
                path = root / f"figure.{ext}"
                if ext == "svg":
                    path.write_text('<svg width="7.2in" height="6.8in"><image href="panel.png"/></svg>', encoding="utf-8")
                elif ext in {"png", "tiff"}:
                    image = Image.new("RGB", (round(preset.width_in * preset.raster_dpi), round(preset.height_in * preset.raster_dpi)), "white")
                    image.save(path)
                else:
                    path.write_bytes(b"asset")
                assets[ext] = path

            report = run_publication_preflight(self.make_spec(str(source)), asset_paths=assets)

        self.assertEqual(report.verdict, "blocker")
        self.assertTrue(any(finding.check_id == "export.svg.vector_native" for finding in report.findings))

    def test_preflight_rejects_unreadable_raster_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.csv"
            source.write_text("dose,response\n0,1\n1,2\n", encoding="utf-8")
            preset = get_journal_preset("nature_two_column")
            assets = {
                "svg": root / "figure.svg",
                "pdf": root / "figure.pdf",
                "png": root / "figure.png",
                "tiff": root / "figure.tiff",
            }
            assets["svg"].write_text('<svg width="7.2in" height="6.8in"><text>A</text></svg>', encoding="utf-8")
            assets["pdf"].write_bytes(b"asset")
            image = Image.new("RGB", (round(preset.width_in * preset.raster_dpi), round(preset.height_in * preset.raster_dpi)), "white")
            image.save(assets["png"])
            assets["tiff"].write_bytes(b"not a tiff")

            report = run_publication_preflight(self.make_spec(str(source)), asset_paths=assets)

        self.assertEqual(report.verdict, "needs_revision")
        self.assertTrue(any(finding.check_id == "export.tiff.dimensions_readable" for finding in report.findings))


if __name__ == "__main__":
    unittest.main()
