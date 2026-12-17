"""Recover unittest identifiers printed separately from their result lines."""

import re

HEADER = re.compile(r'^(test_\S+ \([^\n]+?\))\s*$')
SUMMARY = re.compile(r'^(FAIL|ERROR): (test_\S+ \([^\n]+?\))(?:\s|$)')
TERMINAL = re.compile(r' \.\.\. (ok|OK|FAIL|ERROR|skipped.*)$')


def legacy_identifier(identifier):
    match = re.fullmatch(r'(test_\S+) \((.+)\)', identifier)
    if match and match.group(2).endswith('.' + match.group(1)):
        owner = match.group(2)[:-(len(match.group(1)) + 1)]
        return f'{match.group(1)} ({owner})'
    return identifier


def pytest_status_aliases(raw):
    """Expose actual verbose per-test results to prefix-based official parsers."""
    pattern = re.compile(r'^(.+?\.py::.+?)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)(?=\s*(?:\(|\[|$))')
    output, aliases = [], []
    for number, line in enumerate(raw.splitlines(), 1):
        output.append(line)
        match = pattern.match(line.strip())
        if match:
            output.append(match.group(2) + ' ' + match.group(1))
            aliases.append({'identifier': match.group(1), 'status': match.group(2), 'result_line': number})
    return '\n'.join(output) + '\n', aliases


def django_aliases(raw):
    """Keep original text; add observed result aliases with raw line provenance.

    unittest prints ``test_method (module.Class)`` on one line and a docstring
    followed by ``... ok`` on the next. The official parser sees the docstring
    name; legacy dataset entries also reference the stable unittest identifier.
    Both names refer to the same real execution. No result is inferred when an
    observed terminal result is absent.
    """
    output, aliases, pending = [], [], None
    def add(identifier, status, header_line, result_line, original=True):
        names = [identifier] if original else []
        legacy = legacy_identifier(identifier)
        if legacy != identifier:
            names.append(legacy)
        for name in names:
            output.append(name + ' ... ' + status)
            aliases.append({'identifier': name, 'status': status,
                            'header_line': header_line, 'result_line': result_line})
    for number, line in enumerate(raw.splitlines(), 1):
        output.append(line)
        value = line.strip()
        header = HEADER.fullmatch(value)
        if header:
            pending = (header.group(1), number)
            continue
        summary = SUMMARY.match(value)
        if summary:
            status = 'FAIL' if summary.group(1) == 'FAIL' else 'ERROR'
            add(summary.group(2), status, number, number)
            pending = None
            continue
        terminal = TERMINAL.search(value)
        if terminal and value.startswith('test_'):
            add(value[:terminal.start()], terminal.group(1), number, number, original=False)
        if pending and terminal:
            # A new one-line unittest result must not be assigned to an older header.
            if value.startswith('test_'):
                pending = None
                continue
            status = terminal.group(1)
            add(pending[0], status, pending[1], number)
            pending = None
    return '\n'.join(output) + '\n', aliases
