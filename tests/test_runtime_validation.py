from __future__ import annotations

import unittest

from app.runtime_validation import (
    filter_allowed_fields,
    normalize_export_job_create_payload,
    normalize_figure_update_payload,
    normalize_project_create_payload,
    normalize_project_update_payload,
)


class RuntimeValidationTest(unittest.TestCase):
    def test_filter_allowed_fields_drops_unknown_keys(self) -> None:
        filtered = filter_allowed_fields(
            {"name": "Atlas", "status": "Draft", "ignore": "x"},
            {"name", "status"},
        )

        self.assertEqual(filtered, {"name": "Atlas", "status": "Draft"})

    def test_project_create_normalizes_optional_strings(self) -> None:
        payload = normalize_project_create_payload(
            {
                "name": " Immune Signaling Atlas ",
                "owner": " Maya Singh ",
                "status": " Draft setup ",
                "summary": "   ",
            }
        )

        self.assertEqual(payload["name"], "Immune Signaling Atlas")
        self.assertEqual(payload["owner"], "Maya Singh")
        self.assertEqual(payload["status"], "Draft setup")
        self.assertNotIn("summary", payload)

    def test_project_create_validates_numeric_fields(self) -> None:
        payload = normalize_project_create_payload(
            {
                "name": "Immune Signaling Atlas",
                "completion": 88,
                "figure_count": 3,
                "dataset_count": 2,
            }
        )

        self.assertEqual(payload["completion"], 88)
        self.assertEqual(payload["figure_count"], 3)
        self.assertEqual(payload["dataset_count"], 2)

        with self.assertRaisesRegex(ValueError, "Project completion must be at most 100"):
            normalize_project_create_payload({"name": "Atlas", "completion": 101})

        with self.assertRaisesRegex(ValueError, "Project dataset_count must be an integer"):
            normalize_project_create_payload({"name": "Atlas", "dataset_count": "2"})

    def test_project_create_validates_nested_references(self) -> None:
        payload = normalize_project_create_payload(
            {
                "name": "Immune Signaling Atlas",
                "figures": [{"slug": "fig-a", "title": " Figure A ", "owner": " Maya "}],
                "datasets": [{"slug": "data-a", "name": " Dataset A ", "rows": 12, "columns": 4}],
            }
        )

        self.assertEqual(payload["figures"][0]["title"], "Figure A")
        self.assertEqual(payload["figures"][0]["owner"], "Maya")
        self.assertEqual(payload["datasets"][0]["rows"], 12)

        with self.assertRaisesRegex(ValueError, "Project figures must be a list of objects"):
            normalize_project_create_payload({"name": "Atlas", "figures": ["fig-a"]})

        with self.assertRaisesRegex(ValueError, "Project datasets contains unsupported fields: payload_json"):
            normalize_project_create_payload(
                {
                    "name": "Atlas",
                    "datasets": [{"slug": "data-a", "name": "Dataset A", "payload_json": {}}],
                }
            )

    def test_project_update_rejects_blank_name(self) -> None:
        with self.assertRaisesRegex(ValueError, "Project name must be a non-empty string"):
            normalize_project_update_payload({"name": "   "})

    def test_project_update_rejects_invalid_completion(self) -> None:
        with self.assertRaisesRegex(ValueError, "Project completion must be at least 0"):
            normalize_project_update_payload({"completion": -1})

    def test_figure_update_rejects_blank_summary(self) -> None:
        with self.assertRaisesRegex(ValueError, "Figure summary must be a non-empty string"):
            normalize_figure_update_payload({"summary": "   "})

    def test_export_job_create_rejects_blank_required_field(self) -> None:
        with self.assertRaisesRegex(ValueError, "Export job title must be a non-empty string"):
            normalize_export_job_create_payload(
                {"title": "   ", "detail": "TIFF bundle", "path": "/figures/demo-figure"}
            )


if __name__ == "__main__":
    unittest.main()
