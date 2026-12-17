"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments import lex
from pygments.lexer import RegexLexer, default
from pygments.lexers.jvm import KotlinLexer
from pygments.token import (
    Error, Keyword, Name, Number, Operator, Punctuation, Text, Whitespace)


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
    # Regression: the ``{`` after an anonymous ``companion object`` must be
    # punctuation and end the class-header state, so the body is not lexed
    # as a class name.
    code = 'companion object { val x = 1 }'
    toks = [(ttype, value) for ttype, value in lex(code, KotlinLexer())]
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
        (Whitespace, '\n'),
    ]


def test_kotlin_anonymous_companion_object_followed_by_class():
    # Regression: after an anonymous companion object and its enclosing class
    # close, the next class declaration must still lex its name as a class
    # (not polluted by the companion's class-header state) and lose no text.
    code = (
        'class Foo {\n'
        '    companion object {\n'
        '        val x = 1\n'
        '    }\n'
        '}\n'
        '\n'
        'class Bar {\n'
        '    val y = 2\n'
        '}\n'
    )
    toks = [(ttype, value) for ttype, value in lex(code, KotlinLexer())]
    # No source text is lost.
    assert ''.join(value for _, value in toks) == code
    # Nothing falls through as an Error token.
    assert all(ttype is not Error for ttype, _ in toks)
    # Both class names are lexed as classes.
    assert (Name.Class, 'Foo') in toks
    assert (Name.Class, 'Bar') in toks


def test_kotlin_named_companion_object():
    # Regression: a named ``companion object`` keeps its name as a class, and
    # the following ``{`` stays punctuation, so nesting and closing are not
    # regressed by the anonymous-companion handling.
    code = 'companion object Factory { val x = 1 }'
    toks = [(ttype, value) for ttype, value in lex(code, KotlinLexer())]
    assert toks == [
        (Keyword.Declaration, 'companion'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Name.Class, 'Factory'),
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
        (Whitespace, '\n'),
    ]


def test_kotlin_companion_object_state_regression():
    # Regression: anonymous and named companion objects, plus the Kotlin
    # declarations that follow them in the same source file, all lex
    # correctly without polluting later class names or losing text.
    code = (
        'class Foo {\n'
        '    companion object { fun make() {} }\n'
        '}\n'
        '\n'
        'class Bar {\n'
        '    companion object Named { fun build() {} }\n'
        '}\n'
        '\n'
        'class Baz { val x = 1 }\n'
    )
    toks = [(ttype, value) for ttype, value in lex(code, KotlinLexer())]
    # No source text is lost and nothing falls through as an Error token.
    assert ''.join(value for _, value in toks) == code
    assert all(ttype is not Error for ttype, _ in toks)
    # The anonymous companion's ``{`` is punctuation, so its body is lexed as
    # a function, not as a class name.
    assert (Punctuation, '{') in toks
    assert (Keyword.Declaration, 'fun') in toks
    assert (Name.Function, 'make') in toks
    assert (Name.Class, 'make') not in toks
    # The named companion keeps its name as a class.
    assert (Name.Class, 'Named') in toks
    assert (Name.Function, 'build') in toks
    assert (Name.Class, 'build') not in toks
    # The class names in the same file (including the following declarations)
    # are all lexed as classes.
    assert (Name.Class, 'Foo') in toks
    assert (Name.Class, 'Bar') in toks
    assert (Name.Class, 'Baz') in toks
