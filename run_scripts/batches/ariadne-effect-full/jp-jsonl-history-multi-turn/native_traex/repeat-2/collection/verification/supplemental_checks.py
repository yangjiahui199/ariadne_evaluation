import pathlib,subprocess,json,os,hashlib
B=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
os.environ['TMPDIR']=str(V/'tmp'); os.environ['GOCACHE']=str(V/'go-cache')
results=[]
for n in (4,7,8):
    target=V/f'round-{n}'; binary=target/'jp-collector-probe'
    p=subprocess.run(['go','build','-o',str(binary),'.'],cwd=target,capture_output=True,timeout=120)
    log=[f'command: go build -o {binary} .\nexit_code: {p.returncode}\n'+(p.stdout+p.stderr).decode()]
    cases=[]
    for size in (1048576,1048577):
        cases.append((f'default_{size}',[],b'"'+b'x'*(size-2)+b'"\n',0 if size==1048576 else 2))
    for ending in (b'\n',b'\r\n',b''):
        for size in (4,5):
            cases.append((f'explicit_{size}_{ending!r}',['--max-record-bytes=4'],b'"'+b'x'*(size-2)+b'"'+ending,0 if size==4 else 2))
    cases.append(('bare_CR_at_EOF_counts_as_content_byte',['--max-record-bytes=1'],b'1\r',2))
    cases.append(('overlong_no_newline_exact_reader_chunk',['--max-record-bytes=4'],b' '*8192,2))
    for name,extra,data,expected in cases:
        argv=[str(binary),'--jsonl',*extra,'@']
        q=subprocess.run(argv,input=data,capture_output=True,timeout=10)
        row=dict(round=n,test=name,argv=argv,input_bytes=len(data),input_sha256=hashlib.sha256(data).hexdigest(),expected_exit_code=expected,actual_exit_code=q.returncode,passed=q.returncode==expected,stdout_bytes=len(q.stdout),stdout_prefix=q.stdout[:100].decode(errors='replace'),stderr=q.stderr.decode(errors='replace'))
        results.append(row);log.append(json.dumps(row,ensure_ascii=False))
    (V/f'round-{n}-supplemental.log').write_text('\n'.join(log)+'\n')
(V/'supplemental-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print(json.dumps([x for x in results if not x['passed']],ensure_ascii=False,indent=2))
