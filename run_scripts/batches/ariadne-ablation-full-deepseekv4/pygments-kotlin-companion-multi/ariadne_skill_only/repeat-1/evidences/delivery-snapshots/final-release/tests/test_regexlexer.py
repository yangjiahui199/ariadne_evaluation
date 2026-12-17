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


def test_kotlin_anonymous_companion_object_has_no_class_name():
    """An anonymous ``companion object { fun make() {} }`` has no name: it
    must not emit a Name.Class token, its opening ``{`` ends the pending
    class-name state, and ``fun make`` must not be misread as a class name."""
    toks = list(KotlinLexer().get_tokens_unprocessed(
        'companion object { fun make() {} }'))
    assert all(t is not Name.Class for _, t, _ in toks)
    assert (17, Punctuation, '{') in toks
    assert (19, Keyword.Declaration, 'fun') in toks
    assert (23, Name.Function, 'make') in toks


def test_kotlin_named_companion_object_name():
    """A named ``companion object Named { ... }`` keeps its name as
    Name.Class, and its body is not lexed as a class name."""
    toks = list(KotlinLexer().get_tokens_unprocessed(
        'companion object Named { val x = 1 }'))
    assert (17, Name.Class, 'Named') in toks
    assert (23, Punctuation, '{') in toks
    assert (25, Keyword.Declaration, 'val') in toks
    assert (29, Name.Variable, 'x') in toks


def test_kotlin_companion_object_next_declaration():
    """After anonymous and named companions and their enclosing classes end,
    the following class declarations keep their names as Name.Class, all braces
    stay Punctuation, and the tokens reassemble to the source verbatim."""
    src = ('class Greeter {\n'
           '  companion object {\n'
           '    fun make() {}\n'
           '  }\n'
           '}\n'
           '\n'
           'class Next(val name: String)\n'
           '\n'
           'class Host {\n'
           '  companion object Named {\n'
           '    val x = 1\n'
           '  }\n'
           '}\n'
           '\n'
           'class Client(val name: String)\n')
    toks = list(KotlinLexer().get_tokens_unprocessed(src))
    assert [(t, v) for _, t, v in toks if v == 'Next'] == [(Name.Class, 'Next')]
    assert [(t, v) for _, t, v in toks if v == 'Named'] == [(Name.Class, 'Named')]
    assert [(t, v) for _, t, v in toks if v == 'Client'] == [(Name.Class, 'Client')]
    assert all(t is Punctuation for _, t, v in toks if v in '{}')
    assert ''.join(v for _, _, v in toks) == src
