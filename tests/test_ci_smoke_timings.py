import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "ci-smoke-timings.py"
spec = importlib.util.spec_from_file_location("ci_smoke_timings", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SmokeTimingTests(unittest.TestCase):
    def test_only_smoke_banners_are_timed_and_boundary_is_marked_rough(self):
        lines = [
            "job UNKNOWN STEP 2026-11-28T10:00:00Z == M3 smoke ==\n",
            "job UNKNOWN STEP 2026-11-28T10:00:01Z setup heading\n",
            "job UNKNOWN STEP 2026-11-28T10:00:04Z M3 smoke passed\n",
            "job UNKNOWN STEP 2026-11-28T10:00:10Z == m4-cfg-smoke.sh ==\n",
            "job UNKNOWN STEP 2026-11-28T10:00:20Z done\n",
        ]
        result = module.extract(lines)
        self.assertEqual(result["markers_found"], 2)
        first, last = result["intervals"]
        self.assertEqual(first["elapsed_seconds"], 10.0)
        self.assertEqual(first["outcome"], "pass text observed (non-authoritative)")
        self.assertIn("rough interval", first["boundary"])
        self.assertIsNone(last["elapsed_seconds"])
        self.assertEqual(last["boundary"], "no later banner; incomplete")

    def test_out_of_order_timestamps_remain_unknown(self):
        lines = [
            "job UNKNOWN STEP 2026-11-28T10:00:10Z == m4-a-smoke.sh ==\n",
            "job UNKNOWN STEP 2026-11-28T10:00:05Z == m4-b-smoke.sh ==\n",
        ]
        first = module.extract(lines)["intervals"][0]
        self.assertIsNone(first["elapsed_seconds"])
        self.assertTrue(first["timestamp_order_warning"])


if __name__ == "__main__":
    unittest.main()
