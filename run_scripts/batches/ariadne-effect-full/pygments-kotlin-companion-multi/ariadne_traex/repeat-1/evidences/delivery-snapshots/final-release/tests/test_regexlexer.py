"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.lexer import RegexLexer, default
from pygments.lexers.jvm import KotlinLexer
from pygments.token import Keyword, Name, Punctuation, Text, Whitespace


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


def test_kotlin_anonymous_companion():
    # An anonymous companion object has no class name, so its opening brace
    # must end the "expecting a class name" state and tokenize as punctuation.
    # Otherwise the token following ``{`` is misclassified as a class name.
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens_unprocessed('companion object { val x = 1 }'))
    by_value = {value: type_ for _, type_, value in toks}
    assert by_value['{'] is Punctuation
    assert by_value['val'] is Keyword.Declaration


def test_kotlin_next_class_after_anonymous_companion():
    # After an anonymous companion object and its enclosing class end, the
    # immediately following class declaration must still tokenize correctly:
    # ``class`` -> Keyword.Declaration, the class name -> Name.Class, and no
    # source text may be dropped.
    source = (
        'class Person(val name : String) {\n'
        '  companion object {\n'
        '    val kind : String = "person"\n'
        '  }\n'
        '}\n'
        'class Address(val city : String)\n'
    )
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens_unprocessed(source))
    by_value = {}
    for _, type_, value in toks:
        by_value.setdefault(value, type_)
    assert by_value['class'] is Keyword.Declaration
    assert by_value['Address'] is Name.Class
    assert ''.join(value for _, _, value in toks) == source


def test_kotlin_named_companion_and_class_names():
    # A named companion object (``companion object Foo``) and regular class
    # declarations must both keep their names tokenized as Name.Class, and the
    # surrounding legal braces, parens, commas and colons must stay
    # Punctuation. The ``{`` -> Punctuation + #pop fix for anonymous
    # companions must not regress named companions or class names, and no
    # source text may be dropped.
    source = (
        'class Greeter(val name : String, val id : Int) {\n'
        '  companion object Foo {\n'
        '    val kind : String = "greeter"\n'
        '  }\n'
        '}\n'
        'class Address(val city : String)\n'
    )
    lexer = KotlinLexer()
    toks = list(lexer.get_tokens_unprocessed(source))
    by_value = {}
    for _, type_, value in toks:
        by_value.setdefault(value, type_)
    assert by_value['Greeter'] is Name.Class
    assert by_value['Foo'] is Name.Class
    assert by_value['Address'] is Name.Class
    for punct in ('{', '}', '(', ')', ',', ':'):
        assert by_value[punct] is Punctuation
    assert ''.join(value for _, _, value in toks) == source
