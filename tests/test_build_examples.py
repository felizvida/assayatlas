from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "data" / "generated" / "use_cases.json"


class BuildExamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        subprocess.run([sys.executable, "scripts/build_examples.py"], cwd=ROOT, check=True)

    def test_manifest_contains_twenty_use_cases(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(manifest["product_name"], "AssayAtlas")
        self.assertEqual(len(manifest["use_cases"]), 20)

    def test_expected_chart_assets_exist(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        for item in manifest["use_cases"]:
            chart_path = ROOT / "app" / "static" / item["chart_path"]
            self.assertTrue(chart_path.exists(), msg=f"Missing chart asset for {item['slug']}")
            for rel_path in item["publication_assets"].values():
                self.assertTrue((ROOT / rel_path).exists(), msg=f"Missing publication asset for {item['slug']}: {rel_path}")

    def test_publication_board_export_is_vector_native_and_preflighted(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        board = next(item for item in manifest["use_cases"] if item["slug"] == "publication-figure-board")
        export_dir = ROOT / "data" / "generated" / "exports" / "20-publication-figure-board"
        svg_text = (export_dir / "20-publication-figure-board.svg").read_text(encoding="utf-8").lower()
        preflight = json.loads((export_dir / "publication-preflight.json").read_text(encoding="utf-8"))
        render_manifest = json.loads((export_dir / "render-manifest.json").read_text(encoding="utf-8"))

        self.assertNotIn("<image", svg_text)
        self.assertEqual(preflight["verdict"], "pass")
        self.assertEqual(render_manifest["renderer_contract"], "assayatlas.figure_spec.v1")
        self.assertEqual(render_manifest["figure_spec"]["preset_key"], "nature_two_column")
        self.assertEqual(board["preflight_report"], "data/generated/exports/20-publication-figure-board/publication-preflight.json")

    def test_every_use_case_has_publication_preflight_contract(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        for item in manifest["use_cases"]:
            with self.subTest(slug=item["slug"]):
                self.assertIn("figure_spec", item)
                preflight_path = ROOT / item["preflight_report"]
                render_manifest_path = ROOT / item["render_manifest"]
                self.assertTrue(preflight_path.exists())
                self.assertTrue(render_manifest_path.exists())

                preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
                render_manifest = json.loads(render_manifest_path.read_text(encoding="utf-8"))
                svg_text = (ROOT / item["publication_assets"]["svg"]).read_text(encoding="utf-8").lower()

                self.assertEqual(preflight["verdict"], "pass")
                self.assertEqual(preflight["score"], 100)
                self.assertEqual(render_manifest["renderer_contract"], "assayatlas.figure_spec.v1")
                self.assertNotIn("<image", svg_text)


if __name__ == "__main__":
    unittest.main()
