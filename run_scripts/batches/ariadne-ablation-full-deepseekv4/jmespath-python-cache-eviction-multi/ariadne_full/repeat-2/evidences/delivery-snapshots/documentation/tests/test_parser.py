#!/usr/bin/env python
import re
import random
import string
import threading
from unittest import mock

from tests import unittest, OrderedDict

from jmespath import parser
from jmespath import visitor
from jmespath import ast
from jmespath import exceptions


class TestParser(unittest.TestCase):
    def setUp(self):
        self.parser = parser.Parser()

    def assert_parsed_ast(self, expression, expected_ast):
        parsed = self.parser.parse(expression)
        self.assertEqual(parsed.parsed, expected_ast)

    def test_parse_empty_string_raises_exception(self):
        with self.assertRaises(exceptions.EmptyExpressionError):
            self.parser.parse('')

    def test_field(self):
        self.assert_parsed_ast('foo', ast.field('foo'))

    def test_dot_syntax(self):
        self.assert_parsed_ast('foo.bar',
                               ast.subexpression([ast.field('foo'),
                                                  ast.field('bar')]))

    def test_multiple_dots(self):
        parsed = self.parser.parse('foo.bar.baz')
        self.assertEqual(
            parsed.search({'foo': {'bar': {'baz': 'correct'}}}), 'correct')

    def test_index(self):
        parsed = self.parser.parse('foo[1]')
        self.assertEqual(
            parsed.search({'foo': ['zero', 'one', 'two']}),
            'one')

    def test_quoted_subexpression(self):
        self.assert_parsed_ast('"foo"."bar"',
                               ast.subexpression([
                                   ast.field('foo'),
                                   ast.field('bar')]))

    def test_wildcard(self):
        parsed = self.parser.parse('foo[*]')
        self.assertEqual(
            parsed.search({'foo': ['zero', 'one', 'two']}),
            ['zero', 'one', 'two'])

    def test_wildcard_with_children(self):
        parsed = self.parser.parse('foo[*].bar')
        self.assertEqual(
            parsed.search({'foo': [{'bar': 'one'}, {'bar': 'two'}]}),
            ['one', 'two'])

    def test_or_expression(self):
        parsed = self.parser.parse('foo || bar')
        self.assertEqual(parsed.search({'foo': 'foo'}), 'foo')
        self.assertEqual(parsed.search({'bar': 'bar'}), 'bar')
        self.assertEqual(parsed.search({'foo': 'foo', 'bar': 'bar'}), 'foo')
        self.assertEqual(parsed.search({'bad': 'bad'}), None)

    def test_complex_or_expression(self):
        parsed = self.parser.parse('foo.foo || foo.bar')
        self.assertEqual(parsed.search({'foo': {'foo': 'foo'}}), 'foo')
        self.assertEqual(parsed.search({'foo': {'bar': 'bar'}}), 'bar')
        self.assertEqual(parsed.search({'foo': {'baz': 'baz'}}), None)

    def test_or_repr(self):
        self.assert_parsed_ast('foo || bar', ast.or_expression(ast.field('foo'),
                                                               ast.field('bar')))

    def test_unicode_literals_escaped(self):
        self.assert_parsed_ast(r'`"\u2713"`', ast.literal(u'\u2713'))

    def test_multiselect(self):
        parsed = self.parser.parse('foo.{bar: bar,baz: baz}')
        self.assertEqual(
            parsed.search({'foo': {'bar': 'bar', 'baz': 'baz', 'qux': 'qux'}}),
            {'bar': 'bar', 'baz': 'baz'})

    def test_multiselect_subexpressions(self):
        parsed = self.parser.parse('foo.{"bar.baz": bar.baz, qux: qux}')
        self.assertEqual(
            parsed.search({'foo': {'bar': {'baz': 'CORRECT'}, 'qux': 'qux'}}),
            {'bar.baz': 'CORRECT', 'qux': 'qux'})

    def test_multiselect_with_all_quoted_keys(self):
        parsed = self.parser.parse('foo.{"bar": bar.baz, "qux": qux}')
        result = parsed.search({'foo': {'bar': {'baz': 'CORRECT'}, 'qux': 'qux'}})
        self.assertEqual(result, {"bar": "CORRECT", "qux": "qux"})

    def test_function_call_with_and_statement(self):
        self.assert_parsed_ast(
            'f(@ && @)',
            {'children': [{'children': [{'children': [], 'type': 'current'},
                                        {'children': [], 'type': 'current'}],
                           'type': 'and_expression'}],
             'type': 'function_expression',
             'value': 'f'})


class TestErrorMessages(unittest.TestCase):

    def setUp(self):
        self.parser = parser.Parser()

    def assert_error_message(self, expression, error_message,
                             exception=exceptions.ParseError):
        try:
            self.parser.parse(expression)
        except exception as e:
            self.assertEqual(error_message, str(e))
            return
        except Exception as e:
            self.fail(
                "Unexpected error raised (%s: %s) for bad expression: %s" %
                (e.__class__.__name__, e, expression))
        else:
            self.fail(
                "ParseError not raised for bad expression: %s" % expression)

    def test_bad_parse(self):
        with self.assertRaises(exceptions.ParseError):
            self.parser.parse('foo]baz')

    def test_bad_parse_error_message(self):
        error_message = (
            'Unexpected token: ]: Parse error at column 3, '
            'token "]" (RBRACKET), for expression:\n'
            '"foo]baz"\n'
            '    ^')
        self.assert_error_message('foo]baz', error_message)

    def test_bad_parse_error_message_with_multiselect(self):
        error_message = (
            'Invalid jmespath expression: Incomplete expression:\n'
            '"foo.{bar: baz,bar: bar"\n'
            '                       ^')
        self.assert_error_message('foo.{bar: baz,bar: bar', error_message)

    def test_incomplete_expression_with_missing_paren(self):
        error_message = (
            'Invalid jmespath expression: Incomplete expression:\n'
            '"length(@,"\n'
            '          ^')
        self.assert_error_message('length(@,', error_message)

    def test_bad_lexer_values(self):
        error_message = (
            'Bad jmespath expression: '
            'Unclosed " delimiter:\n'
            'foo."bar\n'
            '    ^')
        self.assert_error_message('foo."bar', error_message,
                                  exception=exceptions.LexerError)

    def test_bad_unicode_string(self):
        # This error message is straight from the JSON parser
        # and pypy has a slightly different error message,
        # so we're not using assert_error_message.
        error_message = re.compile(
            r'Bad jmespath expression: '
            r'Invalid \\uXXXX escape.*\\uAZ12', re.DOTALL)
        with self.assertRaisesRegex(exceptions.LexerError, error_message):
            self.parser.parse(r'"\uAZ12"')


class TestParserWildcards(unittest.TestCase):
    def setUp(self):
        self.parser = parser.Parser()
        self.data = {
            'foo': [
                {'bar': [{'baz': 'one'}, {'baz': 'two'}]},
                {'bar': [{'baz': 'three'}, {'baz': 'four'}, {'baz': 'five'}]},
            ]
        }

    def test_multiple_index_wildcards(self):
        parsed = self.parser.parse('foo[*].bar[*].baz')
        self.assertEqual(parsed.search(self.data),
                         [['one', 'two'], ['three', 'four', 'five']])

    def test_wildcard_mix_with_indices(self):
        parsed = self.parser.parse('foo[*].bar[0].baz')
        self.assertEqual(parsed.search(self.data),
                         ['one', 'three'])

    def test_wildcard_mix_last(self):
        parsed = self.parser.parse('foo[0].bar[*].baz')
        self.assertEqual(parsed.search(self.data),
                         ['one', 'two'])

    def test_indices_out_of_bounds(self):
        parsed = self.parser.parse('foo[*].bar[2].baz')
        self.assertEqual(parsed.search(self.data),
                         ['five'])

    def test_root_indices(self):
        parsed = self.parser.parse('[0]')
        self.assertEqual(parsed.search(['one', 'two']), 'one')

    def test_root_wildcard(self):
        parsed = self.parser.parse('*.foo')
        data = {'top1': {'foo': 'bar'}, 'top2': {'foo': 'baz'},
                'top3': {'notfoo': 'notfoo'}}
        # Sorted is being used because the order of the keys are not
        # required to be in any specific order.
        self.assertEqual(sorted(parsed.search(data)), sorted(['bar', 'baz']))
        self.assertEqual(sorted(self.parser.parse('*.notfoo').search(data)),
                         sorted(['notfoo']))

    def test_only_wildcard(self):
        parsed = self.parser.parse('*')
        data = {'foo': 'a', 'bar': 'b', 'baz': 'c'}
        self.assertEqual(sorted(parsed.search(data)), sorted(['a', 'b', 'c']))

    def test_escape_sequences(self):
        self.assertEqual(self.parser.parse(r'"foo\tbar"').search(
            {'foo\tbar': 'baz'}), 'baz')
        self.assertEqual(self.parser.parse(r'"foo\nbar"').search(
            {'foo\nbar': 'baz'}), 'baz')
        self.assertEqual(self.parser.parse(r'"foo\bbar"').search(
            {'foo\bbar': 'baz'}), 'baz')
        self.assertEqual(self.parser.parse(r'"foo\fbar"').search(
            {'foo\fbar': 'baz'}), 'baz')
        self.assertEqual(self.parser.parse(r'"foo\rbar"').search(
            {'foo\rbar': 'baz'}), 'baz')

    def test_consecutive_escape_sequences(self):
        parsed = self.parser.parse(r'"foo\\nbar"')
        self.assertEqual(parsed.search({'foo\\nbar': 'baz'}), 'baz')

        parsed = self.parser.parse(r'"foo\n\t\rbar"')
        self.assertEqual(parsed.search({'foo\n\t\rbar': 'baz'}), 'baz')

    def test_escape_sequence_at_end_of_string_not_allowed(self):
        with self.assertRaises(ValueError):
            self.parser.parse('foobar\\')

    def test_wildcard_with_multiselect(self):
        parsed = self.parser.parse('foo.*.{a: a, b: b}')
        data = {
            'foo': {
                'one': {
                    'a': {'c': 'CORRECT', 'd': 'other'},
                    'b': {'c': 'ALSOCORRECT', 'd': 'other'},
                },
                'two': {
                    'a': {'c': 'CORRECT', 'd': 'other'},
                    'c': {'c': 'WRONG', 'd': 'other'},
                },
            }
        }
        match = parsed.search(data)
        self.assertEqual(len(match), 2)
        self.assertIn('a', match[0])
        self.assertIn('b', match[0])
        self.assertIn('a', match[1])
        self.assertIn('b', match[1])


class TestMergedLists(unittest.TestCase):
    def setUp(self):
        self.parser = parser.Parser()
        self.data = {
            "foo": [
                [["one", "two"], ["three", "four"]],
                [["five", "six"], ["seven", "eight"]],
                [["nine"], ["ten"]]
            ]
        }

    def test_merge_with_indices(self):
        parsed = self.parser.parse('foo[][0]')
        match = parsed.search(self.data)
        self.assertEqual(match, ["one", "three", "five", "seven",
                                 "nine", "ten"])

    def test_trailing_merged_operator(self):
        parsed = self.parser.parse('foo[]')
        match = parsed.search(self.data)
        self.assertEqual(
            match,
            [["one", "two"], ["three", "four"],
             ["five", "six"], ["seven", "eight"],
             ["nine"], ["ten"]])


class TestParserCaching(unittest.TestCase):
    def test_compile_lots_of_expressions(self):
        # We have to be careful here because this is an implementation detail
        # that should be abstracted from the user, but we need to make sure we
        # exercise the code and that it doesn't blow up.
        p = parser.Parser()
        compiled = []
        compiled2 = []
        for i in range(parser.Parser._MAX_SIZE + 1):
            compiled.append(p.parse('foo%s' % i))
        # Rerun the test and half of these entries should be from the
        # cache but they should still be equal to compiled.
        for i in range(parser.Parser._MAX_SIZE + 1):
            compiled2.append(p.parse('foo%s' % i))
        self.assertEqual(len(compiled), len(compiled2))
        self.assertEqual(
            [expr.parsed for expr in compiled],
            [expr.parsed for expr in compiled2])

    def test_cache_purge(self):
        p = parser.Parser()
        first = p.parse('foo')
        cached = p.parse('foo')
        p.purge()
        second = p.parse('foo')
        self.assertEqual(first.parsed,
                         second.parsed)
        self.assertEqual(first.parsed,
                         cached.parsed)

    def test_thread_safety_of_cache(self):
        errors = []
        expressions = [
            ''.join(random.choice(string.ascii_letters) for _ in range(3))
            for _ in range(2000)
        ]
        def worker():
            p = parser.Parser()
            for expression in expressions:
                try:
                    p.parse(expression)
                except Exception as e:
                    errors.append(e)

        threads = []
        for i in range(10):
            threads.append(threading.Thread(target=worker))
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])

    def test_cache_is_bounded_at_max_size(self):
        # The class-level cache keeps its default bound of 512 entries and
        # never grows past it, even when far more expressions are parsed.
        self.assertEqual(parser.Parser._MAX_SIZE, 512)
        parser.Parser.purge()
        p = parser.Parser()
        for i in range(parser.Parser._MAX_SIZE + 100):
            p.parse('bounded%s' % i)
        self.assertEqual(len(parser.Parser._CACHE), parser.Parser._MAX_SIZE)

    def test_cache_evicts_oldest_entry_in_fifo_order(self):
        # When the cache overflows, exactly one entry is evicted: the oldest
        # inserted one (FIFO), never a random or bulk subset.
        original_max_size = parser.Parser._MAX_SIZE
        try:
            parser.Parser._MAX_SIZE = 3
            parser.Parser.purge()
            p = parser.Parser()
            for expression in ['a', 'b', 'c']:
                p.parse(expression)
            self.assertEqual(list(parser.Parser._CACHE), ['a', 'b', 'c'])
            # Inserting a fourth entry evicts only 'a', the oldest entry.
            p.parse('d')
            self.assertEqual(list(parser.Parser._CACHE), ['b', 'c', 'd'])
            # The next eviction is 'b', confirming strict insertion order.
            p.parse('e')
            self.assertEqual(list(parser.Parser._CACHE), ['c', 'd', 'e'])
        finally:
            parser.Parser._MAX_SIZE = original_max_size
            parser.Parser.purge()

    def test_cache_hit_does_not_reorder_entries(self):
        # A cache hit returns the cached result without moving the entry in
        # eviction order (pure FIFO, not LRU).
        original_max_size = parser.Parser._MAX_SIZE
        try:
            parser.Parser._MAX_SIZE = 3
            parser.Parser.purge()
            p = parser.Parser()
            for expression in ['a', 'b', 'c']:
                p.parse(expression)
            # Hit the oldest and middle entries repeatedly; order is unchanged.
            p.parse('a')
            p.parse('a')
            p.parse('b')
            self.assertEqual(list(parser.Parser._CACHE), ['a', 'b', 'c'])
            # 'a' is still the next entry evicted, proving the hit did not
            # make it "recent" (which would be LRU behavior).
            p.parse('d')
            self.assertEqual(list(parser.Parser._CACHE), ['b', 'c', 'd'])
        finally:
            parser.Parser._MAX_SIZE = original_max_size
            parser.Parser.purge()

    def test_eviction_ignores_empty_cache(self):
        # Evicting from an empty cache (e.g. a concurrent parser already
        # cleared it) must not raise and must report that nothing was stored.
        parser.Parser.purge()
        p = parser.Parser()
        self.assertFalse(p._free_cache_entries())
        self.assertEqual(len(parser.Parser._CACHE), 0)

    def test_eviction_ignores_oldest_key_already_removed(self):
        # If the oldest key was concurrently evicted before this thread pops
        # it, eviction reports failure instead of raising or double-evicting.
        parser.Parser.purge()
        self.addCleanup(parser.Parser.purge)
        parser.Parser._CACHE['b'] = 'parsed-b'
        p = parser.Parser()
        # Simulate iter() yielding a key that is no longer present in the
        # cache because another parser removed it in the meantime.
        with mock.patch('builtins.iter',
                        return_value=iter(['already-gone'])):
            self.assertFalse(p._free_cache_entries())
        self.assertEqual(list(parser.Parser._CACHE), ['b'])

    def test_eviction_ignores_cache_mutation_during_iteration(self):
        # If the cache changes size while this thread iterates it, CPython
        # raises RuntimeError; eviction must swallow it and skip caching.
        parser.Parser.purge()
        self.addCleanup(parser.Parser.purge)
        parser.Parser._CACHE['a'] = 'parsed-a'
        p = parser.Parser()
        with mock.patch(
                'builtins.iter',
                side_effect=RuntimeError('dictionary changed size '
                                         'during iteration')):
            self.assertFalse(p._free_cache_entries())
        self.assertEqual(list(parser.Parser._CACHE), ['a'])

    def test_parse_returns_result_when_eviction_races(self):
        # When eviction races with another parser, parse() still returns the
        # freshly parsed result and skips storing it in the cache.
        original_max_size = parser.Parser._MAX_SIZE
        try:
            parser.Parser._MAX_SIZE = 2
            parser.Parser.purge()
            p = parser.Parser()
            p.parse('a')
            p.parse('b')
            with mock.patch.object(
                    parser.Parser, '_free_cache_entries', return_value=False):
                result = p.parse('c')
            self.assertEqual(result.parsed, ast.field('c'))
            self.assertNotIn('c', parser.Parser._CACHE)
            self.assertEqual(list(parser.Parser._CACHE), ['a', 'b'])
        finally:
            parser.Parser._MAX_SIZE = original_max_size
            parser.Parser.purge()


class TestParserEvictionRaceRegression(unittest.TestCase):
    """parse() must return a correct result and skip the cache write when
    eviction races with another parser, without surfacing the race."""

    def setUp(self):
        # Temporarily lower the class-level cache bound so every test reaches
        # the eviction path, restoring the default in tearDown.
        self._original_max_size = parser.Parser._MAX_SIZE
        parser.Parser._MAX_SIZE = 2
        parser.Parser.purge()

    def tearDown(self):
        parser.Parser._MAX_SIZE = self._original_max_size
        parser.Parser.purge()

    def _fill_cache(self):
        p = parser.Parser()
        p.parse('a')
        p.parse('b')
        self.assertEqual(list(parser.Parser._CACHE), ['a', 'b'])
        return p

    def test_parse_returns_result_when_oldest_key_already_removed(self):
        # The oldest key was concurrently removed between the lookup and the
        # pop; parse() must return the result and skip the write (no KeyError).
        p = self._fill_cache()
        with mock.patch('builtins.iter', return_value=iter(['already-gone'])):
            result = p.parse('c')
        self.assertEqual(result.parsed, ast.field('c'))
        self.assertNotIn('c', parser.Parser._CACHE)
        self.assertEqual(list(parser.Parser._CACHE), ['a', 'b'])

    def test_parse_returns_result_when_cache_mutated_during_iteration(self):
        # The cache changed size while eviction iterated it; parse() must
        # return the result and skip the write (no RuntimeError).
        p = self._fill_cache()
        with mock.patch('builtins.iter', side_effect=RuntimeError(
                'dictionary changed size during iteration')):
            result = p.parse('c')
        self.assertEqual(result.parsed, ast.field('c'))
        self.assertNotIn('c', parser.Parser._CACHE)
        self.assertEqual(list(parser.Parser._CACHE), ['a', 'b'])

    def test_parse_returns_result_when_cache_emptied(self):
        # The cache was concurrently emptied before the oldest-key lookup;
        # parse() must return the result and skip the write (no StopIteration).
        p = self._fill_cache()
        with mock.patch('builtins.iter', return_value=iter([])):
            result = p.parse('c')
        self.assertEqual(result.parsed, ast.field('c'))
        self.assertNotIn('c', parser.Parser._CACHE)
        self.assertEqual(list(parser.Parser._CACHE), ['a', 'b'])


class TestParserContractPreservation(unittest.TestCase):
    def setUp(self):
        parser.Parser.purge()
        self.parser = parser.Parser()

    def tearDown(self):
        parser.Parser.purge()

    def test_purge_clears_and_resets_cache(self):
        # Parser.purge() must keep clearing and resetting the class-level
        # cache: after purge the cache is empty and re-parsing the same
        # expression yields a correct, freshly parsed result.
        self.parser.parse('foo.bar')
        self.assertEqual(len(parser.Parser._CACHE), 1)
        self.parser.purge()
        self.assertEqual(len(parser.Parser._CACHE), 0)
        result = self.parser.parse('foo.bar')
        self.assertEqual(
            result.parsed,
            ast.subexpression([ast.field('foo'), ast.field('bar')]))
        self.assertEqual(len(parser.Parser._CACHE), 1)

    def test_cache_hit_reuses_same_parsed_result_object(self):
        # A cache hit returns the exact same ParsedResult instance (identity),
        # not an equivalent copy.
        first = self.parser.parse('foo.bar')
        second = self.parser.parse('foo.bar')
        self.assertIs(first, second)
        self.assertEqual(len(parser.Parser._CACHE), 1)

    def test_cache_hit_does_not_reparse(self):
        # A cache hit must return the cached object without parsing again.
        with mock.patch.object(
                self.parser, '_do_parse',
                wraps=self.parser._do_parse) as do_parse:
            self.parser.parse('foo.bar')
            self.parser.parse('foo.bar')
        self.assertEqual(do_parse.call_count, 1)

    def test_valid_expression_returns_correct_result(self):
        # A normal, valid expression still parses and searches correctly.
        result = self.parser.parse('foo.bar')
        self.assertEqual(
            result.parsed,
            ast.subexpression([ast.field('foo'), ast.field('bar')]))
        self.assertEqual(
            result.search({'foo': {'bar': 'correct'}}), 'correct')

    def test_invalid_expressions_raise_original_errors(self):
        # Invalid expressions still raise the original syntax errors.
        with self.assertRaises(exceptions.ParseError):
            self.parser.parse('foo]baz')
        with self.assertRaises(exceptions.IncompleteExpressionError):
            self.parser.parse('length(@,')
        with self.assertRaises(exceptions.LexerError):
            self.parser.parse('foo."bar')


class TestParserAddsExpressionAttribute(unittest.TestCase):
    def test_expression_available_from_parser(self):
        p = parser.Parser()
        parsed = p.parse('foo.bar')
        self.assertEqual(parsed.expression, 'foo.bar')


class TestParsedResultAddsOptions(unittest.TestCase):
    def test_can_have_ordered_dict(self):
        p = parser.Parser()
        parsed = p.parse('{a: a, b: b, c: c}')
        options = visitor.Options(dict_cls=OrderedDict)
        result = parsed.search(
            {"c": "c", "b": "b", "a": "a"}, options=options)
        # The order should be 'a', 'b' because we're using an
        # OrderedDict
        self.assertEqual(list(result), ['a', 'b', 'c'])


class TestRenderGraphvizFile(unittest.TestCase):
    def test_dot_file_rendered(self):
        p = parser.Parser()
        result = p.parse('foo')
        dot_contents = result._render_dot_file()
        self.assertEqual(dot_contents,
                         'digraph AST {\nfield1 [label="field(foo)"]\n}')

    def test_dot_file_subexpr(self):
        p = parser.Parser()
        result = p.parse('foo.bar')
        dot_contents = result._render_dot_file()
        self.assertEqual(
            dot_contents,
            'digraph AST {\n'
            'subexpression1 [label="subexpression()"]\n'
            '  subexpression1 -> field2\n'
            'field2 [label="field(foo)"]\n'
            '  subexpression1 -> field3\n'
            'field3 [label="field(bar)"]\n}')


if __name__ == '__main__':
    unittest.main()
