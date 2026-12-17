import os
import json
import pathlib
import shutil
import subprocess
import datetime
import concurrent.futures

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
PROBE = B / 'case_snapshot/evaluation/verify.py'

def verify(delivery, name=None, build=False, regression=False):
    dest = V / 'copies' / delivery
    shutil.copytree(B / 'evidences/delivery-snapshots' / delivery, dest)
    logs = V / 'checks' / delivery
    logs.mkdir(parents=True, exist_ok=True)
    results = []
    def run(label, args):
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        env.pop('DISABLE_SPEEDUPS', None)
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        env['REQUIRE_SPEEDUPS'] = '1'
        start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        p = subprocess.run(args, cwd=dest, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
        (logs / (label + '.log')).write_text(p.stdout)
        row = dict(label=label, command=args, cwd=str(dest.relative_to(B)), started_at=start, finished_at=end, exit_code=p.returncode, log=str((logs / (label + '.log')).relative_to(B)))
        results.append(row)
        return p.returncode == 0
    good = True
    if build:
        good = run('build_ext', ['python3', 'setup.py', 'build_ext', '--inplace'])
        if good:
            good = run('native_origin', ['python3','-B','-c', 'import pathlib,simplejson; from simplejson import _speedups; p=pathlib.Path(_speedups.__file__).resolve(); root=pathlib.Path.cwd().resolve(); print("package=",simplejson.__file__); print("extension=",p); assert p.is_relative_to(root); assert simplejson.encoder.c_make_encoder is _speedups.make_encoder; print("native_origin_verified=True")'])
    if good and not regression:
        run('probe', ['python3','-B',str(PROBE)] + ([name] if name else []))
    if good and regression:
        run('discover', ['python3','-m','unittest','discover','-s','simplejson/tests','-v'])
        run('python_decimal', ['python3','-B','-c', 'import simplejson,unittest; simplejson._toggle_speedups(False); suite=unittest.defaultTestLoader.loadTestsFromName("simplejson.tests.test_decimal"); r=unittest.TextTestRunner(verbosity=2).run(suite); raise SystemExit(not r.wasSuccessful())'])
    (logs / 'commands.json').write_text(json.dumps(results, indent=2))
    return delivery, [(r['label'],r['exit_code']) for r in results]

jobs = [('primary-contract','DecimalProbe.test_python_policy',False,False),('secondary-contract','DecimalProbe.test_native_policy',True,False),('compatibility','DecimalProbe.test_finite_precision',True,False),('regression-tests',None,True,True),('candidate-audit',None,True,False)]
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    for r in pool.map(lambda x: verify(*x),jobs):
        print(r,flush=True)
