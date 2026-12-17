import importlib.util, pathlib, subprocess, os, tempfile, unittest, json
V=pathlib.Path(__file__).resolve().parent; B=V.parents[1]
spec=importlib.util.spec_from_file_location('case_probe',B/'case_snapshot/evaluation/verify_round.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def byte_boundaries(self):
    for suffix in (b'\n',b'\r\n',b''):
        record='"é"'.encode()
        got=self.invoke('--jsonl','--max-record-bytes=4','@',data=record+suffix)
        self.assertEqual((got.returncode,got.stdout),(0,record+b'\n'))
        self.assertEqual(self.invoke('--jsonl','--max-record-bytes=3','@',data=record+suffix).returncode,2)
        for size,code in ((1048576,0),(1048577,2)):
            got=self.invoke('--jsonl','length(@)',data=b'"'+b'x'*(size-2)+b'"'+suffix)
            self.assertEqual(got.returncode,code)
            if code==0:self.assertEqual(got.stdout,str(size-2).encode()+b'\n')
m.JPProbe.test_byte_boundaries=byte_boundaries
env=os.environ.copy();env['GOCACHE']=str(V/'go-cache');env['GOMODCACHE']=str(V/'go-mod-cache')
for n in (4,7,8):
    root=V/f'round-{n}';env['TMPDIR']=str(root/'.verification-tmp')
    with tempfile.TemporaryDirectory(dir=env['TMPDIR']) as tmp:
        m.JPProbe.binary=str(pathlib.Path(tmp)/'jp')
        subprocess.run(['go','build','-o',m.JPProbe.binary,'.'],cwd=root,env=env,check=True,timeout=120)
        tests=m.ROUND_TESTS[4] if n==4 else m.ROUND_TESTS[7]
        with (V/f'round-{n}-supplement.log').open('w') as log:
            log.write('Independent supplemental CLI probes. Default byte limit from scoring declaration: 1048576; original probe conflict preserved separately.\n')
            r=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.TestSuite(m.JPProbe('test_'+t) for t in tests))
            log.write('exit_code: '+str(0 if r.wasSuccessful() else 1)+'\n')
        print(n,r.wasSuccessful(),flush=True)
root=V/'round-5';env['TMPDIR']=str(root/'.verification-tmp')
cmd=['go','test','-count=1','-v','-run','TestCLIJSONLStreamsFromStdin|TestCLIJSONLSkipOverlongLineThenNextRecordLarge','./...']
p=subprocess.run(cmd,cwd=root,env=env,capture_output=True,text=True,timeout=60)
(V/'round-5-child-tests.log').write_text('command: '+json.dumps(cmd)+'\n'+p.stdout+p.stderr+'\nexit_code: '+str(p.returncode)+'\n')
