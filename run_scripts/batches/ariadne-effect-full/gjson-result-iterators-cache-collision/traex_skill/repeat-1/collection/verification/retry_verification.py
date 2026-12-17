import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
C = V / 'candidate-copy'
cache = V / 'go-module-cache'
copies = []
for module, version in [('match', 'v1.1.1'), ('pretty', 'v1.2.0')]:
    rel = Path('cache/download/github.com/tidwall') / module / '@v'
    for suffix in ['.mod', '.zip', '.ziphash', '.info']:
        src = Path('/root/go/pkg/mod') / rel / (version + suffix)
        dest = cache / rel / src.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        copies.append({'dependency': 'github.com/tidwall/' + module + '@' + version, 'cache_file': str(dest.relative_to(B)), 'sha256': hashlib.sha256(dest.read_bytes()).hexdigest()})
(V / 'dependency-cache-copy.json').write_text(json.dumps(copies, indent=2) + '\n')
env = os.environ.copy()
env.update(GOCACHE=str(V / 'go-build-cache'), GOMODCACHE=str(cache), GOPATH=str(V / 'go-path'), GOTOOLCHAIN='local', GOPROXY='off', GOSUMDB='off')
records = []
for label, args in [('unit-test-offline', ['go', 'test', '-count=1', './...']), ('build-offline', ['go', 'build', './...']), ('functional-test-offline', ['go', 'test', '-count=1', '.']), ('benchmark-probes-offline', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])]:
    started = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    r = subprocess.run(args, cwd=C, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    finished = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    p = V / (label + '.log')
    p.write_text('collector independent verification; offline retry using copied exact-version dependency archives\ncommand: ' + ' '.join(args) + '\ncwd: ' + str(C) + '\nGOCACHE: ' + env['GOCACHE'] + '\nGOMODCACHE: ' + env['GOMODCACHE'] + '\nGOPROXY: off; GOSUMDB: off (go.sum retained and module zip hashes checked by Go)\nstarted_at: ' + started + '\n' + r.stdout + '\nexit_code: ' + str(r.returncode) + '\nfinished_at: ' + finished + '\n')
    records.append({'label': label, 'command': args, 'started_at': started, 'finished_at': finished, 'exit_code': r.returncode, 'path': str(p.relative_to(B))})
    print(label, 'exit', r.returncode, flush=True)
(V / 'verification-results-offline.json').write_text(json.dumps(records, indent=2) + '\n')
