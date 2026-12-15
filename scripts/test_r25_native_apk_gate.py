"""Offline boundary controls for the native APK admission helper."""

import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "r25_native_apk_gate", Path(__file__).resolve().with_name("r25_native_apk_gate.py"))
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class NativeApkGateTests(unittest.TestCase):
    def test_fixture_tree_requires_exact_regular_paths(self):
        expected = {f"{gate.FIXTURE_ROOT}/{path}": ("100644", "blob")
                    for path in gate.FIXTURE_PATHS}
        gate.validate_fixture_paths(expected)

        with self.assertRaisesRegex(ValueError, "path set differs"):
            gate.validate_fixture_paths({**expected, "evidence/native-apk-25-12/extra.sh":
                                         ("100755", "blob")})

        symlink = dict(expected)
        path = f"{gate.FIXTURE_ROOT}/openwrt-25.12.pem"
        symlink[path] = ("120000", "blob")
        with self.assertRaisesRegex(ValueError, "non-regular"):
            gate.validate_fixture_paths(symlink)

    def test_lock_and_archive_digest_mismatches_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = root / "lock.json"
            lock.write_bytes(b'{"schema":"pinned"}\n')
            expected = hashlib.sha256(lock.read_bytes()).hexdigest()
            self.assertEqual(gate.require_file_sha256(lock, expected, "fixture lock"), expected)

            lock.write_bytes(b'{"schema":"changed"}\n')
            with self.assertRaisesRegex(ValueError, "fixture lock digest differs"):
                gate.require_file_sha256(lock, expected, "fixture lock")

            archive = root / "package.apk"
            archive.write_bytes(b"authenticated package bytes")
            archive_pin = hashlib.sha256(archive.read_bytes()).hexdigest()
            self.assertEqual(gate.require_file_sha256(archive, archive_pin, "package"), archive_pin)
            archive.write_bytes(b"substituted package bytes")
            with self.assertRaisesRegex(ValueError, "package digest differs"):
                gate.require_file_sha256(archive, archive_pin, "package")

    def test_bundled_runner_receives_a_fresh_output_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = root / "bundle"
            bundle.mkdir()
            (bundle / "bundle-manifest.json").write_text("{}\n")
            fixture = root / "data" / gate.FIXTURE_ROOT / "luci-base"
            fixture.mkdir(parents=True)
            oracle = {"schema": "ucode-installed-stage-v1", "files": [{
                "path": "usr/share/rpcd/ucode/example", "sha256": "a" * 64,
                "expect_success": True,
                "route": {"classification": "plain", "reason": "ucode_extension",
                          "status": "plain_route_selected", "inconclusive_reason": None}}]}
            (fixture / "oracle.json").write_text(json.dumps(oracle))
            commands = []

            def stub_runner(label, argv, output_root, records, *, env, cwd=None, timeout=300):
                output = Path(argv[argv.index("--output") + 1])
                self.assertFalse(output.exists(), "runner output must be fresh at call time")
                self.assertEqual(output.name, "run-luci")
                output.mkdir()
                (output / "output").mkdir()
                coverage = {"files": [{"path": entry["path"], "sha256": entry["sha256"],
                            "route": entry["route"], "successful_count": 1,
                            "extraction_error_count": 0} for entry in oracle["files"]],
                            "sarif": {"result_count": 0, "rule_ids": ["ucode/m4/direct-rpc-shell-word"]}}
                (output / "output/coverage-manifest.json").write_text(json.dumps(coverage))
                records.append({"label": label, "exit_status": 0})
                return b""

            with patch.object(gate, "command", side_effect=stub_runner):
                summary = gate.run_producer("luci-base", {}, root, bundle,
                    root / "codeql", root / "codeql.zip", commands)

            self.assertEqual(summary["member_count"], 1)
            self.assertEqual(summary["successful_count"], 1)


if __name__ == "__main__":
    unittest.main()
