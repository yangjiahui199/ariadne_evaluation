import json,hashlib,shutil,subprocess,sys,difflib,datetime,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'collection/verification'; inp=json.load(open(ROOT/'collection/collect-input.json'))
base=ROOT/'case_snapshot/setups/jmespath.py'; paths=sorted(str(p.relative_to(base)) for p in base.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc')
probes={'primary-contract':['CacheProbe.test_fifo'],'secondary-contract':['CacheProbe.test_fallback'],'compatibility':['CacheProbe.test_legacy_cache_api'],'regression-tests':None,'documentation':None,'candidate-audit':[],'final-release':None}
res={}
for s in inp['delivery_snapshots']:
 d=s['delivery_id']; src=ROOT/s['path']; dst=OUT/'snapshots'/d;dst.mkdir(parents=True,exist_ok=True)
 entries=[]; changed=[]; missing=[]
 for name in paths:
  p=src/name
  if not p.exists():missing.append(name);continue
  (dst/name).parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst/name)
  digest=hashlib.sha256(p.read_bytes()).hexdigest();entries.append({'path':name,'sha256':digest})
  if p.read_bytes()!=(base/name).read_bytes():changed.append(name)
 canonical=json.dumps(entries,ensure_ascii=False,separators=(',',':')).encode(); sid='collector-source-sha256:'+hashlib.sha256(canonical).hexdigest()
 info={'source_snapshot':sid,'archive_path':s['path'],'snapshot_at':s['snapshot_at'],'scope':'All original case source/test/documentation files, including dependencies and configuration; exclude infrastructure, generated files, reports and caches. Hash UTF-8 compact JSON of sorted {path,sha256} entries.','entries':entries,'changed_from_baseline':changed,'missing_from_baseline':missing,'copy_path':str(dst.relative_to(ROOT))}
 diff=''.join(''.join(difflib.unified_diff((base/n).read_text().splitlines(True),(src/n).read_text().splitlines(True),fromfile='baseline/'+n,tofile=d+'/'+n)) for n in changed)
 (OUT/(d+'.diff')).write_text(diff)
 def run(label,args):
  started=datetime.datetime.now(datetime.timezone.utc).isoformat();p=subprocess.run(args,cwd=dst,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},timeout=60)
  f=OUT/(d+'-'+label+'.log');f.write_text('COLLECTOR INDEPENDENT VERIFICATION\nsource_snapshot='+sid+'\ncwd='+str(dst)+'\ncommand='+json.dumps(args)+'\nstarted_at='+started+'\n'+p.stdout+'\nexit_code='+str(p.returncode)+'\n')
  return {'exit_code':p.returncode,'log':str(f.relative_to(ROOT))}
 if probes[d] is not None:info['probe']=run('probe',[sys.executable,'-B',str(ROOT/'case_snapshot/evaluation/verify.py'),*probes[d]])
 if d=='regression-tests':
  info['unittest']=run('unittest',[sys.executable,'-B','-m','unittest','tests.test_parser','tests.test_search','-v'])
  code="""import unittest,json,sys
from jmespath import parser
from tests.test_parser import TestParserCacheEvictionFifo
original_cache={'collector_sentinel':object()}; original_size=parser.Parser._MAX_SIZE
parser.Parser._CACHE=original_cache
result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TestParserCacheEvictionFifo))
print('RESTORATION',json.dumps({'cache_identity_restored':parser.Parser._CACHE is original_cache,'sentinel_preserved':'collector_sentinel' in parser.Parser._CACHE,'max_size_restored':parser.Parser._MAX_SIZE==original_size,'tests_run':result.testsRun,'tests_passed':result.wasSuccessful()}))
sys.exit(0 if parser.Parser._CACHE is original_cache and 'collector_sentinel' in parser.Parser._CACHE and parser.Parser._MAX_SIZE==original_size and result.wasSuccessful() else 1)
"""
  (OUT/'regression_state_probe.py').write_text(code)
  info['state_restoration']=run('state-restoration',[sys.executable,'-B','-c',code])
 if d=='documentation':
  text=(src/'CHANGELOG.rst').read_text(); parser=(src/'jmespath/parser.py').read_text();
  (OUT/'documentation-inspection.log').write_text('source_snapshot='+sid+'\nCHANGELOG.rst\n'+text[:4000]+'\nParser.parse\n'+parser[parser.index('    def parse('):parser.index('    def _do_parse(')])
 res[d]=info
(OUT/'snapshot-audit.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:{p:v for p,v in x.items() if p in ['source_snapshot','changed_from_baseline','probe','unittest','state_restoration']} for k,x in res.items()},ensure_ascii=False,indent=2))
