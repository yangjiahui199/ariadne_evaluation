from evidence_helpers import *
import hashlib

current=json.loads(pathlib.Path(I['output_file']).read_text())
previous=json.loads((V/'candidate-before-scope-fix.json').read_text())
json_cache={}
checked=0
origin_counts=collections.Counter()
input_refs=0

def references(value):
    if isinstance(value,dict):
        if {'path','locator','origin','note'}<=value.keys():yield value
        for child in value.values():yield from references(child)
    elif isinstance(value,list):
        for child in value:yield from references(child)

for ref in references(current):
    path=(B/ref['path']).resolve()
    origin_counts[ref['origin']]+=1
    if ref['origin']=='collector':
        assert path.is_relative_to(V) and path.is_file() and path!=pathlib.Path(I['output_file'])
    else:
        assert not path.is_relative_to(B/'collection') and not path.is_relative_to(B/'.runtime')
    assert ref['path']!='collection/tool-events.json'
    input_refs+=ref['path']=='collection/verification/collect-input-evidence.json'
    locator=ref['locator']
    fields=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z_0-9]*|\[\d+\]|\["[^"]+"\])*',locator)
    fields=[p for p in fields if p!='$']
    if not fields:continue
    first_line=re.search(r'\bL(\d+)',locator)
    key=(path,first_line[1] if path.suffix=='.jsonl' and first_line else None)
    if key not in json_cache:
        json_cache[key]=json.loads(lines(str(path.relative_to(B)))[int(key[1])-1]) if key[1] else json.loads(path.read_text())
    for field in fields:
        value=json_cache[key]
        for name,index,quoted in re.findall(r'\.([A-Za-z_][A-Za-z_0-9]*)|\[(\d+)\]|\["([^"]+)"\]',field):
            value=value[int(index)] if index else value[name or quoted]
        checked+=1

changes=[]
def compare(a,b,path='$'):
    if type(a)!=type(b):changes.append({'field':path,'before':a,'after':b});return
    if isinstance(a,dict):
        assert a.keys()==b.keys(),path
        for key in a:compare(a[key],b[key],path+'.'+key)
    elif isinstance(a,list):
        assert len(a)==len(b),path
        for index,(left,right) in enumerate(zip(a,b)):compare(left,right,path+'['+str(index)+']')
    elif a!=b:changes.append({'field':path,'before':a,'after':b})
compare(previous,current)
assert len(changes)==1 and changes[0]['field'].endswith('.parameters.tool_event_ref.scope'),changes
assert input_refs==58
assert (V/'collect-input-evidence.json').read_bytes()==(B/'collection/collect-input.json').read_bytes()
result={'all_evidence_origins_valid':True,'all_json_field_locators_valid':True,'json_field_locators_checked':checked,'evidence_origins':dict(origin_counts),'corrected_entry_reference_count':input_refs,'entry_copy_sha256':hashlib.sha256((V/'collect-input-evidence.json').read_bytes()).hexdigest(),'changes_after_origin_repair':changes,'business_facts_unchanged_after_scope_correction':True}
(V/'repair-1-reference-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
