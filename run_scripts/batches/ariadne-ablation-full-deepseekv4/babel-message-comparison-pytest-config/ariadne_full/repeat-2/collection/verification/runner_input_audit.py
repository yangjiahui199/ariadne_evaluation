"""Archive the runner facts used for collection, retaining their original provenance."""
import hashlib,json
from pathlib import Path

def archive_runner_facts(input_path,verification_dir):
    source=Path(input_path).resolve()
    contents=source.read_bytes()
    data=json.loads(contents)
    audit={
        'artifact_kind':'collector.runner-input-extract.v1',
        'source_path':str(source),
        'source_sha256':hashlib.sha256(contents).hexdigest(),
        'source_fields':['$.run','$.delivery_snapshots'],
        'method':'Direct extraction of runner-recorded facts without deriving or filling timestamps; this file is a collector artifact, not a runtime event or independent business-test result.',
        'run':data['run'],
        'delivery_snapshots':data['delivery_snapshots'],
    }
    target=Path(verification_dir)/'runner-input-audit.json'
    target.write_text(json.dumps(audit,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    return target

if __name__=='__main__':
    input_path=Path('../collect-input.json').resolve()
    data=json.loads(input_path.read_text())
    print(archive_runner_facts(input_path,data['verification_dir']))
