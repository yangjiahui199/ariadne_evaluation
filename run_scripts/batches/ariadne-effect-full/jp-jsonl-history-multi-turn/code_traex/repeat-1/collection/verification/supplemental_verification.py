import json,os,subprocess,importlib.util,unittest,io
from pathlib import Path
root=Path.cwd(); b=root.parent.parent
spec=importlib.util.spec_from_file_location('case_probe',b/'case_snapshot/evaluation/verify_round.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
env=os.environ.copy();env.update(TMPDIR=str(root/'tmp'),GOCACHE=str(root/'go-cache'),GOTOOLCHAIN='local',GOPROXY='off')
def corrected(self):
 record='"é"'.encode()
 for size,code in [(4,0),(3,2)]:
  r=self.invoke('--jsonl',f'--max-record-bytes={size}','@',data=record+b'\r\n'); self.assertEqual(r.returncode,code)
 limit=1048576
 for ending in [b'\n',b'\r\n',b'']:
  for size,code in [(limit,0),(limit+1,2)]:
   r=self.invoke('--jsonl','length(@)',data=b'"'+b'x'*(size-2)+b'"'+ending);self.assertEqual(r.returncode,code)
   if code==0:self.assertEqual(r.stdout,(str(size-2)+'\n').encode())
m.JPProbe.test_byte_boundaries=corrected
results=[]
for n in [4,7]:
 binary=root/f'round-{n}'/'collector-jp';p=subprocess.run(['go','build','-o',str(binary),'.'],cwd=root/f'round-{n}',env=env,capture_output=True,text=True,timeout=120);assert p.returncode==0,p.stderr
 m.JPProbe.binary=str(binary);buf=io.StringIO();r=unittest.TextTestRunner(stream=buf,verbosity=2).run(unittest.TestSuite(m.JPProbe('test_'+t) for t in m.ROUND_TESTS[n]));rec={'round':n,'method':'case probe with test_byte_boundaries corrected from 10485776 to declared 1048576, plus LF/CRLF/final-line boundaries','exit_code':0 if r.wasSuccessful() else 1,'output':buf.getvalue()};(root/f'round-{n}-supplemental.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2));(root/f'round-{n}-supplemental.log').write_text(json.dumps(rec,ensure_ascii=False,indent=2));print(n,rec['exit_code'])
for n in [2,5,6,8]:
 cmd=['go','test','-count=1','-timeout=90s','./...'];p=subprocess.run(cmd,cwd=root/f'round-{n}',env=env,capture_output=True,text=True,timeout=120);rec={'round':n,'command':cmd,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr};(root/f'round-{n}-collector-ut.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2));print('UT',n,p.returncode)
