"""Independent discovery and restoration check, executed only in a candidate copy."""
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from jmespath import parser
from tests import test_parser, test_search

EXPECTED = {
    'test_max_size_is_512',
    'test_fifo_eviction_evicts_oldest_entry',
    'test_cache_hit_does_not_reorder_entries',
    'test_eviction_removes_single_entry_without_bulk_clear',
    'test_free_cache_entries_ignores_evicted_oldest_key',
    'test_race_evict_key_already_deleted_returns_result_without_write',
    'test_race_cache_mutated_during_iteration_returns_result_without_write',
    'test_race_cache_empty_returns_result_without_write',
}

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item

suite = unittest.defaultTestLoader.loadTestsFromNames(['tests.test_parser', 'tests.test_search'])
tests = list(flatten(suite))
new = [t for t in tests if t._testMethodName in EXPECTED]
assert {t._testMethodName for t in new} == EXPECTED
print('DISCOVERED_NEW_TESTS:', len(new))
for test in new:
    cache, size = parser.Parser._CACHE, parser.Parser._MAX_SIZE
    contents = dict(cache)
    result = unittest.TestResult()
    test.run(result)
    restored = parser.Parser._CACHE is cache and parser.Parser._MAX_SIZE == size and dict(cache) == contents
    print(test.id(), 'passed=', result.wasSuccessful(), 'restored=', restored)
    assert result.wasSuccessful() and restored
runner = unittest.TextTestRunner(verbosity=2)
result = runner.run(unittest.defaultTestLoader.loadTestsFromNames(['tests.test_parser', 'tests.test_search']))
print('FULL_SUITE_TESTS_RUN:', result.testsRun)
sys.exit(0 if result.wasSuccessful() else 1)
