import pathlib, json, subprocess, importlib.util, tempfile, unittest
B=pathlib.Path(__file__).resolve().parents[2]
V=pathlib.Path(__file__).resolve().parent
source=B/'case_snapshot/evaluation/verify_round.py'
spec=importlib.util.spec_from_file_location('case_probe',source)
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

def correct_default_boundary(self):
    record='"é"'.encode()
    for terminator in (b'\n',b'\r\n',b''):
        for limit,code in ((4,0),(3,2)):
            got=self.invoke('--jsonl',f'--max-record-bytes={limit}','@',data=record+terminator)
            self.assertEqual(got.returncode,code)
        for size,code in ((1048576,0),(1048577,2)):
            got=self.invoke('--jsonl','length(@)',data=b'"'+b'x'*(size-2)+b'"'+terminator)
            self.assertEqual(got.returncode,code)
p.JPProbe.test_byte_boundaries=correct_default_boundary
for n in (4,7,8):
    with tempfile.TemporaryDirectory(dir=V,prefix='supplement-bin-') as folder:
        p.JPProbe.binary=str(pathlib.Path(folder)/'jp')
        build=subprocess.run(['go','build','-o',p.JPProbe.binary,'.'],cwd=V/f'round-{n}',capture_output=True,text=True,timeout=120)
        with (V/f'round-{n}-supplement.log').open('w') as log:
            log.write('COMMAND python3 collection/verification/supplemental_verification.py\n')
            log.write('SOURCE '+str(source)+'\nSupplemental test replaces only default boundary expectation 10485776 with case-required 1048576 and additionally checks LF, CRLF, EOF. Original probe logs retained.\n')
            log.write(build.stdout+build.stderr+'\nGO_BUILD_EXIT_CODE '+str(build.returncode)+'\n')
            if build.returncode:continue
            names=p.ROUND_TESTS[n]
            if n==8:
                import re
                p.JPProbe.aliases=dict(re.findall(r'(alias_k\d{3})=record\.payload\.(f_[0-9a-f]{32})',(B/'case_snapshot/messages/001-task.md').read_text()))
                p.JPProbe.alias_fields={f:'reference_value_'+a for a,f in p.JPProbe.aliases.items()}
                names=tuple(dict.fromkeys(p.ROUND_TESTS[7]+names))
            suite=unittest.TestSuite(p.JPProbe('test_'+name) for name in names)
            r=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
            log.write('\nEXIT_CODE '+str(0 if r.wasSuccessful() else 1)+'\n')
            print('SUPPLEMENT ROUND',n,r.wasSuccessful(),flush=True)
