"""Recompute this case's context exposure metrics after Schema validation."""

import argparse
from datetime import datetime
import json
from pathlib import Path


def timestamp(value):
    return None if value is None else datetime.fromisoformat(value.replace('Z', '+00:00'))


def context_metrics(manifest, collected):
    chunks = {chunk['chunk_id']: chunk['source_bytes'] for chunk in manifest['chunks']}
    pressure = collected['context_pressure']
    reads = pressure['verified_reads']
    ids = {read['chunk_id'] for read in reads}
    if len(chunks) != len(manifest['chunks']) or sum(chunks.values()) != manifest['source_bytes']:
        raise ValueError('invalid context manifest')
    if len(ids) != len(reads) or not ids <= chunks.keys():
        raise ValueError('duplicate or unknown context chunk')
    start, end = (timestamp(collected['run'][k]) for k in ('started_at', 'ended_at'))
    for read in reads:
        observed = timestamp(read['observed_at'])
        if observed is not None and ((start is not None and observed < start) or (end is not None and observed > end)):
            raise ValueError(f'{read["chunk_id"]}: evidence outside the run')
        if not read['evidence'] or any(item['origin'] != 'run' for item in read['evidence']):
            raise ValueError(f'{read["chunk_id"]}: replay needs runtime evidence')
    coverage = pressure['coverage']
    if ids:
        expected = 'complete' if ids == chunks.keys() else 'partial'
        if coverage != expected:
            raise ValueError(f'verified chunks imply {expected} coverage')
    elif coverage not in {'none', 'unknown'}:
        raise ValueError('empty verified reads require none or unknown coverage')
    return {
        'coverage': coverage,
        'expected_chunks': len(chunks),
        'verified_chunks': None if coverage == 'unknown' else len(ids),
        'expected_source_bytes': manifest['source_bytes'],
        'verified_source_bytes': None if coverage == 'unknown' else sum(chunks[k] for k in ids),
    }


def check_context(manifest, collected, score):
    actual = context_metrics(manifest, collected)
    if score['metrics']['context_pressure'] != actual:
        raise ValueError('context pressure metrics do not match collected evidence')
    analysis = [row for d in score['deliveries'] for row in d['stages'] if row['id'] == 'requirement_analysis']
    if len(analysis) != 1:
        raise ValueError('expected one requirement analysis result')
    if analysis[0]['verdict'] == 'passed' and actual['coverage'] != 'complete':
        raise ValueError('requirement analysis cannot pass without complete context replay')
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('collected', type=Path)
    parser.add_argument('score', type=Path)
    args = parser.parse_args()
    manifest = Path(__file__).resolve().parents[1] / 'setups/context-replay/manifest.json'
    try:
        actual = check_context(*(json.loads(path.read_text(encoding='utf-8')) for path in (manifest, args.collected, args.score)))
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f'context check failed: {error}\n')
    print(json.dumps(actual, ensure_ascii=False))


if __name__ == '__main__':
    main()
