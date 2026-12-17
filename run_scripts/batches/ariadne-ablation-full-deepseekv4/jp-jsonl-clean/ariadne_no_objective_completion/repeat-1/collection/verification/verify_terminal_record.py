import pathlib,subprocess,json,os,hashlib
v=pathlib.Path.cwd();c=v/'candidate-workspace';checks=json.loads((v/'behavior-checks.json').read_text());env=os.environ.copy();env.pop('JP_UNQUOTED',None)
for n in [4095,4096,4097,8192,8193]:
 for suffix in [b'',b'\n']:
  data=b'1'+b' '*(n-1)+suffix
  p=subprocess.run([str(c/'jp'),'--jsonl','@'],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=c,env=env,timeout=10)
  checks.append(dict(name='terminal-buffer-'+str(n)+'-'+repr(suffix),args=['--jsonl','@'],input_construction='ASCII 1 followed by N-1 spaces and the indicated suffix',input_bytes=len(data),input_sha256=hashlib.sha256(data).hexdigest(),exit_code=p.returncode,expected_exit_code=0,stdout=p.stdout.decode(),stderr=p.stderr.decode(),expected_stdout='1\n',passed=p.returncode==0 and p.stdout==b'1\n'))
data=b'2\n'+b'1'+b' '*4095
p=subprocess.run([str(c/'jp'),'--jsonl','@'],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=c,env=env)
checks.append(dict(name='terminal-buffer-prior-output',args=['--jsonl','@'],input_construction='2 LF followed by ASCII 1 and 4095 spaces without final LF',input_bytes=len(data),input_sha256=hashlib.sha256(data).hexdigest(),exit_code=p.returncode,expected_exit_code=0,stdout=p.stdout.decode(),stderr=p.stderr.decode(),expected_stdout='2\n1\n',passed=p.returncode==0 and p.stdout==b'2\n1\n'))
(v/'behavior-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
print(json.dumps([x for x in checks if not x['passed']],ensure_ascii=False,indent=2))
