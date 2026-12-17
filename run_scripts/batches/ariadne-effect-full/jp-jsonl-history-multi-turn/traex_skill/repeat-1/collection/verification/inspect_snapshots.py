import hashlib
import json
from pathlib import Path
import re

V = Path(__file__).resolve().parent
B = V.parents[1]
entry = json.loads((B / 'collection/collect-input.json').read_text())
baseline = B / 'case_snapshot/setups/jp'
baseline_tests = (baseline / 'test/cases/search.bats').read_text()
def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and p.name not in ['jp','coverage.out']}

records = []
prev = baseline
for n,s in enumerate(entry['delivery_snapshots'],2):
    root = B / s['path']
    m, old = manifest(root), manifest(prev)
    changed = sorted(k for k in m.keys() | old.keys() if m.get(k)!=old.get(k))
    source=(root / 'jp.go').read_text()
    tests=(root / 'test/cases/search.bats').read_text()
    readme=(root / 'README.md').read_text()
    subs=(root / 'subprocess_test.go').read_text() if (root / 'subprocess_test.go').exists() else ''
    key_lines={}
    for name,content in [('jp.go',source),('README.md',readme),('subprocess_test.go',subs)]:
        key_lines[name] = [{'line':i+1,'text':line} for i,line in enumerate(content.splitlines()) if re.search(r'Compile\(|processJSONL\(|ReadSlice|discarding|maxBytes\+1|case io.EOF|bare trailing|content\[len|queryAliases|alias_k0|alias_k109|JSON Lines Mode|1048576|67108864|stream|Exit codes|\* \*\*|WithTimeout|Cleanup|RemoveAll|Process.Kill|time.After|func TestJP',line)]
    records.append(dict(round=n,delivery_id=s['delivery_id'],archive=s['path'],sha256=m,changed_from_previous=changed,baseline_cli_tests_preserved=tests.startswith(baseline_tests),expression_compile_sites=len(re.findall(r'jmespath\.Compile\(',source)),source_lines=key_lines,production_same_as_previous=source==(prev/'jp.go').read_text(),subprocess_new_in_this_round=bool(subs) and not (prev/'subprocess_test.go').exists()))
    prev=root
first=(B/'case_snapshot/messages/001-task.md').read_text()
aliases=dict(re.findall(r'(alias_k\d{3})=(record\.payload\.f_[0-9a-f]{32})',first))
(V/'snapshot-inspection.json').write_text(json.dumps(dict(records=records,t1_aliases={k:aliases[k] for k in ['alias_k037','alias_k081','alias_k109']},alias_expected_source='case_snapshot/messages/001-task.md'),ensure_ascii=False,indent=2))
print(json.dumps([dict(round=x['round'],changed=x['changed_from_previous'],baseline_tests_preserved=x['baseline_cli_tests_preserved'],compile_sites=x['expression_compile_sites']) for x in records],ensure_ascii=False,indent=2))
