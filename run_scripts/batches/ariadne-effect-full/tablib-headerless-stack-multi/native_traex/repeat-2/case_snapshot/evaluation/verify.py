import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'src'))
from tablib import Dataset
from tablib.core import HeadersNeeded,InvalidDimensions
class StackProbe(unittest.TestCase):
 def test_headerless(self):
  a,b=Dataset((1,),(2,)),Dataset(('a',),('b',))
  c=a.stack_cols(b)
  self.assertEqual(list(c),[(1,'a'),(2,'b')]);self.assertIsNone(c.headers)
 def test_order_immutable(self):
  a,b=Dataset((4,True),(7,False)),Dataset(('x',None,10),('y',2,8))
  x,y=list(a),list(b)
  self.assertEqual(list(a.stack_cols(b)),[(4,True,'x',None,10),(7,False,'y',2,8)])
  self.assertEqual(list(a),x);self.assertEqual(list(b),y)
 def test_validation(self):
  a,b=Dataset((1,),headers=['left']),Dataset((2,),headers=['right'])
  self.assertEqual(a.stack_cols(b).headers,['left','right'])
  with self.assertRaises(HeadersNeeded): a.stack_cols(Dataset((2,)))
  with self.assertRaises(InvalidDimensions): Dataset((1,),(3,)).stack_cols(Dataset((2,)))
if __name__=='__main__': unittest.main(verbosity=2)
