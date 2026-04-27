from __future__ import annotations

from pathlib import Path

from flask import Flask, abort, render_template, request, send_file, url_for

from app.ai import AiConfigurationError, AiProviderError, FigureReviewService
from app.content import ContentService, DownloadPolicy
from app.runtime import WorkspaceRepairRequired, WorkspaceService
from app.runtime_validation import (
    DATASET_UPDATE_FIELDS,
    EXPORT_JOB_CREATE_FIELDS,
    EXPORT_JOB_UPDATE_FIELDS,
    FIGURE_UPDATE_FIELDS,
    MANUSCRIPT_UPDATE_FIELDS,
    PROJECT_CREATE_FIELDS,
    PROJECT_UPDATE_FIELDS,
    filter_allowed_fields,
)


def create_app(
    content_service: ContentService | None = None,
    download_policy: DownloadPolicy | None = None,
    workspace_service: WorkspaceService | None = None,
    ai_figure_review_service: FigureReviewService | None = None,
) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    service = content_service or ContentService(workspace_service=workspace_service)
    downloads = download_policy or DownloadPolicy()
    figure_reviews = ai_figure_review_service or FigureReviewService()

    @app.context_processor
    def inject_globals() -> dict:
        site = service.site_globals()
        return {
            "product_name": site.product_name,
            "brand_mark": site.brand_mark,
            "doc_pages": site.doc_pages,
        }

    @app.errorhandler(WorkspaceRepairRequired)
    def workspace_repair_required(error: WorkspaceRepairRequired):
        payload = {
            "error": str(error),
            "workspace_integrity": error.report.to_payload(),
            "repair_endpoint": url_for("api_workspace_reseed"),
        }
        if request.path.startswith("/api/") or request.path == "/healthz":
            return payload, 409
        return render_template("workspace_repair.html", repair=payload), 503

    @app.get("/")
    def index():
        page = service.landing_page()
        return render_template(
            "landing.html",
            featured_cases=page.featured_cases,
            hero_stats=page.hero_stats,
            feature_groups=page.feature_groups,
            publication_steps=page.publication_steps,
        )

    @app.get("/workspace")
    def workspace():
        page = service.workspace_page()
        return render_template("workspace.html", workspace=page.workspace)

    @app.get("/projects/<slug>")
    def project_detail(slug: str):
        page = service.project_page(slug)
        if not page:
            abort(404)
        return render_template("project_detail.html", project=page.project, manuscript=page.manuscript)

    @app.get("/datasets/<slug>")
    def dataset_detail(slug: str):
        page = service.dataset_page(slug)
        if not page:
            abort(404)
        return render_template("dataset_detail.html", dataset=page.dataset)

    @app.get("/manuscripts/<slug>")
    def manuscript_detail(slug: str):
        page = service.manuscript_page(slug)
        if not page:
            abort(404)
        return render_template("manuscript_detail.html", manuscript=page.manuscript, project=page.project)

    @app.get("/figures/<slug>")
    def figure_detail(slug: str):
        page = service.figure_page(slug)
        if not page:
            abort(404)
        return render_template(
            "figure_detail.html",
            figure=page.figure,
            project=page.project,
            manuscript=page.manuscript,
        )

    @app.get("/tutorial")
    def tutorial():
        page = service.tutorial_page()
        return render_template("tutorial.html", use_cases=page.use_cases)

    @app.get("/docs")
    @app.get("/docs/<slug>")
    def docs_page(slug: str = "training"):
        page = service.docs_page(slug)
        if not page:
            abort(404)
        return render_template("docs.html", selected_doc=page.selected_doc, doc_pages=page.doc_pages)

    @app.get("/use-cases/<slug>")
    def use_case(slug: str):
        page = service.use_case_page(slug)
        if not page:
            abort(404)
        return render_template(
            "use_case.html",
            item=page.item,
            previous_item=page.previous_item,
            next_item=page.next_item,
        )

    @app.get("/download/<path:relative_path>")
    def download(relative_path: str):
        try:
            target = downloads.resolve_download(relative_path)
        except (FileNotFoundError, PermissionError, ValueError):
            abort(404)
        return send_file(target, as_attachment=True)

    @app.get("/assets/<path:relative_path>")
    def asset(relative_path: str):
        try:
            target = downloads.resolve_asset(relative_path)
        except (FileNotFoundError, PermissionError, ValueError):
            abort(404)
        return send_file(target)

    @app.get("/favicon.ico")
    def favicon():
        return send_file(Path(app.static_folder) / "favicon.svg", mimetype="image/svg+xml")

    @app.get("/healthz")
    def healthz():
        manifest_exists = service.repository.manifest_path.exists()
        integrity = service.workspace_service.workspace_integrity_report().to_payload()
        workspace_db_exists = service.workspace_service.repository.db_path.exists()
        return {
            "ok": not integrity["repair_required"],
            "manifest": manifest_exists,
            "workspace_db": workspace_db_exists,
            "workspace_schema_version": service.workspace_service.schema_version(),
            "workspace_integrity": integrity,
        }

    @app.get("/api/workspace")
    def api_workspace():
        page = service.workspace_page()
        return page.workspace

    @app.post("/api/workspace/reseed")
    def api_workspace_reseed():
        payload = request.get_json(silent=True) or {}
        confirmation = payload.get("confirm") or request.args.get("confirm")
        if confirmation != "reseed":
            return {"error": "Workspace reseed requires confirm=reseed."}, 400
        return {
            "workspace_integrity": service.reseed_runtime_from_manifest(source="api-reseed"),
        }

    @app.get("/api/projects/<slug>")
    def api_project_detail(slug: str):
        page = service.project_page(slug)
        if not page:
            abort(404)
        return {"project": page.project, "manuscript": page.manuscript}

    @app.post("/api/projects")
    def api_project_create():
        service.ensure_runtime_seeded()
        payload = filter_allowed_fields(request.get_json(silent=True) or {}, PROJECT_CREATE_FIELDS)
        try:
            project = service.workspace_service.create_project(payload)
        except ValueError as exc:
            return {"error": str(exc)}, 400
        return {"project": project, "location": url_for("project_detail", slug=project["slug"])}, 201

    @app.get("/api/figures/<slug>")
    def api_figure_detail(slug: str):
        page = service.figure_page(slug)
        if not page:
            abort(404)
        return {"figure": page.figure, "project": page.project, "manuscript": page.manuscript}

    @app.post("/api/figures/<slug>/ai-review")
    def api_figure_ai_review(slug: str):
        page = service.figure_page(slug)
        if not page:
            abort(404)
        try:
            review = figure_reviews.review_figure(page.figure, page.project, page.manuscript)
        except AiConfigurationError as exc:
            return {"error": str(exc), "configured": False}, 503
        except AiProviderError as exc:
            return {"error": str(exc), "configured": True}, 502
        event = service.workspace_service.record_ai_review(slug, review)
        return {"review": review, "event": event}

    @app.get("/api/datasets/<slug>")
    def api_dataset_detail(slug: str):
        page = service.dataset_page(slug)
        if not page:
            abort(404)
        return {"dataset": page.dataset}

    @app.get("/api/manuscripts/<slug>")
    def api_manuscript_detail(slug: str):
        page = service.manuscript_page(slug)
        if not page:
            abort(404)
        return {"manuscript": page.manuscript, "project": page.project}

    @app.patch("/api/projects/<slug>")
    def api_project_update(slug: str):
        service.ensure_runtime_seeded()
        payload = request.get_json(silent=True) or {}
        changes = filter_allowed_fields(payload, PROJECT_UPDATE_FIELDS)
        if not changes:
            return {"error": "No updatable fields provided."}, 400
        try:
            project = service.workspace_service.update_project(slug, changes)
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if not project:
            abort(404)
        return {"project": project}

    @app.patch("/api/datasets/<slug>")
    def api_dataset_update(slug: str):
        service.ensure_runtime_seeded()
        payload = request.get_json(silent=True) or {}
        changes = filter_allowed_fields(payload, DATASET_UPDATE_FIELDS)
        if not changes:
            return {"error": "No updatable fields provided."}, 400
        try:
            dataset = service.workspace_service.update_dataset(slug, changes)
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if not dataset:
            abort(404)
        return {"dataset": dataset}

    @app.patch("/api/figures/<slug>")
    def api_figure_update(slug: str):
        service.ensure_runtime_seeded()
        payload = request.get_json(silent=True) or {}
        changes = filter_allowed_fields(payload, FIGURE_UPDATE_FIELDS)
        if not changes:
            return {"error": "No updatable fields provided."}, 400
        try:
            figure = service.workspace_service.update_figure(slug, changes)
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if not figure:
            abort(404)
        return {"figure": figure}

    @app.patch("/api/manuscripts/<slug>")
    def api_manuscript_update(slug: str):
        service.ensure_runtime_seeded()
        payload = request.get_json(silent=True) or {}
        changes = filter_allowed_fields(payload, MANUSCRIPT_UPDATE_FIELDS)
        if not changes:
            return {"error": "No updatable fields provided."}, 400
        try:
            manuscript = service.workspace_service.update_manuscript(slug, changes)
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if not manuscript:
            abort(404)
        return {"manuscript": manuscript}

    @app.get("/api/export-jobs")
    def api_export_jobs():
        service.ensure_runtime_seeded()
        return {"export_jobs": service.workspace_service.list_export_jobs()}

    @app.post("/api/export-jobs")
    def api_export_job_create():
        service.ensure_runtime_seeded()
        payload = filter_allowed_fields(request.get_json(silent=True) or {}, EXPORT_JOB_CREATE_FIELDS)
        try:
            job = service.workspace_service.create_export_job(payload)
        except ValueError as exc:
            return {"error": str(exc)}, 400
        return {"export_job": job}, 201

    @app.patch("/api/export-jobs/<job_key>")
    def api_export_job_update(job_key: str):
        service.ensure_runtime_seeded()
        payload = request.get_json(silent=True) or {}
        changes = filter_allowed_fields(payload, EXPORT_JOB_UPDATE_FIELDS)
        if not changes:
            return {"error": "No updatable fields provided."}, 400
        try:
            job = service.workspace_service.update_export_job(job_key, changes)
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if not job:
            abort(404)
        return {"export_job": job}

    @app.get("/api/workspace-events")
    def api_workspace_events():
        service.ensure_runtime_seeded()
        return {"events": service.workspace_service.list_workspace_events()}

    return app
