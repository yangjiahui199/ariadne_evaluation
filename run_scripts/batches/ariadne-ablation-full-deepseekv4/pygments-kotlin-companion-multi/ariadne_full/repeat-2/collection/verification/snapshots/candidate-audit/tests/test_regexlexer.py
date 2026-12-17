"""
    Pygments regex lexer tests
    ~~~~~~~~~~~~~~~~~~~~~~~~~~

    :copyright: Copyright 2006-present by the Pygments team, see AUTHORS.
    :license: BSD, see LICENSE for details.
"""

import pytest

from pygments.token import Error, Keyword, Name, Punctuation, Text, Whitespace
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


def kotlin_tokens(code):
    return list(KotlinLexer().get_tokens_unprocessed(code))


def test_kotlin_anonymous_companion_object_left_brace():
    code = 'class A { companion object { fun runFactory() {} } }'
    toks = kotlin_tokens(code)
    assert ''.join(t[2] for t in toks) == code

    # ``object`` 头之后第一个有效 token 应为左花括号 Punctuation，
    # 并结束仍在等待类名的状态。
    obj_idx = next(i for i, t in enumerate(toks) if t[2] == 'object')
    brace = next(t for t in toks[obj_idx + 1:] if t[1] != Whitespace)
    assert brace[1] == Punctuation
    assert brace[2] == '{'

    # 后续 token 按正常 Kotlin 规则标记，不再被误当作类名。
    assert (Name.Class, 'fun') not in [(t[1], t[2]) for t in toks]
    assert (Keyword.Declaration, 'fun') in [(t[1], t[2]) for t in toks]
    assert (Name.Function, 'runFactory') in [(t[1], t[2]) for t in toks]

    assert all(t[1] != Error for t in toks)


def test_kotlin_named_companion_object():
    code = 'class Outer { companion object Factory { fun make() {} } }'
    toks = kotlin_tokens(code)
    assert ''.join(t[2] for t in toks) == code
    assert [t[2] for t in toks if t[1] == Name.Class] == ['Outer', 'Factory']


def test_kotlin_anonymous_companion_does_not_consume_next_class():
    code = 'class Before { companion object { fun makeIt() {} } }\nclass After { }'
    toks = kotlin_tokens(code)
    assert ''.join(t[2] for t in toks) == code
    assert [t[2] for t in toks if t[1] == Name.Class] == ['Before', 'After']
    assert all(t[1] != Error for t in toks)


def test_kotlin_object_expression():
    code = 'val r = object : Runnable { override fun run() {} }'
    toks = kotlin_tokens(code)
    assert ''.join(t[2] for t in toks) == code
    assert (Name.Class, 'Runnable') in [(t[1], t[2]) for t in toks]
    assert all(t[1] != Error for t in toks)


def test_kotlin_plain_class_name():
    # 普通 Kotlin class 的名称仍标记为 Name.Class（R7/AC8）。
    code = 'class Foo { }'
    toks = kotlin_tokens(code)
    assert ''.join(t[2] for t in toks) == code
    assert [t[2] for t in toks if t[1] == Name.Class] == ['Foo']
    assert all(t[1] != Error for t in toks)


def test_kotlin_nested_and_closing_punctuation_unchanged():
    # 原本合法的嵌套/结束标点仍为 Punctuation，无 Error、不丢字符（R8/AC9）。
    code = 'class Foo { fun bar(): Int { val x: Int = listOf(1, 2, 3) } }'
    toks = kotlin_tokens(code)
    assert ''.join(t[2] for t in toks) == code
    assert [t[2] for t in toks if t[1] == Name.Class] == ['Foo']
    punct = {t[2] for t in toks if t[1] == Punctuation}
    for ch in ('{', '}', '(', ')', ',', ':'):
        assert ch in punct
    assert all(t[1] != Error for t in toks)
