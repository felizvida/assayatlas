# AssayAtlas

[![Release](https://img.shields.io/github/v/release/felizvida/assayatlas)](https://github.com/felizvida/assayatlas/releases)
[![License](https://img.shields.io/github/license/felizvida/assayatlas)](https://github.com/felizvida/assayatlas/blob/main/LICENSE)

AssayAtlas is a production-oriented SaaS-style GraphPad Prism alternative built around one promise: publication-grade figures should be the default output, not the last mile.

Current release notes are in [docs/releases/v0.1.3.md](docs/releases/v0.1.3.md).

This repository ships a runnable product shell with:

- a true SaaS-style workspace for projects, figures, datasets, manuscripts, and exports,
- 20 guided, real-data tutorial use cases kept separate from the workspace,
- a persisted SQLite workspace runtime seeded from the generated manifest on first boot,
- inline editors on project, dataset, figure, and manuscript pages backed by the persisted runtime API,
- a workspace export queue manager that can create and update delivery jobs in place,
- a project-creation workflow in `/workspace` that opens a new persisted study shell immediately,
- an optional OpenAI-powered Figure Review Copilot for publication polish and manuscript-readiness checks,
- a FigureSpec-based figure engine foundation with journal presets and deterministic export preflight,
- generated analysis artifacts and polished chart assets,
- a hand-held training tutorial with step-by-step instructions,
- and a Flask web app with a landing page, workspace, docs center, tutorial, and manuscript export flow.

## What is in the product shell

- Workspace entities: active projects, figure drafts, manuscript packets, dataset library pages, export queue, and activity feed.
- Guided analyses: t tests, ANOVA, paired studies, regression, nonlinear fitting, survival, Cox modeling, logistic regression, contingency analysis, PCA, and QC review.
- Figure-first workflows: raw-point plots, violin plots, Kaplan-Meier curves, kinetic fits, PK profiles, correlation heatmaps, and a four-panel publication board.
- Publication exports: editable SVG/PDF, high-resolution PNG/TIFF, source-data bundles, render manifests, and deterministic preflight reports for all 20 tutorial/workspace figures.
- Training assets: a real-data tutorial and a use-case catalog generated from the same manifest that drives the app.

## Quick start

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
./.venv/bin/python scripts/build_examples.py
./.venv/bin/python run.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

Primary routes:

- `/` landing page
- `/workspace` project command center
- `/projects/<slug>` project workspaces
- `/figures/<slug>` figure draft pages
- `/datasets/<slug>` dataset detail pages
- `/manuscripts/<slug>` manuscript packet pages
- `/tutorial` step-by-step training view
- `/docs` rendered documentation center

Runtime API routes:

- `GET /api/workspace`
- `POST /api/workspace/reseed`
- `POST /api/projects`
- `GET|PATCH /api/projects/<slug>`
- `GET|PATCH /api/datasets/<slug>`
- `GET|PATCH /api/figures/<slug>`
- `POST /api/figures/<slug>/ai-review`
- `GET|PATCH /api/manuscripts/<slug>`
- `GET|POST /api/export-jobs`
- `PATCH /api/export-jobs/<job_key>`
- `GET /api/workspace-events`

![AssayAtlas workspace](assets/screenshots/home.png)

## Documentation

- Changelog: `CHANGELOG.md`
- Release notes: `docs/releases/v0.1.2.md`
- Training tutorial: `docs/tutorial/REAL_DATA_TRAINING_TUTORIAL.md`
- Use-case catalog: `docs/tutorial/USE_CASE_CATALOG.md`
- Publication workflow: `docs/PUBLICATION_WORKFLOW.md`
- Figure engine: `docs/FIGURE_ENGINE.md`
- Architecture: `docs/ARCHITECTURE.md`
- Deployment: `docs/DEPLOYMENT.md`
- Modernization plan: `docs/MODERNIZATION_PLAN.md`
- Strategic roadmap: `docs/STRATEGIC_ROADMAP.md`
- Relational migration plan: `docs/RELATIONAL_MIGRATION_PLAN.md`
- Contributing: `CONTRIBUTING.md`
- Security policy: `SECURITY.md`

## Validate locally

```bash
./.venv/bin/python scripts/build_examples.py
./.venv/bin/python -m unittest discover -s tests -v
```

For release-shell verification after route or browser-polish changes:

```bash
./.venv/bin/python -m unittest tests.test_app -v
```

## Container run

```bash
docker build -t assayatlas .
docker run --rm -p 5000:5000 assayatlas
```

## Optional AI review

Set `OPENAI_API_KEY` to enable the Figure Review Copilot on figure draft pages. The endpoint uses structured AI output as a suggestion layer only; it does not recalculate statistics or overwrite user-edited figure text.

```bash
export OPENAI_API_KEY="..."
export ASSAYATLAS_OPENAI_MODEL="gpt-5.5"
```

When a review completes, AssayAtlas records an audit event with the model, prompt version, readiness score, verdict, and structured review payload. Drafting suggestions can be staged into the figure editor, but they are not persisted until the user saves the figure draft.

## Why this shape

GraphPad Prism users love polished figures, approachable analysis flows, and quick movement from input table to submission-ready panel. This product shell focuses on those strengths first, but now separates onboarding recipes from the real workspace so projects, figure drafts, datasets, and manuscript packets feel like first-class SaaS objects.

## Notes

- All tutorial outputs are generated from real public datasets or open example datasets shipped with Python packages.
- The web app reads a generated manifest from `data/generated/use_cases.json`; rebuild it whenever you change the use-case generator.
- The workspace runtime persists to `data/assayatlas.db` and seeds from the generated manifest the first time it needs workspace records.
- Partial non-empty workspace databases now enter an explicit repair-required state instead of being silently reseeded; deliberate reseed calls require a confirmation token.
- The persisted runtime now exposes a small JSON API for workspace reads, project updates, figure/manuscript edits, export jobs, and workspace event history.
- The workspace now uses that export-job API directly so users can queue and advance export work without leaving `/workspace`.
- The workspace can now create new persisted project shells directly, so product growth is no longer limited to the seeded manifest inventory.
- Runtime entities now pass through typed record models before they are stored or rehydrated, which keeps repository changes more isolated from route and template code.
- Runtime write payloads now flow through `app/runtime_validation.py`, so route-layer allowlists and persistence-layer normalization stay in sync.
- Relational schema drafts live in `app/relational_schema.py` to guide the migration away from opaque JSON payload tables.
- Figure specifications, journal presets, render manifests, and deterministic publication preflight live in `app/figure_engine.py` and `app/publication_preflight.py`.
- All 20 generated figures now carry a `FigureSpec`, render manifest, and passing publication preflight report; the flagship publication board adds a richer multi-panel contract on top of the same system.
- Standard browser requests to `/favicon.ico` are now served directly to avoid stray 404s during demos and review sessions.
- The README screenshot is produced after the app is running and the tutorial pages are captured locally.
