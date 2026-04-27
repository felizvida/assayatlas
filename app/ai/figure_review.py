from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "gpt-5.5"
PROMPT_VERSION = "figure-review-v1"


class AiConfigurationError(RuntimeError):
    """Raised when AI is requested but not configured for this deployment."""


class AiProviderError(RuntimeError):
    """Raised when the model provider returns an unusable response."""


class FigureReviewClient(Protocol):
    def review(self, context: dict[str, Any]) -> dict[str, Any]:
        """Return a raw figure review payload from a model provider."""


FIGURE_REVIEW_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "summary": {"type": "string"},
        "readiness_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "publication_verdict": {
            "type": "string",
            "enum": ["ready", "minor_revision", "major_revision", "blocked"],
        },
        "strengths": {
            "type": "array",
            "maxItems": 5,
            "items": {"type": "string"},
        },
        "findings": {
            "type": "array",
            "maxItems": 8,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "priority": {
                        "type": "string",
                        "enum": ["critical", "major", "minor", "polish"],
                    },
                    "category": {
                        "type": "string",
                        "enum": [
                            "visual",
                            "statistics",
                            "biological_interpretation",
                            "manuscript",
                            "export",
                            "data_integrity",
                        ],
                    },
                    "title": {"type": "string"},
                    "detail": {"type": "string"},
                    "recommendation": {"type": "string"},
                    "evidence": {"type": "string"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": [
                    "priority",
                    "category",
                    "title",
                    "detail",
                    "recommendation",
                    "evidence",
                    "confidence",
                ],
            },
        },
        "copy_suggestions": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "legend": {"type": "string"},
                "methods": {"type": "string"},
                "results": {"type": "string"},
            },
            "required": ["legend", "methods", "results"],
        },
        "export_checklist": {
            "type": "array",
            "maxItems": 8,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "label": {"type": "string"},
                    "status": {"type": "string", "enum": ["ready", "review", "missing"]},
                    "note": {"type": "string"},
                },
                "required": ["label", "status", "note"],
            },
        },
        "human_review_required": {"type": "boolean"},
    },
    "required": [
        "summary",
        "readiness_score",
        "publication_verdict",
        "strengths",
        "findings",
        "copy_suggestions",
        "export_checklist",
        "human_review_required",
    ],
}


SYSTEM_INSTRUCTIONS = """
You are the AssayAtlas Figure Review Copilot for biomedical researchers.
Review only the supplied figure metadata, export inventory, manuscript text,
analysis labels, and data preview. Do not invent sample sizes, p-values,
biological mechanisms, or journal requirements that are not present in the
input. Treat app-owned statistics and exported assets as source-of-truth.

Prioritize publication-grade figure quality, manuscript drafting clarity,
export readiness, statistical caveats, biological interpretation precision,
and data-integrity risks. Be concrete and action-oriented. Suggestions must be
helpful to a scientist preparing a figure for peer-reviewed publication.
""".strip()


def build_figure_review_context(
    figure: dict[str, Any],
    project: dict[str, Any],
    manuscript: dict[str, Any] | None,
) -> dict[str, Any]:
    assets = figure.get("publication_assets") if isinstance(figure.get("publication_assets"), dict) else {}
    return {
        "figure": {
            "slug": figure.get("slug", ""),
            "title": figure.get("title", ""),
            "status": figure.get("status", ""),
            "summary": figure.get("summary", ""),
            "analysis": figure.get("analysis", ""),
            "what_to_notice": figure.get("what_to_notice", ""),
            "key_metrics": _string_list(figure.get("key_metrics")),
            "source_note": figure.get("source_note", ""),
            "caption_text": figure.get("caption_text", ""),
            "methods_text": figure.get("methods_text", ""),
            "results_text": figure.get("results_text", ""),
            "data_preview": _preview_rows(figure.get("data_preview")),
            "chart_asset": _asset_descriptor(figure.get("chart_path"), root=ROOT / "app" / "static"),
            "publication_assets": {
                name: _asset_descriptor(path)
                for name, path in assets.items()
            },
        },
        "project": {
            "slug": project.get("slug", ""),
            "name": project.get("name", ""),
            "target_journal": project.get("target_journal", ""),
            "export_preset": project.get("export_preset", ""),
            "summary": project.get("summary", ""),
            "next_review": project.get("next_review", ""),
        },
        "manuscript": _manuscript_context(manuscript),
        "review_contract": {
            "source_of_truth": "AssayAtlas statistics, figure metadata, manuscript text, and export inventory.",
            "allowed_output": "Structured publication-readiness suggestions only.",
            "forbidden_output": "Do not calculate new statistics, invent claims, or overwrite user text.",
        },
    }


def normalize_figure_review_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise AiProviderError("AI review response was not a JSON object.")

    return {
        "summary": _required_text(payload.get("summary"), "summary"),
        "readiness_score": _bounded_int(payload.get("readiness_score"), 0, 100, "readiness_score"),
        "publication_verdict": _enum_text(
            payload.get("publication_verdict"),
            {"ready", "minor_revision", "major_revision", "blocked"},
            "publication_verdict",
        ),
        "strengths": _bounded_text_list(payload.get("strengths"), "strengths", limit=5),
        "findings": _normalize_findings(payload.get("findings")),
        "copy_suggestions": _normalize_copy_suggestions(payload.get("copy_suggestions")),
        "export_checklist": _normalize_export_checklist(payload.get("export_checklist")),
        "human_review_required": _required_bool(payload.get("human_review_required"), "human_review_required"),
    }


@dataclass(frozen=True)
class OpenAIFigureReviewClient:
    model: str = field(default_factory=lambda: os.getenv("ASSAYATLAS_OPENAI_MODEL", DEFAULT_MODEL))

    def review(self, context: dict[str, Any]) -> dict[str, Any]:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise AiConfigurationError("AI figure review is not configured. Set OPENAI_API_KEY to enable it.")

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise AiConfigurationError(
                "The openai package is not installed. Install requirements.txt to enable AI review."
            ) from exc

        client = OpenAI(api_key=api_key)
        try:
            response = client.responses.create(
                model=self.model,
                input=[
                    {"role": "system", "content": SYSTEM_INSTRUCTIONS},
                    {
                        "role": "user",
                        "content": (
                            "Review this AssayAtlas figure packet and return the strict JSON review object.\n\n"
                            f"{json.dumps(context, sort_keys=True)}"
                        ),
                    },
                ],
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "assayatlas_figure_review",
                        "strict": True,
                        "schema": FIGURE_REVIEW_SCHEMA,
                    }
                },
                max_output_tokens=2400,
            )
        except Exception as exc:
            raise AiProviderError(f"AI figure review failed: {exc}") from exc

        return _parse_response_payload(response)


class FigureReviewService:
    def __init__(self, client: FigureReviewClient | None = None) -> None:
        self.client = client or OpenAIFigureReviewClient()

    def review_figure(
        self,
        figure: dict[str, Any],
        project: dict[str, Any],
        manuscript: dict[str, Any] | None,
    ) -> dict[str, Any]:
        context = build_figure_review_context(figure, project, manuscript)
        review = normalize_figure_review_payload(self.client.review(context))
        review.update(
            {
                "schema_version": 1,
                "prompt_version": PROMPT_VERSION,
                "model": getattr(self.client, "model", "configured-provider"),
                "reviewed_at": datetime.now(UTC).isoformat(),
                "input_summary": {
                    "figure_slug": figure.get("slug", ""),
                    "project_slug": project.get("slug", ""),
                    "manuscript_slug": manuscript.get("slug", "") if manuscript else None,
                },
            }
        )
        return review


def _asset_descriptor(path: Any, root: Path = ROOT) -> dict[str, Any]:
    path_text = path.strip() if isinstance(path, str) else ""
    if not path_text:
        return {"path": "", "present": False}
    candidate = (root / path_text).resolve()
    return {
        "path": path_text,
        "present": candidate.exists(),
        "extension": candidate.suffix.lower().lstrip("."),
    }


def _manuscript_context(manuscript: dict[str, Any] | None) -> dict[str, Any] | None:
    if not manuscript:
        return None
    return {
        "slug": manuscript.get("slug", ""),
        "title": manuscript.get("title", ""),
        "target_journal": manuscript.get("target_journal", ""),
        "submission_preset": manuscript.get("submission_preset", ""),
        "narrative": manuscript.get("narrative", ""),
        "figure_progress": manuscript.get("figure_progress", ""),
        "deliverables": _preview_rows(manuscript.get("deliverables"), limit=8),
    }


def _preview_rows(value: Any, limit: int = 6) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    rows = [row for row in value if isinstance(row, dict)]
    return rows[:limit]


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]


def _parse_response_payload(response: Any) -> dict[str, Any]:
    direct_text = getattr(response, "output_text", None)
    if isinstance(direct_text, str) and direct_text.strip():
        return _json_object_from_text(direct_text)

    if isinstance(response, dict):
        if isinstance(response.get("output_text"), str):
            return _json_object_from_text(response["output_text"])
        output = response.get("output")
    else:
        output = getattr(response, "output", None)

    for item in output or []:
        content_items = _get_value(item, "content", [])
        for content in content_items or []:
            parsed = _get_value(content, "parsed", None)
            if isinstance(parsed, dict):
                return parsed
            content_type = _get_value(content, "type", "")
            if content_type == "refusal":
                refusal = _get_value(content, "refusal", "The model refused to produce a figure review.")
                raise AiProviderError(str(refusal))
            text = _get_value(content, "text", None)
            if isinstance(text, str) and text.strip():
                return _json_object_from_text(text)

    raise AiProviderError("AI review response did not include parseable JSON output.")


def _json_object_from_text(value: str) -> dict[str, Any]:
    try:
        payload = json.loads(value)
    except json.JSONDecodeError as exc:
        raise AiProviderError("AI review response was not valid JSON.") from exc
    if not isinstance(payload, dict):
        raise AiProviderError("AI review response JSON was not an object.")
    return payload


def _get_value(item: Any, key: str, default: Any) -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _required_text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AiProviderError(f"AI review field '{field_name}' must be a non-empty string.")
    return value.strip()


def _enum_text(value: Any, allowed: set[str], field_name: str) -> str:
    text = _required_text(value, field_name)
    if text not in allowed:
        raise AiProviderError(f"AI review field '{field_name}' has an unsupported value.")
    return text


def _bounded_int(value: Any, minimum: int, maximum: int, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise AiProviderError(f"AI review field '{field_name}' must be an integer.")
    if value < minimum or value > maximum:
        raise AiProviderError(f"AI review field '{field_name}' is outside the allowed range.")
    return value


def _bounded_float(value: Any, minimum: float, maximum: float, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise AiProviderError(f"AI review field '{field_name}' must be numeric.")
    result = float(value)
    if result < minimum or result > maximum:
        raise AiProviderError(f"AI review field '{field_name}' is outside the allowed range.")
    return result


def _required_bool(value: Any, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise AiProviderError(f"AI review field '{field_name}' must be a boolean.")
    return value


def _bounded_text_list(value: Any, field_name: str, limit: int) -> list[str]:
    if not isinstance(value, list):
        raise AiProviderError(f"AI review field '{field_name}' must be a list.")
    items = []
    for item in value[:limit]:
        if isinstance(item, str) and item.strip():
            items.append(item.strip())
    return items


def _normalize_findings(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise AiProviderError("AI review field 'findings' must be a list.")
    findings = []
    for item in value[:8]:
        if not isinstance(item, dict):
            raise AiProviderError("AI review finding must be an object.")
        findings.append(
            {
                "priority": _enum_text(item.get("priority"), {"critical", "major", "minor", "polish"}, "priority"),
                "category": _enum_text(
                    item.get("category"),
                    {"visual", "statistics", "biological_interpretation", "manuscript", "export", "data_integrity"},
                    "category",
                ),
                "title": _required_text(item.get("title"), "title"),
                "detail": _required_text(item.get("detail"), "detail"),
                "recommendation": _required_text(item.get("recommendation"), "recommendation"),
                "evidence": _required_text(item.get("evidence"), "evidence"),
                "confidence": _bounded_float(item.get("confidence"), 0, 1, "confidence"),
            }
        )
    return findings


def _normalize_copy_suggestions(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        raise AiProviderError("AI review field 'copy_suggestions' must be an object.")
    return {
        "legend": _text_or_empty(value.get("legend")),
        "methods": _text_or_empty(value.get("methods")),
        "results": _text_or_empty(value.get("results")),
    }


def _normalize_export_checklist(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise AiProviderError("AI review field 'export_checklist' must be a list.")
    checklist = []
    for item in value[:8]:
        if not isinstance(item, dict):
            raise AiProviderError("AI review checklist item must be an object.")
        checklist.append(
            {
                "label": _required_text(item.get("label"), "label"),
                "status": _enum_text(item.get("status"), {"ready", "review", "missing"}, "status"),
                "note": _required_text(item.get("note"), "note"),
            }
        )
    return checklist


def _text_or_empty(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""
