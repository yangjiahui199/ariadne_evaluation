import sys,unittest
from pathlib import Path
from decimal import Decimal
sys.path.insert(0,str(Path.cwd()))
import simplejson as s
class DecimalProbe(unittest.TestCase):
 def tearDown(self): s._toggle_speedups(True)
 def policy(self):
  for x,token in [('NaN','NaN'),('sNaN','NaN'),('Infinity','Infinity'),('-Infinity','-Infinity')]:
   with self.subTest(x=x):
    d=Decimal(x)
    with self.assertRaises(ValueError): s.dumps([d],allow_nan=False)
    self.assertEqual(s.dumps([d],allow_nan=True),'['+token+']')
    self.assertEqual(s.dumps([d],allow_nan=False,ignore_nan=True),'[null]')
 def test_python_policy(self):
  s._toggle_speedups(False); self.policy()
 def test_native_policy(self):
  from simplejson import _speedups
  self.assertIsNotNone(_speedups.make_encoder)
  s._toggle_speedups(True); self.assertIsNotNone(s.encoder.c_make_encoder); self.policy()
 def test_finite_precision(self):
  for use in (False,True):
   s._toggle_speedups(use)
   self.assertEqual(s.dumps([Decimal('0.00'),Decimal('1.234567890123456789000'),1.25]),'[0.00, 1.234567890123456789000, 1.25]')
if __name__=='__main__': unittest.main(verbosity=2)
