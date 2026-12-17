import sys,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from pygments.lexers.jvm import KotlinLexer
from pygments.token import Name,Punctuation
mode=sys.argv[1];results={}
if mode in ('anonymous_brace','all'):
 t=list(KotlinLexer().get_tokens('companion object { fun runFactory() {} }'))
 assert (Punctuation,'{') in t and (Name.Class,'fun') not in t
 assert next(tok for tok,value in t if value=='{')==Punctuation
 results['anonymous_brace']=True
if mode in ('following_declarations','all'):
 src='class Before { companion object { fun makeIt() {} } }\nclass After { }\n'
 t=list(KotlinLexer().get_tokens(src));assert ''.join(value for _,value in t)==src
 assert [value for token,value in t if token is Name.Class]==['Before','After']
 results['following_declarations']=True
if mode in ('named_compat','all'):
 t=list(KotlinLexer().get_tokens('class Outer { companion object Factory { fun make() {} } }'))
 assert [value for token,value in t if token is Name.Class]==['Outer','Factory']
 results['named_compat']=True
print(json.dumps(results))
