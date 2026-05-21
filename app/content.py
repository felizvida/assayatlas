from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import markdown
from markupsafe import Markup

from app.runtime import WorkspaceService

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "data" / "generated" / "use_cases.json"


@dataclass(frozen=True)
class DocDescriptor:
    slug: str
    title: str
    description: str
    path: Path


DOC_PAGE_CONFIG: dict[str, DocDescriptor] = {
    "training": DocDescriptor(
        slug="training",
        title="Training Guide",
        description="The full hand-held tutorial for all twenty scientific workflows.",
        path=ROOT / "docs" / "tutorial" / "REAL_DATA_TRAINING_TUTORIAL.md",
    ),
    "publication": DocDescriptor(
        slug="publication",
        title="Publication Workflow",
        description="How authors move from final figure to manuscript and submission bundle.",
        path=ROOT / "docs" / "PUBLICATION_WORKFLOW.md",
    ),
    "figure-engine": DocDescriptor(
        slug="figure-engine",
        title="Figure Engine",
        description="FigureSpec, journal presets, vector-native exports, and deterministic preflight.",
        path=ROOT / "docs" / "FIGURE_ENGINE.md",
    ),
    "architecture": DocDescriptor(
        slug="architecture",
        title="Architecture",
        description="How the service, generator, and artifact pipeline fit together.",
        path=ROOT / "docs" / "ARCHITECTURE.md",
    ),
    "deployment": DocDescriptor(
        slug="deployment",
        title="Deployment",
        description="Local run, Docker, and operational regeneration steps.",
        path=ROOT / "docs" / "DEPLOYMENT.md",
    ),
    "relational-migration": DocDescriptor(
        slug="relational-migration",
        title="Relational Migration",
        description="The planned move from JSON payload persistence to relational workspace records.",
        path=ROOT / "docs" / "RELATIONAL_MIGRATION_PLAN.md",
    ),
}


@dataclass(frozen=True)
class DocPageSummary:
    slug: str
    title: str
    description: str


@dataclass(frozen=True)
class DocPage(DocPageSummary):
    html: Markup


@dataclass(frozen=True)
class ManifestSnapshot:
    product_name: str
    summary: str
    use_cases: list[dict[str, Any]]
    workspace: dict[str, Any]
    raw: dict[str, Any] = field(repr=False)
    _use_cases_by_slug: dict[str, dict[str, Any]] = field(repr=False)
    _use_case_positions: dict[str, int] = field(repr=False)
    _projects_by_slug: dict[str, dict[str, Any]] = field(repr=False)
    _datasets_by_slug: dict[str, dict[str, Any]] = field(repr=False)
    _manuscripts_by_slug: dict[str, dict[str, Any]] = field(repr=False)
    _figures_by_slug: dict[str, dict[str, Any]] = field(repr=False)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ManifestSnapshot":
        use_cases = payload["use_cases"]
        workspace = payload["workspace"]
        return cls(
            product_name=payload["product_name"],
            summary=payload["summary"],
            use_cases=use_cases,
            workspace=workspace,
            raw=payload,
            _use_cases_by_slug={item["slug"]: item for item in use_cases},
            _use_case_positions={item["slug"]: index for index, item in enumerate(use_cases)},
            _projects_by_slug={item["slug"]: item for item in workspace["projects"]},
            _datasets_by_slug={item["slug"]: item for item in workspace["datasets"]},
            _manuscripts_by_slug={item["slug"]: item for item in workspace["manuscripts"]},
            _figures_by_slug={item["slug"]: item for item in workspace["figure_drafts"]},
        )

    def get_use_case(self, slug: str) -> dict[str, Any] | None:
        return self._use_cases_by_slug.get(slug)

    def get_project(self, slug: str) -> dict[str, Any] | None:
        return self._projects_by_slug.get(slug)

    def get_dataset(self, slug: str) -> dict[str, Any] | None:
        return self._datasets_by_slug.get(slug)

    def get_manuscript(self, slug: str) -> dict[str, Any] | None:
        return self._manuscripts_by_slug.get(slug)

    def get_figure(self, slug: str) -> dict[str, Any] | None:
        return self._figures_by_slug.get(slug)

    def adjacent_use_cases(self, slug: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        index = self._use_case_positions.get(slug)
        if index is None:
            return None, None
        previous_item = self.use_cases[index - 1] if index > 0 else None
        next_item = self.use_cases[index + 1] if index < len(self.use_cases) - 1 else None
        return previous_item, next_item


@dataclass(frozen=True)
class SiteGlobals:
    product_name: str
    brand_mark: str
    doc_pages: list[DocPageSummary]


@dataclass(frozen=True)
class LandingPageContext:
    featured_cases: list[dict[str, Any]]
    hero_stats: list[tuple[str, str]]
    feature_groups: list[dict[str, str]]
    publication_steps: list[str]


@dataclass(frozen=True)
class WorkspacePageContext:
    workspace: dict[str, Any]


@dataclass(frozen=True)
class ProjectPageContext:
    project: dict[str, Any]
    manuscript: dict[str, Any] | None


@dataclass(frozen=True)
class DatasetPageContext:
    dataset: dict[str, Any]


@dataclass(frozen=True)
class ManuscriptPageContext:
    manuscript: dict[str, Any]
    project: dict[str, Any]


@dataclass(frozen=True)
class FigurePageContext:
    figure: dict[str, Any]
    project: dict[str, Any]
    manuscript: dict[str, Any] | None


@dataclass(frozen=True)
class TutorialPageContext:
    use_cases: list[dict[str, Any]]


@dataclass(frozen=True)
class DocsPageContext:
    selected_doc: DocPage
    doc_pages: list[DocPageSummary]


@dataclass(frozen=True)
class UseCasePageContext:
    item: dict[str, Any]
    previous_item: dict[str, Any] | None
    next_item: dict[str, Any] | None


def make_brand_mark(name: str) -> str:
    capitals = "".join(char for char in name if char.isupper())
    if len(capitals) >= 2:
        return capitals[:2]
    tokens = [token[0] for token in name.split() if token]
    if len(tokens) >= 2:
        return "".join(tokens[:2]).upper()
    return name[:2].upper()


class FileBackedContentRepository:
    def __init__(
        self,
        manifest_path: Path = MANIFEST_PATH,
        doc_page_config: dict[str, DocDescriptor] = DOC_PAGE_CONFIG,
    ) -> None:
        self.manifest_path = manifest_path
        self.doc_page_config = doc_page_config
        self._manifest_cache: tuple[int, ManifestSnapshot] | None = None
        self._doc_cache: dict[str, tuple[int, DocPage]] = {}

    def manifest(self) -> ManifestSnapshot:
        if not self.manifest_path.exists():
            raise FileNotFoundError(
                "Generated manifest missing. Run `./.venv/bin/python scripts/build_examples.py` first."
            )
        mtime = self.manifest_path.stat().st_mtime_ns
        if self._manifest_cache and self._manifest_cache[0] == mtime:
            return self._manifest_cache[1]
        payload = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        snapshot = ManifestSnapshot.from_dict(payload)
        self._manifest_cache = (mtime, snapshot)
        return snapshot

    def doc_page(self, slug: str) -> DocPage:
        descriptor = self.doc_page_config[slug]
        mtime = descriptor.path.stat().st_mtime_ns
        cached = self._doc_cache.get(slug)
        if cached and cached[0] == mtime:
            return cached[1]
        markdown_text = descriptor.path.read_text(encoding="utf-8")
        html = markdown.markdown(
            markdown_text,
            extensions=["extra", "fenced_code", "tables", "toc", "sane_lists"],
        )
        page = DocPage(
            slug=descriptor.slug,
            title=descriptor.title,
            description=descriptor.description,
            html=Markup(html),
        )
        self._doc_cache[slug] = (mtime, page)
        return page

    def doc_page_summaries(self) -> list[DocPageSummary]:
        return [
            DocPageSummary(slug=item.slug, title=item.title, description=item.description)
            for item in self.doc_page_config.values()
        ]


class DownloadPolicy:
    def __init__(
        self,
        root: Path = ROOT,
        allowed_roots: tuple[Path, ...] | None = None,
        allowed_files: tuple[Path, ...] | None = None,
    ) -> None:
        self.root = root.resolve()
        self.allowed_roots = tuple(
            path.resolve()
            for path in (allowed_roots or (self.root / "data" / "generated", self.root / "data" / "raw"))
        )
        self.allowed_files = tuple(
            path.resolve()
            for path in (allowed_files or (self.root / "docs" / "tutorial" / "USE_CASE_CATALOG.md",))
        )
        self.asset_root = (self.root / "assets").resolve()

    def resolve_download(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        self._ensure_under_root(candidate)
        if not candidate.exists():
            raise FileNotFoundError(relative_path)
        if candidate in self.allowed_files:
            return candidate
        if any(root == candidate or root in candidate.parents for root in self.allowed_roots):
            return candidate
        raise PermissionError(relative_path)

    def resolve_asset(self, relative_path: str) -> Path:
        candidate = (self.asset_root / relative_path).resolve()
        self._ensure_under_root(candidate, self.asset_root)
        if not candidate.exists():
            raise FileNotFoundError(relative_path)
        return candidate

    def _ensure_under_root(self, candidate: Path, root: Path | None = None) -> None:
        boundary = root or self.root
        if boundary not in candidate.parents and candidate != boundary:
            raise PermissionError(str(candidate))


class ContentService:
    def __init__(
        self,
        repository: FileBackedContentRepository | None = None,
        workspace_service: WorkspaceService | None = None,
    ) -> None:
        self.repository = repository or FileBackedContentRepository()
        self.workspace_service = workspace_service or WorkspaceService()

    def _ensure_workspace_seeded(self) -> ManifestSnapshot:
        manifest = self.repository.manifest()
        self.workspace_service.ensure_seeded(manifest.workspace)
        return manifest

    def _read_json_artifact(self, relative_path: str | None) -> dict[str, Any] | None:
        if not relative_path:
            return None
        path = (ROOT / relative_path).resolve()
        generated_root = (ROOT / "data" / "generated").resolve()
        if generated_root not in path.parents and path != generated_root:
            return None
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    def _quality_paths_from_record(self, record: dict[str, Any]) -> tuple[str | None, str | None]:
        preflight_path = record.get("preflight_report")
        render_manifest_path = record.get("render_manifest")
        if not render_manifest_path and preflight_path:
            render_manifest_path = str(Path(preflight_path).with_name("render-manifest.json"))
        return preflight_path, render_manifest_path

    def _publication_quality(self, record: dict[str, Any]) -> dict[str, Any] | None:
        preflight_path, render_manifest_path = self._quality_paths_from_record(record)
        preflight = self._read_json_artifact(preflight_path)
        render_manifest = self._read_json_artifact(render_manifest_path)
        if not preflight and not render_manifest:
            return None

        preset = (render_manifest or {}).get("preset", {})
        figure_spec = (render_manifest or {}).get("figure_spec") or record.get("figure_spec") or {}
        panels = figure_spec.get("panels", [])
        source_paths = figure_spec.get("source_data_paths", [])
        findings = (preflight or {}).get("findings", [])
        passed_checks = (preflight or {}).get("passed_checks", [])
        verdict = (preflight or {}).get("verdict", "not available")
        score = (preflight or {}).get("score")
        export_formats = preset.get("export_formats") or figure_spec.get("export_formats") or []

        return {
            "score": score,
            "verdict": verdict,
            "verdict_label": str(verdict).replace("_", " ").title(),
            "tone": "success" if verdict == "pass" else "warning",
            "findings": findings,
            "passed_checks": passed_checks,
            "passed_count": len(passed_checks),
            "preset": preset,
            "preset_label": preset.get("label", "Publication preset"),
            "dimensions": (
                f"{preset.get('width_in')} x {preset.get('height_in')} in"
                if preset.get("width_in") and preset.get("height_in")
                else None
            ),
            "dpi": preset.get("raster_dpi") or preset.get("dpi"),
            "export_formats": export_formats,
            "panel_count": len(panels),
            "source_count": len(source_paths),
            "renderer_contract": (render_manifest or {}).get("renderer_contract"),
            "preflight_path": preflight_path,
            "render_manifest_path": render_manifest_path,
        }

    def _attach_publication_quality(self, record: dict[str, Any]) -> dict[str, Any]:
        enriched = dict(record)
        quality = self._publication_quality(enriched)
        if quality:
            enriched["publication_quality"] = quality
        return enriched

    def _merge_manifest_quality(self, runtime_record: dict[str, Any], manifest_record: dict[str, Any] | None) -> dict[str, Any]:
        merged = dict(runtime_record)
        if manifest_record:
            for key in ["figure_spec", "preflight_report", "render_manifest"]:
                if key in manifest_record:
                    merged[key] = manifest_record[key]
        return self._attach_publication_quality(merged)

    def _enrich_figure_record(self, figure: dict[str, Any], manifest: ManifestSnapshot) -> dict[str, Any]:
        slug = figure.get("slug")
        manifest_record = manifest.get_use_case(slug) if slug else None
        return self._merge_manifest_quality(figure, manifest_record)

    def _enrich_figure_list(self, figures: list[dict[str, Any]], manifest: ManifestSnapshot) -> list[dict[str, Any]]:
        return [self._enrich_figure_record(figure, manifest) for figure in figures]

    def _publication_quality_summary(self, figures: list[dict[str, Any]]) -> dict[str, Any] | None:
        if not figures:
            return None

        quality_records = [
            figure["publication_quality"]
            for figure in figures
            if isinstance(figure.get("publication_quality"), dict)
        ]
        ready_count = sum(1 for quality in quality_records if quality.get("verdict") == "pass")
        blocked_count = sum(1 for quality in quality_records if quality.get("verdict") not in {None, "pass"})
        pending_count = max(len(figures) - len(quality_records), 0)
        scores = [
            quality["score"]
            for quality in quality_records
            if isinstance(quality.get("score"), int | float)
        ]
        best_score = max(scores) if scores else None
        if ready_count == len(figures) and not blocked_count and not pending_count:
            tone = "success"
        elif blocked_count:
            tone = "warning"
        elif pending_count:
            tone = "progress"
        else:
            tone = "neutral"
        pending_phrase = (
            f"{pending_count} figures still need journal preflight"
            if pending_count
            else "All linked figures have deterministic journal preflight records"
        )

        return {
            "total": len(figures),
            "ready": ready_count,
            "blocked": blocked_count,
            "pending": pending_count,
            "best_score": best_score,
            "tone": tone,
            "label": f"{ready_count}/{len(figures)} passed preflight",
            "detail": pending_phrase,
        }

    def _enrich_project_record(self, project: dict[str, Any], manifest: ManifestSnapshot) -> dict[str, Any]:
        enriched = dict(project)
        figures = self._enrich_figure_list(enriched.get("figures", []), manifest)
        enriched["figures"] = figures
        summary = self._publication_quality_summary(figures)
        if summary:
            enriched["publication_quality_summary"] = summary
        return enriched

    def _enrich_manuscript_record(self, manuscript: dict[str, Any], manifest: ManifestSnapshot) -> dict[str, Any]:
        enriched = dict(manuscript)
        figures = self._enrich_figure_list(enriched.get("figures", []), manifest)
        enriched["figures"] = figures
        summary = self._publication_quality_summary(figures)
        if summary:
            enriched["publication_quality_summary"] = summary
        return enriched

    def _enrich_workspace(self, workspace: dict[str, Any], manifest: ManifestSnapshot) -> dict[str, Any]:
        enriched = dict(workspace)
        enriched["figure_drafts"] = self._enrich_figure_list(enriched.get("figure_drafts", []), manifest)
        enriched["projects"] = [
            self._enrich_project_record(project, manifest)
            for project in enriched.get("projects", [])
        ]
        enriched["manuscripts"] = [
            self._enrich_manuscript_record(manuscript, manifest)
            for manuscript in enriched.get("manuscripts", [])
        ]
        summary = self._publication_quality_summary(enriched["figure_drafts"])
        if summary:
            enriched["publication_quality_summary"] = summary
        return enriched

    def ensure_runtime_seeded(self) -> None:
        self._ensure_workspace_seeded()

    def reseed_runtime_from_manifest(self, source: str = "manual-reseed") -> dict[str, Any]:
        manifest = self.repository.manifest()
        report = self.workspace_service.reseed_workspace(manifest.workspace, source=source)
        return report.to_payload()

    def site_globals(self) -> SiteGlobals:
        manifest = self.repository.manifest()
        return SiteGlobals(
            product_name=manifest.product_name,
            brand_mark=make_brand_mark(manifest.product_name),
            doc_pages=self.repository.doc_page_summaries(),
        )

    def landing_page(self) -> LandingPageContext:
        manifest = self.repository.manifest()
        featured_cases = [manifest.use_cases[0], manifest.use_cases[11], manifest.use_cases[14]]
        hero_stats = [
            ("20", "scientific workflows"),
            ("4", "export formats per figure"),
            ("1", "bundle click to manuscript assets"),
            ("100%", "real datasets"),
        ]
        feature_groups = [
            {
                "title": "Publication-first figures",
                "body": "Vector-ready charts, multi-panel boards, and exports designed for Word, LaTeX, Illustrator, and journal portals.",
            },
            {
                "title": "Guided, trustworthy analysis",
                "body": "Transparent statistical workflows with result summaries, source data, and manuscript drafting text built in.",
            },
            {
                "title": "Fast from data to draft",
                "body": "Each analysis ships with SVG, PDF, PNG, TIFF, caption text, methods text, results text, and a submission checklist.",
            },
        ]
        publication_steps = [
            "Run or open the analysis in the workspace.",
            "Download the manuscript bundle from the figure page.",
            "Insert the SVG or PDF in the manuscript and adapt the included drafting text.",
        ]
        return LandingPageContext(
            featured_cases=featured_cases,
            hero_stats=hero_stats,
            feature_groups=feature_groups,
            publication_steps=publication_steps,
        )

    def workspace_page(self) -> WorkspacePageContext:
        manifest = self._ensure_workspace_seeded()
        workspace = self._enrich_workspace(self.workspace_service.workspace_snapshot(), manifest)
        return WorkspacePageContext(workspace=workspace)

    def project_page(self, slug: str) -> ProjectPageContext | None:
        manifest = self._ensure_workspace_seeded()
        project = self.workspace_service.get_project(slug)
        if not project:
            return None
        project = self._enrich_project_record(project, manifest)
        manuscript = self.workspace_service.get_manuscript(project["manuscript_slug"]) if project["manuscript_slug"] else None
        if manuscript:
            manuscript = self._enrich_manuscript_record(manuscript, manifest)
        return ProjectPageContext(project=project, manuscript=manuscript)

    def dataset_page(self, slug: str) -> DatasetPageContext | None:
        self._ensure_workspace_seeded()
        dataset = self.workspace_service.get_dataset(slug)
        if not dataset:
            return None
        return DatasetPageContext(dataset=dataset)

    def manuscript_page(self, slug: str) -> ManuscriptPageContext | None:
        manifest = self._ensure_workspace_seeded()
        manuscript = self.workspace_service.get_manuscript(slug)
        if not manuscript:
            return None
        manuscript = self._enrich_manuscript_record(manuscript, manifest)
        project = self.workspace_service.get_project(manuscript["project_slug"])
        if not project:
            return None
        project = self._enrich_project_record(project, manifest)
        return ManuscriptPageContext(manuscript=manuscript, project=project)

    def figure_page(self, slug: str) -> FigurePageContext | None:
        manifest = self._ensure_workspace_seeded()
        figure = self.workspace_service.get_figure(slug)
        if not figure:
            return None
        figure = self._merge_manifest_quality(figure, manifest.get_use_case(slug))
        project = self.workspace_service.get_project(figure["project_slug"])
        if not project:
            return None
        manuscript = self.workspace_service.get_manuscript(figure["manuscript_slug"]) if figure["manuscript_slug"] else None
        return FigurePageContext(figure=figure, project=project, manuscript=manuscript)

    def tutorial_page(self) -> TutorialPageContext:
        manifest = self.repository.manifest()
        return TutorialPageContext(use_cases=manifest.use_cases)

    def docs_page(self, slug: str) -> DocsPageContext | None:
        if slug not in self.repository.doc_page_config:
            return None
        return DocsPageContext(
            selected_doc=self.repository.doc_page(slug),
            doc_pages=self.repository.doc_page_summaries(),
        )

    def use_case_page(self, slug: str) -> UseCasePageContext | None:
        manifest = self.repository.manifest()
        item = manifest.get_use_case(slug)
        if not item:
            return None
        item = self._attach_publication_quality(item)
        previous_item, next_item = manifest.adjacent_use_cases(slug)
        return UseCasePageContext(item=item, previous_item=previous_item, next_item=next_item)
