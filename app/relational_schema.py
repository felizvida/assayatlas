from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ColumnDraft:
    name: str
    storage_type: str
    nullable: bool = False
    primary_key: bool = False
    unique: bool = False
    indexed: bool = False
    foreign_key: str | None = None


@dataclass(frozen=True)
class TableDraft:
    name: str
    purpose: str
    columns: tuple[ColumnDraft, ...]

    @property
    def primary_key(self) -> str | None:
        for column in self.columns:
            if column.primary_key:
                return column.name
        return None

    @property
    def foreign_keys(self) -> dict[str, str]:
        return {
            column.name: column.foreign_key
            for column in self.columns
            if column.foreign_key is not None
        }


RELATIONAL_SCHEMA_DRAFTS: tuple[TableDraft, ...] = (
    TableDraft(
        name="projects",
        purpose="Top-level research workspaces that own analyses, figures, manuscripts, and exports.",
        columns=(
            ColumnDraft("id", "Integer", primary_key=True),
            ColumnDraft("slug", "String(140)", unique=True, indexed=True),
            ColumnDraft("name", "String(220)"),
            ColumnDraft("status", "String(80)"),
            ColumnDraft("tone", "String(40)"),
            ColumnDraft("summary", "Text"),
            ColumnDraft("owner", "String(160)"),
            ColumnDraft("target_journal", "String(160)"),
            ColumnDraft("completion", "Integer"),
            ColumnDraft("due_date", "String(80)", nullable=True),
            ColumnDraft("created_at", "DateTime"),
            ColumnDraft("updated_at", "DateTime"),
        ),
    ),
    TableDraft(
        name="datasets",
        purpose="Imported assay tables and source datasets with ownership, provenance, and shape metadata.",
        columns=(
            ColumnDraft("id", "Integer", primary_key=True),
            ColumnDraft("slug", "String(140)", unique=True, indexed=True),
            ColumnDraft("project_id", "Integer", nullable=True, indexed=True, foreign_key="projects.id"),
            ColumnDraft("name", "String(220)"),
            ColumnDraft("kind", "String(120)"),
            ColumnDraft("source", "Text"),
            ColumnDraft("description", "Text"),
            ColumnDraft("storage_path", "String(500)"),
            ColumnDraft("row_count", "Integer"),
            ColumnDraft("column_count", "Integer"),
            ColumnDraft("checksum", "String(128)", nullable=True, indexed=True),
            ColumnDraft("created_at", "DateTime"),
            ColumnDraft("updated_at", "DateTime"),
        ),
    ),
    TableDraft(
        name="analysis_runs",
        purpose="Reproducible recipe executions connecting datasets to statistical results and figure specs.",
        columns=(
            ColumnDraft("id", "Integer", primary_key=True),
            ColumnDraft("project_id", "Integer", indexed=True, foreign_key="projects.id"),
            ColumnDraft("dataset_id", "Integer", indexed=True, foreign_key="datasets.id"),
            ColumnDraft("recipe_key", "String(160)", indexed=True),
            ColumnDraft("status", "String(60)"),
            ColumnDraft("parameters_json", "JSON"),
            ColumnDraft("results_json", "JSON"),
            ColumnDraft("warnings_json", "JSON", nullable=True),
            ColumnDraft("created_at", "DateTime"),
            ColumnDraft("updated_at", "DateTime"),
        ),
    ),
    TableDraft(
        name="figure_drafts",
        purpose="Publication-oriented figure drafts generated from analysis runs and tracked through review.",
        columns=(
            ColumnDraft("id", "Integer", primary_key=True),
            ColumnDraft("slug", "String(140)", unique=True, indexed=True),
            ColumnDraft("project_id", "Integer", indexed=True, foreign_key="projects.id"),
            ColumnDraft("analysis_run_id", "Integer", nullable=True, indexed=True, foreign_key="analysis_runs.id"),
            ColumnDraft("title", "String(260)"),
            ColumnDraft("status", "String(80)"),
            ColumnDraft("version", "String(40)"),
            ColumnDraft("chart_path", "String(500)"),
            ColumnDraft("figure_spec_json", "JSON"),
            ColumnDraft("caption_text", "Text"),
            ColumnDraft("methods_text", "Text"),
            ColumnDraft("results_text", "Text"),
            ColumnDraft("created_at", "DateTime"),
            ColumnDraft("updated_at", "DateTime"),
        ),
    ),
    TableDraft(
        name="manuscript_packets",
        purpose="Submission packages that organize figure order, legends, methods, and journal presets.",
        columns=(
            ColumnDraft("id", "Integer", primary_key=True),
            ColumnDraft("slug", "String(140)", unique=True, indexed=True),
            ColumnDraft("project_id", "Integer", indexed=True, foreign_key="projects.id"),
            ColumnDraft("title", "String(260)"),
            ColumnDraft("status", "String(80)"),
            ColumnDraft("target_journal", "String(160)"),
            ColumnDraft("submission_preset", "String(160)"),
            ColumnDraft("narrative", "Text"),
            ColumnDraft("created_at", "DateTime"),
            ColumnDraft("updated_at", "DateTime"),
        ),
    ),
    TableDraft(
        name="export_jobs",
        purpose="Durable export work items for manuscript bundles, figures, source data, and review packets.",
        columns=(
            ColumnDraft("id", "Integer", primary_key=True),
            ColumnDraft("job_key", "String(160)", unique=True, indexed=True),
            ColumnDraft("project_id", "Integer", nullable=True, indexed=True, foreign_key="projects.id"),
            ColumnDraft("figure_draft_id", "Integer", nullable=True, indexed=True, foreign_key="figure_drafts.id"),
            ColumnDraft("title", "String(220)"),
            ColumnDraft("detail", "Text"),
            ColumnDraft("status", "String(80)"),
            ColumnDraft("artifact_path", "String(500)"),
            ColumnDraft("created_at", "DateTime"),
            ColumnDraft("updated_at", "DateTime"),
        ),
    ),
    TableDraft(
        name="audit_events",
        purpose="Append-only history for imports, analysis runs, figure edits, exports, and repairs.",
        columns=(
            ColumnDraft("id", "Integer", primary_key=True),
            ColumnDraft("event_type", "String(160)", indexed=True),
            ColumnDraft("actor", "String(160)", nullable=True),
            ColumnDraft("project_id", "Integer", nullable=True, indexed=True, foreign_key="projects.id"),
            ColumnDraft("subject_table", "String(120)"),
            ColumnDraft("subject_id", "Integer", nullable=True),
            ColumnDraft("payload_json", "JSON"),
            ColumnDraft("created_at", "DateTime"),
        ),
    ),
)


def schema_by_table() -> dict[str, TableDraft]:
    return {table.name: table for table in RELATIONAL_SCHEMA_DRAFTS}
