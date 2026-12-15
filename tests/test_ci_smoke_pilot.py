"""Cheap controls for hosted pilot partitioning and failure propagation."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

OTHER_A = [
    'm3-smoke.sh', 'markup-ast-smoke.py', 'markup-cfg-smoke.py',
    'markup-creation-smoke.py', 'markup-association-smoke.py',
    'm4-backend-declarations-smoke.sh', 'm4-open-read-model-smoke.sh',
    'm4-template-call-arguments-smoke.sh', 'm4-rename-model-smoke.sh',
    'm4-receiver-provenance-smoke.sh', 'm4-fs-binding-smoke.sh',
    'm4-viable-source-callable-smoke.sh', 'm4-imported-fs-readlink-smoke.sh',
    'm4-ssa-smoke.sh', 'm4-encode-content-smoke.sh',
    'm4-simple-call-jump-smoke.sh', 'm4-parameter-node-smoke.sh',
    'm4-single-return-system-shape-smoke.sh', 'm4-stat-model-smoke.sh',
    'm4-namespace-stat-smoke.sh', 'm4-staged-routing-smoke.sh',
    'm4-rpc-ownership-smoke.sh', 'm4-call-get-argument-smoke.sh',
    'm4-arrow-cfgscope-smoke.sh', 'm4-formal-variables-smoke.sh',
    'm4-quote-smoke.sh', 'm4-request-args-scope-smoke.sh',
    'm4-models-callee-smoke.sh', 'm4-init-action-guard-smoke.sh',
    'm4-receiver-alias-smoke.sh', 'm4-uci-helper-observation-smoke.sh',
    'm4-getblock-effect-table-smoke.sh', 'm4-variable-order-controls-smoke.sh',
    'm4-setblockdetect-effect-table-smoke.sh', 'm4-smoke.sh',
    'm4-flow-summary-smoke.sh',
]
OTHER_B = [
    'm4-setlocaltime-construction-smoke.sh', 'm4-models-local-helper-smoke.sh',
    'm4-models-fs-popen-smoke.sh', 'm4-open-wx-model-smoke.sh',
    'm4-mkdir-model-smoke.sh', 'm4-store-read-smoke.sh',
    'm4-wol-query-local-smoke.sh', 'm4-block-device-smoke.sh',
    'm4-get-a-call-smoke.sh', 'm4-receiver-direct-copy-smoke.sh',
    'm4-content-encoding-smoke.sh', 'm4-identity-arrow-smoke.sh',
    'm4-jump-local-smoke.sh', 'm4-return-out-smoke.sh',
    'm4-luci-sys-status-exec-smoke.sh', 'm4-value-flow-smoke.sh',
    'm4-markup-bridge-smoke.sh', 'm4-switch-scope-smoke.sh',
    'm4-parameter-position-smoke.sh', 'm4-switch-break-smoke.sh',
    'm4-rest-value-smoke.sh', 'm4-variable-order-smoke.sh',
    'm4-system-lexical-smoke.sh', 'm4-sys-smoke.sh',
    'm4-call-get-identifier-smoke.sh', 'm4-cfg-smoke.sh',
    'm4-analysis-kind-inventory-smoke.sh', 'm4-system-rpc-smoke.sh',
    'm4-dispatcher-formvalue-smoke.sh', 'm4-ubus-call-smoke.sh',
    'm4-fixed-helpers-smoke.sh', 'm4-imported-callee-smoke.sh',
]


def workflow_contract_errors(source):
    """Check the specific workflow wiring on which the pilot gate relies."""
    import re

    jobs = {}
    for match in re.finditer(r'^  ([a-z][a-z0-9-]*):\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)',
                             source.split("jobs:\n", 1)[-1], re.MULTILINE | re.DOTALL):
        jobs[match.group(1)] = match.group(2)
    errors = []
    if source.count('  push:\n    branches: [main]\n  pull_request:\n  workflow_dispatch:\n') != 1:
        errors.append('workflow events')
    if set(jobs) != {'pilot-uci', 'pilot-other-a', 'pilot-other-b',
                     'pilot-snapshots', 'm3-m4-smoke'}:
        errors.append('job identities')
    if re.search(r'^    name\s*:', source, re.MULTILINE):
        errors.append('custom job name')
    aggregate = jobs.get('m3-m4-smoke', '')
    expected_needs = '    needs: [pilot-uci, pilot-other-a, pilot-other-b, pilot-snapshots]'
    if aggregate.splitlines().count('    if: always()') != 1:
        errors.append('aggregate condition')
    for job in ('pilot-uci', 'pilot-other-a', 'pilot-other-b', 'pilot-snapshots'):
        if re.search(r'^    if\s*:', jobs.get(job, ''), re.MULTILINE):
            errors.append(f'{job} condition')
    if re.search(r'^ {6,}if\s*:', aggregate, re.MULTILINE):
        errors.append('aggregate step condition')
    if aggregate.splitlines().count(expected_needs) != 1:
        errors.append('aggregate needs')
    for variable, job in (('UCI_RESULT', 'pilot-uci'),
                          ('OTHER_A_RESULT', 'pilot-other-a'),
                          ('OTHER_B_RESULT', 'pilot-other-b'),
                          ('SNAPSHOT_RESULT', 'pilot-snapshots')):
        expected = f'          {variable}: ${{{{ needs.{job}.result }}}}'
        if aggregate.splitlines().count(expected) != 1:
            errors.append(f'{variable} mapping')
    if aggregate.splitlines().count('        run: bash scripts/ci-smoke-pilot-aggregate.sh') != 1:
        errors.append('aggregate command')
    for job in ('pilot-uci', 'pilot-other-a', 'pilot-other-b',
                'pilot-snapshots', 'm3-m4-smoke'):
        body = jobs.get(job, '')
        if not body or re.search(r'^\s*continue-on-error\s*:', body, re.MULTILINE):
            errors.append(f'{job} failure propagation')
    for job, shard in (('pilot-uci', 'uci'), ('pilot-other-a', 'other-a'),
                       ('pilot-other-b', 'other-b')):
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
            if name == 'scripts/m3-smoke.sh':
                path.write_text('printf "%s\\n" "$(basename "$0")" >> "$LOG"\n'
                                '[[ -e extractor-ready ]] || bash scripts/create-extractor-pack.sh\n'
                                '[[ "${FAIL:-}" != "$(basename "$0")" ]] || exit 17\n')
            elif path.suffix == '.py':
                path.write_text('import os, sys\nopen(os.environ["LOG"], "a").write(os.path.basename(__file__) + "\\n")\nsys.exit(17 if os.environ.get("FAIL") == os.path.basename(__file__) else 0)\n')
            else:
                path.write_text('printf "%s\\n" "$(basename "$0")" >> "$LOG"\n[[ "${FAIL:-}" != "$(basename "$0")" ]] || exit 17\n')
        (self.root / 'scripts/ql-smoke-pack-install.sh').write_text('install_smoke_packs() { :; }\n')
        (self.root / 'scripts/create-extractor-pack.sh').write_text(
            'printf "build\\n" >> "$LOG"\ntouch extractor-ready\n')
        (self.root / 'codeql').write_text('#!/bin/sh\nexit 0\n')
        (self.root / 'codeql').chmod(0o755)
        self.log = self.root / 'log'
        self.env = dict(os.environ, PATH=f'{self.root}:{os.environ["PATH"]}', LOG=str(self.log))

    def run_shard(self, shard, **env):
        (self.root / 'extractor-ready').unlink(missing_ok=True)
        command = ['bash', 'scripts/ci-ql-smoke.sh']
        if shard is not None:
            command.append(shard)
        return subprocess.run(command, cwd=self.root,
                              env=dict(self.env, **env), capture_output=True, text=True)

    def test_partition_complete_and_ordered(self):
        real = ['scripts/m3-smoke.sh', 'scripts/markup-ast-smoke.py',
                'scripts/markup-cfg-smoke.py', 'scripts/markup-creation-smoke.py',
                'scripts/markup-association-smoke.py', 'scripts/m4-smoke.sh']
        real += [str(p.relative_to(ROOT)) for p in (ROOT / 'scripts').glob('m4-*-smoke.sh')]
        self.assertCountEqual(self.inventory, real)
        self.assertEqual(len(self.inventory), 69)
        self.assertEqual(len(set(self.inventory)), 69)
        self.assertEqual(len(OTHER_A), 36)
        self.assertEqual(len(OTHER_B), 32)
        self.assertEqual(len(set(OTHER_A + OTHER_B)), 68)
        self.assertFalse(set(OTHER_A) & set(OTHER_B))
        self.assertEqual(set(OTHER_A + OTHER_B), {
            Path(x).name for x in self.inventory
            if x != 'scripts/m4-uci-commit-model-smoke.sh'
        })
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
        expected.insert(1, 'build')
        self.assertEqual(other, expected)
        other_wrappers = [name for name in other if name != 'build']
        self.assertEqual(set(other_wrappers + uci[1:]), {Path(x).name for x in self.inventory})

        self.log.unlink()
        result = self.run_shard('other-a')
        self.assertEqual(result.returncode, 0, result.stderr)
        other_a = self.log.read_text().splitlines()
        self.assertEqual(other_a, ['m3-smoke.sh', 'build'] + OTHER_A[1:])

        self.log.unlink()
        result = self.run_shard('other-b')
        self.assertEqual(result.returncode, 0, result.stderr)
        other_b = self.log.read_text().splitlines()
        self.assertEqual(other_b, ['build'] + OTHER_B)
        self.assertEqual(set(other_a[:1] + other_a[2:] + other_b[1:]), set(other_wrappers))

        self.log.unlink()
        result = self.run_shard(None)
        self.assertEqual(result.returncode, 0, result.stderr)
        serial = self.log.read_text().splitlines()
        expected_serial = ['m3-smoke.sh', 'markup-ast-smoke.py', 'markup-cfg-smoke.py',
                           'markup-creation-smoke.py', 'markup-association-smoke.py']
        expected_serial += ['m4-smoke.sh']
        expected_serial += sorted(Path(x).name for x in self.inventory
                                  if x.startswith('scripts/m4-') and
                                  x != 'scripts/m4-smoke.sh')
        expected_serial.insert(1, 'build')
        self.assertEqual(serial, expected_serial)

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
                for shard in ('uci', 'other', 'other-a', 'other-b'):
                    result = self.run_shard(shard)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('unclassified smoke candidate' if mutation == 'new' else 'smoke inventory changed', result.stderr)
                    self.assertFalse(self.log.exists())
                manifest.write_text(before)
                if old is None: path.unlink()
                else: path.write_text(old)

    def test_partition_assignments_fail_closed(self):
        script = self.root / 'scripts/ci-ql-smoke.sh'
        original = script.read_text()
        assignment = '    scripts/m4-setlocaltime-construction-smoke.sh\n'
        mutations = {
            'duplicate': original.replace(
                assignment, '    scripts/m4-block-device-smoke.sh\n', 1),
            'missing': original.replace(assignment, '', 1),
            'uci overlap': original.replace(
                assignment, '    scripts/m4-uci-commit-model-smoke.sh\n', 1),
        }
        for mutation, source in mutations.items():
            with self.subTest(mutation=mutation):
                self.assertNotEqual(source, original)
                script.write_text(source)
                for shard in ('other-a', 'other-b'):
                    with self.subTest(shard=shard):
                        self.log.unlink(missing_ok=True)
                        result = self.run_shard(shard)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertFalse(self.log.exists())

        script.write_text(original)

        # Legacy entrypoints remain dynamic when a classified wrapper is
        # added to the inventory before the new partition lists are updated.
        manifest = self.root / 'scripts/ci-smoke-inventory.txt'
        before = manifest.read_text()
        extra = 'scripts/m4-new-smoke.sh'
        (self.root / extra).write_text(
            'printf "%s\\n" "$(basename "$0")" >> "$LOG"\n'
            '[[ "${FAIL:-}" != "$(basename "$0")" ]] || exit 17\n')
        manifest.write_text(before + extra + '\n')
        for shard in ('other-a', 'other-b'):
            with self.subTest(new_cohort=shard):
                self.log.unlink(missing_ok=True)
                result = self.run_shard(shard)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.log.exists())
        for shard in ('uci', 'other'):
            with self.subTest(legacy_shard=shard):
                self.log.unlink(missing_ok=True)
                result = self.run_shard(shard)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(self.log.exists())
                if shard == 'other':
                    self.assertIn('m4-new-smoke.sh', self.log.read_text().splitlines())
        manifest.write_text(before)
        (self.root / extra).unlink()

    def test_unclassified_markup_and_uci_preflight_fail_closed(self):
        extra = self.root / 'scripts/markup-new-smoke.py'
        extra.write_text('pass\n')
        for shard in ('uci', 'other', 'other-a', 'other-b'):
            result = self.run_shard(shard)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('unclassified smoke candidate', result.stderr)
        extra.unlink()
        for candidate in ('m4-new-smoke.py', 'm3-additional-smoke.sh', 'markup-shell-smoke.sh'):
            extra = self.root / 'scripts' / candidate
            extra.write_text('pass\n')
            for shard in ('uci', 'other', 'other-a', 'other-b'):
                result = self.run_shard(shard)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('unclassified smoke candidate', result.stderr)
            extra.unlink()
        for shard in ('uci', 'other', 'other-a', 'other-b'):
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
            ('  pull_request:\n', '', 'workflow events'),
            ('  workflow_dispatch:\n', '', 'workflow events'),
            ('  push:\n    branches: [main]\n', '', 'workflow events'),
            ('  pilot-uci:\n', '  pilot-uci:\n    name: m3-m4-smoke\n', 'custom job name'),
            ('    if: always()', '    if: always() && success()', 'aggregate condition'),
            ('    if: always()', '    if: success()', 'aggregate condition'),
            ('        run: bash scripts/ci-smoke-pilot-aggregate.sh',
             '        run: bash scripts/ci-smoke-pilot-aggregate.sh || true', 'aggregate command'),
            *[(f'  {job}:\n', f'  {job}:\n    if: false\n', f'{job} condition')
              for job in ('pilot-uci', 'pilot-other-a', 'pilot-other-b', 'pilot-snapshots')],
            ('      - name: Require every pilot job\n        env:',
             '      - name: Require every pilot job\n        if: false\n        env:', 'aggregate step condition'),
            ('needs.pilot-uci.result', 'needs.pilot-other-a.result', 'UCI_RESULT mapping'),
            ('needs.pilot-other-a.result', 'needs.pilot-other-b.result', 'OTHER_A_RESULT mapping'),
            ('needs.pilot-other-b.result', 'needs.pilot-other-a.result', 'OTHER_B_RESULT mapping'),
            ('needs.pilot-snapshots.result', 'needs.pilot-other-a.result', 'SNAPSHOT_RESULT mapping'),
            ('    needs: [pilot-uci, pilot-other-a, pilot-other-b, pilot-snapshots]',
             '    needs: [pilot-uci, pilot-other-a, pilot-snapshots]', 'aggregate needs'),
            ('      - name: Check committed interchange snapshots\n        run: python3 -m unittest discover -s tests -v\n  m3-m4-smoke:',
             '      - name: Check committed interchange snapshots\n        continue-on-error: true\n        run: python3 -m unittest discover -s tests -v\n  m3-m4-smoke:',
             'pilot-snapshots failure propagation'),
            ('      - name: Check committed interchange snapshots\n        run: python3 -m unittest discover -s tests -v\n  m3-m4-smoke:',
             '      - name: Check committed interchange snapshots\n        if: false\n        run: python3 -m unittest discover -s tests -v\n  m3-m4-smoke:',
             'snapshot step condition'),
        ]
        for job, shard, label in (('pilot-uci', 'uci', 'Pilot uci smoke shard'),
                                  ('pilot-other-a', 'other-a', 'Pilot other A smoke cohort'),
                                  ('pilot-other-b', 'other-b', 'Pilot other B smoke cohort')):
            command = f'        run: bash scripts/ci-ql-smoke.sh {shard}'
            mutations.extend([
                (command, '        run: true', f'{job} command'),
                (command, command + ' || true', f'{job} command'),
                (f'      - name: {label}\n' + command,
                 f'      - name: {label}\n        if: false\n' + command,
                 f'{job} step condition'),
            ])
        for before, after, expected in mutations:
            with self.subTest(expected=expected):
                self.assertEqual(workflow.count(before), 1)
                errors = workflow_contract_errors(workflow.replace(before, after, 1))
                self.assertIn(expected, errors)

    def test_aggregate_requires_each_success(self):
        script = ROOT / 'scripts/ci-smoke-pilot-aggregate.sh'
        keys = ('UCI_RESULT', 'OTHER_A_RESULT', 'OTHER_B_RESULT', 'SNAPSHOT_RESULT')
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
        for shard, name in [('uci', 'm4-uci-commit-model-smoke.sh'),
                            ('other', 'markup-cfg-smoke.py'),
                            ('other-a', 'markup-cfg-smoke.py'),
                            ('other-b', 'm4-block-device-smoke.sh'),
                            (None, 'markup-cfg-smoke.py')]:
            with self.subTest(shard=shard):
                self.log.unlink(missing_ok=True)
                result = self.run_shard(shard, FAIL=name)
                self.assertEqual(result.returncode, 17, result.stderr)
                self.assertEqual(self.log.read_text().splitlines()[-1], name)


if __name__ == '__main__':
    unittest.main()
