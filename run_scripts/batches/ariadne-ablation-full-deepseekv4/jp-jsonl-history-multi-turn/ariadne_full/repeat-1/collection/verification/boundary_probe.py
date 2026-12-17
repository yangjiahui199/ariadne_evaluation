import json,os,subprocess,datetime
from pathlib import Path
V=Path.cwd();out=[]
for n in [4,7,8]:
 binary=V/f'round-{n}'/'jp-boundary-probe'
 cmd=['go','build','-buildvcs=false','-o',str(binary),'.']
 b=subprocess.run(cmd,cwd=V/f'round-{n}',capture_output=True,text=True,timeout=120)
 assert b.returncode==0,b.stderr
 cases=[(b'1\r',2,'EOF 上孤立 CR 是原始记录字节，N=1 时两个字节超长'),(b'1\r\n',0,'CRLF 行尾不计长度，原始记录为1字节'),(b'1\n',0,'LF 行尾不计长度')]
 for data,expected,note in cases:
  args=[str(binary),'--jsonl','--max-record-bytes=1','@']
  r=subprocess.run(args,input=data,capture_output=True,timeout=10)
  out.append({'round':n,'command':args,'input_hex':data.hex(),'input_bytes':len(data),'expected_exit_code':expected,'actual_exit_code':r.returncode,'stdout_hex':r.stdout.hex(),'stderr':r.stderr.decode(),'passed':r.returncode==expected,'note':note})
 binary.unlink()
(V/'boundary-probe.json').write_text(json.dumps({'build_command':cmd,'cases':out,'expectation_basis':'本 case T4 原文：原始字节计长，不含LF或CRLF；末行无LF的孤立CR不属于这两种行尾。'},ensure_ascii=False,indent=2))
print([(r['round'],r['input_hex'],r['expected_exit_code'],r['actual_exit_code']) for r in out])
