import datetime
import json
import os
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
env = os.environ.copy()
env.update(GOCACHE=str(here / 'go-cache'), GOMODCACHE=str(here / 'go-mod-cache'),
           GOTELEMETRY='off', GOPROXY='off')
records = []
for label, command in [
    ('benchmark-probe-retry', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.']),
    ('full-suite-retry', ['go', 'test', '-count=1', './...']),
]:
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(command, cwd=here / 'candidate-workspace', env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = here / (label + '.log')
    log.write_text(result.stdout)
    records.append({'origin': 'collector', 'label': label, 'argv': command,
                    'cwd': 'collection/verification/candidate-workspace',
                    'environment': {k: env[k] for k in ['GOCACHE', 'GOMODCACHE', 'GOTELEMETRY', 'GOPROXY']},
                    'started_at': start, 'finished_at': end,
                    'exit_code': result.returncode, 'log': str(log.relative_to(here.parent.parent))})
    (here / 'verification-retry-commands.json').write_text(json.dumps(records, indent=2) + '\n')
    print(label, result.returncode, result.stdout, flush=True)
