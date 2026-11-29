"""Cheap controls for hosted pilot partitioning and failure propagation."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def workflow_contract_errors(source):
    """Check the specific workflow wiring on which the pilot gate relies."""
    import re

    jobs = {}
    for match in re.finditer(r'^  ([a-z][a-z0-9-]*):\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)',
                             source, re.MULTILINE | re.DOTALL):
        jobs[match.group(1)] = match.group(2)
    errors = []
    aggregate = jobs.get('pilot-aggregate', '')
    expected_needs = '    needs: [pilot-uci, pilot-other, pilot-snapshots]'
    if aggregate.splitlines().count("    if: always() && (github.event_name == 'workflow_dispatch')") != 1:
        errors.append('aggregate condition')
    for job in ('pilot-uci', 'pilot-other', 'pilot-snapshots'):
        if jobs.get(job, '').splitlines().count("    if: github.event_name == 'workflow_dispatch'") != 1:
            errors.append(f'{job} condition')
    if re.search(r'^ {6,}if\s*:', aggregate, re.MULTILINE):
        errors.append('aggregate step condition')
    if aggregate.splitlines().count(expected_needs) != 1:
        errors.append('aggregate needs')
    for variable, job in (('UCI_RESULT', 'pilot-uci'), ('OTHER_RESULT', 'pilot-other'),
                          ('SNAPSHOT_RESULT', 'pilot-snapshots')):
        expected = f'          {variable}: ${{{{ needs.{job}.result }}}}'
        if aggregate.splitlines().count(expected) != 1:
            errors.append(f'{variable} mapping')
    if aggregate.splitlines().count('        run: bash scripts/ci-smoke-pilot-aggregate.sh') != 1:
        errors.append('aggregate command')
    for job in ('pilot-uci', 'pilot-other', 'pilot-snapshots', 'pilot-aggregate'):
        body = jobs.get(job, '')
        if not body or re.search(r'^\s*continue-on-error\s*:', body, re.MULTILINE):
            errors.append(f'{job} failure propagation')
    for job, shard in (('pilot-uci', 'uci'), ('pilot-other', 'other')):
        body = jobs.get(job, '')
        if re.search(r'^ {6,}if\s*:', body, re.MULTILINE):
            errors.append(f'{job} step condition')
        if body.splitlines().count(f'        run: bash scripts/ci-ql-smoke.sh {shard}') != 1:
            errors.append(f'{job} command')
    if re.search(r'^ {6,}if\s*:', jobs.get('pilot-snapshots', ''), re.MULTILINE):
        errors.append('snapshot step condition')
    if jobs.get('pilot-snapshots', '').splitlines().count(
            '        run: python3 -m unittest discover -s tests -v') != 1:
        errors.append('snapshot command')
    return errors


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
                    self.assertIn('unclassified smoke candidate' if mutation == 'new' else 'smoke inventory changed', result.stderr)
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
            self.assertIn('unclassified smoke candidate', result.stderr)
        extra.unlink()
        for candidate in ('m4-new-smoke.py', 'm3-additional-smoke.sh', 'markup-shell-smoke.sh'):
            extra = self.root / 'scripts' / candidate
            extra.write_text('pass\n')
            for shard in ('uci', 'other'):
                result = self.run_shard(shard)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('unclassified smoke candidate', result.stderr)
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

    def test_real_workflow_contract_and_mutations(self):
        workflow = (ROOT / '.github/workflows/ql-smoke.yml').read_text()
        self.assertEqual(workflow_contract_errors(workflow), [])
        mutations = [
            ("    if: always() && (github.event_name == 'workflow_dispatch')",
             "    if: always() && (github.event_name == 'workflow_dispatch') && success()", 'aggregate condition'),
            ('        run: bash scripts/ci-smoke-pilot-aggregate.sh',
             '        run: bash scripts/ci-smoke-pilot-aggregate.sh || true', 'aggregate command'),
            ("    if: always() && (github.event_name == 'workflow_dispatch')",
             "    if: github.event_name == 'workflow_dispatch'", 'aggregate condition'),
            ("  pilot-uci:\n    if: github.event_name == 'workflow_dispatch'",
             "  pilot-uci:\n    if: false", 'pilot-uci condition'),
            ("  pilot-other:\n    if: github.event_name == 'workflow_dispatch'",
             "  pilot-other:\n    if: false", 'pilot-other condition'),
            ("  pilot-snapshots:\n    if: github.event_name == 'workflow_dispatch'",
             "  pilot-snapshots:\n    if: false", 'pilot-snapshots condition'),
            ('      - name: Require every pilot job\n        env:',
             '      - name: Require every pilot job\n        if: false\n        env:', 'aggregate step condition'),
            ('needs.pilot-uci.result', 'needs.pilot-other.result', 'UCI_RESULT mapping'),
            ('needs.pilot-other.result', 'needs.pilot-uci.result', 'OTHER_RESULT mapping'),
            ('needs.pilot-snapshots.result', 'needs.pilot-other.result', 'SNAPSHOT_RESULT mapping'),
            ('    needs: [pilot-uci, pilot-other, pilot-snapshots]',
             '    needs: [pilot-uci, pilot-other]', 'aggregate needs'),
            ('      - name: Check committed interchange snapshots\n        run: python3 -m unittest discover -s tests -v\n  pilot-aggregate:',
             '      - name: Check committed interchange snapshots\n        continue-on-error: true\n        run: python3 -m unittest discover -s tests -v\n  pilot-aggregate:',
             'pilot-snapshots failure propagation'),
            ('      - name: Check committed interchange snapshots\n        run: python3 -m unittest discover -s tests -v\n  pilot-aggregate:',
             '      - name: Check committed interchange snapshots\n        if: false\n        run: python3 -m unittest discover -s tests -v\n  pilot-aggregate:',
             'snapshot step condition'),
            ('        run: bash scripts/ci-smoke-pilot-aggregate.sh',
             '        run: true', 'aggregate command'),
        ]
        for shard in ('uci', 'other'):
            command = f'        run: bash scripts/ci-ql-smoke.sh {shard}'
            mutations.extend([
                (command, '        run: true', f'pilot-{shard} command'),
                (command, command + ' || true', f'pilot-{shard} command'),
                (f'      - name: Pilot {shard} smoke shard\n' + command,
                 f'      - name: Pilot {shard} smoke shard\n        if: false\n' + command,
                 f'pilot-{shard} step condition'),
            ])
        for before, after, expected in mutations:
            with self.subTest(expected=expected):
                self.assertEqual(workflow.count(before), 1)
                errors = workflow_contract_errors(workflow.replace(before, after, 1))
                self.assertIn(expected, errors)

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
