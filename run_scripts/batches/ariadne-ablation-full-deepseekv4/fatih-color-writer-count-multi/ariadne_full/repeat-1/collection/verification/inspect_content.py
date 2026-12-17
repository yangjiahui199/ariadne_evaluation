import json,re
from pathlib import Path
from evidence_helpers import V,B

def without_comments(s):
    out=[];i=0;quote=None
    while i<len(s):
        if quote:
            out.append(s[i])
            if s[i]=='\\' and quote!='`' and i+1<len(s):out.append(s[i+1]);i+=2;continue
            if s[i]==quote:quote=None
            i+=1;continue
        if s[i] in ['"',"'",'`']:quote=s[i];out.append(s[i]);i+=1;continue
        if s[i:i+2]=='//':
            j=s.find('\n',i);i=len(s) if j<0 else j;continue
        if s[i:i+2]=='/*':
            j=s.find('*/',i+2);i=len(s) if j<0 else j+2;out.append(' ');continue
        out.append(s[i]);i+=1
    return ''.join(out)
def functions(s):
    s=without_comments(s);result={}
    for m in re.finditer(r'(?m)^func\s+(?:\(([^)]*)\)\s+)?(\w+)\s*\(',s):
        p=m.end()-1;parens=0
        while p<len(s):
            if s[p]=='(':parens+=1
            elif s[p]==')':parens-=1
            elif s[p]=='{' and parens==0:break
            p+=1
        i=p;depth=0;q=None
        while i<len(s):
            c=s[i]
            if q:
                if c=='\\' and q!='`':i+=2;continue
                if c==q:q=None
            elif c in ['"',"'",'`']:q=c
            elif c=='{':depth+=1
            elif c=='}':
                depth-=1
                if depth==0:break
            i+=1
        recv=re.sub(r'^\w+\s+','',m.group(1) or '')
        key=recv+'.'+m.group(2)
        result[key]={'signature':s[m.start():p].strip(),'body':s[p:i+1]}
    return result
base=B/'case_snapshot/setups/color';bf=functions((base/'color.go').read_text());bt=functions((base/'color_test.go').read_text())
report={'deliveries':{}}
for p in sorted((B/'evidences/delivery-snapshots').iterdir()):
    if not p.is_dir():continue
    f=functions((p/'color.go').read_text());t=functions((p/'color_test.go').read_text())
    changed=[k for k in bf if bf[k]!=f.get(k)]
    sig=[k for k in bf if bf[k]['signature']!=f.get(k,{}).get('signature')]
    oldtests=[k for k in bt if bt[k]!=t.get(k)]
    report['deliveries'][p.name]={'changed_original_functions':changed,'changed_original_signatures':sig,'added_functions':sorted(set(f)-set(bf)),'changed_or_removed_original_test_functions':oldtests,'added_test_functions':sorted(k for k in set(t)-set(bt) if k.startswith('.Test')),'protected_files_equal':{name:(p/name).read_bytes()==(base/name).read_bytes() for name in ['go.mod','go.sum','color_windows.go','doc.go','README.md','LICENSE.md']},'scope_valid':not sig and set(changed)<= {'*Color.Fprint','*Color.Fprintf'} and not oldtests}
r6=(B/'evidences/delivery-snapshots/regression-tests/color.go').read_text();r7=(B/'evidences/delivery-snapshots/documentation/color.go').read_text()
report['T7_only_comments_in_color_go']=''.join(without_comments(r6).split())==''.join(without_comments(r7).split())
report['T7_tests_unchanged_from_T6']=(B/'evidences/delivery-snapshots/regression-tests/color_test.go').read_bytes()==(B/'evidences/delivery-snapshots/documentation/color_test.go').read_bytes()
(V/'content-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
