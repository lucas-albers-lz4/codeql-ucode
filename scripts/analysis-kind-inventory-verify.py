#!/usr/bin/env python3
"""Compare a fresh fixture's inventory rows and extraction diagnostics."""
import csv
import json
import pathlib
import sys

work = pathlib.Path(sys.argv[1])
def rows(name):
    with (work / (name + '.csv')).open(newline='') as f:
        return list(csv.reader(f))[1:]

def require(condition, message):
    if not condition:
        raise SystemExit(message)

routing = json.loads((work / 'routing.json').read_text())['decisions']
require(len(routing) == 1 and routing[0]['status'] == 'plain_route_selected'
        and pathlib.Path(routing[0]['path']).resolve() == (work / 'source/control.uc').resolve(), 'unexpected routing receipt')
require(not rows('ExtractionErrors'), 'extraction errors')
files = rows('SuccessfullyExtractedFiles')
require(len(files) == 1 and pathlib.Path(files[0][0]).resolve() == (work / 'source/control.uc').resolve(), f'unexpected extracted files: {files}')
actual = rows('AnalysisKindInventory')
# Compare the complete row multiset to the checked-in fixture oracle.
with (pathlib.Path(__file__).resolve().parent.parent / 'ql/test/analysis-kind-inventory/expected.csv').open(newline='') as f:
    expected = list(csv.reader(f))[1:]
require(sorted(actual) == sorted(expected), f'inventory mismatch: actual={actual!r}')
# The CSV is a display projection; verify the BQRS entity identity separately.
from collections import defaultdict
identity_rows = json.loads((work / 'AnalysisKindInventory.json').read_text())['#select']['tuples']
groups = defaultdict(list)
for entity, file, line, col, end_line, end_col, kind, status in identity_rows:
    require('id' in entity, f'missing BQRS identity: {entity}')
    groups[entity['id']].append((entity['label'], file, line, col, end_line, end_col, kind, status))
require(len(identity_rows) == 33 and len(groups) == 25, 'unexpected entity/row multiplicity')
expected_pairs = {
    ('LexicalDeclaration', 1, 1): {('declaration', 'transparent'), ('lexical_declaration', 'supported')},
    ('LexicalDeclaration', 2, 1): {('declaration', 'transparent'), ('lexical_declaration', 'supported')},
    ('n', 1, 5): {('primary_expression', 'transparent'), ('Identifier', 'unknown')},
    ('s', 2, 5): {('primary_expression', 'transparent'), ('Identifier', 'unknown')},
    ('n', 2, 15): {('primary_expression', 'transparent'), ('Identifier', 'unknown')},
    ('n', 3, 1): {('primary_expression', 'transparent'), ('Identifier', 'unknown')},
    ('1', 1, 9): {('primary_expression', 'transparent'), ('number', 'transparent')},
    ('TemplateString', 2, 9): {('primary_expression', 'transparent'), ('template_string', 'unknown')},
}
actual_pairs = {}
for group in groups.values():
    require(len(group) in (1, 2), f'unexpected memberships on entity: {group}')
    if len(group) == 2:
        require(group[0][:6] == group[1][:6], f'identity rows disagree: {group}')
        key = (group[0][0], group[0][2], group[0][3])
        require(key not in actual_pairs, f'duplicate overlap: {key}')
        actual_pairs[key] = {(r[6], r[7]) for r in group}
require(actual_pairs == expected_pairs, f'wrong identity overlaps: {actual_pairs}')
print('analysis kind inventory: exact fixture rows and extraction checks passed')

if '--mutant' in sys.argv:
    from collections import Counter
    mutant = rows('mutant')
    missing = [row for row in expected if row[-2:] == ['Identifier', 'unknown']]
    require(len(missing) == 4, f'fixture identifier controls changed: {missing}')
    require(Counter(map(tuple, mutant)) == Counter(map(tuple, expected)) - Counter(map(tuple, missing)),
            f'mutant did not remove exactly the identifier unknown rows: {mutant}')
    require(sorted(mutant) != sorted(expected), 'unchanged oracle accepted mutant')
    print('analysis kind inventory: union-masking mutant detected')
