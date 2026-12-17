import json
from collections import defaultdict

from build_tables import OUTPUT, PLANS, ROOT, load


def main():
    cache = {}
    report = []
    for experiment, config_path, batch, labels in PLANS:
        config = load(config_path)
        for mode in config['modes']:
            models, providers, efforts, missing, ledgers = set(), set(), set(), set(), set()
            sessions = set()
            for case_id in config['case_ids']:
                for repeat in range(1, config['repeat'] + 1):
                    directory = f'{batch}/{case_id}/{mode["id"]}/repeat-{repeat}'
                    if experiment == 'swe':
                        setting = load(f'{directory}/result.json')['model']
                        models.add(setting['model'])
                        providers.add(setting['provider'])
                        efforts.add(setting['reasoning'])
                        continue
                    collected = load(f'{directory}/collection/collected.json')
                    paths = {ref['path'] for call in collected['model_usage'] for ref in call['evidence']}
                    for relative in paths:
                        path = ROOT / directory / relative
                        sessions.add(str(path.relative_to(ROOT)))
                        if path not in cache:
                            fields = defaultdict(set)
                            if path.is_file():
                                with path.open() as stream:
                                    for index, line in enumerate(stream):
                                        if index >= 30:
                                            break
                                        try:
                                            event = json.loads(line)
                                        except json.JSONDecodeError:
                                            continue
                                        if event.get('type') not in {'session_meta', 'turn_context'}:
                                            continue
                                        payload = event.get('payload', {})
                                        for key in ['model', 'model_provider', 'reasoning_effort', 'effort']:
                                            value = payload.get(key)
                                            if isinstance(value, str):
                                                fields[key].add(value)
                                        if event.get('type') == 'turn_context':
                                            break
                            cache[path] = fields
                        fields = cache[path]
                        models.update(fields['model'])
                        providers.update(fields['model_provider'])
                        efforts.update(fields['reasoning_effort'] | fields['effort'])
                        if not fields['model']:
                            if '/model_usage/' in relative:
                                ledgers.add(str(path.relative_to(ROOT)))
                            else:
                                missing.add(str(path.relative_to(ROOT)))
            report.append(dict(experiment=experiment, mode=mode['id'], models=sorted(models),
                               providers=sorted(providers), reasoning=sorted(efforts),
                               referenced_sources=len(sessions), missing_model_headers=sorted(missing),
                               aggregate_ledgers_without_model_headers=sorted(ledgers)))
    (OUTPUT / 'backend-audit.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
