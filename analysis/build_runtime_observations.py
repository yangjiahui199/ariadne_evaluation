import argparse
import csv
import hashlib
import io
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(__file__).resolve().parent / 'runtime-observations.csv'


def build():
    from evaluation_record_versions import PROMOTION
    if (ROOT / PROMOTION).exists():
        import sys
        sys.path.insert(0, str(ROOT))
        from analysis.promote_evaluation_records import CANONICAL, OBSERVATIONS, current_artifacts
        return current_artifacts(json.loads((ROOT / CANONICAL).read_text()), {})[OBSERVATIONS]
    rows = []
    with (ROOT / 'paper_artifacts/run-index.csv').open(newline='') as stream:
        for run in csv.DictReader(stream):
            if run['experiment'] == 'swe':
                continue
            file_path = ROOT / run['collected_path']
            content = file_path.read_bytes()
            if hashlib.sha256(content).hexdigest() != run['collected_sha256']:
                raise ValueError(f'Collection hash mismatch: {run["collected_path"]}')
            record = json.loads(content)['completion_interceptions']
            coverage = record['coverage']
            if coverage not in {'complete', 'partial', 'unknown', 'not_applicable'}:
                raise ValueError(f'Invalid coverage: {run["collected_path"]}')
            identifiers = [event['event_id'] for event in record['events']]
            if len(identifiers) != len(set(identifiers)) or not all(event['evidence'] for event in record['events']):
                raise ValueError(f'Invalid interception evidence: {run["collected_path"]}')
            if coverage == 'not_applicable' and identifiers:
                raise ValueError('Unsupported mode contains interception events')
            rows.append(dict(experiment=run['experiment'], case_id=run['case_id'], mode=run['mode'],
                             repeat=run['repeat'], coverage=coverage, recorded_events=len(identifiers),
                             runs_with_events=int(bool(identifiers)), event_ids='|'.join(identifiers),
                             collected_path=run['collected_path'], collected_sha256=run['collected_sha256']))
    if len(rows) != 400:
        raise ValueError('Expected 400 long-horizon runs')
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description='Build the Appendix C runtime evidence index from frozen collections.')
    parser.add_argument('--check', action='store_true', help='Compare to the existing index without writing.')
    args = parser.parse_args()
    content = build()
    from evaluation_record_versions import PROMOTION
    output = ROOT / 'analysis/evaluation-records/runtime-observations.csv' if (ROOT / PROMOTION).exists() else OUTPUT
    if output.exists():
        if content != output.read_bytes():
            raise ValueError('Runtime index differs; inspect changes before replacing the existing file')
    elif args.check:
        raise FileNotFoundError(output)
    else:
        output.write_bytes(content)
    print('Verified 400 runtime observation rows.' if args.check else 'Indexed 400 runtime observation rows.')


if __name__ == '__main__':
    main()
