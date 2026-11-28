import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "ci-smoke-timings.py"
spec = importlib.util.spec_from_file_location("ci_smoke_timings", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SmokeTimingTests(unittest.TestCase):
    def test_only_smoke_banners_are_timed_and_boundary_is_marked_rough(self):
        lines = [
            "\ufeffjob with spaces\tRun smoke aggregate\t\ufeff2026-11-28T10:00:00Z == M3 smoke ==\n",
            "job with spaces\tRun smoke aggregate\t2026-11-28T10:00:01Z setup heading\n",
            "job with spaces\tRun smoke aggregate\t2026-11-28T10:00:04Z M3 smoke passed\n",
            "job with spaces\tRun smoke aggregate\t2026-11-28T10:00:10Z == Markup AST smoke ==\n",
            "job with spaces\tRun smoke aggregate\t2026-11-28T10:00:20Z == m4-cfg-smoke.sh ==\n",
            "job with spaces\tRun smoke aggregate\t2026-11-28T10:00:30Z done\n",
        ]
        result = module.extract(lines)
        self.assertEqual(result["markers_found"], 3)
        first, markup, last = result["intervals"]
        self.assertEqual(first["elapsed_seconds"], 10.0)
        self.assertEqual(first["outcome"], "pass text observed (non-authoritative)")
        self.assertIn("same rendered job/step", first["boundary"])
        self.assertEqual(markup["name"], "Markup AST smoke")
        self.assertEqual(markup["elapsed_seconds"], 10.0)
        self.assertIsNone(last["elapsed_seconds"])
        self.assertIn("incomplete", last["boundary"])

    def test_out_of_order_timestamps_remain_unknown(self):
        lines = [
            "job\tstep\t2026-11-28T10:00:10Z == m4-a-smoke.sh ==\n",
            "job\tstep\t2026-11-28T10:00:05Z == m4-b-smoke.sh ==\n",
        ]
        first = module.extract(lines)["intervals"][0]
        self.assertIsNone(first["elapsed_seconds"])
        self.assertTrue(first["timestamp_order_warning"])

    def test_other_jobs_and_steps_do_not_create_boundaries_or_pass_text(self):
        lines = [
            "smoke job\taggregate step\t2026-11-28T10:00:00Z == m4-a-smoke.sh ==\n",
            "another job\taggregate step\t2026-11-28T10:00:01Z unrelated smoke passed\n",
            "smoke job\tother step\t2026-11-28T10:00:02Z unrelated smoke passed\n",
            "smoke job\taggregate step\t2026-11-28T10:00:10Z == m4-b-smoke.sh ==\n",
        ]
        first = module.extract(lines)["intervals"][0]
        self.assertEqual(first["elapsed_seconds"], 10.0)
        self.assertEqual(first["outcome"], "unknown (no pass text observed)")

    def test_unknown_step_label_does_not_claim_actual_step_identity(self):
        lines = [
            "job\tUNKNOWN STEP\t2026-11-28T10:00:00Z == m4-a-smoke.sh ==\n",
            "job\tUNKNOWN STEP\t2026-11-28T10:00:10Z == m4-b-smoke.sh ==\n",
        ]
        first = module.extract(lines)["intervals"][0]
        self.assertEqual(first["rendered_step_label"], "UNKNOWN STEP")
        self.assertFalse(first["step_label_available"])

    def test_cli_rejects_non_utf8_and_does_not_emit_full_input_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.log"
            path.write_bytes(b"\xff\xfe")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("input log bad.log is not valid UTF-8", result.stderr)
            self.assertNotIn(directory, result.stderr)

            path.write_text(
                "job\tstep\t2026-11-28T10:00:00Z == m4-a-smoke.sh ==\n"
                "job\tstep\t2026-11-28T10:00:10Z == m4-b-smoke.sh ==\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["input_log_name"], "bad.log")
            self.assertNotIn(str(path), result.stdout)

    def test_all_markup_banner_forms_are_recognized_and_bad_rows_counted(self):
        names = ["Markup AST smoke", "Markup CFG smoke", "Markup creation smoke", "Markup association smoke"]
        lines = [f"job\tstep\t2026-11-28T10:00:0{i}Z == {name} ==\n" for i, name in enumerate(names)]
        lines.append("unparseable line\n")
        lines.append("job\tstep\tbad timestamp == m4-extra-smoke.sh ==\n")
        result = module.extract(lines)
        self.assertEqual([item["name"] for item in result["intervals"]], names)
        self.assertEqual(result["unparsed_lines"], 2)

    def test_calendar_invalid_timestamp_is_retained_as_unknown(self):
        lines = [
            "job\tstep\t2026-11-28T10:00:00Z == m4-a-smoke.sh ==\n",
            "job\tstep\t2026-99-99T10:00:01Z == m4-b-smoke.sh ==\n",
            "job\tstep\t2026-11-28T10:00:02Z == m4-c-smoke.sh ==\n",
        ]
        rows = module.extract(lines)["intervals"]
        self.assertIsNone(rows[0]["elapsed_seconds"])
        self.assertTrue(rows[0]["timestamp_parse_warning"])
        self.assertIsNone(rows[1]["elapsed_seconds"])
        self.assertTrue(rows[1]["timestamp_parse_warning"])


if __name__ == "__main__":
    unittest.main()
