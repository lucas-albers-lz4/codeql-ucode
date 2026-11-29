"""Exercise the real aggregate runner with cheap child smokes and a fake CLI."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class SmokePackInstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        scripts = self.root / "scripts"
        scripts.mkdir()
        for name in ("ci-ql-smoke.sh", "ql-smoke-pack-install.sh",
                     "m4-uci-helper-observation-smoke.sh", "m4-uci-commit-model-smoke.sh", "m4-namespace-stat-smoke.sh", "m4-stat-model-smoke.sh", "m4-rename-model-smoke.sh", "m4-open-read-model-smoke.sh", "m4-open-wx-model-smoke.sh", "m4-mkdir-model-smoke.sh",
                     "smoke-extractor-platform.sh"):
            shutil.copy(REPO / "scripts" / name, scripts / name)
        child = '''#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$ROOT/scripts/ql-smoke-pack-install.sh"
install_smoke_packs
printf '%s\\n' "$(basename "$0")" >> "$SMOKE_LOG"
'''
        (scripts / "markup-ast-smoke.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("markup-ast-smoke.py\\n")
if os.environ.get("FAIL_MARKUP"):
    raise SystemExit(43)
""")
        (scripts / "markup-cfg-smoke.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("markup-cfg-smoke.py\\n")
if os.environ.get("FAIL_MARKUP_CFG"):
    raise SystemExit(44)
""")
        (scripts / "markup-creation-smoke.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("markup-creation-smoke.py\\n")
if os.environ.get("FAIL_MARKUP_CREATION"):
    raise SystemExit(45)
""")
        (scripts / "markup-association-smoke.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("markup-association-smoke.py\\n")
if os.environ.get("FAIL_MARKUP_ASSOCIATION"):
    raise SystemExit(46)
""")
        (scripts / "uci-helper-observation-smoke.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("uci-helper-observation-smoke.py\\n")
if os.environ.get("FAIL_UCI"):
    raise SystemExit(47)
""")
        (scripts / "issue155-stat-ci.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("issue155-stat-ci.py\\n")
if os.environ.get("FAIL_STAT"):
    raise SystemExit(49)
""")
        (scripts / "issue155-namespace-ci.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("issue155-namespace-ci.py\\n")
if os.environ.get("FAIL_NAMESPACE_STAT"):
    raise SystemExit(52)
""")
        (scripts / "issue155-rename-ci.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("issue155-rename-ci.py\\n")
if os.environ.get("FAIL_RENAME"):
    raise SystemExit(50)
""")
        (scripts / "issue155-open-read-ci.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("issue155-open-read-ci.py\\n")
if os.environ.get("FAIL_OPEN_READ"):
    raise SystemExit(55)
""")
        (scripts / "issue155-open-wx-ci.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("issue155-open-wx-ci.py\\n")
if os.environ.get("FAIL_OPEN_WX"):
    raise SystemExit(51)
""")
        (scripts / "issue155-mkdir-ci.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("issue155-mkdir-ci.py\\n")
if os.environ.get("FAIL_MKDIR"):
    raise SystemExit(53)
""")
        (scripts / "issue53-uci-commit-ci.py").write_text("""import os
from pathlib import Path
with Path(os.environ["SMOKE_LOG"]).open("a") as log:
    log.write("issue53-uci-commit-ci.py\\n")
if os.environ.get("FAIL_UCI_COMMIT"):
    raise SystemExit(54)
""")
        for platform in ("linux64", "osx64"):
            extractor = self.root / "extractor-pack" / "tools" / platform / "extractor"
            extractor.parent.mkdir(parents=True)
            extractor.touch(mode=0o755)
        (scripts / "m4-analysis-kind-inventory-smoke.sh").write_text(child)
        (scripts / "m4-z-after-smoke.sh").write_text(child)
        (scripts / "m4-request-args-scope-smoke.sh").write_text(child)
        (scripts / "m3-smoke.sh").write_text(child)
        # A nested M3 invocation must inherit aggregate readiness.
        (scripts / "m4-block-device-smoke.sh").write_text(
            child + 'bash "$ROOT/scripts/m3-smoke.sh"\n'
        )
        (scripts / "m4-smoke.sh").write_text(child)
        fake = self.root / "codeql"
        fake.write_text('''#!/usr/bin/env bash
set -euo pipefail
[[ "$1 $2" == 'pack install' ]]
printf '%s\\n' "$3" >> "$INSTALL_LOG"
[[ "${FAIL_PACK:-}" != "$(basename "$3")" ]] || exit 23
''')
        fake.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}",
                        INSTALL_LOG=str(self.root / "installs"),
                        SMOKE_LOG=str(self.root / "smokes"))
        self.env.pop("CODEQL_UCODE_SMOKE_PACKS_READY", None)
        self.env.pop("FAIL_PACK", None)
        self.env.pop("FAIL_MARKUP", None)
        self.env.pop("FAIL_MARKUP_CFG", None)
        self.env.pop("FAIL_MARKUP_CREATION", None)
        self.env.pop("FAIL_UCI", None)
        self.env.pop("FAIL_STAT", None)
        self.env.pop("FAIL_NAMESPACE_STAT", None)
        self.env.pop("FAIL_RENAME", None)
        self.env.pop("FAIL_OPEN_READ", None)
        self.env.pop("FAIL_OPEN_WX", None)
        self.env.pop("FAIL_MKDIR", None)

    def run_script(self, name, **env):
        return subprocess.run(["bash", f"scripts/{name}"], cwd=self.root,
                              env=dict(self.env, **env), capture_output=True, text=True)

    def lines(self, name):
        path = self.root / name
        return path.read_text().splitlines() if path.exists() else []

    def timing_line(self, result, name, outcome, status):
        pattern = re.compile(rf"TIMING END name={re.escape(name)} outcome={outcome} "
                             rf"elapsed_seconds=\d+ exit_code={status}")
        self.assertTrue(any(pattern.fullmatch(line) for line in result.stdout.splitlines()),
                        result.stdout)

    def fail_timing_printf(self, pattern, status=98, occurrence=1):
        runner = self.root / "scripts/ci-ql-smoke.sh"
        source = runner.read_text()
        marker = "run_timed codeql_cli_check check_codeql_cli\n"
        self.assertEqual(source.count(marker), 1)
        override = ("timing_failure_count=0\n"
                    "printf() {\n"
                    f"    if [[ \"$1\" == '{pattern}' ]]; then\n"
                    "        timing_failure_count=$((timing_failure_count + 1))\n"
                    f"        if (( timing_failure_count == {occurrence} )); then return {status}; fi\n"
                    "    fi\n"
                    "    builtin printf \"$@\"\n"
                    "}\n")
        runner.write_text(source.replace(marker, override + marker))

    def test_aggregate_installs_once_and_preserves_order(self):
        result = self.run_script("ci-ql-smoke.sh",
                                 CODEQL_UCODE_SMOKE_PACKS_READY=str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.lines("installs"),
                         [str(self.root / "ql/lib"), str(self.root / "ql/src")])
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
                         "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
                         "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh",
                         "issue155-mkdir-ci.py", "issue155-namespace-ci.py", "issue155-open-read-ci.py", "issue155-open-wx-ci.py", "issue155-rename-ci.py", "m4-request-args-scope-smoke.sh", "issue155-stat-ci.py", "issue53-uci-commit-ci.py", "uci-helper-observation-smoke.py", "m4-z-after-smoke.sh"])
        for phase in ("codeql_cli_check", "smoke_pack_install", "m3_smoke",
                      "markup_ast_smoke", "markup_cfg_smoke", "markup_creation_smoke",
                      "markup_association_smoke", "m4-smoke.sh",
                      "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m4-request-args-scope-smoke.sh"):
            with self.subTest(phase=phase):
                self.assertIn(f"TIMING START name={phase}", result.stdout)
                self.timing_line(result, phase, "PASS", 0)

    def test_aggregate_propagates_child_failures(self):
        for child, status, trace in (
            ("m3-smoke.sh", 37, ["m3-smoke.sh"]),
            ("m4-smoke.sh", 41, ["m3-smoke.sh", "markup-ast-smoke.py", "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh"]),
            ("m4-analysis-kind-inventory-smoke.sh", 42, ["m3-smoke.sh", "markup-ast-smoke.py", "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh", "m4-analysis-kind-inventory-smoke.sh"]),
        ):
            with self.subTest(child=child):
                for log in ("installs", "smokes"):
                    (self.root / log).unlink(missing_ok=True)
                script = self.root / "scripts" / child
                original = script.read_text()
                # Fail only on the first M3 invocation, so a swallowed failure
                # cannot be detected accidentally by the nested M3 smoke.
                script.write_text(original + f'''
if [[ $(grep -cx "{child}" "$SMOKE_LOG") -eq 1 ]]; then
    exit {status}
fi
''')
                try:
                    result = self.run_script("ci-ql-smoke.sh")
                    self.assertEqual(result.returncode, status, result.stderr)
                    timing_name = "m3_smoke" if child == "m3-smoke.sh" else child
                    self.timing_line(result, timing_name, "FAIL", status)
                    self.assertEqual(self.lines("smokes"), trace)
                    self.assertEqual(self.lines("installs"),
                                     [str(self.root / "ql/lib"), str(self.root / "ql/src")])
                finally:
                    script.write_text(original)

    def test_failed_end_report_preserves_smoke_failure_status(self):
        child = self.root / "scripts/m3-smoke.sh"
        child.write_text(child.read_text() + "exit 37\n")
        self.fail_timing_printf(
            "TIMING END name=%s outcome=FAIL elapsed_seconds=%s exit_code=%s\\n")
        result = self.run_script("ci-ql-smoke.sh")
        self.assertEqual(result.returncode, 37, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh"])

    def test_successful_smoke_fails_if_end_report_fails(self):
        self.fail_timing_printf(
            "TIMING END name=%s outcome=PASS elapsed_seconds=%s exit_code=0\\n",
            occurrence=3)
        result = self.run_script("ci-ql-smoke.sh")
        self.assertEqual(result.returncode, 98, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh"])

    def test_start_report_failure_stops_before_smoke(self):
        self.fail_timing_printf("TIMING START name=%s\\n")
        result = self.run_script("ci-ql-smoke.sh")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(self.lines("installs"), [])
        self.assertEqual(self.lines("smokes"), [])

    def test_scope_installer_uses_pinned_cli_override(self):
        script = self.root / "scripts/m4-request-args-scope-smoke.sh"
        shutil.copy(REPO / "scripts/m4-request-args-scope-smoke.sh", script)
        selected = self.root / "selected" / "codeql"
        selected.parent.mkdir()
        selected.write_text('''#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$SELECTED_LOG"
exit 29
''')
        selected.chmod(0o755)
        result = self.run_script("m4-request-args-scope-smoke.sh", CODEQL=str(selected),
                                 SELECTED_LOG=str(self.root / "selected-log"))
        self.assertEqual(result.returncode, 29, result.stderr)
        self.assertEqual(self.lines("selected-log"), [f"pack install {self.root}/ql/lib"])
        self.assertEqual(self.lines("installs"), [])

    def test_request_args_scope_failure_stops_later_smokes(self):
        script = self.root / "scripts/m4-request-args-scope-smoke.sh"
        script.write_text(script.read_text() + "exit 48\n")
        result = self.run_script("ci-ql-smoke.sh")
        self.assertEqual(result.returncode, 48, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
                         "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
                         "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh",
                         "issue155-mkdir-ci.py", "issue155-namespace-ci.py", "issue155-open-read-ci.py", "issue155-open-wx-ci.py", "issue155-rename-ci.py", "m4-request-args-scope-smoke.sh"])

    def test_open_read_model_failure_stops_later_smokes(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_OPEN_READ="1")
        self.assertEqual(result.returncode, 55, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
            "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
            "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh", "issue155-mkdir-ci.py",
            "issue155-namespace-ci.py", "issue155-open-read-ci.py"])

    def test_open_wx_model_failure_stops_later_smokes(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_OPEN_WX="1")
        self.assertEqual(result.returncode, 51, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
                         "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
                         "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh", "issue155-mkdir-ci.py", "issue155-namespace-ci.py", "issue155-open-read-ci.py", "issue155-open-wx-ci.py"])

    def test_rename_model_failure_stops_later_smokes(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_RENAME="1")
        self.assertEqual(result.returncode, 50, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
                         "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
                         "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh", "issue155-mkdir-ci.py", "issue155-namespace-ci.py", "issue155-open-read-ci.py", "issue155-open-wx-ci.py", "issue155-rename-ci.py"])

    def test_mkdir_model_failure_stops_later_smokes(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_MKDIR="1")
        self.assertEqual(result.returncode, 53, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
            "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
            "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh", "issue155-mkdir-ci.py"])

    def test_namespace_stat_failure_stops_later_smokes(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_NAMESPACE_STAT="1")
        self.assertEqual(result.returncode, 52, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
            "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
            "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh", "issue155-mkdir-ci.py", "issue155-namespace-ci.py"])

    def test_stat_model_failure_stops_later_smokes(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_STAT="1")
        self.assertEqual(result.returncode, 49, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
                         "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
                         "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh",
                         "issue155-mkdir-ci.py", "issue155-namespace-ci.py", "issue155-open-read-ci.py", "issue155-open-wx-ci.py", "issue155-rename-ci.py", "m4-request-args-scope-smoke.sh", "issue155-stat-ci.py"])

    def test_uci_commit_failure_stops_later_smokes(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_UCI_COMMIT="1")
        self.assertEqual(result.returncode, 54, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
                         "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
                         "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh", "issue155-mkdir-ci.py",
                         "issue155-namespace-ci.py", "issue155-open-read-ci.py", "issue155-open-wx-ci.py", "issue155-rename-ci.py",
                         "m4-request-args-scope-smoke.sh", "issue155-stat-ci.py", "issue53-uci-commit-ci.py"])

    def test_uci_observer_failure_stops_later_smokes(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_UCI="1")
        self.assertEqual(result.returncode, 47, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py",
                         "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py", "m4-smoke.sh",
                         "m4-analysis-kind-inventory-smoke.sh", "m4-block-device-smoke.sh", "m3-smoke.sh",
                         "issue155-mkdir-ci.py", "issue155-namespace-ci.py", "issue155-open-read-ci.py", "issue155-open-wx-ci.py", "issue155-rename-ci.py", "m4-request-args-scope-smoke.sh", "issue155-stat-ci.py", "issue53-uci-commit-ci.py", "uci-helper-observation-smoke.py"])

    def test_markup_failure_stops_before_m4(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_MARKUP="1")
        self.assertEqual(result.returncode, 43, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py"])

    def test_markup_cfg_failure_stops_before_m4(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_MARKUP_CFG="1")
        self.assertEqual(result.returncode, 44, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py", "markup-cfg-smoke.py"])

    def test_markup_creation_failure_stops_before_m4(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_MARKUP_CREATION="1")
        self.assertEqual(result.returncode, 45, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py", "markup-cfg-smoke.py", "markup-creation-smoke.py"])

    def test_markup_association_failure_stops_before_m4(self):
        result = self.run_script("ci-ql-smoke.sh", FAIL_MARKUP_ASSOCIATION="1")
        self.assertEqual(result.returncode, 46, result.stderr)
        self.assertEqual(self.lines("smokes"), ["m3-smoke.sh", "markup-ast-smoke.py", "markup-cfg-smoke.py", "markup-creation-smoke.py", "markup-association-smoke.py"])

    def test_both_install_failures_stop_before_smokes(self):
        for pack, count in (("lib", 1), ("src", 2)):
            with self.subTest(pack=pack):
                (self.root / "installs").unlink(missing_ok=True)
                result = self.run_script("ci-ql-smoke.sh", FAIL_PACK=pack)
                self.assertEqual(result.returncode, 23)
                self.timing_line(result, "smoke_pack_install", "FAIL", 23)
                self.assertEqual(len(self.lines("installs")), count)
                self.assertEqual(self.lines("smokes"), [])

    def test_nested_m3_extractor_build_reports_success_and_failure(self):
        real_m3 = (REPO / "scripts/m3-smoke.sh").read_text()
        continuation = 'source "$ROOT/scripts/ql-smoke-pack-install.sh"\n'
        self.assertEqual(real_m3.count(continuation), 1)
        # Keep the real M3 build gate and timing wrapper; stop after it so this
        # focused test does not run extraction or queries.
        fixture_m3 = real_m3.split(continuation, 1)[0] + "exit 0\n"
        (self.root / "scripts/m3-smoke.sh").write_text(fixture_m3)
        builder = self.root / "scripts/create-extractor-pack.sh"
        builder.write_text('''#!/usr/bin/env bash
set -euo pipefail
printf 'create-extractor-pack.sh\\n' >> "$BUILD_LOG"
if [[ "${FAIL_BUILD:-}" ]]; then exit 31; fi
case "$OSTYPE" in
  darwin*) platform=osx64 ;;
  linux-gnu*) platform=linux64 ;;
  *) exit 32 ;;
esac
mkdir -p "extractor-pack/tools/$platform"
touch "extractor-pack/tools/$platform/extractor"
chmod +x "extractor-pack/tools/$platform/extractor"
''')
        self.env["BUILD_LOG"] = str(self.root / "builds")
        platform = "osx64" if sys.platform == "darwin" else "linux64"
        extractor = self.root / "extractor-pack" / "tools" / platform / "extractor"
        extractor.unlink()

        passed = self.run_script("m3-smoke.sh")
        self.assertEqual(passed.returncode, 0, passed.stderr)
        self.timing_line(passed, "m3_extractor_pack_build", "PASS", 0)
        self.assertLess(passed.stdout.index("TIMING START name=m3_extractor_pack_build"),
                        passed.stdout.index("TIMING END name=m3_extractor_pack_build"))
        self.assertEqual(self.lines("builds"), ["create-extractor-pack.sh"])

        extractor.unlink()
        failed = self.run_script("m3-smoke.sh", FAIL_BUILD="1")
        self.assertEqual(failed.returncode, 31, failed.stderr)
        self.timing_line(failed, "m3_extractor_pack_build", "FAIL", 31)
        self.assertEqual(self.lines("builds"), ["create-extractor-pack.sh"] * 2)

    def test_standalone_and_nested_standalone_install(self):
        for script, pairs in (("m3-smoke.sh", 1), ("m4-smoke.sh", 1),
                              ("m4-block-device-smoke.sh", 2)):
            with self.subTest(script=script):
                (self.root / "installs").unlink(missing_ok=True)
                result = self.run_script(script)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(self.lines("installs")), pairs * 2)

    def test_readiness_for_another_checkout_does_not_skip(self):
        result = self.run_script("m3-smoke.sh", CODEQL_UCODE_SMOKE_PACKS_READY="/other")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.lines("installs")), 2)

    def test_all_real_smokes_use_shared_installer(self):
        paths = [REPO / "scripts/m3-smoke.sh", *(REPO / "scripts").glob("m4*smoke.sh")]
        for path in paths:
            with self.subTest(script=path.name):
                source = path.read_text()
                self.assertIn('source "$ROOT/scripts/ql-smoke-pack-install.sh"', source)
                self.assertIn("\ninstall_smoke_packs\n", source)
                self.assertNotIn("codeql pack install", source)


if __name__ == "__main__":
    unittest.main()
