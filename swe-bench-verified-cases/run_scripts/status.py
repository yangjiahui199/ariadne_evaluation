#!/usr/bin/env python3
"""Print current execution, collection and official-score coverage by mode."""

import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_scripts.common import BenchmarkError, batch_path, read_batch_meta, runner_running
from run_scripts.state import collection_record, finished_record, optional_json, score_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', help='实验配置文件／目录，批次 ID 或批次目录')
    args = parser.parse_args()
    batch = batch_path(args.batch)
    meta = read_batch_meta(batch)
    config = meta['experiment']
    active = runner_running(batch, meta)
    modes = {}
    for mode in config['modes']:
        mode = mode if isinstance(mode, str) else mode['id']
        counts = {'planned': len(config['case_ids']) * config['repeat'], 'started': 0, 'running': 0,
                  'finished': 0, 'runner_errors': 0, 'collected': 0, 'scored': 0, 'resolved': 0}
        for case_id in config['case_ids']:
            for number in range(1, config['repeat'] + 1):
                root = batch / case_id / mode / f'repeat-{number}'
                row = optional_json(root / 'result.json')
                if row is not None:
                    counts['started'] += 1
                    counts['running'] += row.get('status') == 'running' and active
                    done = finished_record(root)
                    counts['finished'] += done is not None
                    counts['runner_errors'] += (row.get('status') in {'incomplete', 'failed', 'finished_with_errors'}
                                                or (row.get('status') == 'running' and not active)
                                                or (row.get('status') in {'finished', 'finished_with_errors'} and done is None))
                counts['collected'] += collection_record(root) is not None
                score = score_record(root)
                if score is not None:
                    counts['scored'] += 1
                    counts['resolved'] += score['metrics']['resolved']
        counts['queued'] = counts['planned'] - counts['started']
        modes[mode] = counts
    status = 'interrupted' if meta['status'] == 'running' and not active else meta['status']
    print(json.dumps({'batch_id': meta['batch_id'], 'status': status, 'phase': meta.get('phase'),
                      'backend': 'local', 'modes': modes}, indent=2))


if __name__ == '__main__':
    try:
        main()
    except BenchmarkError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
