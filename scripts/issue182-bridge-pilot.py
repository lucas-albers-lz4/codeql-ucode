#!/usr/bin/env python3
"""Fresh extraction of the testing-only fixture-bound markup association pilot."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tests/data/issue182-bridge'
QUERY = ROOT / 'ql/src/testing/issue182-bridge'
EXPECTED = {'positive.uc', 'positive.ut', 'near-miss.uc', 'near-miss.ut', 'dynamic.uc',
            'unknown-receiver.uc', 'scope-variable.uc', 'include.uc', 'include.ut', 'shadow.uc',
            'shadow.ut', 'malformed.uc', 'malformed.ut', 'duplicate-key.uc', 'spread.uc',
            'computed.uc', 'wrong-path.uc', 'dispatcher.uc',
            'modules/luci-base/ucode/template/error500.ut', 'modules/luci-base/ucode/template/error404.ut',
            'decoy/error500.ut', 'source-dynamic.uc', 'source-unsupported.uc', 'source-missing.uc'}
STATUSES = {'positive.uc': 'conditional_witness', 'near-miss.uc': 'explicit_scope_name_absent_inherited_unknown',
            'dynamic.uc': 'inconclusive_dynamic_path', 'unknown-receiver.uc': 'inconclusive_receiver',
            'wrong-path.uc': 'inconclusive_mapping', 'scope-variable.uc': 'inconclusive_scope',
            'duplicate-key.uc': 'inconclusive_scope', 'spread.uc': 'inconclusive_scope',
            'computed.uc': 'inconclusive_scope', 'include.uc': 'inconclusive_template_remainder',
            'shadow.uc': 'inconclusive_template_remainder', 'malformed.uc': 'inconclusive_diagnostics',
            'dispatcher.uc': 'inconclusive_template_remainder',
            'source-dynamic.uc': 'inconclusive_dynamic_path',
            'source-unsupported.uc': 'inconclusive_mapping', 'source-missing.uc': 'inconclusive_mapping'}
PINS = {'dispatcher.uc': '4f9923cf569aeebb956343d208bcc38f40d8a26d2f46f12c5539a9582fa4f037',
        'modules/luci-base/ucode/template/error500.ut': '6c7a519229524d7a34b18c5da97cb8b05f622ee0938fe1a4b2d2516a6adf1887',
        'modules/luci-base/ucode/template/error404.ut': '8fa2306435be3aca3ca59b09adaaa0190292c6cfe2fecda9df4eb3eeac5b8552'}


def main():
    if not __debug__:
        raise RuntimeError('This evidence runner requires assertions')
    cli = Path(os.environ['CODEQL']).resolve(strict=True)
    pack = Path(os.environ['UCODE_EXTRACTOR_PACK']).resolve(strict=True)
    revision = os.environ['UCODE_EXTRACTOR_PACK_SOURCE_REVISION']
    if not revision.strip():
        raise ValueError('Extractor pack producing revision must be supplied')
    binaries = [p for p in (pack / 'tools').glob('*/extractor') if p.is_file()]
    if len(binaries) != 1:
        raise ValueError(f'Expected one physical extractor binary: {binaries}')
    out = Path(os.environ['ISSUE182_BRIDGE_OUT']).absolute()
    out.mkdir(parents=True, exist_ok=False)
    assert not SOURCE.is_symlink() and not any(p.is_symlink() for p in SOURCE.rglob('*'))
    assert {p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*') if p.is_file()} == EXPECTED
    inputs = {p.relative_to(SOURCE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCE.rglob('*') if p.is_file()}
    assert all(inputs[name] == digest for name, digest in PINS.items()), inputs
    (out / 'pack-provenance.json').write_text(json.dumps({'producer_revision': revision, 'pack': str(pack), 'extractor': str(binaries[0]), 'extractor_sha256': hashlib.sha256(binaries[0].read_bytes()).hexdigest()}, indent=2) + '\n')
    (out / 'inputs.json').write_text(json.dumps(inputs, indent=2, sort_keys=True) + '\n')
    counter = 0

    def run(*args):
        nonlocal counter
        command = [str(cli), *map(str, args)]
        result = subprocess.run(command, text=True, capture_output=True)
        (out / f'{counter:02}-command.json').write_text(json.dumps({'argv': command, 'exit': result.returncode}) + '\n')
        (out / f'{counter:02}-stdout').write_text(result.stdout)
        (out / f'{counter:02}-stderr').write_text(result.stderr)
        counter += 1
        if result.returncode:
            raise RuntimeError(f'Command failed: {command!r}; see retained output')
        return result.stdout

    version = json.loads(run('version', '--format=json'))
    assert version['version'] == '2.27.4', version
    resolved = run('resolve', 'library-path', f'--query={QUERY / "Bridge.ql"}', f'--search-path={ROOT}:{pack}')
    assert str(ROOT / 'ql/lib/ucode.dbscheme') in resolved and str(ROOT / 'ql/src') in resolved, resolved
    db = out / 'db'
    run('database', 'init', db, '--language=ucode', f'--search-path={pack}', f'--source-root={SOURCE}')
    run('database', 'index-files', db, '--language=ucode', '--include=**/*.uc', '--include=**/*.ut', f'--working-dir={SOURCE}')
    receipt = json.loads((db / 'trap/ucode/routing.json').read_text())
    (out / 'routing.json').write_text(json.dumps(receipt, indent=2) + '\n')
    decisions = receipt['decisions']
    assert len(decisions) == len(EXPECTED) and {Path(d['path']).resolve().as_uri() for d in decisions} == {(SOURCE / n).resolve().as_uri() for n in EXPECTED}
    for d in decisions:
        if d['path'].endswith('.ut'):
            assert d['classification'] == 'markup' and d['status'] == 'inconclusive' and d['inconclusive_reason'] == 'markup_not_modeled', d
        else:
            assert d['classification'] == 'plain' and d['status'] == 'plain_route_selected', d
    run('database', 'finalize', db)
    with zipfile.ZipFile(db / 'src.zip') as archive:
        names = archive.namelist()
        expected_names = {str((SOURCE / n).resolve()).lstrip('/') for n in EXPECTED}
        assert len(names) == len(expected_names) and set(names) == expected_names, names
        assert all(hashlib.sha256(archive.read(str((SOURCE / n).resolve()).lstrip('/'))).hexdigest() == inputs[n] for n in EXPECTED)

    def query(name, path):
        bqrs = out / f'{name}.bqrs'
        run('query', 'run', path, f'--database={db}', f'--search-path={ROOT}:{pack}', f'--output={bqrs}', '--threads=1', '--ram=2048')
        return json.loads(run('bqrs', 'decode', '--format=json', '--entities=id,url,string', bqrs))['#select']['tuples']

    files = query('files', ROOT / 'ql/src/diagnostics/SuccessfullyExtractedFiles.ql')
    assert len(files) == len(EXPECTED) - 1
    assert {r[0]['url']['uri'] for r in files} == {(SOURCE / n).resolve().as_uri() for n in EXPECTED - {'malformed.ut'}}
    errors = query('errors', ROOT / 'ql/src/diagnostics/ExtractionErrors.ql')
    assert len(errors) == 2 and {(r[0]['url']['uri'], r[0]['url']['startLine'], r[0]['url']['startColumn'], r[0]['url']['endLine'], r[0]['url']['endColumn'], r[2]) for r in errors} == {((SOURCE / 'malformed.ut').resolve().as_uri(), 1, 3, 1, 2, 2), ((SOURCE / 'malformed.ut').resolve().as_uri(), 1, 1, 1, 5, 2)}, errors
    assert {r[0]['label'] for r in errors} == {
        'A parse error occurred (expected identifier symbol). Check the syntax of the file. If the file is invalid, correct the error or exclude the file from analysis.',
        'Missing value for field: expression_tag::child',
    }, errors
    assert all(r[1] == f"Extraction failed in {SOURCE / 'malformed.ut'} with error {r[0]['label']}" for r in errors), errors
    statuses = query('statuses', QUERY / 'Statuses.ql')
    expected_statuses = {((SOURCE / n).resolve().as_uri(), 44 if n == 'dispatcher.uc' else 1, 3 if n == 'dispatcher.uc' else 1): v for n, v in STATUSES.items()}
    expected_statuses[((SOURCE / 'positive.uc').resolve().as_uri(), 1, 53)] = 'inconclusive_receiver'
    expected_statuses[((SOURCE / 'dispatcher.uc').resolve().as_uri(), 27, 3)] = 'inconclusive_template_remainder'
    assert len(statuses) == len(expected_statuses) and {(r[0]['url']['uri'], r[0]['url']['startLine'], r[0]['url']['startColumn']): r[1] for r in statuses} == expected_statuses, statuses
    source_maps = query('source-mapping', QUERY / 'SourceMapping.ql')
    def mapped_entity(e):
        u = e['url']
        return (u['uri'], e['label'], u['startLine'], u['startColumn'], u['endLine'], u['endColumn'])
    dispatcher_uri = (SOURCE / 'dispatcher.uc').resolve().as_uri()
    assert len(source_maps) == 2 and {(mapped_entity(r[0]), r[1], mapped_entity(r[2])) for r in source_maps} == {
        ((dispatcher_uri, 'CallExpression', 27, 3, 27, 61), 'error404', ((SOURCE / 'modules/luci-base/ucode/template/error404.ut').resolve().as_uri(), 'Markup', 1, 1, 14, 24)),
        ((dispatcher_uri, 'CallExpression', 44, 3, 52, 4), 'error500', ((SOURCE / 'modules/luci-base/ucode/template/error500.ut').resolve().as_uri(), 'Markup', 1, 1, 67, 7)),
    }, source_maps
    assert len({r[0]['id'] for r in source_maps}) == 2 and len({r[2]['id'] for r in source_maps}) == 2
    projection = query('source-projection', QUERY / 'SourceProjection.ql')
    expected_projection = {(n, 'modules/luci-base/ucode/template/' + n + '.ut') for n in ('error404', 'error500', 'missing')}
    assert len(projection) == 3 and {tuple(r) for r in projection} == expected_projection, projection
    projection_mutation = query('source-projection-mutation', QUERY / 'SourceProjectionMutation.ql')
    forbidden = {(n, 'modules/luci-base/ucode/template/' + n + '.ut') for n in ('../decoy/error500', '/error500')}
    assert len(projection_mutation) == 5 and {tuple(r) for r in projection_mutation} == expected_projection | forbidden, projection_mutation
    source_controls = query('source-path-controls', QUERY / 'SourcePathControls.ql')
    assert len(source_controls) == 2 and {(r[0], r[1]['url']['uri']) for r in source_controls} == {('error404', (SOURCE / 'modules/luci-base/ucode/template/error404.ut').resolve().as_uri()), ('error500', (SOURCE / 'modules/luci-base/ucode/template/error500.ut').resolve().as_uri())}, source_controls
    source_mutation = query('source-path-mutation', QUERY / 'SourcePathMutation.ql')
    assert len(source_mutation) == 3 and {(r[0], r[1]['url']['uri']) for r in source_mutation} == {('error404', (SOURCE / 'modules/luci-base/ucode/template/error404.ut').resolve().as_uri()), ('error500', (SOURCE / 'modules/luci-base/ucode/template/error500.ut').resolve().as_uri()), ('error500', (SOURCE / 'decoy/error500.ut').resolve().as_uri())}, source_mutation
    assert {(r[0], r[1]['id']) for r in source_controls} < {(r[0], r[1]['id']) for r in source_mutation}
    decoys = query('decoy-inventory', QUERY / 'DecoyInventory.ql')
    assert len(decoys) == 2 and len({r[0]['id'] for r in decoys}) == 2
    assert {(r[0]['url']['uri'], r[0]['url']['startLine'], r[0]['url']['startColumn'], r[0]['url']['endLine'], r[0]['url']['endColumn']) for r in decoys} == {((SOURCE / 'positive.uc').resolve().as_uri(), 1, 1, 1, 50), ((SOURCE / 'positive.uc').resolve().as_uri(), 1, 53, 1, 94)}, decoys
    selected_statuses = [r[0] for r in statuses if r[0]['url']['uri'] == (SOURCE / 'positive.uc').resolve().as_uri()]
    assert {(r['id'], r['url']['startColumn'], r['url']['endColumn']) for r in selected_statuses} == {(r[0]['id'], r[0]['url']['startColumn'], r[0]['url']['endColumn']) for r in decoys}
    rows = query('bridge', QUERY / 'Bridge.ql')
    def row_id(row):
        return (Path(row[0]['url']['uri']).name, row[2]['label'], Path(row[4]['url']['uri']).name,
                row[5]['label'], row[4]['url']['startLine'], row[4]['url']['startColumn'],
                row[4]['url']['endLine'], row[4]['url']['endColumn'])
    expected = {('positive.uc', 'message', 'positive.ut', 'message', 1, 1, 1, 13),
                ('dispatcher.uc', 'title', 'error500.ut', 'title', 58, 6, 58, 16),
                ('dispatcher.uc', 'message', 'error500.ut', 'message', 59, 23, 59, 35)}
    assert len(rows) == len(expected) and {row_id(r) for r in rows} == expected, rows
    assert next(r[0]['id'] for r in rows if r[0]['url']['uri'] == (SOURCE / 'positive.uc').resolve().as_uri()) == next(r[0]['id'] for r in decoys if r[0]['url']['startColumn'] == 1)
    def entity(entity):
        u = entity['url']
        return (u['uri'], entity['label'], u['startLine'], u['startColumn'], u['endLine'], u['endColumn'])
    def expected_entity(file, label, *span):
        return ((SOURCE / ('modules/luci-base/ucode/template/' + file if file == 'error500.ut' else file)).resolve().as_uri(), label, *span)
    full_expected = {
        (expected_entity('positive.uc', 'CallExpression', 1, 1, 1, 50), expected_entity('positive.uc', 'Pair', 1, 26, 1, 47), expected_entity('positive.uc', 'message', 1, 26, 1, 32), expected_entity('positive.uc', 'request_value', 1, 35, 1, 47), expected_entity('positive.ut', 'ExpressionTag', 1, 1, 1, 13), expected_entity('positive.ut', 'message', 1, 4, 1, 10)),
        (expected_entity('dispatcher.uc', 'CallExpression', 44, 3, 52, 4), expected_entity('dispatcher.uc', 'Pair', 45, 4, 45, 41), expected_entity('dispatcher.uc', 'title', 45, 4, 45, 8), expected_entity('dispatcher.uc', 'BinaryExpression', 45, 11, 45, 41), expected_entity('error500.ut', 'ExpressionTag', 58, 6, 58, 16), expected_entity('error500.ut', 'title', 58, 9, 58, 13)),
        (expected_entity('dispatcher.uc', 'CallExpression', 44, 3, 52, 4), expected_entity('dispatcher.uc', 'Pair', 46, 4, 50, 4), expected_entity('dispatcher.uc', 'message', 46, 4, 46, 10), expected_entity('dispatcher.uc', 'CallExpression', 46, 13, 50, 4), expected_entity('error500.ut', 'ExpressionTag', 59, 23, 59, 35), expected_entity('error500.ut', 'message', 59, 26, 59, 32)),
    }
    assert {tuple(entity(e) for e in r) for r in rows} == full_expected, rows
    for row in rows:
        assert len({e['id'] for e in row}) == len(row), row
    real = [r for r in rows if r[0]['url']['uri'] == (SOURCE / 'dispatcher.uc').resolve().as_uri()]
    assert real[0][0]['id'] == real[1][0]['id'] and real[0][1]['id'] != real[1][1]['id']
    parents = query('parents', QUERY / 'Parents.ql')
    assert len(parents) == len(rows)
    by_key = {r[1]['id']: r for r in parents}
    assert len(by_key) == len(rows)
    assert by_key[real[0][1]['id']][2]['id'] == by_key[real[1][1]['id']][2]['id']
    assert by_key[real[0][1]['id']][11]['id'] == by_key[real[1][1]['id']][11]['id']
    for row in rows:
        call, pair, key, value, tag, read = row
        witness = by_key[pair['id']]
        assert witness[0]['id'] == call['id'] and witness[2]['id'] == witness[16]['id']
        if call['url']['uri'] == (SOURCE / 'dispatcher.uc').resolve().as_uri():
            assert entity(witness[2]) == expected_entity('dispatcher.uc', 'Object', 44, 30, 52, 3)
            assert entity(witness[11]) == expected_entity('error500.ut', 'Markup', 1, 1, 67, 7)
        else:
            assert entity(witness[2]) == expected_entity('positive.uc', 'Object', 1, 24, 1, 49)
            assert entity(witness[11]) == expected_entity('positive.ut', 'Markup', 1, 1, 1, 14)
        assert witness[4]['id'] == key['id'] and witness[5]['id'] == pair['id'] and witness[6] == 0
        assert witness[7]['id'] == value['id'] and witness[8]['id'] == pair['id'] and witness[9] == 2
        assert witness[10]['id'] == tag['id'] and witness[11]['label'] == 'Markup'
        assert witness[13]['id'] == read['id'] and witness[14]['id'] == tag['id'] and witness[15] == 1
        if key['label'] == 'title':
            assert witness[3] == 1 and witness[12] == 2
        elif call['url']['uri'] == (SOURCE / 'dispatcher.uc').resolve().as_uri():
            assert witness[3] == 3 and witness[12] == 4
        else:
            assert witness[3] == 1 and witness[12] == 0
    names = query('name-mutation', QUERY / 'NameMutation.ql')
    name_extras = {
        ('dispatcher.uc', 'title', 'error500.ut', 'message', 59, 23, 59, 35),
        ('dispatcher.uc', 'message', 'error500.ut', 'title', 58, 6, 58, 16),
        ('dispatcher.uc', 'exception', 'error500.ut', 'title', 58, 6, 58, 16),
        ('dispatcher.uc', 'exception', 'error500.ut', 'message', 59, 23, 59, 35),
        ('near-miss.uc', 'message', 'near-miss.ut', 'other', 1, 1, 1, 11),
    }
    assert len(names) == 8 and {row_id(r) for r in names} == expected | name_extras, names
    by_name = {r[2]['label']: tuple(entity(e) for e in r) for r in real}
    title, message = by_name['title'], by_name['message']
    exception_head = (title[0], expected_entity('dispatcher.uc', 'Pair', 51, 4, 51, 16),
                      expected_entity('dispatcher.uc', 'exception', 51, 4, 51, 12),
                      expected_entity('dispatcher.uc', 'ex', 51, 15, 51, 16))
    near = (expected_entity('near-miss.uc', 'CallExpression', 1, 1, 1, 50),
            expected_entity('near-miss.uc', 'Pair', 1, 26, 1, 47),
            expected_entity('near-miss.uc', 'message', 1, 26, 1, 32),
            expected_entity('near-miss.uc', 'request_value', 1, 35, 1, 47),
            expected_entity('near-miss.ut', 'ExpressionTag', 1, 1, 1, 11),
            expected_entity('near-miss.ut', 'other', 1, 4, 1, 8))
    full_name_extras = {title[:4] + message[4:], message[:4] + title[4:],
                        exception_head + title[4:], exception_head + message[4:], near}
    assert {tuple(entity(e) for e in r) for r in names} == full_expected | full_name_extras
    assert {tuple(e['id'] for e in r) for r in rows} <= {tuple(e['id'] for e in r) for r in names}
    mappings = query('mapping-mutation', QUERY / 'MappingMutation.ql')
    mapping_extra = ('wrong-path.uc', 'message', 'positive.ut', 'message', 1, 1, 1, 13)
    assert len(mappings) == 4 and {row_id(r) for r in mappings} == expected | {mapping_extra}, mappings
    wrong = (expected_entity('wrong-path.uc', 'CallExpression', 1, 1, 1, 51),
             expected_entity('wrong-path.uc', 'Pair', 1, 27, 1, 48),
             expected_entity('wrong-path.uc', 'message', 1, 27, 1, 33),
             expected_entity('wrong-path.uc', 'request_value', 1, 36, 1, 48),
             expected_entity('positive.ut', 'ExpressionTag', 1, 1, 1, 13),
             expected_entity('positive.ut', 'message', 1, 4, 1, 10))
    assert {tuple(entity(e) for e in r) for r in mappings} == full_expected | {wrong}
    assert {tuple(e['id'] for e in r) for r in rows} <= {tuple(e['id'] for e in r) for r in mappings}
    assert inputs == {p.relative_to(SOURCE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCE.rglob('*') if p.is_file()}
    print(f'Pilot checks passed; evidence: {out}')


if __name__ == '__main__':
    main()
