# Relational Migration Plan

Reviewed on April 23, 2026.

## Purpose

AssayAtlas currently persists workspace entities as typed records inside SQLite JSON payload columns. That was a useful bootstrap layer, but it cannot enforce relationships, numeric ranges, required fields, or migration-level integrity. The next architecture step is to move live workspace state into relational records while keeping the current user interface stable.

The draft target schema lives in `app/relational_schema.py`.

## Target Entities

- `projects`: top-level research workspaces.
- `datasets`: imported assay tables and source-data records.
- `analysis_runs`: reproducible recipe executions with parameters, results, and warnings.
- `figure_drafts`: publication figures connected to projects and analysis runs.
- `manuscript_packets`: journal-oriented submission packets.
- `export_jobs`: durable manuscript and figure export work items.
- `audit_events`: append-only operational and scientific provenance.

The design intentionally keeps JSON only for bounded scientific payloads such as analysis parameters, results, warnings, figure specs, and audit details. Whole workspace records should no longer be stored as opaque JSON blobs.

## Migration Sequence

1. Add SQLAlchemy and Alembic without changing the route layer.
2. Translate the draft schema into ORM models and first migrations.
3. Create a manifest importer that maps `data/generated/use_cases.json` into relational seed rows.
4. Create a compatibility repository that can read from relational tables and return the current template/API view models.
5. Run the old JSON runtime and the relational repository side-by-side in tests until route behavior is identical.
6. Switch workspace reads and writes to the relational repository.
7. Keep a one-time JSON-to-relational importer for existing `data/assayatlas.db` installs.
8. Remove JSON-blob entity tables after the compatibility window closes.

## Repair Semantics

The current runtime now treats an incomplete non-empty database as `repair_required` and refuses to silently reseed it. The relational runtime should preserve that rule:

- empty database: seed from the manifest,
- complete database: serve normally,
- partial database with user data: enter repair-required state,
- explicit repair command: import, migrate, or reseed based on operator choice,
- destructive reseed: allowed only through a deliberate command/API with clear naming.

## Import Mapping

- Manifest `workspace.projects[]` becomes `projects`.
- Manifest `workspace.datasets[]` becomes `datasets`.
- Manifest `workspace.figure_drafts[]` becomes `figure_drafts`.
- Manifest `workspace.manuscripts[]` becomes `manuscript_packets`.
- Manifest `workspace.export_queue[]` becomes `export_jobs`.
- Manifest `workspace.activity_feed[]` and runtime `workspace_events` become `audit_events`.
- Tutorial `use_cases[]` remains tutorial content, not live workspace state.

## Definition Of Done

- New projects, datasets, figures, manuscripts, and exports are stored in relational tables.
- Database constraints enforce required entity fields and key relationships.
- Repository tests can validate one feature module without regenerating the full tutorial corpus.
- A corrupted or partially migrated workspace cannot silently delete user work.
- Existing tutorial seed data can initialize a fresh local app.
