import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from diff_to_eval.cli import build_case, main, parse_changed_files


SAMPLE_DIFF = """diff --git a/scripts/commit_daily_update.sh b/scripts/commit_daily_update.sh
index 1111111..2222222 100755
--- a/scripts/commit_daily_update.sh
+++ b/scripts/commit_daily_update.sh
@@ -1,5 +1,6 @@
 #!/usr/bin/env bash
 set -euo pipefail
+echo "checking expected paths"
-echo "old"
diff --git a/docs/automation-runbook.md b/docs/automation-runbook.md
index 3333333..4444444 100644
--- a/docs/automation-runbook.md
+++ b/docs/automation-runbook.md
@@ -4,3 +4,4 @@
 Run the publishing workflow.
+Document the dirty-path guard.
"""


class DiffToEvalTests(unittest.TestCase):
    def test_parse_changed_files_counts_additions_and_deletions(self) -> None:
        files = parse_changed_files(SAMPLE_DIFF)

        self.assertEqual(len(files), 2)
        self.assertEqual(files[0].path, "scripts/commit_daily_update.sh")
        self.assertEqual(files[0].additions, 1)
        self.assertEqual(files[0].deletions, 1)
        self.assertEqual(files[1].path, "docs/automation-runbook.md")

    def test_build_case_infers_tags_and_checks(self) -> None:
        case = build_case(
            diff_text=SAMPLE_DIFF,
            title="Publish guard",
            objective="Catch unsafe publish diffs.",
            expected_outcome="The guard blocks unrelated changes.",
            notes="Regression case from profile repo automation.",
        )

        self.assertIn("shell", case.risk_tags)
        self.assertIn("automation", case.risk_tags)
        self.assertIn("documentation", case.risk_tags)
        self.assertIn("bash -n scripts/commit_daily_update.sh", case.suggested_checks)
        self.assertTrue(case.case_id.startswith("publish-guard-"))

    def test_cli_writes_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            diff_path = Path(tmp) / "sample.diff"
            output_path = Path(tmp) / "case.json"
            diff_path.write_text(SAMPLE_DIFF, encoding="utf-8")

            with redirect_stdout(StringIO()):
                exit_code = main([
                    str(diff_path),
                    "--title",
                    "Publish guard",
                    "--output",
                    str(output_path),
                ])

            payload = json.loads(output_path.read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(payload["schema_version"], "diff-to-eval.v1")
        self.assertEqual(payload["changed_files"][0]["path"], "scripts/commit_daily_update.sh")

    def test_empty_diff_returns_usage_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            diff_path = Path(tmp) / "empty.diff"
            diff_path.write_text("", encoding="utf-8")

            with redirect_stderr(StringIO()):
                exit_code = main([str(diff_path), "--title", "Empty"])

        self.assertEqual(exit_code, 2)


if __name__ == "__main__":
    unittest.main()
