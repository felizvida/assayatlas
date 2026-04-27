from __future__ import annotations

import unittest

from app.ai import (
    AiProviderError,
    FigureReviewService,
    build_figure_review_context,
    normalize_figure_review_payload,
)


class FakeModelClient:
    model = "fake-review-model"

    def __init__(self, payload: dict) -> None:
        self.payload = payload
        self.context: dict | None = None

    def review(self, context: dict) -> dict:
        self.context = context
        return self.payload


def sample_review_payload() -> dict:
    return {
        "summary": "The figure is close to publication-ready with minor export checks remaining.",
        "readiness_score": 88,
        "publication_verdict": "minor_revision",
        "strengths": ["Strong biological framing", "Clear export bundle"],
        "findings": [
            {
                "priority": "minor",
                "category": "manuscript",
                "title": "Tighten the result claim",
                "detail": "The current wording can be more explicit about what was measured.",
                "recommendation": "State the assay endpoint and comparison in the first sentence.",
                "evidence": "Result text and key metrics",
                "confidence": 0.9,
            }
        ],
        "copy_suggestions": {
            "legend": "Suggested legend.",
            "methods": "Suggested methods.",
            "results": "Suggested results.",
        },
        "export_checklist": [
            {"label": "SVG", "status": "ready", "note": "Vector asset is present."},
            {"label": "TIFF", "status": "review", "note": "Confirm target journal DPI."},
        ],
        "human_review_required": True,
    }


class FigureReviewTest(unittest.TestCase):
    def test_build_context_limits_preview_and_marks_assets(self) -> None:
        context = build_figure_review_context(
            {
                "slug": "figure-1",
                "title": "Figure 1",
                "chart_path": "generated/charts/missing.png",
                "data_preview": [{"row": index} for index in range(10)],
                "publication_assets": {"svg": "data/generated/publication/missing.svg"},
            },
            {"slug": "project-1", "name": "Project 1", "target_journal": "Cell"},
            {"slug": "paper-1", "title": "Paper 1", "deliverables": [{"label": "Figure"}]},
        )

        self.assertEqual(context["figure"]["slug"], "figure-1")
        self.assertEqual(len(context["figure"]["data_preview"]), 6)
        self.assertFalse(context["figure"]["chart_asset"]["present"])
        self.assertEqual(context["project"]["target_journal"], "Cell")
        self.assertEqual(context["manuscript"]["slug"], "paper-1")

    def test_review_service_adds_audit_metadata(self) -> None:
        client = FakeModelClient(sample_review_payload())
        service = FigureReviewService(client=client)

        review = service.review_figure(
            {"slug": "figure-1", "title": "Figure 1", "project_slug": "project-1"},
            {"slug": "project-1", "name": "Project 1"},
            None,
        )

        self.assertEqual(review["readiness_score"], 88)
        self.assertEqual(review["model"], "fake-review-model")
        self.assertEqual(review["prompt_version"], "figure-review-v1")
        self.assertEqual(review["input_summary"]["figure_slug"], "figure-1")
        self.assertEqual(client.context["review_contract"]["allowed_output"], "Structured publication-readiness suggestions only.")

    def test_normalize_rejects_invalid_schema_values(self) -> None:
        payload = sample_review_payload()
        payload["publication_verdict"] = "ship_it"

        with self.assertRaises(AiProviderError):
            normalize_figure_review_payload(payload)


if __name__ == "__main__":
    unittest.main()
