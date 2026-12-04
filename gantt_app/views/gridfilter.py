"""
Filtering the task grid by what each column carries.

WHY THIS MODULE EXISTS:
======================
The search box finds rows by any text on them; this answers the narrower
question a project manager actually asks: "show me the tasks starting in
September", "only the milestones", "everything less than half done". Each
visible column takes a filter of its own kind - a date or number column a
range, a fixed-value column a checklist, a text column a substring - and a
row stays on screen only while every set filter passes it.

The ribbon's Filter button opens the dialog; Clear empties it again. While
a filter is in force the chart follows the grid, because the chart draws
the rows the tree is showing.

DEVELOPMENT NOTES:
------------------
The matching is pure and lives at the top of this module: column_value
reads what a cell means (a date stays a date, not its text), row passes or
not, and filtered_task_ids answers the id set the list keeps. None of it
touches a widget, so it is tested without a display. The dialog below only
collects the specs and hands them to the task list, which owns the tree.

A match keeps its ancestors on screen, as the search does: without them a
matching sub-task floats to the top level with no sign of what it belongs
to. Ancestors are shown as ordinary rows - MS Project's "related summary
rows" - and a column with no matches under a branch hides the branch.
"""

import tkinter as tk
from datetime import datetime
from typing import Dict, Optional, Set

import customtkinter as ctk

import fnmatch

from gantt_app.views import theme
from gantt_app.core.calendarregistry import PROJECT_DEFAULT_LABEL
from gantt_app.core.dependencysyntax import format_links
from gantt_app.core.models import TASK_TYPES
from gantt_app.core.workdaycalendar import as_date
from gantt_app.views.datepicker import DateEntry, DATE_FORMAT, parse_date
from gantt_app.views.modal import grab_when_visible
from gantt_app.views.scrollframe import ScrollFrame
from gantt_app.views.buttonstyle import secondary_button
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


TASK_NAME_COLUMN = 'Task Name'
TASK_CALENDAR_COLUMN = 'Task Calendar'
RETURN_SEQUENCE = '<Return>'
ESCAPE_SEQUENCE = '<Escape>'

#: The picker rows read like menu items; the same pair the menus use.
MENU_TEXT = theme.MENU_TEXT
MENU_HOVER = theme.MENU_HOVER

#: Which kind of filter each column takes: 'text' a substring box,
#: 'number' and 'date' a From/To pair, 'choice' a tick per value present.
#: Task Name is the tree column (#0) rather than a member of
#: GRID_DATA_COLUMNS, but a name filter is the one everybody reaches for.
COLUMN_KIND = {
    TASK_NAME_COLUMN: 'text', 'Label': 'text', 'Dependencies': 'text',
    'Alert': 'choice', 'Type': 'choice', 'Status': 'choice',
    'Milestone': 'choice', 'Summary': 'choice', 'Late': 'choice',
    'Deadline': 'date', TASK_CALENDAR_COLUMN: 'choice', 'Resources': 'text',
    'Duration': 'number', 'Progress': 'number', 'Outline': 'number',
    'Start Variance': 'number', 'Finish Variance': 'number',
    'Baseline Duration': 'number', 'Duration Variance': 'number',
    'Baseline Work': 'number', 'Work Variance': 'number',
    'Baseline Cost': 'number', 'Cost Variance': 'number',
    'Start': 'date', 'End': 'date',
    'Baseline Start': 'date', 'Baseline Finish': 'date',
}

#: How much text a text filter wants before it means anything. A typed
#: letter filters, the way SQL's LIKE '%x%' does - the minimum only
#: keeps an empty box from pretending to be a rule (issue #82).
TEXT_MIN = 1

#: What an unticked-or-ticked Alert choice says, for a column whose real
#: values are a warning sign and nothing.
ALERT_MARK = '⚠'
ALERT_NONE = '(none)'


def column_value(task, column: str, project, context: Dict = None):
    """The value a grid cell carries, in its own type."""
    context = context or {}
    simple = _simple_column_value(task, column)
    if simple is not _MISSING:
        return simple

    if column in ('Summary', 'Late'):
        return _flag_column_value(task, column, project, context)
    if column in ('Resources', 'Alert', TASK_CALENDAR_COLUMN, 'Dependencies',
                  'Outline', 'Duration'):
        return _project_column_value(task, column, project, context)
    return _baseline_column_value(task, column, context)


_MISSING = object()


def _simple_column_value(task, column: str):
    """The grid values read straight from the task, or _MISSING."""
    value = _identity_column_value(task, column)
    if value is not _MISSING:
        return value
    return _schedule_column_value(task, column)


def _identity_column_value(task, column: str):
    """The task's descriptive text and type columns, or _MISSING."""
    if column == TASK_NAME_COLUMN:
        return task.name or ''
    if column == 'Label':
        return getattr(task, 'label', '') or ''
    if column == 'Type':
        # A milestone is a flagged Task (issue #73): filtering by type
        # still finds them.
        return 'Milestone' if task.effective_milestone \
            else (task.task_type or '')
    if column == 'Status':
        return task.status or ''
    if column == 'Milestone':
        return 'Yes' if task.effective_milestone else 'No'
    return _MISSING


def _schedule_column_value(task, column: str):
    """The task's date, progress and deadline columns, or _MISSING."""
    values = {
        'Deadline': getattr(task, 'deadline', None),
        'Progress': task.progress,
        'Start': task.start_date,
        'End': task.end_date,
    }
    return values.get(column, _MISSING)


def _flag_column_value(task, column: str, project, context: Dict):
    """The Yes/No answer of a computed flag column."""
    if column == 'Summary':
        summaries = context.get('summaries')
        if summaries is None and project is not None:
            summaries = project.get_summary_task_ids()
            context['summaries'] = summaries
        return ('Yes' if task.is_container or task.id in (summaries or ())
                else 'No')

    late = context.get('late')
    if late is None and project is not None:
        late = project.late_task_ids()
        context['late'] = late
    return 'Yes' if task.id in (late or ()) else 'No'


def _project_column_value(task, column: str, project, context: Dict):
    """A grid value answered with the project's help."""
    if column == 'Resources':
        return _resources_column_value(task, project)
    if column == 'Alert':
        return _alert_column_value(task, project, context)
    if column == TASK_CALENDAR_COLUMN:
        return _task_calendar_column_value(task, project)
    if column == 'Dependencies':
        return _dependencies_column_value(task, project, context)
    if column == 'Outline':
        return project.outline_level(task.id) if project is not None else 1
    if task.is_container and project is not None:
        return project.working_duration(task)
    return task.duration_days


def _resources_column_value(task, project) -> str:
    """The resource names assigned to a row."""
    if project is None:
        return ''
    return ", ".join(project.task_resource_names(task))


def _alert_column_value(task, project, context: Dict) -> str:
    """The warning mark a scheduling-conflict row carries."""
    conflicts = context.get('conflicts')
    if conflicts is None and project is not None:
        conflicts = project.tasks_in_conflict()
        context['conflicts'] = conflicts
    return ALERT_MARK if task.id in (conflicts or ()) else ''


def _task_calendar_column_value(task, project) -> str:
    """The display name of the calendar a task follows."""
    named = project.calendars.get(getattr(task, 'calendar_id', None))
    return named.name if named is not None else PROJECT_DEFAULT_LABEL


def _dependencies_column_value(task, project, context: Dict) -> str:
    """The predecessor text a row carries, in display numbering."""
    numbers = context.get('numbers')
    if numbers is None and project is not None:
        numbers = project.display_ids()
    return format_links(task.dependencies, numbers or {})


def _baseline_column_value(task, column: str, context: Dict):
    """The baseline or variance value one baseline column carries."""
    variance = (context.get('variances') or {}).get(task.id)
    if variance is None:
        return None
    attributes = {
        'Baseline Start': 'baseline_start',
        'Baseline Finish': 'baseline_finish',
        'Start Variance': 'start_variance_days',
        'Finish Variance': 'finish_variance_days',
        'Baseline Duration': 'baseline_duration',
        'Duration Variance': 'duration_variance_days',
        'Baseline Work': 'baseline_work',
        'Work Variance': 'work_variance_hours',
        'Baseline Cost': 'baseline_cost',
        'Cost Variance': 'cost_variance',
    }
    attribute = attributes.get(column)
    return getattr(variance, attribute) if attribute is not None else None

def choice_values(project, column: str, context: Dict = None) -> list:
    """
    The distinct values a fixed-set column carries in this plan, sorted.

    What the checklist offers: Type and Status have a closed list, Task
    Calendar lists whichever calendars the plan names, Alert offers the
    warning sign and "(none)" for the rows that carry nothing.
    """
    values = {column_value(task, column, project, context)
              for task in project.tasks}
    if column == 'Alert':
        return sorted(ALERT_NONE if v == '' else v for v in values)
    if column == 'Type':
        # Type is a closed vocabulary, not just what the plan happens to
        # hold - a plan without a Phase still wants to filter for one,
        # which is why Milestone rides along: the flag a Task carries is
        # offered as the type it reads as (issues #73 and #77).
        values |= set(TASK_TYPES) | {'Milestone'}
    elif column in ('Summary', 'Late', 'Milestone'):
        values |= {'Yes', 'No'}
    return sorted(v for v in values if v not in (None, ''))


def filter_is_active(column: str, spec, project=None,
                     context: Dict = None) -> bool:
    """
    Whether a spec actually rules any row out.

    An empty text box, a range with no ends and a checklist with every
    value ticked all pass everything, so they count as no filter - the
    grid would otherwise be rebuilt for a spec that changes nothing.
    """
    if spec is None:
        return False
    kind = COLUMN_KIND.get(column)
    if kind == 'text':
        return len((spec.get('text') or '').strip()) >= TEXT_MIN
    if kind == 'number':
        return spec.get('min') is not None or spec.get('max') is not None
    if kind == 'date':
        return spec.get('from') is not None or spec.get('to') is not None
    if kind == 'choice':
        allowed = spec.get('allowed')
        if allowed is None or project is None:
            return allowed is not None
        present = set(choice_values(project, column, context))
        shown = {ALERT_NONE if v == '' else v for v in allowed}
        return shown != present
    return False


def row_matches(task, column: str, spec, project,
                context: Dict = None) -> bool:
    """
    Whether one row passes one column's filter.

    A spec that asks nothing passes everything - see filter_is_active - so
    a half-typed word does not empty the grid while it is being typed.
    """
    if not filter_is_active(column, spec, project, context):
        return True
    kind = COLUMN_KIND.get(column)
    value = column_value(task, column, project, context)

    return _row_kind_matches(kind, value, spec)


def _row_kind_matches(kind: str, value, spec) -> bool:
    """Whether one typed cell value passes its column's spec."""
    if kind == 'text':
        return spec['text'].strip().lower() in str(value or '').lower()
    if kind == 'number':
        return _within_optional_bounds(value, spec.get('min'), spec.get('max'))
    if kind == 'date':
        return _date_row_matches(value, spec)
    if kind == 'choice':
        return _choice_row_matches(value, spec)
    return True


def _date_row_matches(value, spec) -> bool:
    """Whether a date cell passes the optional from/to bounds."""
    if value is None:
        return False
    lower = spec.get('from')
    upper = spec.get('to')
    return _within_optional_bounds(
        as_date(value),
        as_date(lower) if lower is not None else None,
        as_date(upper) if upper is not None else None)


def _choice_row_matches(value, spec) -> bool:
    """Whether a fixed-set cell is among the ticked values."""
    shown = ALERT_NONE if value == '' else value
    return shown in {ALERT_NONE if v == '' else v
                     for v in spec.get('allowed', ())}


def _within_optional_bounds(value, lower, upper) -> bool:
    """Whether a value lies inside bounds that may be absent."""
    if value is None:
        return False
    if lower is not None and value < lower:
        return False
    if upper is not None and value > upper:
        return False
    return True


def filtered_task_ids(project, filters: Dict,
                      variances: Dict = None) -> Optional[Set[str]]:
    """
    Which rows a set of column filters leaves on screen.

    PARAMETERS:
    -----------
    project : Project
        The plan being filtered.
    filters : Dict
        Column name to spec; see COLUMN_KIND for the shapes.
    variances : Dict, optional
        The baseline compare's answers, for the baseline columns. None
        while no baseline is compared, which is also when those columns
        are off the grid.

    RETURNS:
    --------
    Optional[Set[str]]
        The ids to show - matches and their ancestors - or None when no
        filter is set, which the task list reads as "everything".

    DEVELOPMENT NOTES:
    ------------------
    Every set filter has to pass for a row to stay - the columns AND, the
    way MS Project's AutoFilter combines its column rules. A match keeps
    its ancestors so a found sub-task still shows the phase it sits in.
    """
    context = {
        'variances': variances or {},
        'numbers': project.display_ids(),
        'conflicts': None,  # asked lazily, and only by the Alert column
    }
    active = {column: spec for column, spec in (filters or {}).items()
              if filter_is_active(column, spec, project, context)}
    if not active:
        return None

    by_id = {task.id: task for task in project.tasks}
    visible: Set[str] = set()

    for task in project.tasks:
        if not all(row_matches(task, column, spec, project, context)
                   for column, spec in active.items()):
            continue
        visible.add(task.id)

        # Ancestors come along for context - a looped parent chain on a
        # damaged file is walked once rather than forever.
        seen = {task.id}
        parent_id = task.parent_task_id
        while parent_id and parent_id not in seen:
            seen.add(parent_id)
            visible.add(parent_id)
            parent = by_id.get(parent_id)
            if parent is None:
                break
            parent_id = parent.parent_task_id

    return visible


def matching_task_ids(project, filters: Dict,
                      variances: Dict = None) -> Set[str]:
    """The rows matching in their own right - what the count reports."""
    context = {'variances': variances or {}, 'numbers': project.display_ids(),
               'conflicts': None}
    active = {column: spec for column, spec in (filters or {}).items()
              if filter_is_active(column, spec, project, context)}
    if not active:
        return set()
    return {task.id for task in project.tasks
            if all(row_matches(task, column, spec, project, context)
                   for column, spec in active.items())}


# ------------------------------------------------------------------
# Named filter definitions
# ------------------------------------------------------------------
#
# A saved filter is a name, a show-in-menu flag and a list of rules; each
# rule is {join, field, test, value, value2?} with every value a string.
# Rows chain the way MS Project's Filter Definition reads them: an 'or'
# join starts a new group, so "A and B or C and D" means
# (A and B) or (C and D). The first row's join is ignored, as is MS's.

#: The tests each kind of field offers, by identifier. The labels the
#: dialog shows for them sit in TEST_LABELS.
TESTS_BY_KIND = {
    'text': ('equals', 'does_not_equal', 'contains', 'does_not_contain',
             'is_empty', 'is_not_empty'),
    'number': ('equals', 'does_not_equal', 'lt', 'lte', 'gt', 'gte',
               'within', 'not_within'),
    'date': ('equals', 'does_not_equal', 'lt', 'lte', 'gt', 'gte',
             'within', 'not_within', 'is_empty', 'is_not_empty'),
    'choice': ('equals', 'does_not_equal', 'is_one_of', 'not_one_of'),
}

TEST_LABELS = {
    'equals': "equals",
    'does_not_equal': "does not equal",
    'contains': "contains",
    'does_not_contain': "does not contain",
    'lt': "is less than",
    'lte': "is less than or equal to",
    'gt': "is greater than",
    'gte': "is greater than or equal to",
    'within': "is within",
    'not_within': "is not within",
    'is_one_of': "is one of",
    'not_one_of': "is not one of",
    'is_empty': "is empty",
    'is_not_empty': "is not empty",
}

#: The tests that ask no value at all - "Deadline is not empty" answers
#: whether a row carries one, which no comparison can say.
NO_VALUE_TESTS = ('is_empty', 'is_not_empty')

#: The tests that take two values; every other test takes one.
TWO_VALUE_TESTS = ('within', 'not_within')

#: The fields a definition may name, in the order the dialog lists them -
#: the tree column first, then the data columns in grid order.
FILTER_FIELDS = [TASK_NAME_COLUMN] + [
    c for c in COLUMN_KIND if c != TASK_NAME_COLUMN]


def _rule_value(rule: Dict, which: str = 'value') -> str:
    """The string a rule carries under a key; never None, never raises."""
    value = rule.get(which)
    return str(value).strip() if value is not None else ''


def rule_matches(task, rule: Dict, project,
                 context: Dict = None) -> bool:
    """
    Whether one row passes one rule of a named filter.

    A rule naming a field or a test this build does not know cannot match -
    a file can outlive the vocabulary it was written with, and the honest
    answer to an unreadable rule is no row, not an exception. The same for
    a value that will not parse as its field's kind, and for a cell that
    is empty where the rule wants a number or a date.
    """
    field = rule.get('field')
    kind = COLUMN_KIND.get(field)
    test = rule.get('test')
    if kind is None or test not in TESTS_BY_KIND.get(kind, ()):
        return False
    value = column_value(task, field, project, context)

    if test in NO_VALUE_TESTS:
        empty = value is None or str(value).strip() == ''
        return empty if test == 'is_empty' else not empty

    if kind == 'text':
        return _rule_text_matches(value, test, _rule_value(rule))
    if kind == 'choice':
        return _rule_choice_matches(value, test, rule)

    # Number and date share the shape: compare the cell's typed value
    # against the rule's parsed bound(s).
    if value is None:
        return False
    bounds = _rule_typed_bounds(value, kind, test, rule)
    if bounds is None:
        return False
    point, lower, upper = bounds
    return _rule_scalar_matches(point, test, lower, upper)


def _rule_text_matches(value, test: str, wanted: str) -> bool:
    """Whether a text cell passes a named-filter rule."""
    text = str(value or '')
    if test == 'contains':
        return wanted.lower() in text.lower()
    if test == 'does_not_contain':
        return wanted.lower() not in text.lower()
    # Equals and its negative take MS Project's wildcards: * any run of
    # characters, ? one character.
    matched = fnmatch.fnmatchcase(text.lower(), wanted.lower())
    return matched if test == 'equals' else not matched


def _rule_choice_matches(value, test: str, rule: Dict) -> bool:
    """Whether a fixed-set cell passes a named-filter rule."""
    shown = ALERT_NONE if value == '' else str(value or '')
    if test in ('is_one_of', 'not_one_of'):
        wanted = rule.get('value')
        if isinstance(wanted, str):
            wanted = [v.strip() for v in wanted.split(',')]
        inside = shown in (wanted or [])
        return inside if test == 'is_one_of' else not inside
    matched = shown == _rule_value(rule)
    return matched if test == 'equals' else not matched


def _rule_typed_bounds(value, kind: str, test: str, rule: Dict):
    """A cell and a rule's bounds as comparable numbers or dates."""
    if kind == 'number':
        try:
            point = float(value)
            lower = float(_rule_value(rule))
            upper = (float(_rule_value(rule, 'value2'))
                     if test in TWO_VALUE_TESTS else None)
        except (TypeError, ValueError):
            return None
        return point, lower, upper

    point = as_date(value)
    lower = parse_date(_rule_value(rule))
    upper = (parse_date(_rule_value(rule, 'value2'))
             if test in TWO_VALUE_TESTS else None)
    if lower is not None:
        lower = as_date(lower)
    if upper is not None:
        upper = as_date(upper)
    if lower is None or (test in TWO_VALUE_TESTS and upper is None):
        return None
    return point, lower, upper


def _rule_scalar_matches(point, test: str, lower, upper) -> bool:
    """Whether a typed point passes a comparison or range rule."""
    comparisons = {
        'equals': point == lower,
        'does_not_equal': point != lower,
        'lt': point < lower,
        'lte': point <= lower,
        'gt': point > lower,
        'gte': point >= lower,
    }
    if test in comparisons:
        return comparisons[test]
    inside = lower <= point <= upper
    return inside if test == 'within' else not inside


def definition_matching_ids(project, definition: Dict,
                            variances: Dict = None) -> Set[str]:
    """
    The rows a named filter matches in their own right.

    The definition carries either And/Or 'rules' or a 'query' - the
    Advanced tab's text, saved under a name. An empty rule list or an
    unparseable query matches nothing rather than everything: an
    unfinished filter hiding the whole grid is the kind of surprise that
    reads as a defect.
    """
    definition = definition or {}
    if definition.get('query'):
        from gantt_app.views import filterlang
        try:
            return filterlang.query_matching_ids(
                project, definition['query'], variances)
        except filterlang.QueryError as error:
            logger.warning("Saved filter query %r does not parse: %s; it "
                           "matches nothing",
                           definition['query'], error)
            return set()
    rules = definition.get('rules') or []
    if not rules:
        return set()
    context = {'variances': variances or {},
               'numbers': project.display_ids(),
               'conflicts': None}

    # 'or' opens a new group; every other join extends the current one.
    groups = [[]]
    for index, rule in enumerate(rules):
        if index > 0 and rule.get('join') == 'or':
            groups.append([rule])
        else:
            groups[-1].append(rule)

    return {task.id for task in project.tasks
            if any(all(rule_matches(task, rule, project, context)
                       for rule in group) for group in groups)}


def _with_ancestors(project, matches: Set[str]) -> Set[str]:
    """
    A match set plus the chain above each of its rows.

    A found sub-task shown without its phase floats to the top level with
    no sign of what it belongs to; the phase rows come along as context,
    as they do for the column filters and the search.
    """
    by_id = {task.id: task for task in project.tasks}
    visible = set(matches)
    for task_id in matches:
        seen = {task_id}
        parent_id = getattr(by_id.get(task_id), 'parent_task_id', None)
        while parent_id and parent_id not in seen:
            seen.add(parent_id)
            visible.add(parent_id)
            parent = by_id.get(parent_id)
            if parent is None:
                break
            parent_id = parent.parent_task_id
    return visible


def definition_visible_ids(project, definition: Dict,
                           variances: Dict = None) -> Optional[Set[str]]:
    """
    The rows a named filter leaves on screen: matches and their ancestors.

    None rather than a set while the definition carries no rules, so the
    caller reads it the way it reads the column filters' None: nothing is
    being filtered.
    """
    definition = definition or {}
    if not definition.get('rules') and not definition.get('query'):
        return None
    return _with_ancestors(
        project, definition_matching_ids(project, definition, variances))


def specs_to_rules(filters: Dict, project=None) -> list:
    """
    The per-column dialog's specs as definition rules, for Save As.

    A range with both ends becomes 'within', one end its one-sided test;
    a checklist becomes one 'equals' rule per allowed value, 'or'-joined -
    the definition's way of saying what the ticks said. A spec that asks
    nothing contributes no rule, and a definition built of no rules is a
    filter that was never saved.
    """
    rules = []
    for column, spec in (filters or {}).items():
        if spec is not None:
            rules.extend(_spec_to_rules(column, spec, project))
    # Every rule after the first joins with 'and' - the first row's join
    # is read but ignored, the way MS Project's is.
    for rule in rules:
        rule['join'] = 'and'
    return rules


def _spec_to_rules(column: str, spec, project) -> list:
    """One column filter spec as zero or more definition rules."""
    kind = COLUMN_KIND.get(column)
    if kind == 'text':
        text = (spec.get('text') or '').strip()
        return ([{'field': column, 'test': 'contains', 'value': text}]
                if len(text) >= TEXT_MIN else [])
    if kind == 'number':
        return _range_spec_rules(column, spec.get('min'), spec.get('max'), str)
    if kind == 'date':
        stamp = lambda d: d.strftime(DATE_FORMAT)
        return _range_spec_rules(column, spec.get('from'), spec.get('to'), stamp)
    if kind == 'choice':
        return _choice_spec_rules(column, spec, project)
    return []


def _range_spec_rules(column: str, lower, upper, stamp) -> list:
    """A numeric or date range spec as its definition rule."""
    if lower is not None and upper is not None:
        return [{'field': column, 'test': 'within',
                 'value': stamp(lower), 'value2': stamp(upper)}]
    if lower is not None:
        return [{'field': column, 'test': 'gte', 'value': stamp(lower)}]
    if upper is not None:
        return [{'field': column, 'test': 'lte', 'value': stamp(upper)}]
    return []


def _choice_spec_rules(column: str, spec, project) -> list:
    """A checklist spec as one set-membership rule, unless it selects all."""
    allowed = spec.get('allowed')
    if allowed is None:
        return []
    present = (set(choice_values(project, column))
               if project is not None else None)
    if present is not None and set(allowed) == present:
        return []
    return [{'field': column, 'test': 'is_one_of',
             'value': sorted(str(v) for v in allowed)}]


def field_name_for_query(column: str) -> str:
    """
    The way a column is written in a query.

    The shortest alias that resolves back to it, or the column's own name
    quoted when it holds a space - "Task Name" stays readable either way.
    """
    from gantt_app.views.filterlang import FIELD_ALIASES
    best = None
    for alias, target in FIELD_ALIASES.items():
        if target == column and (best is None or len(alias) < len(best)):
            best = alias
    if best is not None:
        return best
    return f'"{column}"' if ' ' in column else column


def specs_to_query(filters: Dict, project=None) -> str:
    """
    The Basic tab's specs as Advanced-tab text.

    The inverse of query_to_specs, used when the reader switches tabs:
    the form's rules are written out as the query that asks the same
    thing. A spec that asks nothing contributes nothing.
    """
    parts = []
    for column, spec in (filters or {}).items():
        if spec is None or not filter_is_active(column, spec, project):
            continue
        parts.append(_spec_query_part(column, spec))
    return ' and '.join(parts)


def _spec_query_part(column: str, spec) -> str:
    """One active column filter written in query language."""
    kind = COLUMN_KIND.get(column)
    name = field_name_for_query(column)
    if kind == 'text':
        return f'{name} ~ "{spec["text"].strip()}"'
    if kind == 'number':
        return _range_query_part(name, spec.get('min'), spec.get('max'), str)
    if kind == 'date':
        stamp = lambda d: d.strftime(DATE_FORMAT)
        return _range_query_part(name, spec.get('from'), spec.get('to'), stamp)

    allowed = sorted(str(v) for v in spec.get('allowed', ()))
    if len(allowed) == 1:
        return f'{name} = "{allowed[0]}"'
    return (f"{name} in ("
            + ", ".join(f'"{v}"' for v in allowed) + ")")


def _range_query_part(name: str, lower, upper, stamp) -> str:
    """A one- or two-ended range written in query language."""
    if lower is not None and upper is not None:
        return f'{name} within {stamp(lower)}, {stamp(upper)}'
    if lower is not None:
        return f'{name} >= {stamp(lower)}'
    return f'{name} <= {stamp(upper)}'


def _flat_and_conditions(tree):
    """A query tree as flat conditions, or None when it is not a flat AND."""
    if tree[0] in ('or', 'not'):
        return None
    if tree[0] != 'and':
        return [tree]

    conditions = tree[1]
    # A chain of ands nests left-deep: flatten it.
    while conditions and conditions[0][0] == 'and':
        conditions = conditions[0][1] + conditions[1:]
    if any(c[0] in ('and', 'or', 'not') for c in conditions):
        return None
    return conditions


def _present_choice_values(project) -> Dict:
    """Canonical fixed-set values by field, lower-case keyed."""
    present = {}
    if project is None:
        return present
    for field_name in FILTER_FIELDS:
        if COLUMN_KIND.get(field_name) == 'choice':
            present[field_name] = {
                str(v).lower(): v
                for v in choice_values(project, field_name)}
    return present


def _condition_to_spec(field: str, test: str, values, project, present):
    """One query condition as a Basic-tab spec, or None when inexpressible."""
    kind = COLUMN_KIND.get(field)
    if kind == 'text':
        return {'text': values[0]} if test == 'contains' else None
    if kind == 'number':
        return _number_condition_spec(test, values)
    if kind == 'date':
        return _date_condition_spec(test, values)
    if kind == 'choice':
        return _choice_condition_spec(field, test, values, project, present)
    return None


def _number_condition_spec(test: str, values):
    """A numeric condition as a min/max spec."""
    spec = {'min': None, 'max': None}
    if test == 'equals':
        return {'min': float(values[0]), 'max': float(values[0])}
    if test == 'within':
        return {'min': float(values[0]), 'max': float(values[1])}
    if test == 'gte':
        spec['min'] = float(values[0])
    elif test == 'lte':
        spec['max'] = float(values[0])
    else:
        return None
    return spec


def _date_condition_spec(test: str, values):
    """A date condition as a from/to spec."""
    days = [parse_date(v) for v in values]
    if any(d is None for d in days):
        return None
    spec = {'from': None, 'to': None}
    if test == 'equals':
        return {'from': days[0], 'to': days[0]}
    if test == 'within':
        return {'from': days[0], 'to': days[1]}
    if test == 'gte':
        spec['from'] = days[0]
    elif test == 'lte':
        spec['to'] = days[0]
    else:
        return None
    return spec


def _choice_condition_spec(field: str, test: str, values, project, present):
    """A fixed-set condition as a checklist spec."""
    canonical = [present.get(field, {}).get(
        str(v).strip().lower(), str(v).strip())
        for v in values]
    if test == 'equals':
        return {'allowed': {canonical[0]}}
    if test == 'in':
        return {'allowed': set(canonical)}
    if test in ('not_equals', 'not_in') and project is not None:
        # A whitelist only: "not X" is "everything but X".
        excluded = {canonical[0]} if test == 'not_equals' else set(canonical)
        return {'allowed': set(present.get(field, ())) - excluded}
    return None


def query_to_specs(text: str, project=None) -> Optional[Dict]:
    """
    The Basic-tab equivalent of a query, or None where there is none.

    Only a flat AND of conditions the columns can express converts -
    the same limit Jira's Basic mode has. Contains becomes the text box,
    a two-ended range or an equals becomes min and max, a one-ended range
    its single end, and equals/in on a fixed-set field becomes the
    checklist. Anything with or, not or a bracket answers None and stays
    on the Advanced tab.
    """
    from gantt_app.views import filterlang

    try:
        tree = filterlang.parse_query(text)
    except filterlang.QueryError:
        return None
    if tree is None:
        return {}
    conditions = _flat_and_conditions(tree)
    if conditions is None:
        return None

    specs = {}
    present = _present_choice_values(project)

    try:
        for field, test, values, _pos in conditions:
            if field in specs:
                return None  # two conditions on one column - can't show
            spec = _condition_to_spec(field, test, values, project, present)
            if spec is None:
                return None
            specs[field] = spec
    except (ValueError, IndexError):
        return None
    return specs


class GridFilterDialog(ctk.CTkToplevel):
    """
    The window the View tab's Filter button opens.

    PARAMETERS:
    -----------
    master : widget
        The application window.
    columns : list
        The grid's visible columns in display order, Task Name first.
    current : Dict
        The specs already in force, so reopening shows what is set rather
        than a fresh form.
    values : callable
        column name -> the distinct values to offer a choice column.
    on_apply : callable
        Given the spec dict when Apply is pressed.
    on_clear : callable
        Run by Clear All, which also empties every control.
    on_save_as : callable, optional
        Given the collected specs by Save As..., which stores them as a
        named filter - MS Project's AutoFilter Save. No button when absent.

    DEVELOPMENT NOTES:
    ------------------
    One section per visible column, control by kind: a box for text, a
    From/To pair for numbers and dates, a checklist for the columns with a
    fixed set. Nothing applies until Apply - a half-typed date or a
    checklist mid-way through being unticked should not rebuild the grid
    under the window the reader is still working in.
    """

    def __init__(self, master, columns, current, values, on_apply, on_clear,
                 on_save_as=None, project=None, variances=None,
                 query='', history=None):
        super().__init__(master)
        self.title("Filter Tasks")
        self.transient(master)
        self._on_apply = on_apply
        self._on_clear = on_clear
        self._on_save_as = on_save_as
        self._values = values
        self._project = project
        self._variances = variances
        self._history = list(history or [])
        #: The control each section feeds back into a spec, by column.
        self._controls = {}
        self._suggest_list = None
        self._press_serial = -1

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(12, 4))
        ctk.CTkLabel(
            head, text="Show only the rows where every set rule passes.",
            text_color=theme.MUTED_TEXT,
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w")

        # Basic is the per-column form; Advanced is the query box. The
        # tabview's command carries the state across on every switch.
        self.tabview = ctk.CTkTabview(self, command=self._tab_switched)
        self.tabview.pack(fill="both", expand=True, padx=12, pady=4)
        basic = self.tabview.add("Basic")
        advanced = self.tabview.add("Advanced")

        self._body = ScrollFrame(basic, height=420)
        self._body.pack(fill="both", expand=True)
        for column in columns:
            self._build_section(column, (current or {}).get(column))

        self._build_advanced(advanced, query)

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=12, pady=(4, 12))
        ctk.CTkButton(buttons, text="Apply", width=90,
                      command=self._apply).pack(side="right", padx=(6, 0))
        secondary_button(buttons, "Close", self.destroy,
                         width=70).pack(side="right")
        secondary_button(buttons, "Clear All", self._clear_all,
                         width=80).pack(side="left")
        if self._on_save_as is not None:
            secondary_button(buttons, "Save As...", self._save_as,
                             width=80).pack(side="left", padx=(6, 0))

        if query:
            # set() rather than _set_tab: the prefilled query is the
            # state, not something to re-render from the Basic specs.
            self.tabview.set("Advanced")

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        grab_when_visible(self)

    # ------------------------------------------------------------------
    # The Advanced tab
    # ------------------------------------------------------------------

    def _build_advanced(self, tab, query):
        """The query box, its verdict line, and the recent queries."""
        ctk.CTkLabel(
            tab,
            text='Write the filter: name ~ "art" and progress < 50, '
                 'type in (Task, Milestone), start >= 2026-09-01.',
            anchor="w", wraplength=520, justify="left",
            text_color=theme.MUTED_TEXT,
            font=ctk.CTkFont(size=12),
        ).pack(fill="x", pady=(6, 4))

        entry_row = ctk.CTkFrame(tab, fg_color="transparent")
        entry_row.pack(fill="x")
        self._query_entry = ctk.CTkEntry(
            entry_row, placeholder_text='status = "In Progress" ...')
        self._query_entry.pack(side="left", fill="x", expand=True)
        if query:
            self._query_entry.insert(0, query)
        if self._history:
            secondary_button(
                entry_row, "Recent", self._post_history,
                width=64).pack(side="left", padx=(6, 0))

        self._query_status = ctk.CTkLabel(tab, text="", anchor="w",
                                          font=ctk.CTkFont(size=12))
        self._query_status.pack(fill="x", pady=(4, 0))

        # The suggestion list is a child of the tab, laid over whatever
        # sits under the box - the way Jira's dropdown is. It used to be a
        # floating Toplevel, which lives outside the grab a modal dialog
        # holds: its rows lit up on hover and took no clicks (views/
        # modal.take_grab says why a grab is exclusive), and the window
        # manager chose where it opened, which is why it wandered to a
        # different corner of the screen each time. Inside the dialog it
        # takes clicks, keeps its place under the box when the window is
        # moved, and goes away with the dialog.
        self._suggest_list = tk.Listbox(
            tab, height=6, activestyle='dotbox', exportselection=0,
            font=ctk.CTkFont(size=13),
            bg=theme.now(theme.DROPDOWN_BG),
            fg=theme.now(theme.FIELD_TEXT),
            selectbackground=theme.now(theme.GRID_SELECT_BG),
            selectforeground=theme.now(theme.FIELD_TEXT),
            highlightthickness=1, relief='flat', borderwidth=0,
            highlightbackground=theme.now(theme.SASH_BG),
            highlightcolor=theme.now(theme.SASH_BG))
        self._suggest_list.bind('<ButtonPress-1>', self._list_pressed)
        self._suggest_list.bind('<ButtonRelease-1>',
                                lambda _e: self._take_suggestion())
        self._suggest_list.bind(RETURN_SEQUENCE,
                                lambda _e: self._take_suggestion() or 'break')
        self._suggest_list.bind(ESCAPE_SEQUENCE, self._suggest_escape)
        self._suggest_list.bind('<Up>', self._list_up, add='+')
        self._suggest_list.bind('<Key>', self._list_key, add='+')
        self._suggest_list.bind('<FocusOut>', self._suggest_focus_lost)

        self._query_entry.bind('<KeyRelease>', lambda _e:
                               self._query_changed())
        # The caret can move without a keystroke; the list answers for
        # where the click left it.
        self._query_entry.bind('<ButtonRelease-1>', lambda _e:
                               self.after_idle(self._offer_suggestions),
                               add='+')
        self._query_entry.bind('<FocusOut>', self._suggest_focus_lost)
        self.bind('<Button-1>', self._outside_suggestion_click, add='+')
        self._query_entry.bind(RETURN_SEQUENCE, lambda _e: self._apply())
        self._query_entry.bind(ESCAPE_SEQUENCE, lambda _e:
                               self._close_suggestions())
        self._query_entry.bind('<Down>', lambda _e: self._open_suggestions())
        self._query_changed()

    def _post_history(self):
        """The Recent button's menu: past queries, newest first."""
        menu = tk.Menu(self, tearoff=0)
        for query in self._history:
            menu.add_command(
                label=query,
                command=lambda q=query: (
                    self._query_entry.delete(0, 'end'),
                    self._query_entry.insert(0, q),
                    self._query_changed()))
        button = self._query_entry
        try:
            menu.post(button.winfo_rootx() + button.winfo_width(),
                      button.winfo_rooty() + button.winfo_height())
        except tk.TclError:
            pass

    def _set_tab(self, name: str):
        """
        Switch the tab the way a click does.

        CTkTabview.set() moves the tabs but not the command - only the
        segmented button's own callback runs it - so a programmatic switch
        calls the carry-over itself.
        """
        self.tabview.set(name)
        self._tab_switched()

    def _active_tab(self) -> str:
        """'advanced' while the query tab is the one on show."""
        return 'advanced' if self.tabview.get() == "Advanced" else 'basic'

    def _query_changed(self):
        """
        Re-read the box after each keystroke.

        The verdict line answers before Apply does: a parse error in red
        with where it stopped, or the match count in green - the reader
        sees what the query will do while writing it. The suggestion list
        is rebuilt on the same keystroke.
        """
        from gantt_app.views import filterlang

        text = self._query_entry.get()
        try:
            filterlang.parse_query(text)
        except filterlang.QueryError as error:
            self._query_status.configure(
                text=f"✗ {error} (position {error.position})",
                text_color=('#b00020', '#ff6b6b'))
            self._offer_suggestions()
            return
        try:
            matches = filterlang.query_matching_ids(
                self._project, text, self._variances) \
                if self._project is not None else set()
            note = ("everything" if filterlang.parse_query(text) is None
                    else f"{len(matches)} row(s) match")
            self._query_status.configure(
                text=f"✓ {note}",
                text_color=theme.POSITIVE_TEXT)
        except Exception as error:
            self._query_status.configure(
                text=f"✓ parses; matching failed: {error}",
                text_color=theme.MUTED_TEXT)
        self._offer_suggestions()

    # ------------------------------------------------------------------
    # Suggestions - the dropdown that knows what may come next
    # ------------------------------------------------------------------

    def _offer_suggestions(self):
        """Refresh the floating suggestion list for the cursor's spot."""
        if self._active_tab() != 'advanced':
            return
        from gantt_app.views import filterlang
        text = self._query_entry.get()
        cursor = min(self._query_entry.index('insert'), len(text))
        found = filterlang.suggestions(text, cursor, self._project)
        # A word half-typed narrows the list rather than hiding it.
        start = cursor
        while start > 0 and (text[start - 1].isalnum()
                             or text[start - 1] in '._-'):
            start -= 1
        prefix = text[start:cursor].lower()
        if prefix:
            found = [s for s in found if s.lower().startswith(prefix)]
        if not found:
            self._close_suggestions()
            return
        self._show_suggestions(found)

    def _show_suggestions(self, items):
        """Open or refill the list anchored under the entry."""
        self.update_idletasks()
        listing = self._suggest_list
        listing.delete(0, 'end')
        for item in items:
            listing.insert('end', item)
        listing.configure(height=min(8, len(items)))
        listing.selection_clear(0, 'end')
        listing.selection_set(0)
        listing.activate(0)
        listing.place(in_=self._query_entry, x=0,
                      y=self._query_entry.winfo_height() + 2,
                      relwidth=1.0)
        listing.lift()

    def _open_suggestions(self):
        """Down-arrow: offer the list and move the selection into it."""
        if not self._suggest_list.winfo_ismapped():
            self._offer_suggestions()
        if self._suggest_list.winfo_ismapped():
            self._suggest_list.focus_set()
            return 'break'

    def _list_pressed(self, event):
        """A press in the list takes the focus and the row under it."""
        self._press_serial = event.serial
        listing = self._suggest_list
        listing.focus_set()
        index = listing.nearest(event.y)
        if 0 <= index < listing.size():
            listing.selection_clear(0, 'end')
            listing.selection_set(index)
            listing.activate(index)

    def _list_up(self, _e):
        """Up past the first row climbs back into the box."""
        if self._suggest_list.index('active') <= 0:
            self._query_entry.focus_set()
            self._query_entry.icursor('end')
            return 'break'

    def _list_key(self, event):
        """Typing in the list carries on typing in the box."""
        if event.char and event.char.isprintable():
            self._query_entry.focus_set()
            self._query_entry.insert('insert', event.char)
            self._query_changed()
            return 'break'
        if event.keysym == 'BackSpace':
            pos = self._query_entry.index('insert')
            if pos > 0:
                self._query_entry.focus_set()
                self._query_entry.delete(pos - 1, pos)
                self._query_changed()
            return 'break'

    def _suggest_escape(self, _e):
        """Escape: the list goes and the box gets the focus back."""
        self._close_suggestions()
        self._query_entry.focus_set()
        return 'break'

    def _outside_suggestion_click(self, event):
        """
        A press outside the list puts the list away.

        On macOS a press meant for the list can be reported to the
        dialog instead - the same grab quirk take_grab exists for: the
        rows highlight on hover (motion is delivered by where the
        pointer is) but the press arrives with this window as its
        widget. Check the pointer's place on screen rather than the
        reported widget: a press that lands inside the list's frame
        picks that row wherever Tk chose to deliver it.
        """
        listing = self._suggest_list
        if listing is None or not listing.winfo_ismapped():
            return
        if event.widget is listing:
            return                      # the list's own bindings pick
        left = listing.winfo_rootx()
        top = listing.winfo_rooty()
        inside = (left <= event.x_root <= left + listing.winfo_width()
                  and top <= event.y_root <= top + listing.winfo_height())
        if not inside:
            self._close_suggestions()
            return
        if event.serial == self._press_serial:
            return                      # the list saw this press too
        self._press_serial = event.serial
        index = listing.nearest(event.y_root - top)
        if 0 <= index < listing.size():
            listing.selection_clear(0, 'end')
            listing.selection_set(index)
            listing.activate(index)
            self._take_suggestion()

    def _suggest_focus_lost(self, _e):
        # A click on the list moves the focus there to make the pick, so
        # wait for it to land before deciding it wandered off.
        self.after(120, self._close_unless_in_suggestions)

    def _close_unless_in_suggestions(self):
        # The list stays while the focus is in the box or on the list -
        # after a pick the box takes it back and the next suggestions
        # would otherwise be closed by this late answer.
        focus = self.focus_get()
        if focus is None:
            return
        if focus is self._suggest_list or str(focus).startswith(
                str(self._query_entry)):
            return
        self._close_suggestions()

    def _take_suggestion(self):
        """Write the picked suggestion over the word being typed."""
        listing = self._suggest_list
        sel = listing.curselection()
        if sel:
            picked = listing.get(sel[0])
        elif listing.size():
            active = listing.index('active')
            picked = listing.get(min(active, listing.size() - 1))
        else:
            self._close_suggestions()
            return
        text = self._query_entry.get()
        cursor = self._query_entry.index('insert')
        # CTkEntry draws its placeholder as real text in the widget while
        # get() reports "", so the caret can index past the text's end -
        # an empty box released on the list would read text[-1] and up.
        start = min(cursor, len(text))
        while start > 0 and (text[start - 1].isalnum()
                             or text[start - 1] in '._-'):
            start -= 1
        self._query_entry.delete(start, cursor)
        addition = picked + (' ' if not picked.startswith('(') else '')
        self._query_entry.insert(start, addition)
        self._query_entry.icursor(start + len(addition))
        self._close_suggestions()
        self._query_entry.focus_set()
        self._query_changed()

    def _close_suggestions(self):
        if self._suggest_list is not None:
            self._suggest_list.place_forget()

    def _tab_switched(self):
        """
        Carry the filter across the Basic/Advanced switch.

        Basic to Advanced renders the column rules as query text - the
        language teaches itself by showing the form's own answer. Advanced
        to Basic fills the form back only when the query is a flat AND of
        conditions the columns can express - anything with an or, a not or
        a bracket stays a query, as it does in Jira.
        """
        if self._active_tab() == 'advanced':
            text = specs_to_query(self.collect()['specs'], self._project)
            if text:
                self._query_entry.delete(0, 'end')
                self._query_entry.insert(0, text)
            self._query_changed()
        else:
            self._close_suggestions()
            specs = query_to_specs(self._query_entry.get(), self._project)
            if specs is not None:
                self._fill_sections(specs)

    def _fill_sections(self, specs: Dict):
        """Refill the Basic tab's controls from a spec dict."""
        for column, control in self._controls.items():
            self._fill_control(control, (specs or {}).get(column))

    def _fill_control(self, control, spec) -> None:
        """Refill one column's control set from its spec."""
        kind = control[0]
        if kind == 'text':
            control[1].delete(0, 'end')
            if spec:
                control[1].insert(0, spec.get('text', ''))
        elif kind == 'number':
            self._fill_range_entries(control, spec, 'min', 'max')
        elif kind == 'date':
            self._fill_range_entries(control, spec, 'from', 'to', dates=True)
        elif kind == 'choice':
            allowed = set(spec['allowed']) if spec else None
            for value, var in control[1]:
                var.set(allowed is None or value in allowed)

    @staticmethod
    def _fill_range_entries(control, spec, lower_key, upper_key,
                            dates: bool = False) -> None:
        """Refill a pair of range controls from its spec."""
        lower, upper = control[1], control[2]
        lower.delete(0, 'end')
        upper.delete(0, 'end')
        if not spec:
            return
        if spec.get(lower_key) is not None:
            if dates:
                lower.set_date(spec[lower_key])
            else:
                lower.insert(0, str(spec[lower_key]))
        if spec.get(upper_key) is not None:
            if dates:
                upper.set_date(spec[upper_key])
            else:
                upper.insert(0, str(spec[upper_key]))

    def _build_section(self, column: str, spec):
        """One column's controls: a caption, then the kind's widgets."""
        kind = COLUMN_KIND.get(column)
        section = ctk.CTkFrame(self._body.content, fg_color="transparent")
        section.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            section, text=column, anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(anchor="w")

        if kind == 'text':
            self._build_text_control(column, section, spec)
        elif kind == 'number':
            self._build_number_control(column, section, spec)
        elif kind == 'date':
            self._build_date_control(column, section, spec)
        elif kind == 'choice':
            self._build_choice_control(column, section, spec)

    def _build_text_control(self, column, section, spec) -> None:
        """Build a contains-text filter control."""
        entry = ctk.CTkEntry(section, placeholder_text="contains...",
                             width=280)
        entry.pack(anchor="w", pady=2)
        if spec:
            entry.insert(0, spec.get('text', ''))
        entry.bind(RETURN_SEQUENCE, lambda _e: self._apply())
        self._controls[column] = ('text', entry)

    def _build_number_control(self, column, section, spec) -> None:
        """Build a numeric from/to filter control."""
        row = ctk.CTkFrame(section, fg_color="transparent")
        row.pack(anchor="w", pady=2)
        lower = ctk.CTkEntry(row, placeholder_text="from", width=110)
        lower.pack(side="left")
        ctk.CTkLabel(row, text=" to ").pack(side="left")
        upper = ctk.CTkEntry(row, placeholder_text="to", width=110)
        upper.pack(side="left")
        if spec:
            if spec.get('min') is not None:
                lower.insert(0, str(spec['min']))
            if spec.get('max') is not None:
                upper.insert(0, str(spec['max']))
        for entry in (lower, upper):
            entry.bind(RETURN_SEQUENCE, lambda _e: self._apply())
        self._controls[column] = ('number', lower, upper)

    def _build_date_control(self, column, section, spec) -> None:
        """Build a date from/to filter control."""
        row = ctk.CTkFrame(section, fg_color="transparent")
        row.pack(anchor="w", pady=2)
        lower = DateEntry(row)
        lower.pack(side="left")
        ctk.CTkLabel(row, text=" to ").pack(side="left")
        upper = DateEntry(row)
        upper.pack(side="left")
        if spec:
            if spec.get('from') is not None:
                lower.set_date(spec['from'])
            if spec.get('to') is not None:
                upper.set_date(spec['to'])
        self._controls[column] = ('date', lower, upper)

    def _build_choice_control(self, column, section, spec) -> None:
        """Build the checklist for a fixed-set column."""
        present = self._values(column)
        allowed = (set(spec['allowed']) if spec
                   and spec.get('allowed') is not None else set(present))
        ticks = []
        for value in present:
            var = ctk.BooleanVar(value=value in allowed)
            ctk.CTkCheckBox(
                section, text=str(value), variable=var,
                checkbox_width=18, checkbox_height=18,
                font=ctk.CTkFont(size=12),
            ).pack(anchor="w", padx=8)
            ticks.append((value, var))
        self._controls[column] = ('choice', ticks)

    @staticmethod
    def _number(entry) -> Optional[float]:
        """What a number box holds; an unparseable one asks nothing."""
        try:
            return float(entry.get().strip())
        except (ValueError, AttributeError):
            return None

    @staticmethod
    def _day(entry) -> Optional[datetime]:
        """What a date box holds; an unparseable one asks nothing."""
        try:
            return entry.get_date()
        except Exception:
            return None

    def collect(self) -> Dict:
        """
        What the window currently asks, as one payload.

        'specs' holds the Basic tab's per-column rules; 'query' holds the
        Advanced tab's text; 'mode' says which tab is live. Read back
        rather than remembered: what is in the boxes is the truth, and an
        Apply after edits asks for exactly what is on screen.
        """
        specs = {}
        for column, control in self._controls.items():
            kind = control[0]
            if kind == 'text':
                specs[column] = {'text': control[1].get()}
            elif kind == 'number':
                specs[column] = {'min': self._number(control[1]),
                                 'max': self._number(control[2])}
            elif kind == 'date':
                specs[column] = {'from': self._day(control[1]),
                                 'to': self._day(control[2])}
            elif kind == 'choice':
                specs[column] = {'allowed': {v for v, var in control[1]
                                             if var.get()}}
        return {'mode': self._active_tab(), 'specs': specs,
                'query': self._query_entry.get()}

    def _apply(self):
        """Hand the live tab's contents to whoever opened the dialog."""
        if self._on_apply is not None:
            self._on_apply(self.collect())

    def _save_as(self):
        """Hand the live tab to whoever names and keeps filters."""
        if self._on_save_as is not None:
            self._on_save_as(self.collect())

    def _clear_all(self):
        """Empty every control, then apply - which puts every row back."""
        self._fill_sections({})
        self._query_entry.delete(0, 'end')
        self._query_changed()
        if self._on_clear is not None:
            self._on_clear()

    def destroy(self):
        """Let go cleanly - the filters themselves live in the task list."""
        self._close_suggestions()
        try:
            super().destroy()
        except tk.TclError:
            pass


class FilterDefinitionDialog(ctk.CTkToplevel):
    """
    The builder behind New... and Edit... in the filter manager.

    PARAMETERS:
    -----------
    master : widget
        The application window.
    values_for : callable
        field name -> the values a fixed-set field carries, for the
        dropdown a choice rule gets.
    definition : Dict, optional
        The filter being edited; None builds an empty one.
    on_save : callable
        Given the collected definition when Save succeeds.

    DEVELOPMENT NOTES:
    ------------------
    The row grid is MS Project's Filter Definition: And/Or, Field Name,
    Test, Value(s). Each row's test list and value widget follow the field
    it names - a date field gets calendar boxes, a fixed-set field a box
    that offers the plan's own values, and a two-value test ('is within')
    shows a second box rather than asking for two values in one. A row can
    be dropped with its own button; Add Row appends, which is what Insert
    Row is for in practice.
    """

    def __init__(self, master, values_for, definition=None, on_save=None):
        super().__init__(master)
        self.title("Filter Definition")
        self.transient(master)
        self._values_for = values_for
        self._on_save = on_save
        #: The live rows, in order: dicts of the widgets each row reads.
        self._rows = []

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(12, 4))
        ctk.CTkLabel(head, text="Name:", anchor="w").pack(side="left")
        self._name = ctk.CTkEntry(head, width=280)
        self._name.pack(side="left", padx=(6, 12))
        self._show_in_menu = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(head, text="Show in menu",
                        variable=self._show_in_menu,
                        checkbox_width=18, checkbox_height=18,
                        font=ctk.CTkFont(size=12)).pack(side="left")

        self._body = ScrollFrame(self, height=300)
        self._body.pack(fill="both", expand=True, padx=12, pady=4)

        # The column headers sit above the rows, as the dialog's grid does.
        grid_head = ctk.CTkFrame(self._body.content, fg_color="transparent")
        grid_head.pack(fill="x")
        for text, width in (("", 64), ("Field Name", 170),
                            ("Test", 190), ("Value(s)", 300), ("", 30)):
            ctk.CTkLabel(grid_head, text=text, anchor="w", width=width,
                         font=ctk.CTkFont(size=11, weight="bold"),
                         text_color=theme.MUTED_TEXT,
                         ).pack(side="left", padx=2)

        self._rows_frame = ctk.CTkFrame(self._body.content,
                                        fg_color="transparent")
        self._rows_frame.pack(fill="x")

        secondary_button(self._body.content, "Add Row", self._add_row,
                         width=80).pack(anchor="w", pady=(6, 0))

        self._warning = ctk.CTkLabel(self, text="", anchor="w",
                                   text_color=('#b00020', '#ff6b6b'),
                                   font=ctk.CTkFont(size=12))
        self._warning.pack(fill="x", padx=12)

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=12, pady=(4, 12))
        ctk.CTkButton(buttons, text="Save", width=90,
                      command=self._save).pack(side="right", padx=(6, 0))
        secondary_button(buttons, "Cancel", self.destroy,
                         width=70).pack(side="right")

        for rule in ((definition or {}).get('rules') or []):
            self._add_row(rule)
        if not self._rows:
            self._add_row()
        if definition:
            self._name.insert(0, definition.get('name', ''))
            self._show_in_menu.set(bool(definition.get('show_in_menu', True)))

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._fit_width()
        grab_when_visible(self)

    def _fit_width(self):
        """
        Open - and regrow - wide enough for the widest row.

        A date field with an 'is within' test draws a calendar box on each
        side of its 'and'; a window sized for an ordinary row leaves the
        second box and the row's delete button past the edge, inside a
        canvas that clips what it cannot show rather than saying so. The
        window takes the width the rows ask for once they are built and
        again whenever a row is rebuilt wider. It only ever grows -
        shrinking under the reader's hands would move what they are
        looking at.
        """
        self.update_idletasks()
        try:
            needed = max((row['frame'].winfo_reqwidth()
                          for row in self._rows), default=0)
        except tk.TclError:
            return
        #: Room for the body's padding and for the scrollbar the canvas
        #: adds when the rows grow tall enough to need one.
        needed += 48
        if needed > self.winfo_width():
            self.geometry(
                f"{needed}x{max(self.winfo_reqheight(), 300)}")

    # ------------------------------------------------------------------
    # Rows
    # ------------------------------------------------------------------

    def _add_row(self, rule: Dict = None):
        """One more row of the grid, filled from a rule when editing."""
        rule = rule or {}
        frame = ctk.CTkFrame(self._rows_frame, fg_color="transparent")
        frame.pack(fill="x", pady=1)

        join_var = ctk.StringVar(
            value="And" if rule.get('join', 'and') == 'and' else "Or")
        # Every row shows the And/Or box, the first included - its value is
        # ignored at match time, the way MS Project ignores it, and leaving
        # it there keeps the grid's columns lined up.
        ctk.CTkOptionMenu(frame, variable=join_var,
                          values=["And", "Or"], width=64).pack(
            side="left", padx=2)

        field_var = ctk.StringVar(value=rule.get('field') or FILTER_FIELDS[0])
        ctk.CTkOptionMenu(frame, variable=field_var, values=FILTER_FIELDS,
                          width=170).pack(side="left", padx=2)

        row = {'frame': frame, 'join_var': join_var, 'field_var': field_var,
               'test_var': ctk.StringVar(), 'rule': rule}
        self._rows.append(row)
        field_var.trace_add('write', lambda *_a, r=row: self._rebuild(r))
        self._rebuild(row)

    def _rebuild(self, row: Dict):
        """Redraw a row's test list and value boxes for its field."""
        for key in ('test_menu', 'value', 'value2', 'and_label', 'delete'):
            widget = row.pop(key, None)
            if widget is not None:
                widget.destroy()

        kind = COLUMN_KIND.get(row['field_var'].get()) or 'text'
        rule = row.get('rule') or {}
        labels = [TEST_LABELS[t] for t in TESTS_BY_KIND[kind]]
        by_label = {TEST_LABELS[t]: t for t in TESTS_BY_KIND[kind]}
        saved = rule.get('test')
        start = (TEST_LABELS.get(saved)
                 if saved in TESTS_BY_KIND[kind] else labels[0])
        row['test_var'].set(start)
        menu = ctk.CTkOptionMenu(row['frame'], variable=row['test_var'],
                                 values=labels, width=190,
                                 command=lambda _v, r=row:
                                 self._rebuild_value(r))
        menu.pack(side="left", padx=2)
        row['test_menu'] = menu
        row['by_label'] = by_label

        delete = secondary_button(row['frame'], "✕",
                                  lambda r=row: self._drop_row(r), width=30)
        delete.pack(side="right", padx=2)
        row['delete'] = delete
        self._rebuild_value(row)

    def _rebuild_value(self, row: Dict):
        """Redraw a row's value box(es) for its field and test."""
        self._destroy_value_widgets(row)
        kind = COLUMN_KIND.get(row['field_var'].get()) or 'text'
        test = row['by_label'].get(row['test_var'].get(), 'equals')
        saved, saved2 = self._saved_rule_values(row.get('rule') or {})

        if test in NO_VALUE_TESTS:
            # "is empty" asks nothing after the test itself - no box to
            # type into, so _collect reads the row by test alone.
            row['rule'] = None
            self._fit_width()
            return

        holder = row['frame']
        value = self._value_widget(holder, kind, row, saved)
        value.pack(side="left", padx=2)
        row['value'] = value

        if test in TWO_VALUE_TESTS:
            self._build_second_value(row, holder, kind, saved2)
        # The row's own copy of the rule is spent once the boxes hold it.
        row['rule'] = None
        self._fit_width()

    @staticmethod
    def _destroy_value_widgets(row: Dict) -> None:
        """Remove the value widgets a rule row is about to replace."""
        for key in ('value', 'value2', 'and_label'):
            widget = row.pop(key, None)
            if widget is not None:
                widget.destroy()

    @staticmethod
    def _saved_rule_values(rule: Dict):
        """The first and second saved values as entry text."""
        saved = str(rule.get('value', '')) if rule.get('value') is not None else ''
        if isinstance(rule.get('value'), list):
            saved = ", ".join(str(v) for v in rule['value'])
        saved2 = str(rule.get('value2', '')) if rule.get('value2') is not None else ''
        return saved, saved2

    def _value_widget(self, holder, kind: str, row: Dict, saved: str):
        """Build the first value widget for a row's field type."""
        if kind == 'date':
            value = DateEntry(holder)
            if saved:
                value.insert(0, saved)
        elif kind == 'choice':
            value = ctk.CTkComboBox(
                holder, values=[str(v) for v in
                                self._values_for(row['field_var'].get())],
                width=300)
            if saved:
                value.set(saved)
        else:
            value = ctk.CTkEntry(holder, width=300)
            if saved:
                value.insert(0, saved)
        return value

    def _build_second_value(self, row: Dict, holder, kind: str,
                            saved2: str) -> None:
        """Build the second value widget of a range test."""
        and_label = ctk.CTkLabel(holder, text="and", width=24)
        and_label.pack(side="left", padx=2)
        if kind == 'date':
            value2 = DateEntry(holder)
        else:
            value2 = ctk.CTkEntry(holder, width=120)
        if saved2:
            value2.insert(0, saved2)
        value2.pack(side="left", padx=2)
        row['and_label'] = and_label
        row['value2'] = value2

    def _drop_row(self, row: Dict):
        """Take a row out of the grid; the last row empties instead."""
        if len(self._rows) == 1:
            row['rule'] = None
            self._rebuild(row)
            return
        self._rows.remove(row)
        row['frame'].destroy()

    # ------------------------------------------------------------------
    # Collecting and saving
    # ------------------------------------------------------------------

    def _collect(self) -> Dict:
        """The definition the rows currently describe."""
        rules = []
        for index, row in enumerate(self._rows):
            test = row['by_label'].get(row['test_var'].get(), 'equals')
            field = row['field_var'].get()
            rule = {'join': ('and' if index == 0 else
                             row['join_var'].get().lower()),
                    'field': field, 'test': test}
            if test in NO_VALUE_TESTS:
                rules.append(rule)
                continue
            value = row['value'].get()
            if (COLUMN_KIND.get(field) == 'choice'
                    and test in ('is_one_of', 'not_one_of')):
                rule['value'] = [v.strip() for v in value.split(',')
                                 if v.strip()]
            else:
                rule['value'] = value
            if test in TWO_VALUE_TESTS and row.get('value2') is not None:
                rule['value2'] = row['value2'].get()
            rules.append(rule)
        return {'name': self._name.get().strip(),
                'show_in_menu': bool(self._show_in_menu.get()),
                'rules': rules}

    def _save(self):
        """Check the definition is usable, then hand it back."""
        definition = self._collect()
        if not definition['name']:
            self._warning.configure(text="Give the filter a name.")
            return
        rules = [r for r in definition['rules']
                 if r.get('test') in NO_VALUE_TESTS
                 or r.get('value') not in (None, '', [])
                 or r.get('value2') not in (None, '')]
        if not rules:
            self._warning.configure(
                text="A filter needs at least one rule with a value.")
            return
        definition['rules'] = rules
        if self._on_save is not None:
            # A truthy answer is a reason the save was refused - a name
            # the plan already uses, say - shown in place so the writer
            # can fix it rather than lose the rows they built.
            error = self._on_save(definition)
            if error:
                self._warning.configure(text=str(error))
                return
        self.destroy()

    def destroy(self):
        try:
            super().destroy()
        except tk.TclError:
            pass


class MoreFiltersDialog(ctk.CTkToplevel):
    """
    The filter list, as MS Project's More Filters dialog draws it.

    PARAMETERS:
    -----------
    master : widget
        The application window.
    entries : list
        (key, label, kind) triples - 'standard' or 'custom' - in the order
        they are listed. Custom entries can be edited, copied and deleted;
        standard ones can be copied but not changed, the way the built-in
        set is fixed.
    callbacks : Dict
        'apply', 'highlight', 'new', 'edit', 'copy', 'delete' - each
        called with the selected entry's key where that makes sense; the
        dialog itself only lists and asks. A callback that returns a key
        selects that entry once the listing refreshes, which is how a
        copy lands already chosen.
    selected : str, optional
        The entry to mark when the dialog opens - the filter currently
        highlighting rows, where there is one.
    entries_for : callable, optional
        Asked for a fresh entry list whenever a callback changes the set
        - New saving, Copy cloning, Delete removing - so the listing the
        reader sees is the set the plan actually holds (issue #79).

    DEVELOPMENT NOTES:
    ------------------
    Apply and Highlight are the two uses one definition has: hide the rows
    it fails, or paint the rows it passes. The dialog stays open after
    either so a filter can be tried and swapped without reopening.
    """

    def __init__(self, master, entries, callbacks, selected=None,
                 entries_for=None):
        super().__init__(master)
        self.title("More Filters")
        self.geometry("620x430")
        self.minsize(480, 320)
        self.transient(master)
        self._callbacks = callbacks or {}
        self._entries_for = entries_for
        self._entries = list(entries or ())
        self._selected = None
        self._rows = {}
        self._listing = None

        ctk.CTkLabel(self, text="Filters", anchor="w",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     ).pack(anchor="w", padx=12, pady=(12, 2))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=4)

        self._listing = ScrollFrame(body, height=300, width=380)
        self._listing.pack(side="left", fill="both", expand=True)
        self._rebuild_list()

        side = ctk.CTkFrame(body, fg_color="transparent")
        side.pack(side="left", padx=(10, 0))
        for text, action in (("Apply", 'apply'), ("Highlight", 'highlight'),
                             ("New...", 'new'), ("Edit...", 'edit'),
                             ("Copy", 'copy'), ("Delete", 'delete')):
            secondary_button(side, text,
                             lambda a=action: self._run(a),
                             width=90).pack(pady=2)
        secondary_button(self, "Close", self.destroy,
                         width=90).pack(pady=(4, 12))

        if selected is not None and selected in self._rows:
            self._select(selected)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        grab_when_visible(self)

    def _rebuild_list(self):
        """Draw the current entries, built-ins over customs, by section."""
        for child in self._listing.content.winfo_children():
            child.destroy()
        self._rows = {}

        sections = [
            ("Built-in", [e for e in self._entries
                          if e[2] == 'standard']),
            ("Custom", [e for e in self._entries if e[2] != 'standard']),
        ]
        for heading, entries in sections:
            if not entries:
                continue
            ctk.CTkLabel(
                self._listing.content, text=heading, anchor="w",
                text_color=theme.MUTED_TEXT,
                font=ctk.CTkFont(size=11, weight="bold"),
            ).pack(fill="x", pady=(6, 1))
            for key, label, kind in entries:
                # Built-ins are marked, not just grouped: a reader who
                # scrolls past the heading still knows which set each row
                # belongs to (issue #79).
                text = f"{label} (Built-in)" if kind == 'standard' \
                    else label
                row = ctk.CTkButton(
                    self._listing.content, text=text, anchor="w",
                    fg_color="transparent", text_color=MENU_TEXT,
                    hover_color=MENU_HOVER,
                    command=lambda k=key: self._select(k))
                row.pack(fill="x", pady=1)
                self._rows[key] = (row, kind)

    def reload_entries(self):
        """
        Re-ask for the entry list and redraw, keeping the selection.

        A save, copy or delete changes the set while this dialog stays
        open; without the reload the row keeps standing for a filter that
        no longer exists, or a copy is saved but never shown - the exact
        "nothing happens" this window used to give.
        """
        if self._entries_for is not None:
            self._entries = list(self._entries_for())
        selected = self._selected
        self._rebuild_list()
        self._selected = None
        if selected in self._rows:
            self._select(selected)
        else:
            self._select(None)

    def _select(self, key):
        """Mark a row as the one the side buttons act on."""
        self._selected = key
        for k, (row, _kind) in self._rows.items():
            row.configure(fg_color=('#cfe2f3', '#1f4e79') if k == key
                          else "transparent")

    def _run(self, action: str):
        """The button presses, handed to whoever opened the dialog."""
        callback = self._callbacks.get(action)
        if callback is None:
            return
        if action in ('new',):
            callback()
            self.reload_entries()
            return
        if self._selected is None:
            return
        kind = self._rows.get(self._selected, (None, None))[1]
        if kind != 'custom' and action in ('edit', 'delete'):
            # The built-in set is fixed; only copying one is allowed, its
            # rules becoming the start of a saved custom filter.
            return
        chosen = callback(self._selected)
        if action in ('delete',):
            self._selected = None
        self.reload_entries()
        if isinstance(chosen, str) and chosen in self._rows:
            self._select(chosen)

    def destroy(self):
        try:
            super().destroy()
        except tk.TclError:
            pass


# ------------------------------------------------------------------
# The AutoFilter - a checklist on every column heading
# ------------------------------------------------------------------
#
# MS Project's "Display AutoFilter" switch, and the dropdown each column
# shows while it is on (issue #81). A heading's dropdown asks two things
# of the one column: which way to sort it, and which of the values the
# cells carry to keep. The checklist below answers the second half;
# sorting is the list's own business, reached through the same popup.

#: What the checklist calls a cell that carries nothing - Excel's
#: "(Blanks)".
AUTOFILTER_BLANK = '(Blanks)'


def autofilter_text(task, column: str, project,
                  context: Dict = None) -> str:
    """
    The text a cell shows, as the checklist lists it.

    The checklist's unit is what is on screen, so dates are stamped the
    way the grid stamps them, progress keeps its % and an empty cell is
    named "(Blanks)" - the entry a tick takes away.
    """
    value = column_value(task, column, project, context)
    if value is None or value == '':
        return AUTOFILTER_BLANK
    if isinstance(value, datetime):
        return as_date(value).strftime(DATE_FORMAT)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if column == 'Progress':
        return f'{value}%'
    return str(value)


def autofilter_values(project, column: str, context: Dict = None) -> list:
    """
    The distinct cell texts a column carries, in checklist order.

    Numbers and dates line up as themselves, text folds its case, and
    "(Blanks)" sits at the end - the way the checklist reads naturally.
    """
    texts = {autofilter_text(task, column, project, context)
             for task in project.tasks}
    return sorted(texts, key=_checklist_key)


def _checklist_key(text: str):
    """
    The ordering a checklist's entries sort by.

    A date sorts by its day and a number - "10" or "10%" - by its size,
    so the list reads the way the column does rather than by spelling.
    """
    if text == AUTOFILTER_BLANK:
        return (2, 0.0, '')
    day = parse_date(text)
    if day is not None:
        return (0, float(as_date(day).toordinal()), '')
    try:
        return (0, float(str(text).rstrip('%')), '')
    except (TypeError, ValueError):
        return (1, 0.0, str(text).casefold())


def autofilter_matching_ids(project, allowed: Dict,
                            context: Dict = None) -> Set[str]:
    """
    The rows whose every cell is in its column's ticked set.

    A column with nothing ticked - an empty set - passes no row, which is
    the answer "untick everything" deserves. A column not in the map is
    not being asked.
    """
    active = {column: values for column, values in (allowed or {}).items()
              if values is not None}
    if not active:
        return set()
    return {task.id for task in project.tasks
            if all(autofilter_text(task, column, project, context) in values
                   for column, values in active.items())}


def autofilter_visible_ids(project, allowed: Dict,
                           context: Dict = None) -> Optional[Set[str]]:
    """
    The rows the autofilter leaves on screen: matches and their ancestors.

    None while no column has a checklist in force, the same way
    filtered_task_ids answers "everything" - a match keeps the chain of
    summaries above it, as the column filters and the search keep them.
    """
    if not any(values is not None for values in (allowed or {}).values()):
        return None
    return _with_ancestors(
        project, autofilter_matching_ids(project, allowed, context))


class AutoFilterPopup(ctk.CTkToplevel):
    """
    The dropdown a column heading shows while AutoFilter is on.

    PARAMETERS:
    -----------
    master : widget
        The widget the popup floats over - the task grid.
    column : str
        The column being asked.
    values : list
        The distinct cell texts on offer, from autofilter_values.
    allowed : set, optional
        The ticks currently in force for this column; None when it is
        not filtered, which opens the list with everything ticked.
    direction : str, optional
        'asc' or 'desc' when this column is the current sort key, so the
        matching row can mark itself; None when it is not.
    on_sort : callable
        Given 'asc' or 'desc' by the two sort rows; the popup closes.
    on_apply : callable
        Given the ticked set by Apply, or None by "Clear Filter" - None
        meaning this column asks nothing. The popup closes either way.
    on_close : callable, optional
        Run however the popup goes away, so the list can drop its
        reference.

    DEVELOPMENT NOTES:
    ------------------
    The window is borderless and dismisses itself on a click outside or
    Escape, as the menu popups do - Excel's autofilter closes the same
    way. Applying is deliberate, not live: ticks can be set and unset
    while the list stays open, then Apply asks once. "(Select All)"
    ticks or clears the lot in one press.
    """

    def __init__(self, master, column, values, allowed=None,
                 direction=None, on_sort=None, on_apply=None,
                 on_close=None):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes('-topmost', True)
        self.configure(fg_color=theme.now(theme.DROPDOWN_BG))
        self._column = column
        self._on_sort = on_sort
        self._on_apply = on_apply
        self._on_close = on_close

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8, pady=8)

        for label, direction_key in (("Sort Ascending", 'asc'),
                                     ("Sort Descending", 'desc')):
            marker = '● ' if direction == direction_key else ''
            ctk.CTkButton(
                body, text=f'{marker}{label}', anchor='w',
                fg_color='transparent', text_color=MENU_TEXT,
                hover_color=MENU_HOVER, height=26, corner_radius=6,
                command=lambda d=direction_key: self._sort(d),
            ).pack(fill='x', pady=1)

        ctk.CTkFrame(body, height=1, fg_color=theme.SEPARATOR,
                     corner_radius=0).pack(fill='x', pady=6)

        if allowed is not None:
            ctk.CTkButton(
                body, text='    Clear Filter', anchor='w',
                fg_color='transparent', text_color=MENU_TEXT,
                hover_color=MENU_HOVER, height=26, corner_radius=6,
                command=self._clear,
            ).pack(fill='x', pady=1)

        ticked = set(values) if allowed is None else set(allowed)
        self._vars = {text: tk.BooleanVar(value=text in ticked)
                      for text in values}
        self._all_var = tk.BooleanVar(value=len(ticked) == len(values))

        box = ScrollFrame(body, height=min(220, 24 * (len(values) + 1)))
        box.pack(fill='both', expand=True)
        # The rows live in the ScrollFrame's content frame: the frame
        # itself is spoken for by its canvas and scrollbar, which grid.
        ctk.CTkCheckBox(
            box.content, text='(Select All)', variable=self._all_var,
            command=self._toggle_all, text_color=MENU_TEXT,
        ).pack(anchor='w', pady=1)
        for text in values:
            ctk.CTkCheckBox(
                box.content, text=text, variable=self._vars[text],
                text_color=MENU_TEXT,
            ).pack(anchor='w', pady=1)

        buttons = ctk.CTkFrame(body, fg_color='transparent')
        buttons.pack(fill='x', pady=(6, 0))
        ctk.CTkButton(buttons, text='Apply', width=70,
                      command=self._apply).pack(side='right', padx=(6, 0))
        secondary_button(buttons, 'Close', self.destroy,
                         width=70).pack(side='right')

        self.bind(ESCAPE_SEQUENCE, lambda _e: self.destroy())

        # Posted beside the heading that asked for it; the caller sets the
        # geometry. A click outside dismisses without applying, like a
        # menu's click-away does.
        try:
            from gantt_app.views.toolbar import watch_for_click_elsewhere
            watch_for_click_elsewhere(self.winfo_toplevel(),
                                      self._dismiss_if_outside)
            self.lift()
        except (AttributeError, tk.TclError):
            logger.debug('Could not watch for clicks outside the popup')
            self._watching = False
        else:
            self._watching = True

    def _dismiss_if_outside(self, event):
        """Close when the click landed on something not this popup."""
        widget = getattr(event, 'widget', None)
        if widget is None:
            return
        path = str(widget)
        if path == str(self) or path.startswith(f'{self}.'):
            return
        self.destroy()

    def _toggle_all(self):
        """(Select All) ticks the whole list, or clears it."""
        for var in self._vars.values():
            var.set(self._all_var.get())

    def _sort(self, direction: str):
        if self._on_sort is not None:
            try:
                self._on_sort(direction)
            except Exception:
                logger.exception('Sorting from the autofilter failed')
        self.destroy()

    def _clear(self):
        """Clear Filter asks this column nothing - the full tick set."""
        if self._on_apply is not None:
            try:
                self._on_apply(None)
            except Exception:
                logger.exception('Clearing the autofilter failed')
        self.destroy()

    def _apply(self):
        """
        Hand over the ticked set.

        Every box ticked asks the same as no checklist at all, so it is
        handed over as None - the column drops out of the filter rather
        than holding a set that admits everything.
        """
        if self._on_apply is not None:
            ticked = {text for text, var in self._vars.items()
                      if var.get()}
            try:
                self._on_apply(
                    None if ticked == set(self._vars) else ticked)
            except Exception:
                logger.exception('Applying the autofilter failed')
        self.destroy()

    def destroy(self):
        # The watcher keeps a reference to this popup's bound method, so
        # without the unregister the window's list pins the dead popup.
        if getattr(self, '_watching', False):
            try:
                from gantt_app.views.toolbar import (
                    stop_watching_for_click_elsewhere)
                stop_watching_for_click_elsewhere(
                    self.winfo_toplevel(), self._dismiss_if_outside)
            except tk.TclError:
                pass
            self._watching = False
        try:
            if self._on_close is not None:
                self._on_close()
        finally:
            try:
                super().destroy()
            except tk.TclError:
                pass
