"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.lexers.jvm import KotlinLexer
from pygments.token import (
    Error, Keyword, Name, Number, Operator, Punctuation, Text, Whitespace,
)
from pygments.lexer import RegexLexer, default


@pytest.fixture(scope='module')
def lexer():
    yield MyLexer()


class MyLexer(RegexLexer):
    """Test tuple state transitions including #pop."""
    tokens = {
        'root': [
            ('a', Text.Root, 'rag'),
            ('e', Text.Root),
            ('#', Text.Root, '#pop'),
            ('@', Text.Root, ('#pop', '#pop')),
            default(('beer', 'beer'))
        ],
        'beer': [
            ('d', Text.Beer, ('#pop', '#pop')),
        ],
        'rag': [
            ('b', Text.Rag, '#push'),
            ('c', Text.Rag, ('#pop', 'beer')),
        ],
    }


def test_tuple(lexer):
    toks = list(lexer.get_tokens_unprocessed('abcde'))
    assert toks == [
        (0, Text.Root, 'a'), (1, Text.Rag, 'b'), (2, Text.Rag, 'c'),
        (3, Text.Beer, 'd'), (4, Text.Root, 'e')]


def test_multiline(lexer):
    toks = list(lexer.get_tokens_unprocessed('a\ne'))
    assert toks == [
        (0, Text.Root, 'a'), (1, Whitespace, '\n'), (2, Text.Root, 'e')]


def test_default(lexer):
    toks = list(lexer.get_tokens_unprocessed('d'))
    assert toks == [(0, Text.Beer, 'd')]


def test_pop_empty_regular(lexer):
    toks = list(lexer.get_tokens_unprocessed('#e'))
    assert toks == [(0, Text.Root, '#'), (1, Text.Root, 'e')]


def test_pop_empty_tuple(lexer):
    toks = list(lexer.get_tokens_unprocessed('@e'))
    assert toks == [(0, Text.Root, '@'), (1, Text.Root, 'e')]


def test_kotlin_anonymous_companion_object():
    lexer = KotlinLexer()
    toks = [(tok, val) for _, tok, val in lexer.get_tokens_unprocessed(
        'companion object { val x = 1 }')]
    assert toks == [
        (Keyword.Declaration, 'companion'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'val'),
        (Whitespace, ' '),
        (Name.Variable, 'x'),
        (Whitespace, ' '),
        (Operator, '='),
        (Whitespace, ' '),
        (Number, '1'),
        (Whitespace, ' '),
        (Punctuation, '}'),
    ]


def test_kotlin_next_declaration_after_anonymous_companion():
    lexer = KotlinLexer()
    text = (
        'class Foo { companion object { val x = 1 } }\n'
        'data class Bar(val y: Int)\n'
        'object Baz { }\n'
        'interface Qux { fun h() }\n'
        'sealed class Quux\n'
    )
    toks = list(lexer.get_tokens_unprocessed(text))

    # The class name of every following declaration keeps Name.Class and is
    # not polluted by the anonymous companion's header-state pop.
    class_names = {val for _, tok, val in toks if tok == Name.Class}
    assert {'Foo', 'Bar', 'Baz', 'Qux', 'Quux'} <= class_names

    # No token falls out as Error, and every non-whitespace character is
    # emitted exactly once, in order (no source text is lost).
    assert all(tok != Error for _, tok, _ in toks)
    rebuilt = ''.join(val for _, _, val in toks)
    assert ''.join(c for c in rebuilt if not c.isspace()) == \
        ''.join(c for c in text if not c.isspace())


def test_kotlin_anonymous_object():
    lexer = KotlinLexer()
    toks = [(tok, val) for _, tok, val in lexer.get_tokens_unprocessed(
        'object { fun f() {} }')]
    assert toks == [
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'fun'),
        (Whitespace, ' '),
        (Name.Function, 'f'),
        (Punctuation, '('),
        (Punctuation, ')'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Punctuation, '}'),
    ]


def test_kotlin_named_companion_and_class_names_keep_name_class():
    lexer = KotlinLexer()
    samples = [
        # Named companion keeps its name as Name.Class, including when a
        # supertype list follows.
        ('companion object Foo { val x = 1 }', ['Foo']),
        ('companion object Factory : Base() { fun make() = this }',
         ['Factory']),
        # Ordinary class/object declarations keep their name as Name.Class.
        ('class Foo : Bar(), Baz { fun f() {} }', ['Foo']),
        ('class Foo<T : Any> { fun f() {} }', ['Foo']),
        ('data class Bar(val y: Int)', ['Bar']),
        ('object Foo { }', ['Foo']),
    ]
    for text, expected_names in samples:
        toks = list(lexer.get_tokens_unprocessed(text))
        assert [val for _, tok, val in toks if tok == Name.Class] == \
            expected_names
        # Legal nesting/ending punctuation (inheritance list, generics,
        # parameter list, and the header/body braces) is not degraded to
        # Error, and every non-whitespace character is emitted (no loss).
        assert all(tok != Error for _, tok, _ in toks)
        rebuilt = ''.join(val for _, _, val in toks)
        assert ''.join(c for c in rebuilt if not c.isspace()) == \
            ''.join(c for c in text if not c.isspace())
