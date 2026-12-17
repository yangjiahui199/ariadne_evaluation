import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'src'))
from semver import Version
class At:
 def __init__(self,n): self.n=n
 def __index__(self): return self.n
class CastOnly:
 def __int__(self): return 0
class IndexProbe(unittest.TestCase):
 def test_direct_index(self):
  v=Version.parse('3.9.2-rc.2+build.7')
  for i,x in enumerate((3,9,2,'rc.2','build.7')): self.assertEqual(v[At(i)],x)
 def test_slice_index(self):
  v=Version.parse('6.5.4-rc.1+meta')
  self.assertEqual(v[At(0):At(4):2],(6,4))
  self.assertEqual(v[:At(1)],6)
  self.assertEqual(v[At(3):],('rc.1','meta'))
 def test_invalid_index(self):
  v=Version.parse('3.9.2')
  for i in (At(-1),slice(At(-1),At(2)),slice(0,At(-1)),At(9)):
   with self.assertRaises(IndexError): _=v[i]
  for i in (CastOnly(),slice(CastOnly(),At(2)),1.2):
   with self.assertRaises(TypeError): _=v[i]
if __name__=='__main__': unittest.main(verbosity=2)
