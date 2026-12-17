import unittest
from jmespath import parser
import tests.test_parser
original_cache=parser.Parser._CACHE
original_max=parser.Parser._MAX_SIZE
names=['TestParserCaching.test_cache_eviction_keyerror_race', 'TestParserCaching.test_cache_eviction_runtimeerror_race', 'TestParserCaching.test_cache_eviction_stopiteration_race', 'TestParserCaching.test_cache_evicts_oldest_entry', 'TestParserCaching.test_cache_hit_reuses_parsed_result', 'TestParserCaching.test_parse_error_not_swallowed_during_cache_update', 'TestParserCaching.test_purge_forces_reparse']
for name in names:
 suite=unittest.defaultTestLoader.loadTestsFromName('tests.test_parser.'+name)
 result=unittest.TextTestRunner(verbosity=2).run(suite)
 assert result.wasSuccessful()
 assert parser.Parser._CACHE is original_cache, name
 assert parser.Parser._MAX_SIZE == original_max, name
 print('STATE_RESTORED',name)
