"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import Text, Whitespace, Punctuation, Keyword, Name, Error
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


@pytest.fixture(scope='module')
def kotlin_lexer():
    yield KotlinLexer()


def _kotlin_tokens(lexer, code):
    return [(ttype, value) for ttype, value in lexer.get_tokens(code)]


def test_kotlin_anonymous_companion_object(kotlin_lexer):
    # An anonymous companion object has no name, so its ``{`` ends the
    # object-header state and no class-name token may be emitted.
    toks = _kotlin_tokens(kotlin_lexer, 'companion object { fun make() {} }')
    assert (Keyword.Declaration, 'companion') in toks
    assert (Keyword.Declaration, 'object') in toks
    assert (Punctuation, '{') in toks
    assert (Name.Function, 'make') in toks
    assert not any(ttype is Name.Class for ttype, _ in toks)
    assert not any(ttype is Error for ttype, _ in toks)


def test_kotlin_anonymous_object(kotlin_lexer):
    toks = _kotlin_tokens(kotlin_lexer, 'object { fun f() {} }')
    assert (Punctuation, '{') in toks
    assert not any(ttype is Error for ttype, _ in toks)
    assert (Keyword.Declaration, 'fun') in toks
    assert (Name.Function, 'f') in toks


def test_kotlin_named_companion(kotlin_lexer):
    # A named companion object keeps its name as Name.Class and its braces
    # as Punctuation, unchanged by the anonymous companion/object fix.
    toks = _kotlin_tokens(kotlin_lexer, 'companion object Named { fun make() {} }')
    assert (Name.Class, 'Named') in toks
    assert (Punctuation, '{') in toks
    assert not any(ttype is Error for ttype, _ in toks)
    assert all(ttype is Punctuation for ttype, value in toks
               if value in ('{', '}'))

    # nested braces and the final closing brace stay Punctuation, no Error
    toks = _kotlin_tokens(kotlin_lexer, 'class Outer { companion object Inner { } }')
    assert (Name.Class, 'Outer') in toks
    assert (Name.Class, 'Inner') in toks
    assert not any(ttype is Error for ttype, _ in toks)
    assert all(ttype is Punctuation for ttype, value in toks
               if value in ('{', '}'))


def test_kotlin_named_declarations_unchanged(kotlin_lexer):
    cases = [
        ('class A { }', 'A'),
        ('interface I { }', 'I'),
        ('object Foo { }', 'Foo'),
        ('object : Foo { }', 'Foo'),
    ]
    for code, name in cases:
        toks = _kotlin_tokens(kotlin_lexer, code)
        assert (Name.Class, name) in toks
        assert (Punctuation, '{') in toks
        assert not any(ttype is Error for ttype, _ in toks)


def test_kotlin_following_declaration_after_anonymous_companion(kotlin_lexer):
    code = ('class Version {\n'
            '  companion object {\n'
            '    fun make() = 1\n'
            '  }\n'
            '}\n'
            'class Build {\n'
            '  val version = Version.make()\n'
            '}')
    toks = list(kotlin_lexer.get_tokens_unprocessed(code))
    typed = [(ttype, value) for _, ttype, value in toks]
    assert (Name.Class, 'Version') in typed
    assert (Name.Class, 'Build') in typed
    assert (Punctuation, '{') in typed
    assert not any(ttype is Error for ttype, _ in typed)
    # the token stream must cover the whole source, character for character
    assert ''.join(value for _, _, value in toks) == code
