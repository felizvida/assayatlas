# AssayAtlas Strategic Roadmap

Reviewed on April 23, 2026.

## First Principles

AssayAtlas should not compete with GraphPad Prism by being a larger statistics menu. Prism wins because bench scientists can move from experimental data to polished, trusted, publication-ready figures without becoming statisticians, designers, or build engineers.

The durable product thesis is:

> AssayAtlas is a publication workbench for biomedical research teams. It turns assay data into credible figures, manuscript-ready exports, and reproducible analysis records with less friction than Prism.

That means the product should optimize for:

- figure quality users trust in a manuscript,
- a workflow that follows how labs actually draft papers,
- statistical transparency without statistical intimidation,
- provenance and reproducibility that Prism cannot easily match,
- and extensibility for new biomedical assay types.

## Current State

AssayAtlas now has a useful foundation:

- a polished SaaS-style workspace,
- tutorial cases with real-data training material,
- persisted workspace records in SQLite,
- project, dataset, figure, manuscript, and export-job APIs,
- inline editing for core workspace entities,
- publication bundle exports,
- and a shared runtime validation layer.

Recent runtime hardening is addressed in current code:

- partial workspace detection now checks required metadata and entity tables before accepting the database as initialized,
- partial non-empty workspace databases now enter an explicit repair-required state instead of being silently reseeded,
- export-job creation now rejects blank `title`, `detail`, and `path` values through `app/runtime_validation.py`.
- project creation/update payloads now validate numeric ranges and nested figure/dataset references before persistence.

The bigger strategic issue is that the runtime is still a single-workspace prototype using JSON payload blobs. That is fine for the current release line, but it is not the right long-term application core.

## North Star

The next major version should feel like a real research workspace:

- upload or connect assay datasets,
- choose an analysis recipe,
- generate a high-quality figure draft,
- edit figure/manuscript metadata,
- track review and export status,
- regenerate outputs reproducibly,
- and hand a manuscript-ready bundle to the lab or journal.

The system should make every figure answer three questions:

- What data produced this figure?
- What analysis produced this result?
- What export package belongs in the manuscript?

## Strategic Pillars

### 1. Publication-Grade Figure Engine

This remains the product center of gravity.

Roadmap:

- Define a figure specification model independent of Matplotlib internals.
- Support journal presets for dimensions, fonts, line weights, DPI, and export formats.
- Add preflight checks for clipped labels, raster DPI, missing source data, color accessibility, panel labels, and export completeness.
- Preserve vector-first output as the default.
- Keep a golden-image visual regression suite for representative biomedical figures.

Success metric:

- A user can export an SVG/PDF/TIFF bundle without needing Illustrator for routine polish.

### 2. Real Runtime Domain Model

The current SQLite JSON-blob persistence helped bootstrap the workspace quickly, but the next serious architecture move is a relational domain model.

Roadmap:

- Introduce SQLAlchemy and Alembic.
- Model `Project`, `Dataset`, `AnalysisRun`, `FigureDraft`, `ManuscriptPacket`, `ExportJob`, and `AuditEvent` as first-class entities.
- Make relationships explicit instead of embedding linked figures/datasets inside JSON payloads.
- Add durable version history for figure drafts and analysis runs.
- Replace destructive partial-recovery behavior with explicit repair states and admin-visible diagnostics.

Success metric:

- A partial or corrupted runtime database cannot silently delete user work or silently render an incomplete workspace.

### 3. Analysis Recipes, Not Menus

Biomedical users usually arrive with experimental intent, not with a statistical method name.

Roadmap:

- Build recipe-first flows such as dose-response, before/after paired assay, grouped treatment comparison, survival study, calibration curve, enzyme kinetics, and QC/outlier review.
- Store analysis inputs, assumptions, warnings, and outputs as reproducible analysis records.
- Add method explanations that are short enough for bench scientists but precise enough for manuscript methods.
- Allow Python/R code export for each analysis run.

Success metric:

- A user can choose a biomedical experiment shape and get the right analysis/figure path without browsing a statistical taxonomy.

### 4. Manuscript Workflow

AssayAtlas should own the path from figure to paper, not stop at the plot image.

Roadmap:

- Treat figure legends, methods blurbs, results summaries, source-data CSVs, and submission checklists as first-class outputs.
- Add manuscript packet versioning and review states.
- Add bundle validation for journal-specific requirements.
- Support figure order, panel grouping, supplementary figures, and source-data attachments.

Success metric:

- A manuscript team can use AssayAtlas as the source of truth for figure packets during drafting and submission.

### 5. Trust, Provenance, and Collaboration

Open-source Prism alternatives can win on trust if they make analysis history visible and reproducible.

Roadmap:

- Add audit trails for dataset imports, analysis parameter changes, figure edits, and exports.
- Add project roles and ownership once the single-workspace model is replaced.
- Add review comments and approval states for figures.
- Add immutable export snapshots so submitted figures can be reconstructed later.

Success metric:

- A lab can answer, "Which data and parameters produced the figure we submitted?" without hunting through local files.

## Technical Roadmap

### Phase 0: Stabilize the Current Release Line

Time horizon: now to 2 weeks.

Goals:

- Keep `v0.1.x` stable and easy to deploy.
- Add only low-risk fixes and documentation improvements.
- Avoid frontend rewrites until the domain model is ready.

Work:

- Add a runtime health endpoint that reports seed state and partial-recovery status.
- Add tests for corrupted JSON payloads and invalid numeric fields.
- Make partial DB recovery non-destructive unless explicitly requested.
- Document the current single-workspace limitation clearly.

### Phase 1: Replace JSON-Blob Persistence

Time horizon: 2 to 6 weeks.

Goals:

- Move from JSON payload storage to typed relational persistence.
- Keep the current UI running while changing the internal storage model.

Work:

- Add SQLAlchemy models and Alembic migrations.
- Create repositories and services for projects, datasets, analyses, figures, manuscripts, exports, and audit events.
- Build a one-time importer from the current manifest/runtime format.
- Keep the old JSON runtime behind a compatibility adapter during migration.

Exit criteria:

- Workspace and detail pages read from relational records.
- Tests validate repositories/services without regenerating the tutorial corpus.
- Existing tutorial seed content can still initialize a fresh local app.

### Phase 2: Add Analysis Runs and Figure Specs

Time horizon: 6 to 12 weeks.

Goals:

- Make figure generation reproducible from stored inputs and analysis parameters.
- Decouple figure appearance from one-off plotting code.

Work:

- Define `AnalysisRun` and `FigureSpec` schemas.
- Extract analysis builders from `scripts/build_examples.py` into replaceable recipe modules.
- Add a renderer interface with Matplotlib as the first backend.
- Add golden-image tests for visual regression.

Exit criteria:

- At least three core workflows can regenerate figures from persisted analysis records.
- A figure draft can show its dataset, recipe, parameters, results, and export history.

### Phase 3: Background Jobs and Export Reliability

Time horizon: 3 to 4 months.

Goals:

- Make large exports and figure rendering reliable as user data grows.

Work:

- Add a job table and worker process.
- Move export bundle creation into background jobs.
- Add retry/failure states, logs, and downloadable job artifacts.
- Add storage abstraction for local filesystem now and object storage later.

Exit criteria:

- Export jobs are processed asynchronously and can be retried safely.
- Users can see why an export failed and what to fix.

### Phase 4: Workspace Collaboration

Time horizon: 4 to 6 months.

Goals:

- Turn the single-user shell into a team research workspace.

Work:

- Add users, organizations, and project memberships.
- Add figure review comments and approvals.
- Add immutable snapshots for exports and submitted figure versions.
- Add basic sharing permissions for project packets.

Exit criteria:

- Multiple users can collaborate on a project without overwriting each other's figure/manuscript state.

## Product Roadmap

### Immediate Product Priorities

- Keep improving figure polish with side-by-side comparisons against Prism-style biomedical exemplars.
- Add journal export presets for `Nature`, `Cell`, `PNAS`, and a generic `Publisher TIFF`.
- Add a figure preflight panel to catch export problems before manuscript submission.
- Add upload/import flows for CSV and XLSX datasets.
- Add assay-specific templates for the highest-frequency biomedical workflows.

### Medium-Term Product Priorities

- Add figure version history.
- Add source-data table export for each figure.
- Add manuscript packet assembly for main and supplemental figures.
- Add experiment-shaped analysis wizards.
- Add reproducible code export.

### Deliberate Non-Goals For Now

- Do not chase every statistical test.
- Do not rewrite the frontend before the data model is stable.
- Do not add billing, auth, or multi-tenancy before persistence and job processing are trustworthy.
- Do not treat the tutorial corpus as the product's application model.

## Risks

### Data Loss During Recovery

Incomplete non-empty databases now enter a repair-required state instead of being silently reseeded. The remaining risk is operator misuse of deliberate reseed tools.

Mitigation:

- Keep destructive reseed flows explicit, logged, tested, and absent from routine page-load paths.

### Generator Monolith

`scripts/build_examples.py` is still too large and owns too many responsibilities.

Mitigation:

- Extract recipe modules, renderer modules, export packaging, and tutorial seeding behind typed contracts.

### Figure Quality Regression

The product's core promise depends on figure polish.

Mitigation:

- Add visual regression fixtures and journal-preflight checks before expanding many new chart types.

### Overbuilding SaaS Infrastructure Too Early

Auth, teams, and billing will distract if added before the figure and data model foundations are solid.

Mitigation:

- Sequence collaboration after persistence, analysis records, and background jobs.

## Next Sprint

Implemented sprint: `Runtime Integrity and Relational Model Preparation`.

Deliverables:

- Runtime health diagnostics report seed state, entity counts, and repair status.
- Automatic destructive partial recovery is replaced with a repair-required state plus an explicit reseed API path that requires a confirmation token.
- Numeric validation covers `completion`, `figure_count`, `dataset_count`, and nested dataset `rows`/`columns`.
- Relational model drafts for core entities live in `app/relational_schema.py` without switching routes yet.
- Migration planning docs and a manifest-to-relational import design live in `docs/RELATIONAL_MIGRATION_PLAN.md`.

Definition of done:

- The current app still runs and passes tests.
- The runtime cannot silently wipe a partially initialized database that might contain user work.
- The next implementation step toward relational persistence is unblocked and documented.
