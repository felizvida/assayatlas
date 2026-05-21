# Architecture

## Product-shell architecture

The current implementation is a production-oriented product shell for a single shared workspace, not yet a full multi-tenant platform.

### Runtime pieces

- `scripts/build_examples.py`
  - Defines the twenty workflow specs and the default builder registry.
  - Exposes `ManifestBuilder`, which prepares source datasets, applies tutorial overrides, builds each workflow, and assembles the manifest through injectable collaborators.
  - Writes `data/generated/use_cases.json`.
  - Writes the markdown training tutorial and use-case catalog.
- `app/content.py`
  - Defines the typed manifest snapshot and page-context models.
  - Provides the file-backed repository with mtime-aware reloads for manifests and docs.
  - Centralizes the allowlisted download policy for exported artifacts and tutorial files.
  - Acts as the service boundary between raw generated data and Flask routes.
- `app/runtime.py`
  - Provides the persisted SQLite-backed workspace repository and service.
  - Seeds workspace entities from the generated manifest once, then serves runtime workspace records from the database.
  - Defines the first durable runtime seam between tutorial/generated content and live workspace state.
  - Owns schema-versioned migrations, typed record mapping, runtime write paths, export job persistence, workspace integrity reporting, explicit repair/reseed behavior, and workspace event history.
- `app/runtime_models.py`
  - Defines typed runtime records for projects, datasets, figures, manuscripts, export jobs, activity items, and workspace events.
  - Preserves unknown payload keys so the runtime can evolve without immediately breaking seed data or templates.
- `app/runtime_validation.py`
  - Defines the shared write-validation seam for persisted runtime payloads.
  - Centralizes allowed-field lists, string/numeric normalization, and structured payload checks for project, dataset, figure, manuscript, and export-job writes.
- `app/ai/`
  - Provides optional AI service seams that can be injected, mocked, or replaced independently of Flask routes.
  - The first service is the Figure Review Copilot, which sends app-owned figure/project/manuscript context to OpenAI and validates the returned publication-readiness review against a strict structured schema.
  - AI suggestions are advisory only; statistics, exports, database records, and user edits remain owned by the AssayAtlas application core.
  - Completed AI reviews are captured in the workspace event log for auditability, including model, prompt version, readiness score, verdict, and the returned review payload.
- `app/figure_engine.py`
  - Defines the renderer-neutral `FigureSpec` contract, panel/data/statistical layer metadata, and enforceable journal presets.
  - Applies Matplotlib publication defaults that keep SVG text editable and PDF text TrueType-compatible.
  - Exports figure assets with render manifests so manuscript bundles can preserve the preset and scientific figure contract.
- `app/publication_preflight.py`
  - Runs deterministic manuscript-readiness checks before AI review or human polish.
  - Blocks rasterized SVG boards, missing source data, missing export formats, unreadable preset sizes, and incomplete graph-stat-data metadata.
- `app/relational_schema.py`
  - Captures the next relational domain-model target as executable schema drafts.
  - Keeps the project, dataset, analysis-run, figure, manuscript, export, and audit-event migration target visible before routes are switched.
- `app/__init__.py`
  - Hosts the Flask app factory.
  - Serves the workspace, project, figure, dataset, manuscript, tutorial, and docs pages through the content service.
  - Exposes only allowlisted downloads rather than repo-root file access.
  - Exposes a small JSON workspace API on top of the persisted runtime service, including figure and manuscript update paths.
  - Reuses the runtime validation layer's allowlists so route-level write filtering stays aligned with persistence rules.
- `app/templates/*`
  - Render the SaaS-style user interface.
- `app/static/generated/charts/*`
  - Hold the generated figure assets used by both the app and docs.

### Data flow

1. Source datasets are stored in `data/raw/`.
2. `ManifestBuilder` prepares the offline-friendly source datasets and dispatches each use case through the registered feature builder.
3. The builder registry returns workflow-specific outputs, which are packaged into publication assets and assembled into a canonical manifest JSON file.
4. Every generated figure writes a render manifest and deterministic publication preflight report beside the export assets.
5. The runtime seeds persisted workspace records from the generated manifest when the workspace database is empty.
6. If a non-empty workspace is incomplete, the runtime enters a repair-required state instead of silently reseeding over stored records.
7. The Flask app reads tutorial/docs content from the file-backed manifest layer and reads workspace, project, dataset, manuscript, and figure pages from the persisted runtime service.
8. Screenshots can then be captured from the real pages and referenced from the training docs.

## Why the generator matters

The generator is the source of truth for:

- workspace project metadata,
- figure draft metadata,
- manuscript packet status,
- dataset library previews,
- tutorial sequence,
- numeric results,
- chart assets,
- documentation content,
- and the app cards themselves.

That keeps the repo aligned. If a use case changes, the app and docs change together after one rebuild.

## Current scalability seams

- Feature replacement happens through the manifest builder's injected `builder_registry`, so a workflow can be swapped or added without changing route code.
- Manifest and docs reads are mtime-aware, so regenerated content becomes visible without restarting the process.
- Download access is isolated behind an allowlist, which limits exposure to generated artifacts instead of the whole repository.
- Workspace runtime state now has a persisted repository/service seam, which decouples the workspace path from the generated manifest.
- The runtime now supports explicit write paths for project, figure, manuscript, and export-job updates, plus a lightweight event log.
- The runtime validation module now gives write APIs a replaceable seam of their own, so field rules can evolve without reopening the repository implementation.
- The runtime now exposes integrity diagnostics and requires an explicit reseed path for partial databases, which prevents accidental data loss as write-heavy workflows expand.
- The AI layer now sits behind a provider interface, so OpenAI calls are optional in local development, mockable in tests, and replaceable without changing templates or route payload contracts.
- The figure engine now separates figure intent from renderer implementation through `FigureSpec`, journal presets, render manifests, and preflight reports across all generated tutorial/workspace figures.
- Relational schema drafts document the intended replacement for JSON-blob entity tables before SQLAlchemy/Alembic are introduced.
- The test suite now mixes full-stack smoke coverage with focused unit tests for the content layer, runtime models, runtime workspace repository, runtime API, and manifest-builder seams.

## Suggested production SaaS evolution

If this prototype grows into a true multi-user service, the next architecture step should be:

- Flask or FastAPI API tier behind Gunicorn.
- Postgres for projects, users, comments, audit history, and exports.
- Object storage for uploaded datasets and rendered export bundles.
- Background jobs for heavier analysis and export tasks.
- Authentication with workspace-level roles.
- Durable version history for project states and figure revisions.

## Product-critical technical priorities

- Keep the graph pipeline vector-first.
- Preserve WYSIWYG export behavior.
- Treat multi-panel composition as a first-class feature.
- Keep analysis specs transparent enough to regenerate outside the GUI.
- Maintain both seam-level tests and end-to-end generator coverage so feature swaps stay safe and the tutorial numbers remain trustworthy.
