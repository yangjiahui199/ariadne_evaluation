import json
from pathlib import Path

V = Path(__file__).resolve().parent
report = json.loads((V/'snapshot_verification.json').read_text())
baseline = V/'copies/original-baseline'
def outside_kotlin(text):
    prefix, remainder = text.split('\nclass KotlinLexer', 1)
    _, suffix = remainder.split('\nclass XtendLexer', 1)
    return prefix, suffix
for ident, rec in report.items():
    if ident == 'source_equality':
        continue
    copy = V/'copies'/ident
    rec['inspection_copy'] = copy.relative_to(V.parents[1]).as_posix()
    rec['jvm_changes_within_kotlin'] = outside_kotlin((baseline/'pygments/lexers/jvm.py').read_text()) == outside_kotlin((copy/'pygments/lexers/jvm.py').read_text())
    rec['changes_excerpt'] = (copy/'CHANGES').read_text().splitlines()[37:46]
    assert rec['jvm_changes_within_kotlin'] and rec['allowed_scope'] and rec['original_test_definitions_preserved']
    stored = dict(rec)
    stored.pop('acceptance', None)
    (V/f'{ident}.inspection.json').write_text(json.dumps(stored, ensure_ascii=False, indent=2)+'\n')
(V/'snapshot_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print('Inspected all seven delivery copies; changes outside Kotlin and original test weakening absent.')
