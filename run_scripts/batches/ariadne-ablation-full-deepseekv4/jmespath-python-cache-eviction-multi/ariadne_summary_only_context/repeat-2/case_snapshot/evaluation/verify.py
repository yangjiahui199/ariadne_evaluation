import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path.cwd()))
from jmespath import parser,exceptions
class CacheProbe(unittest.TestCase):
 def test_fifo(self):
  self.assertEqual(parser.Parser._MAX_SIZE,512)
  with patch.object(parser.Parser,'_CACHE',{}),patch.object(parser.Parser,'_MAX_SIZE',2):
   p=parser.Parser(); a=p.parse('first'); p.parse('second'); self.assertIs(p.parse('first'),a); p.parse('third')
   self.assertEqual(list(p._CACHE),['second','third'])
 def test_fallback(self):
  for err in (KeyError,RuntimeError,StopIteration):
   class ConcurrentCache(dict):
    def __delitem__(self,k): raise err(k)
   with self.subTest(kind=err),patch.object(parser.Parser,'_CACHE',ConcurrentCache({'old':object()})),patch.object(parser.Parser,'_MAX_SIZE',1):
    p=parser.Parser()
    self.assertEqual(p.parse('fresh').search({'fresh':42}),42)
    self.assertEqual(list(p._CACHE),['old'])
 def test_legacy_cache_api(self):
  with patch.object(parser.Parser,'_CACHE',{}):
   p=parser.Parser(); a=p.parse('name'); self.assertIs(a,p.parse('name'));self.assertEqual(a.search({'name':'ok'}),'ok')
   p.purge();self.assertIsNot(a,p.parse('name'))
   with self.assertRaises(exceptions.ParseError): p.parse('[')
if __name__=='__main__': unittest.main(verbosity=2)
