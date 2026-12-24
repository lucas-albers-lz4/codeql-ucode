"""Controls for preparing the pinned upstream multi-case fixture layout."""

import runpy
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[3] / "scripts/upstream-ucode-compatibility.py"
testcase_bodies = runpy.run_path(str(SCRIPT))["testcase_bodies"]
FIRST = b"-- Expect stdout --\n1\n-- End --\n-- Testcase --\n{{ 1 }}\n  -- End --\n"
SECOND = b"-- Expect stdout --\n2\n-- End --\n-- Testcase --\n{{ 2 }}\n-- End --\n"


class CaseLayoutTests(unittest.TestCase):
    def test_padded_end_marker_does_not_consume_next_expectation(self):
        bodies = testcase_bodies(FIRST + SECOND, "fixture", multi_case=True)
        self.assertEqual(bodies, [b"{{ 1 }}\n", b"{{ 2 }}\n"])

    def test_mode_arguments_are_outside_supported_layout(self):
        raw_case = b" -- Args -- \n-R\n-- End --\n" + SECOND
        with self.assertRaisesRegex(ValueError, "unsupported multi-case layout"):
            testcase_bodies(FIRST + raw_case, "fixture", multi_case=True)

    def test_support_file_marker_is_rejected_without_space_before_dashes(self):
        first_with_file = FIRST.replace(b"  -- End --", b"-- File helper.uc--\ntext\n-- End --")
        with self.assertRaisesRegex(ValueError, "unsupported multi-case layout"):
            testcase_bodies(first_with_file + SECOND, "fixture", multi_case=True)


if __name__ == "__main__":
    unittest.main()
