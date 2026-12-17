"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import (
    Error, Keyword, Name, Number, Operator, Punctuation, Text, Whitespace)
from pygments.lexer import RegexLexer, default
from pygments.lexers.jvm import KotlinLexer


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
    # The left brace of an anonymous ``companion object { ... }`` must be a
    # Punctuation and end the state that expects a class name, so that the
    # following tokens are not mistaken for the class name.
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens('companion object { val x = 1 }\n'))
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


def test_kotlin_anonymous_companion_object_next_class():
    # After an anonymous companion object and its enclosing class end, the
    # next class declaration must still be tokenized correctly: its ``class``
    # keyword and name must not be swallowed as the pending class name, and no
    # source text may be lost.
    src = 'class A { companion object {} } class B\n'
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens(src))
    assert ''.join(value for _, value in toks) == src
    assert all(token is not Error for token, _ in toks)
    assert toks == [
        (Keyword.Declaration, 'class'),
        (Whitespace, ' '),
        (Name.Class, 'A'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'companion'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'class'),
        (Whitespace, ' '),
        (Name.Class, 'B'),
        (Whitespace, '\n'),
    ]


def test_kotlin_named_companion_object():
    # A named companion object keeps its name as a class name, and the
    # surrounding punctuation is unaffected by the anonymous-companion fix.
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens('companion object Factory { val x = 1 }\n'))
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


def test_kotlin_class_name():
    # A regular Kotlin ``class`` keeps its name as a class name.
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens('class Foo { val y = 2 }\n'))
    assert toks == [
        (Keyword.Declaration, 'class'),
        (Whitespace, ' '),
        (Name.Class, 'Foo'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'val'),
        (Whitespace, ' '),
        (Name.Variable, 'y'),
        (Whitespace, ' '),
        (Operator, '='),
        (Whitespace, ' '),
        (Number, '2'),
        (Whitespace, ' '),
        (Punctuation, '}'),
        (Whitespace, '\n'),
    ]


def test_kotlin_companion_object_nested_object_expression():
    # Nested anonymous object expressions and their closing punctuation keep
    # their existing behaviour, and no source text is lost.
    src = 'companion object Factory { fun make() = object { val z = 3 } }\n'
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens(src))
    assert ''.join(value for _, value in toks) == src
    assert all(token is not Error for token, _ in toks)
    assert toks == [
        (Keyword.Declaration, 'companion'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Name.Class, 'Factory'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'fun'),
        (Whitespace, ' '),
        (Name.Function, 'make'),
        (Punctuation, '('),
        (Punctuation, ')'),
        (Whitespace, ' '),
        (Operator, '='),
        (Whitespace, ' '),
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'val'),
        (Whitespace, ' '),
        (Name.Variable, 'z'),
        (Whitespace, ' '),
        (Operator, '='),
        (Whitespace, ' '),
        (Number, '3'),
        (Whitespace, ' '),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Punctuation, '}'),
        (Whitespace, '\n'),
    ]


def test_kotlin_companion_object_state():
    # One source file exercising an anonymous companion object, a named
    # companion object, and a declaration that follows them. The anonymous
    # ``{`` ends the class-name-expecting state, the named companion keeps
    # ``Named`` as a class name, and the following declaration is unaffected.
    src = (
        'class A { companion object { fun make() {} } }\n'
        'class B { companion object Named { fun build() {} } }\n'
        'class C\n'
    )
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens(src))
    assert ''.join(value for _, value in toks) == src
    assert all(token is not Error for token, _ in toks)
    assert toks == [
        (Keyword.Declaration, 'class'),
        (Whitespace, ' '),
        (Name.Class, 'A'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'companion'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'fun'),
        (Whitespace, ' '),
        (Name.Function, 'make'),
        (Punctuation, '('),
        (Punctuation, ')'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Punctuation, '}'),
        (Whitespace, '\n'),
        (Keyword.Declaration, 'class'),
        (Whitespace, ' '),
        (Name.Class, 'B'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'companion'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'object'),
        (Whitespace, ' '),
        (Name.Class, 'Named'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Whitespace, ' '),
        (Keyword.Declaration, 'fun'),
        (Whitespace, ' '),
        (Name.Function, 'build'),
        (Punctuation, '('),
        (Punctuation, ')'),
        (Whitespace, ' '),
        (Punctuation, '{'),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Punctuation, '}'),
        (Whitespace, ' '),
        (Punctuation, '}'),
        (Whitespace, '\n'),
        (Keyword.Declaration, 'class'),
        (Whitespace, ' '),
        (Name.Class, 'C'),
        (Whitespace, '\n'),
    ]
