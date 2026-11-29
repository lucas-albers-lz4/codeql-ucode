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
