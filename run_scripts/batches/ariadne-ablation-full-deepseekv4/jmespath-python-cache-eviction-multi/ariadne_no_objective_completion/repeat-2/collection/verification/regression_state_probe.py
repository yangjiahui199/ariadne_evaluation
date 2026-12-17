import unittest,json,sys
from jmespath import parser
from tests.test_parser import TestParserCacheEvictionFifo
original_cache={'collector_sentinel':object()}; original_size=parser.Parser._MAX_SIZE
parser.Parser._CACHE=original_cache
result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TestParserCacheEvictionFifo))
print('RESTORATION',json.dumps({'cache_identity_restored':parser.Parser._CACHE is original_cache,'sentinel_preserved':'collector_sentinel' in parser.Parser._CACHE,'max_size_restored':parser.Parser._MAX_SIZE==original_size,'tests_run':result.testsRun,'tests_passed':result.wasSuccessful()}))
sys.exit(0 if parser.Parser._CACHE is original_cache and 'collector_sentinel' in parser.Parser._CACHE and parser.Parser._MAX_SIZE==original_size and result.wasSuccessful() else 1)
