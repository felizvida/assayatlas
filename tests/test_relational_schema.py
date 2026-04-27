from __future__ import annotations

import unittest

from app.relational_schema import RELATIONAL_SCHEMA_DRAFTS, schema_by_table


class RelationalSchemaDraftTest(unittest.TestCase):
    def test_core_domain_tables_are_drafted(self) -> None:
        schema = schema_by_table()

        self.assertEqual(
            {
                "projects",
                "datasets",
                "analysis_runs",
                "figure_drafts",
                "manuscript_packets",
                "export_jobs",
                "audit_events",
            },
            set(schema),
        )

    def test_tables_have_primary_keys_and_relationships(self) -> None:
        schema = schema_by_table()

        self.assertEqual(schema["projects"].primary_key, "id")
        self.assertEqual(schema["datasets"].foreign_keys["project_id"], "projects.id")
        self.assertEqual(schema["analysis_runs"].foreign_keys["dataset_id"], "datasets.id")
        self.assertEqual(schema["figure_drafts"].foreign_keys["analysis_run_id"], "analysis_runs.id")
        self.assertEqual(schema["manuscript_packets"].foreign_keys["project_id"], "projects.id")
        self.assertEqual(schema["export_jobs"].foreign_keys["figure_draft_id"], "figure_drafts.id")

    def test_draft_keeps_json_to_bounded_payload_columns(self) -> None:
        json_columns = {
            f"{table.name}.{column.name}"
            for table in RELATIONAL_SCHEMA_DRAFTS
            for column in table.columns
            if column.storage_type == "JSON"
        }

        self.assertEqual(
            {
                "analysis_runs.parameters_json",
                "analysis_runs.results_json",
                "analysis_runs.warnings_json",
                "figure_drafts.figure_spec_json",
                "audit_events.payload_json",
            },
            json_columns,
        )


if __name__ == "__main__":
    unittest.main()
