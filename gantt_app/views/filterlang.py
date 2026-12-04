"""
The query language behind the Filter window's Advanced tab.

WHY THIS MODULE EXISTS:
======================
The Basic tab's per-column controls answer the common questions; this is
the way to ask the rest - "name like \"art%\" AND progress < 50",
"type in (Task, Milestone) or milestone = Yes", anything with a NOT or
a bracket in it. The spellings follow SQL - LIKE, IN, BETWEEN, AND, OR,
NOT and <> - with the older '~' and 'within' kept as synonyms so
queries saved before still parse (issue #82). The text a reader types
parses to a small tree and compiles to a predicate over a task, so the
grid filters a query the same way it filters a saved definition.

DEVELOPMENT NOTES:
------------------
Nothing here touches a widget: tokenize, parse and compile are pure, and
the tests run them without a display. Cells are read through
views.gridfilter.column_value, so the language and the Basic tab share
one vocabulary - a field means the same thing whichever tab asked.

Values in a query are strings, numbers or dates; dates take the dotted
and slashed forms the date boxes accept as well as the dashed one.
"""

import fnmatch
from typing import Dict, List, Optional, Set

from gantt_app.core.workdaycalendar import as_date
from gantt_app.views.datepicker import parse_date
from gantt_app.views.gridfilter import (
    ALERT_NONE, COLUMN_KIND, column_value, choice_values)


IS_EMPTY_OPERATOR = 'is empty'
IS_NOT_EMPTY_OPERATOR = 'is not empty'


class QueryError(Exception):
    """
    A query that does not parse, with where it stopped.

    ``position`` is the character offset into the query text, so the
    window can point at the offending token the way Jira underlines it.
    """

    def __init__(self, message: str, position: int = 0):
        super().__init__(message)
        self.position = position


#: Friendly names for the grid's columns, lowercased for lookup - the
#: name a reader would naturally type for each. Quoted column names
#: ("Task Name") resolve too; see resolve_field.
FIELD_ALIASES = {
    'name': 'Task Name', 'taskname': 'Task Name',
    'label': 'Label',
    'type': 'Type', 'status': 'Status',
    'duration': 'Duration',
    'start': 'Start', 'end': 'End', 'finish': 'End',
    'progress': 'Progress',
    'dependencies': 'Dependencies', 'deps': 'Dependencies',
    'milestone': 'Milestone', 'outline': 'Outline',
    'alert': 'Alert',
    'summary': 'Summary', 'late': 'Late', 'deadline': 'Deadline',
    'resources': 'Resources', 'resource': 'Resources',
    'calendar': 'Task Calendar', 'taskcalendar': 'Task Calendar',
    'baselinestart': 'Baseline Start',
    'baselinefinish': 'Baseline Finish',
    'baselineend': 'Baseline Finish',
    'startvariance': 'Start Variance',
    'finishvariance': 'Finish Variance',
    'baselineduration': 'Baseline Duration',
    'durationvariance': 'Duration Variance',
    'baselinework': 'Baseline Work',
    'workvariance': 'Work Variance',
    'baselinecost': 'Baseline Cost',
    'costvariance': 'Cost Variance',
}

#: The operator spellings, longest first so '!~' is read before '!'.
#: Each maps to a test id: the same set the definition rules use, plus
#: is_empty/is_not_empty and like, which only the language offers. The
#: SQL spellings - like, in, between, is null, <> - lead; the ~ and
#: within of the first version still parse as synonyms (issue #82).
OPERATORS = (
    ('not between', 'not_within'), ('not within', 'not_within'),
    ('not like', 'not_like'), ('not in', 'not_in'),
    (IS_NOT_EMPTY_OPERATOR, 'is_not_empty'), ('is not null', 'is_not_empty'),
    (IS_EMPTY_OPERATOR, 'is_empty'), ('is null', 'is_empty'),
    ('between', 'within'), ('within', 'within'), ('like', 'like'),
    ('in', 'in'),
    ('!~', 'not_contains'), ('~', 'contains'),
    ('<>', 'not_equals'), ('!=', 'not_equals'), ('>=', 'gte'),
    ('<=', 'lte'), ('>', 'gt'), ('<', 'lt'), ('=', 'equals'),
)

#: Spellings old saved queries still parse but suggestions no longer
#: offer - the SQL form says the same thing and is the one to learn.
LEGACY_OPERATOR_SPELLINGS = {
    '~', '!~', 'within', 'not within',
    IS_EMPTY_OPERATOR, IS_NOT_EMPTY_OPERATOR}

#: Which tests each field kind allows, in the order suggestions list them.
OPERATORS_BY_KIND = {
    'text': ('like', 'not_like', 'contains', 'not_contains',
             'equals', 'not_equals', 'is_empty', 'is_not_empty'),
    'number': ('equals', 'not_equals', 'lt', 'lte', 'gt', 'gte',
               'within', 'not_within', 'is_empty', 'is_not_empty'),
    'date': ('equals', 'not_equals', 'lt', 'lte', 'gt', 'gte',
             'within', 'not_within', 'is_empty', 'is_not_empty'),
    'choice': ('equals', 'not_equals', 'in', 'not_in',
               'is_empty', 'is_not_empty'),
}

#: The tests that read no value at all.
NO_VALUE_TESTS = ('is_empty', 'is_not_empty')


def resolve_field(name: str) -> Optional[str]:
    """
    The grid column a query field names, or None.

    Aliases first, then the column's own name - "Task Name" and
    taskname land on the same field, and the lookup is indifferent to
    case and to quotes.
    """
    text = (name or '').strip().strip('"').strip()
    if not text:
        return None
    lowered = text.lower().replace(' ', '').replace('_', '')
    if lowered in FIELD_ALIASES:
        return FIELD_ALIASES[lowered]
    for column in COLUMN_KIND:
        if column.lower() == text.lower():
            return column
    return None


# ----------------------------------------------------------------------
# Tokenizer
# ----------------------------------------------------------------------

class _Token:
    """One scanned word: its kind, text and where it stood."""

    __slots__ = ('kind', 'text', 'pos')

    def __init__(self, kind, text, pos):
        self.kind = kind      # 'word' | 'string' | 'number' | 'op' | 'paren' | 'comma'
        self.text = text
        self.pos = pos

    def __repr__(self):
        return f"<{self.kind} {self.text!r} @{self.pos}>"


def _tokenize(text: str) -> List[_Token]:
    """
    The query as a token list.

    Words are the loosest token - an unquoted value, a field name, a
    keyword - and the parser sorts out which. Strings are double-quoted
    and may hold anything but a quote. An unrecognized character is an
    error with its position, because a stray glyph should be pointed at,
    not silently skipped.
    """
    tokens = []
    i, n = 0, len(text)
    while i < n:
        char = text[i]
        if char.isspace():
            i += 1
            continue
        if char in '"\'':
            token, i = _scan_quoted(text, i)
            tokens.append(token)
            continue
        if char in '(),':
            tokens.append(_Token('paren' if char in '()' else 'comma',
                                 char, i))
            i += 1
            continue
        operator = _scan_operator(text, i)
        if operator is not None:
            token, i = operator
            tokens.append(token)
            continue
        if char.isalnum() or char in '._-/*?%':
            token, i = _scan_word(text, i)
            tokens.append(token)
            continue
        raise QueryError(f"Unexpected character {char!r}", i)
    return tokens


def _scan_quoted(text: str, index: int):
    """One quoted string token and the position after it."""
    quote = text[index]
    end = text.find(quote, index + 1)
    if end == -1:
        raise QueryError("Unclosed quote", index)
    return _Token('string', text[index + 1:end], index), end + 1


def _scan_operator(text: str, index: int):
    """The symbolic operator at a position, and its end, or None."""
    for spelling, _test in OPERATORS:
        if all(c in '=<>!~' for c in spelling) and \
                text.startswith(spelling, index):
            return _Token('op', spelling, index), index + len(spelling)
    return None


def _scan_word(text: str, index: int):
    """One unquoted word or number token and the position after it."""
    start = index
    while index < len(text) and (text[index].isalnum()
                                 or text[index] in '._-/*?%'):
        index += 1
    word = text[start:index]
    kind = 'number' if word.replace('.', '', 1).replace(
        '-', '', 1).isdigit() else 'word'
    return _Token(kind, word, start), index


# ----------------------------------------------------------------------
# Parser - or / and / not / bracket / condition
# ----------------------------------------------------------------------

#: A condition node is a plain tuple: (field, test, values, position).
#: Compound nodes are ('and'|'or'|'not', [children], position).

def _peek(tokens, index):
    return tokens[index] if index < len(tokens) else None


def _is_keyword(token, *words):
    return (token is not None and token.kind == 'word'
            and token.text.lower() in words)


def _parse_query(tokens):
    """The whole token list as a tree, or a QueryError."""
    node, index = _parse_or(tokens, 0)
    if index < len(tokens):
        raise QueryError(
            f"Unexpected {tokens[index].text!r} - "
            "expected AND, OR or the end", tokens[index].pos)
    return node


def _parse_or(tokens, index):
    node, index = _parse_and(tokens, index)
    while _is_keyword(_peek(tokens, index), 'or'):
        right, index = _parse_and(tokens, index + 1)
        node = ('or', [node, right])
    return node, index


def _parse_and(tokens, index):
    node, index = _parse_not(tokens, index)
    while _is_keyword(_peek(tokens, index), 'and'):
        right, index = _parse_not(tokens, index + 1)
        node = ('and', [node, right])
    return node, index


def _parse_not(tokens, index):
    token = _peek(tokens, index)
    if _is_keyword(token, 'not'):
        child, index = _parse_not(tokens, index + 1)
        return ('not', [child]), index
    if token is not None and token.kind == 'paren' and token.text == '(':
        node, index = _parse_or(tokens, index + 1)
        closer = _peek(tokens, index)
        if closer is None or closer.text != ')':
            if closer is not None:
                pos = closer.pos
            elif tokens:
                pos = tokens[-1].pos + len(tokens[-1].text)
            else:
                pos = 0
            raise QueryError("Missing closing bracket", pos)
        return node, index + 1
    return _parse_condition(tokens, index)


def _parse_condition(tokens, index):
    """
    One field/test/value triple.

    The field may be quoted ("Task Name" = ...); the test is an operator
    symbol or a keyword phrase (is empty, not in, within); the value is
    what the field's kind expects - free text, a number, a date, or one
    of the fixed set.
    """
    token = _peek(tokens, index)
    if token is None:
        pos = tokens[-1].pos + len(tokens[-1].text) if tokens else 0
        raise QueryError("Expected a field name", pos)
    if token.kind not in ('word', 'string'):
        raise QueryError(f"Expected a field name, got {token.text!r}",
                         token.pos)
    field = resolve_field(token.text)
    if field is None:
        raise QueryError(f"Unknown field {token.text!r}", token.pos)
    index += 1

    test, index = _parse_test(tokens, index, field)
    if test in NO_VALUE_TESTS:
        return (field, test, [], token.pos), index
    return _parse_values(tokens, index, field, test, token.pos)


def _parse_test(tokens, index, field):
    """The operator after a field, checked against its kind."""
    kind = COLUMN_KIND[field]
    start = _peek(tokens, index)
    if start is None:
        pos = tokens[-1].pos + len(tokens[-1].text) if tokens else 0
        raise QueryError(f"Expected an operator after {field!r}", pos)

    # Keyword phrases are words: 'not in', 'is empty', 'within'...
    phrase = _keyword_operator(tokens, index) if start.kind == 'word' else None
    if phrase is not None:
        test, eaten = phrase
        index += eaten
    elif start.kind == 'op':
        test = next(t for s, t in OPERATORS if s == start.text)
        index += 1
    else:
        raise QueryError(
            f"Expected an operator after {field!r}, got {start.text!r}",
            start.pos)

    if test not in OPERATORS_BY_KIND[kind]:
        raise QueryError(
            f"That operator does not apply to {field}", start.pos)
    return test, index


def _keyword_operator(tokens, index):
    """The multi-word operator beginning at a token, as (test, words used)."""
    words = []
    for ahead in range(index, index + 3):
        nxt = _peek(tokens, ahead)
        if nxt is None or nxt.kind != 'word':
            break
        words.append(nxt.text.lower())
    for length in range(len(words), 0, -1):
        candidate = ' '.join(words[:length])
        for spelling, test in OPERATORS:
            if spelling == candidate:
                return test, length
    return None


def _parse_values(tokens, index, field, test, field_pos):
    """The value(s) a test wants: one, or a bracketed list for 'in'."""
    values = []
    if test in ('in', 'not_in'):
        opener = _peek(tokens, index)
        if opener is None or opener.text != '(':
            raise QueryError(
                "Expected ( after in", opener.pos if opener else field_pos)
        values, index = _parse_value_list(tokens, index + 1, field_pos)
        return (field, test, values, field_pos), index

    token = _peek(tokens, index)
    if token is None or token.kind not in ('word', 'string', 'number'):
        raise QueryError("Expected a value",
                         token.pos if token else field_pos)
    values.append(token.text)
    index += 1

    if test in ('within', 'not_within'):
        value, index = _parse_second_range_value(tokens, index, field_pos)
        values.append(value)
    return (field, test, values, field_pos), index


def _parse_value_list(tokens, index, field_pos):
    """The bracketed values after IN, and the position after the bracket."""
    values = []
    while True:
        token = _peek(tokens, index)
        if token is None:
            raise QueryError("Missing closing bracket", field_pos)
        if token.kind == 'paren' and token.text == ')':
            return values, index + 1
        if token.kind not in ('word', 'string', 'number'):
            raise QueryError("Expected a value", token.pos)
        values.append(token.text)
        index += 1
        token = _peek(tokens, index)
        index, closed = _value_list_separator(token, index, field_pos)
        if closed:
            return values, index


def _value_list_separator(token, index, field_pos):
    """Consume a comma or closing bracket in an IN list."""
    if token is not None and token.kind == 'comma':
        return index + 1, False
    if token is not None and token.text == ')':
        return index + 1, True
    raise QueryError("Expected , or )",
                     token.pos if token else field_pos)


def _parse_second_range_value(tokens, index, field_pos):
    """The second value of a BETWEEN-style range, and its end position."""
    comma = _peek(tokens, index)
    if comma is not None and comma.kind == 'comma':
        index += 1
    elif _is_keyword(comma, 'and'):
        index += 1
    else:
        raise QueryError("Expected a second value after , or AND",
                         comma.pos if comma else field_pos)
    token = _peek(tokens, index)
    if token is None or token.kind not in ('word', 'string', 'number'):
        raise QueryError("Expected a second value",
                         token.pos if token else field_pos)
    return token.text, index + 1


# ----------------------------------------------------------------------
# The compiler - tree to predicate
# ----------------------------------------------------------------------

def _coerce_values(field: str, values: List[str],
                   project, context: Dict) -> Optional[list]:
    """
    A condition's values in the field's own type.

    Choice fields match case-insensitively against the values actually
    present, so "in progress" finds "In Progress"; numbers and dates parse
    or the condition cannot match anything. A value that does not parse
    makes the condition inert rather than the query an error - the reader
    sees the row count drop to none, which is the honest answer.
    """
    kind = COLUMN_KIND[field]
    if kind == 'choice':
        present = {str(v).lower(): str(v)
                   for v in choice_values(project, field, context)}
        return [present.get(v.strip().lower(), v.strip())
                for v in values]
    if kind == 'number':
        out = []
        for v in values:
            try:
                out.append(float(v))
            except (TypeError, ValueError):
                return None
        return out
    if kind == 'date':
        out = []
        for v in values:
            parsed = parse_date(v)
            if parsed is None:
                return None
            out.append(as_date(parsed))
        return out
    return [str(v) for v in values]


def _compile(node, project, context: Dict):
    """A predicate for one parse node, closing over the plan."""
    tag = node[0]
    if tag == 'and':
        left, right = (_compile(child, project, context)
                       for child in node[1])
        return lambda task: left(task) and right(task)
    if tag == 'or':
        left, right = (_compile(child, project, context)
                       for child in node[1])
        return lambda task: left(task) or right(task)
    if tag == 'not':
        child = _compile(node[1][0], project, context)
        return lambda task: not child(task)

    field, test, raw_values, _pos = node
    if test in NO_VALUE_TESTS:
        return _empty_predicate(field, test, project, context)

    values = _coerce_values(field, raw_values, project, context)
    if values is None:
        return lambda task: False
    return _value_predicate(field, test, values, project, context)


def _empty_predicate(field: str, test: str, project, context: Dict):
    """A predicate for IS EMPTY / IS NOT EMPTY."""
    def empty_check(task):
        value = column_value(task, field, project, context)
        empty = value is None or value == ''
        return empty if test == 'is_empty' else not empty
    return empty_check


def _value_predicate(field: str, test: str, values, project, context: Dict):
    """A predicate comparing a column against already-coerced values."""
    kind = COLUMN_KIND[field]

    def compare(task):
        value = column_value(task, field, project, context)
        if kind == 'text':
            return _compare_text(value, test, values[0])
        if kind == 'choice':
            return _compare_choice(value, test, values)
        if value is None:
            return False
        point = float(value) if kind == 'number' else as_date(value)
        return _compare_scalar(point, test, values)

    return compare


def _compare_text(value, test: str, wanted: str) -> bool:
    """Compare one text cell against a pattern or substring."""
    text = str(value or '')
    if test == 'contains':
        return wanted.lower() in text.lower()
    if test == 'not_contains':
        return wanted.lower() not in text.lower()
    if test in ('like', 'not_like'):
        # SQL wildcards: % any run, _ one character.
        pattern = wanted.replace('%', '*').replace('_', '?')
        matched = fnmatch.fnmatchcase(text.lower(), pattern.lower())
        return matched if test == 'like' else not matched
    matched = fnmatch.fnmatchcase(text.lower(), wanted.lower())
    return matched if test == 'equals' else not matched


def _compare_choice(value, test: str, values) -> bool:
    """Compare one fixed-set value against the query's choice(s)."""
    shown = ALERT_NONE if value == '' else str(value or '')
    if test in ('in', 'not_in'):
        inside = shown in values
        return inside if test == 'in' else not inside
    matched = shown == values[0]
    return matched if test == 'equals' else not matched


def _compare_scalar(point, test: str, values) -> bool:
    """Compare one number or date against a boundary or range."""
    lower = values[0]
    upper = values[1] if test in ('within', 'not_within') else None
    comparisons = {
        'equals': point == lower,
        'not_equals': point != lower,
        'lt': point < lower,
        'lte': point <= lower,
        'gt': point > lower,
        'gte': point >= lower,
    }
    if test in comparisons:
        return comparisons[test]
    inside = lower <= point <= upper
    return inside if test == 'within' else not inside


# ----------------------------------------------------------------------
# The public face
# ----------------------------------------------------------------------

def parse_query(text: str):
    """
    The query's tree, or a QueryError with a position.

    An empty or all-space query is legal and means "everything" - it
    parses to None, which the matching functions read as no filter.
    """
    tokens = _tokenize(text or '')
    if not tokens:
        return None
    return _parse_query(tokens)


def query_matching_ids(project, text: str,
                       variances: Dict = None) -> Set[str]:
    """The rows a query matches in their own right."""
    tree = parse_query(text)
    if tree is None:
        return {task.id for task in project.tasks}
    context = {'variances': variances or {},
               'numbers': project.display_ids(),
               'conflicts': None}
    predicate = _compile(tree, project, context)
    return {task.id for task in project.tasks if predicate(task)}


def describe(text: str) -> str:
    """The parse error for a query, or '' when it parses."""
    try:
        parse_query(text)
        return ''
    except QueryError as error:
        return str(error)


def error_position(text: str) -> Optional[int]:
    """Where a failing query stopped, for the window to underline."""
    try:
        parse_query(text)
        return None
    except QueryError as error:
        return error.position


# ----------------------------------------------------------------------
# Autocomplete - what may stand at the cursor
# ----------------------------------------------------------------------

def _field_before_open_list(tokens, opening_index: int):
    """The field named before 'in (' or 'not in (', if this bracket is one."""
    index = opening_index - 1
    if index < 0 or not _is_keyword(tokens[index], 'in'):
        return None
    index -= 1
    if index >= 0 and _is_keyword(tokens[index], 'not'):
        index -= 1
    return resolve_field(tokens[index].text) if index >= 0 else None


def _in_list_field(tokens):
    """
    The field an open 'in (' list belongs to, and the values it holds.

    A stack of the brackets still open decides: each '(' remembers the
    field before its 'in' keyword - None where a bracket opened for
    grouping instead. The answer is the innermost open list's field plus
    the values already read into it, so a suggestion can skip them.
    """
    stack = []
    for i, token in enumerate(tokens):
        if token.kind == 'paren' and token.text == '(':
            stack.append((_field_before_open_list(tokens, i), i))
        elif token.kind == 'paren' and token.text == ')' and stack:
            stack.pop()
    if not stack:
        return None, []
    field, opened = stack[-1]
    used = [t.text for t in tokens[opened + 1:]
            if t.kind in ('word', 'string', 'number')]
    return field, used


def _suggestion_tokens(text: str, cursor: int):
    """The tokens before the cursor, recovering what an open quote scanned."""
    before = (text or '')[:cursor]
    try:
        return _tokenize(before)
    except QueryError:
        # An unclosed quote mid-typing: keep the tokens that scanned.
        try:
            return _tokenize(before[:before.rfind('"')])
        except QueryError:
            return []


def _choice_value_suggestions(project, field, exclude=(), closer=False):
    """The plan's own values for a fixed-set field."""
    if field is None or COLUMN_KIND.get(field) != 'choice' or project is None:
        return []
    context = {'variances': {}, 'numbers': {}, 'conflicts': None}
    wanted = {str(v) for v in choice_values(project, field, context)}
    offered = sorted(wanted - {str(v) for v in exclude})
    return offered + ([')'] if closer else [])


def _operator_spellings_for(field):
    """The current operator spellings a field's kind accepts."""
    kind = COLUMN_KIND[field]
    return [spelling for spelling, test in OPERATORS
            if test in OPERATORS_BY_KIND[kind]
            and spelling not in LEGACY_OPERATOR_SPELLINGS]


def _word_suggestions(tokens, values_for):
    """Suggestions after a word or string token."""
    last = tokens[-1]
    field = resolve_field(last.text)
    if field is not None and last.kind == 'word':
        return _operator_spellings_for(field)

    prev = tokens[-2] if len(tokens) > 1 else None
    if prev is not None and prev.kind == 'word' and \
            resolve_field(prev.text) is not None:
        field = resolve_field(prev.text)
        kind = COLUMN_KIND[field]
        if kind == 'choice':
            offered = values_for(field)
            if offered:
                return offered
        return _operator_spellings_for(field)

    if _is_keyword(last, 'is'):
        return [IS_EMPTY_OPERATOR, IS_NOT_EMPTY_OPERATOR,
                'is null', 'is not null']
    if _is_keyword(last, 'not'):
        return (['not in', 'not between', 'not like']
                + sorted(FIELD_ALIASES))
    if _is_keyword(last, 'and', 'or'):
        return sorted(FIELD_ALIASES) + ['not', '(']

    # Mid-word on a field name: offer the fields it prefixes.
    fields = [name for name in sorted(FIELD_ALIASES)
              if name.startswith(last.text.lower())]
    return fields or ['and', 'or']


def _operator_value_suggestions(tokens, values_for):
    """The fixed values offerable immediately after an operator."""
    prev = tokens[-2] if len(tokens) > 1 else None
    if prev is not None and prev.kind == 'word':
        return values_for(resolve_field(prev.text))
    return []


def suggestions(text: str, cursor: int, project=None) -> List[str]:
    """
    What may be typed next at the cursor, for the dropdown under the box.

    Read off the tokens up to the cursor rather than a parse: a half-typed
    query does not parse, and the suggestions are exactly for that moment.
    The last complete token's role decides - after a field, its operators;
    after a comparison, AND and OR; after an operator on a fixed-set field,
    or inside its 'in (' list, the values the plan actually carries.
    """
    tokens = _suggestion_tokens(text, cursor)

    def _values_for(field, exclude=(), closer=False):
        """The plan's own values for a fixed-set field."""
        return _choice_value_suggestions(project, field, exclude, closer)

    last = tokens[-1] if tokens else None
    if last is None:
        return sorted(FIELD_ALIASES) + ['not', '(']

    # Inside an open 'in (' list the next word is one of the field's
    # values, whatever kind of token stands last.
    in_field, used = _in_list_field(tokens)
    if in_field is not None:
        offered = _values_for(in_field, exclude=used, closer=True)
        if last.kind in ('word', 'string', 'number'):
            # A value half-typed still offers the rest plus the closer.
            return offered
        return offered

    if last.kind in ('word', 'string'):
        return _word_suggestions(tokens, _values_for)

    if last.kind == 'number':
        return ['and', 'or']
    if last.kind == 'op':
        # An operator wants a value; a fixed-set field's are listable.
        return _operator_value_suggestions(tokens, _values_for)
    if last.kind == 'paren' and last.text == '(':
        return sorted(FIELD_ALIASES) + ['not']
    if last.kind == 'paren' and last.text == ')':
        return ['and', 'or']
    if last.kind == 'comma':
        # A comma after 'within' wants a second number or date; inside an
        # in-list the open bracket was answered above.
        return []
    return sorted(FIELD_ALIASES)
