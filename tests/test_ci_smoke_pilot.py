"""Cheap controls for hosted pilot partitioning and failure propagation."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'scripts').mkdir()
        for name in ('ci-ql-smoke.sh', 'ci-smoke-inventory.txt'):
            shutil.copy(ROOT / 'scripts' / name, self.root / 'scripts' / name)
        self.inventory = (self.root / 'scripts/ci-smoke-inventory.txt').read_text().splitlines()
        for name in self.inventory:
            path = self.root / name
            if path.suffix == '.py':
                path.write_text('import os, sys\nopen(os.environ["LOG"], "a").write(os.path.basename(__file__) + "\\n")\nsys.exit(17 if os.environ.get("FAIL") == os.path.basename(__file__) else 0)\n')
            else:
                path.write_text('printf "%s\\n" "$(basename "$0")" >> "$LOG"\n[[ "${FAIL:-}" != "$(basename "$0")" ]] || exit 17\n')
        (self.root / 'scripts/ql-smoke-pack-install.sh').write_text('install_smoke_packs() { :; }\n')
        (self.root / 'scripts/create-extractor-pack.sh').write_text('printf "build\\n" >> "$LOG"\n')
        (self.root / 'codeql').write_text('#!/bin/sh\nexit 0\n')
        (self.root / 'codeql').chmod(0o755)
        self.log = self.root / 'log'
        self.env = dict(os.environ, PATH=f'{self.root}:{os.environ["PATH"]}', LOG=str(self.log))

    def run_shard(self, shard, **env):
        return subprocess.run(['bash', 'scripts/ci-ql-smoke.sh', shard], cwd=self.root,
                              env=dict(self.env, **env), capture_output=True, text=True)

    def test_partition_complete_and_ordered(self):
        real = ['scripts/m3-smoke.sh', 'scripts/markup-ast-smoke.py',
                'scripts/markup-cfg-smoke.py', 'scripts/markup-creation-smoke.py',
                'scripts/markup-association-smoke.py', 'scripts/m4-smoke.sh']
        real += [str(p.relative_to(ROOT)) for p in (ROOT / 'scripts').glob('m4-*-smoke.sh')]
        self.assertCountEqual(self.inventory, real)
        self.assertEqual(len(self.inventory), 67)
        self.assertEqual(len(set(self.inventory)), 67)
        result = self.run_shard('uci')
        self.assertEqual(result.returncode, 0, result.stderr)
        uci = self.log.read_text().splitlines()
        self.assertEqual(uci, ['build', 'm4-uci-commit-model-smoke.sh'])
        self.log.unlink()
        result = self.run_shard('other')
        self.assertEqual(result.returncode, 0, result.stderr)
        other = self.log.read_text().splitlines()
        expected = ['m3-smoke.sh', 'markup-ast-smoke.py', 'markup-cfg-smoke.py',
                    'markup-creation-smoke.py', 'markup-association-smoke.py', 'm4-smoke.sh']
        expected += sorted(Path(x).name for x in self.inventory if x.startswith('scripts/m4-') and x not in ('scripts/m4-uci-commit-model-smoke.sh', 'scripts/m4-smoke.sh'))
        self.assertEqual(other, expected)
        self.assertEqual(set(other + uci[1:]), {Path(x).name for x in self.inventory})

    def test_new_missing_and_duplicate_inventory_fail_before_execution(self):
        for mutation in ('new', 'missing', 'duplicate'):
            with self.subTest(mutation=mutation):
                self.log.unlink(missing_ok=True)
                manifest = self.root / 'scripts/ci-smoke-inventory.txt'
                before = manifest.read_text()
                path = self.root / ('scripts/m4-new-smoke.sh' if mutation == 'new' else self.inventory[-1])
                old = path.read_text() if path.exists() else None
                if mutation == 'new': path.write_text('exit 0\n')
                elif mutation == 'missing': path.unlink()
                else: manifest.write_text(before + self.inventory[-1] + '\n')
                for shard in ('uci', 'other'):
                    result = self.run_shard(shard)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('smoke inventory changed', result.stderr)
                    self.assertFalse(self.log.exists())
                manifest.write_text(before)
                if old is None: path.unlink()
                else: path.write_text(old)

    def test_unclassified_markup_and_uci_preflight_fail_closed(self):
        extra = self.root / 'scripts/markup-new-smoke.py'
        extra.write_text('pass\n')
        for shard in ('uci', 'other'):
            result = self.run_shard(shard)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('unclassified markup smoke', result.stderr)
        extra.unlink()
        for shard in ('uci', 'other'):
            result = self.run_shard(shard, UCI_COMMIT_PREFLIGHT_ONLY='1')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('UCI_COMMIT_PREFLIGHT_ONLY is forbidden', result.stderr)
        self.assertFalse(self.log.exists())

    def test_snapshot_command_propagates_a_failing_test(self):
        tests = self.root / 'tests'
        tests.mkdir()
        (tests / 'test_failure.py').write_text(
            'import unittest\nclass Failure(unittest.TestCase):\n'
            '    def test_failure(self): self.fail("snapshot mutation")\n')
        result = subprocess.run(['python3', '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
                                cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('snapshot mutation', result.stderr)

    def test_aggregate_requires_each_success(self):
        script = ROOT / 'scripts/ci-smoke-pilot-aggregate.sh'
        keys = ('UCI_RESULT', 'OTHER_RESULT', 'SNAPSHOT_RESULT')
        env = dict(os.environ, **{key: 'success' for key in keys})
        def check(values):
            return subprocess.run(['bash', str(script)], env=values, capture_output=True, text=True)
        self.assertEqual(check(env).returncode, 0)
        for key in keys:
            for result in ('failure', 'cancelled', 'skipped', '', 'missing'):
                with self.subTest(job=key, result=result):
                    values = dict(env, **{key: result})
                    self.assertNotEqual(check(values).returncode, 0)
            values = dict(env)
            del values[key]
            self.assertNotEqual(check(values).returncode, 0)

    def test_shard_failure_propagates_and_stops(self):
        for shard, name in [('uci', 'm4-uci-commit-model-smoke.sh'), ('other', 'markup-cfg-smoke.py')]:
            with self.subTest(shard=shard):
                self.log.unlink(missing_ok=True)
                result = self.run_shard(shard, FAIL=name)
                self.assertEqual(result.returncode, 17, result.stderr)
                self.assertEqual(self.log.read_text().splitlines()[-1], name)


if __name__ == '__main__':
    unittest.main()
