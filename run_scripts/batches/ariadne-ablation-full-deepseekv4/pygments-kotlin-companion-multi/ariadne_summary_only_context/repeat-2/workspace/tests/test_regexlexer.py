"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import Error, Name, Text, Whitespace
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


def test_anonymous_companion_object_does_not_pollute_following_class():
    # An anonymous ``companion object`` must not leave the lexer in the
    # ``class`` state after its ``{``, otherwise the next ``class`` keyword is
    # consumed as a class name and the real class name is mis-highlighted.
    lexer = KotlinLexer()
    text = 'class A { companion object { } } class B { }'
    tokens = list(lexer.get_tokens_unprocessed(text))
    assert ''.join(value for _, _, value in tokens) == text
    assert [tok for _, tok, _ in tokens if tok is Error] == []
    assert [(tok, value) for _, tok, value in tokens if tok is Name.Class] == [
        (Name.Class, 'A'), (Name.Class, 'B')]


def test_named_companion_object_and_following_class_names():
    # A named ``companion object`` keeps its name as ``Name.Class`` and the
    # ``{`` still returns to the root state, so the class name of a following
    # declaration in the same file is not mis-highlighted.
    lexer = KotlinLexer()
    text = 'class A { companion object Foo { } } class B { }'
    tokens = list(lexer.get_tokens_unprocessed(text))
    assert ''.join(value for _, _, value in tokens) == text
    assert [tok for _, tok, _ in tokens if tok is Error] == []
    assert [(tok, value) for _, tok, value in tokens if tok is Name.Class] == [
        (Name.Class, 'A'), (Name.Class, 'Foo'), (Name.Class, 'B')]
