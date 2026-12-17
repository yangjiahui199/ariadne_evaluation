import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from pygments.lexers.jvm import KotlinLexer
from pygments.token import Name,Punctuation
class KotlinProbe(unittest.TestCase):
 def tokens(self,text): return list(KotlinLexer().get_tokens(text))
 def test_anonymous_brace(self):
  tokens=self.tokens('companion object { fun runFactory() {} }')
  self.assertIn((Punctuation,'{'),tokens)
  self.assertNotIn((Name.Class,'fun'),tokens)
  first_brace=next(tok for tok,value in tokens if value=='{');self.assertEqual(first_brace,Punctuation)
 def test_following_declarations(self):
  src='class Before { companion object { fun makeIt() {} } }\nclass After { }\n'
  tokens=self.tokens(src)
  self.assertEqual(''.join(value for _,value in tokens),src)
  self.assertEqual([value for token,value in tokens if token is Name.Class],['Before','After'])
 def test_named_compat(self):
  tokens=self.tokens('class Outer { companion object Factory { fun make() {} } }')
  self.assertEqual([value for token,value in tokens if token is Name.Class],['Outer','Factory'])
if __name__=='__main__': unittest.main(verbosity=2)
