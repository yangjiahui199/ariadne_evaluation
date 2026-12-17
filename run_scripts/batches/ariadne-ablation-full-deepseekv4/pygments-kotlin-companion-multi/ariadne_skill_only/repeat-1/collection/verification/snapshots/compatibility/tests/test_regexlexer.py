"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import Text, Whitespace, Punctuation, Keyword, Name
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


def test_kotlin_anonymous_companion_object_brace():
    """The ``{`` of an anonymous ``companion object {`` must be Punctuation
    and leave the pending class-name state, so the body is not lexed as a
    class name."""
    toks = list(KotlinLexer().get_tokens_unprocessed(
        'companion object { val x = 1 }'))
    assert toks[4] == (17, Punctuation, '{')
    assert (19, Keyword.Declaration, 'val') in toks
    assert (23, Name.Variable, 'x') in toks


def test_kotlin_companion_object_next_declaration():
    """After an anonymous ``companion object`` and its enclosing class end,
    the next class declaration's name must still be a class name and no source
    text may be lost."""
    src = ('class Greeter {\n'
           '  companion object {\n'
           '    val greeting = "Hello"\n'
           '  }\n'
           '}\n'
           '\n'
           'class Next(val name: String)\n')
    toks = list(KotlinLexer().get_tokens_unprocessed(src))
    next_name = [(t, v) for _, t, v in toks if v == 'Next']
    assert next_name == [(Name.Class, 'Next')]
    assert ''.join(v for _, _, v in toks) == src


def test_kotlin_named_companion_object():
    """A named ``companion object Factory`` and ordinary class names stay
    Name.Class, and nested/ending braces stay Punctuation after the anonymous
    companion fix."""
    src = ('class Host {\n'
           '  companion object Factory {\n'
           '    fun create() = Host()\n'
           '  }\n'
           '}\n'
           'class Client(val name: String)\n')
    toks = list(KotlinLexer().get_tokens_unprocessed(src))
    assert [(t, v) for _, t, v in toks if v == 'Factory'] == [(Name.Class, 'Factory')]
    assert [(t, v) for _, t, v in toks if v == 'Client'] == [(Name.Class, 'Client')]
    assert all(t is Punctuation for _, t, v in toks if v in '{}')
    assert ''.join(v for _, _, v in toks) == src
