import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parent.parent
data = json.loads((V / 'candidate.json').read_text())
refs = []
def walk(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            refs.append(value)
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)
walk(data)
cache = {}
errors = []
for ref in refs:
    p = B / ref['path']
    if ref['origin'] == 'collector' and not p.resolve().is_relative_to(V):
        errors.append({'ref': ref, 'error': 'independent evidence outside verification'})
    if ref['origin'] == 'run' and not p.resolve().is_relative_to(B / 'evidences'):
        errors.append({'ref': ref, 'error': 'runtime evidence outside original archive'})
    if p not in cache:
        cache[p] = p.read_text()
    text = cache[p]
    lines = text.splitlines()
    loc = ref['locator']
    for start, end in re.findall(r'L(\d+)(?:-L(\d+))?', loc):
        if not (1 <= int(start) <= len(lines)) or (end and not (int(start) <= int(end) <= len(lines))):
            errors.append({'ref': ref, 'error': 'line range outside file'})
    if loc.startswith('$'):
        obj = json.loads(text)
        for expression in loc.split(';'):
            expression = expression.strip()
            current = obj
            try:
                for dotted, index, quoted in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]|\["([^"]+)"\]', expression):
                    current = current[int(index)] if index else current[dotted or quoted]
            except (KeyError, IndexError, TypeError) as ex:
                errors.append({'ref': ref, 'error': str(ex)})
assert not errors, errors
report = {'status': 'passed', 'evidence_references': len(refs), 'unique_files': len(cache), 'errors': errors,
          'checked': ['actual files', 'actual line ranges', 'JSON field existence', 'non-null locators', 'collector evidence under verification', 'runtime evidence in original archive']}
(V / 'evidence-locator-validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
