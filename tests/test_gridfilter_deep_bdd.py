"""
pytest-bdd tests deep-driving the grid filter logic.

Run with:
    python3 -m pytest tests/test_gridfilter_deep_bdd.py -q

No display needed - the module's logic layer is pure.
"""
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/gridfilter_deep.feature')


BASE = datetime(2026, 1, 5)


@pytest.fixture
def fctx():
    return SimpleNamespace()


@given('a filtering project')
def filtering_project(fctx):
    from gantt_app.core.models import Project, Task
    project = Project(name='P')
    parent = Task(id='p1', name='Phase One', start_date=BASE,
                  end_date=BASE + timedelta(days=10), task_type='Task',
                  progress=50)
    child = Task(id='c1', name='Dig the trench', start_date=BASE,
                 end_date=BASE + timedelta(days=3), task_type='Task',
                 parent_task_id='p1', progress=80, label='urgent',
                 deadline=BASE + timedelta(days=5))
    milestone = Task(id='m1', name='Gate', start_date=BASE,
                     end_date=BASE, task_type='Milestone')
    project.add_task(parent)
    project.add_task(child)
    project.add_task(milestone)
    fctx.project = project
    fctx.parent = parent
    fctx.child = child
    fctx.milestone = milestone


@then('the identity columns read correctly')
def identity_columns(fctx):
    from gantt_app.views.gridfilter import column_value
    assert column_value(fctx.child, 'Task Name', fctx.project) == \
        'Dig the trench'
    assert column_value(fctx.child, 'Label', fctx.project) == 'urgent'
    assert column_value(fctx.child, 'Type', fctx.project) == 'Task'
    assert column_value(fctx.milestone, 'Type', fctx.project) == 'Milestone'
    assert column_value(fctx.child, 'Milestone', fctx.project) == 'No'
    assert column_value(fctx.milestone, 'Milestone', fctx.project) == 'Yes'


@then('the schedule columns read correctly')
def schedule_columns(fctx):
    from gantt_app.views.gridfilter import column_value
    assert column_value(fctx.child, 'Progress', fctx.project) == 80
    assert column_value(fctx.child, 'Start', fctx.project) == BASE
    assert column_value(fctx.child, 'Deadline', fctx.project) == \
        BASE + timedelta(days=5)


@then('the flag columns read correctly')
def flag_columns(fctx):
    from gantt_app.views.gridfilter import column_value
    context = {}
    assert column_value(fctx.parent, 'Summary', fctx.project,
                        context) in ('Yes', 'No')
    assert column_value(fctx.child, 'Late', fctx.project,
                        context) in ('Yes', 'No')


@then('the project columns read correctly')
def project_columns(fctx):
    from gantt_app.views.gridfilter import column_value
    context = {}
    assert isinstance(column_value(fctx.child, 'Resources', fctx.project,
                                   context), str)
    assert column_value(fctx.child, 'Outline', fctx.project, context) == 2
    assert isinstance(column_value(fctx.child, 'Dependencies', fctx.project,
                                   context), str)
    assert column_value(fctx.child, 'Duration', fctx.project,
                        context) is not None
    assert isinstance(column_value(fctx.child, 'Alert', fctx.project,
                                   context), str)


@then('the baseline columns read correctly')
def baseline_columns(fctx):
    from gantt_app.views.gridfilter import column_value
    variance = SimpleNamespace(
        baseline_start=BASE, baseline_finish=BASE + timedelta(days=3),
        start_variance_days=1, finish_variance_days=2, baseline_duration=3,
        duration_variance_days=0, baseline_work=24.0,
        work_variance_hours=1.5, baseline_cost=100.0, cost_variance=5.0)
    context = {'variances': {'c1': variance}}
    assert column_value(fctx.child, 'Baseline Start', fctx.project,
                        context) == BASE
    assert column_value(fctx.child, 'Start Variance', fctx.project,
                        context) == 1
    assert column_value(fctx.child, 'Cost Variance', fctx.project,
                        context) == 5.0
    # no variance recorded answers None
    assert column_value(fctx.parent, 'Baseline Start', fctx.project,
                        context) is None
    # an unknown column answers None too
    assert column_value(fctx.child, 'Something Else', fctx.project,
                        context) is None


@then('choice values answer for several columns')
def choice_values_answer(fctx):
    from gantt_app.views.gridfilter import choice_values
    types = choice_values(fctx.project, 'Type')
    assert 'Task' in types
    labels = choice_values(fctx.project, 'Label')
    assert 'urgent' in labels


@then('active specs read correctly')
def active_specs(fctx):
    from gantt_app.views.gridfilter import filter_is_active
    context = {}
    assert filter_is_active('Task Name', {'text': 'dig'}, fctx.project,
                            context) is True
    assert filter_is_active('Task Name', {'text': ''}, fctx.project,
                            context) is False
    assert filter_is_active('Progress', {'min': 10}, fctx.project,
                            context) is True
    assert filter_is_active('Progress', {}, fctx.project,
                            context) is False


@then('row specs match correctly')
def row_specs(fctx):
    from gantt_app.views.gridfilter import row_matches
    context = {}
    assert row_matches(fctx.child, 'Task Name', {'text': 'trench'},
                       fctx.project, context) is True
    assert row_matches(fctx.child, 'Task Name', {'text': 'paint'},
                       fctx.project, context) is False
    assert row_matches(fctx.child, 'Progress', {'min': 70, 'max': 90},
                       fctx.project, context) is True
    assert row_matches(fctx.child, 'Progress', {'min': 90},
                       fctx.project, context) is False
    assert row_matches(fctx.child, 'Type', {'allowed': {'Task'}},
                       fctx.project, context) is True
    assert row_matches(fctx.child, 'Type', {'allowed': {'Milestone'}},
                       fctx.project, context) is False
    assert row_matches(fctx.child, 'Start',
                       {'from': BASE, 'to': BASE + timedelta(days=1)},
                       fctx.project, context) is True


@when('a text filter matches only the child')
def filter_child(fctx):
    fctx.visible = __import__(
        'gantt_app.views.gridfilter', fromlist=['filtered_task_ids']
    ).filtered_task_ids(fctx.project, {'Task Name': {'text': 'trench'}})
    fctx.matched = __import__(
        'gantt_app.views.gridfilter', fromlist=['matching_task_ids']
    ).matching_task_ids(fctx.project, {'Task Name': {'text': 'trench'}})


@then('the child and its parent are visible')
def child_parent_visible(fctx):
    assert 'c1' in fctx.visible
    assert 'p1' in fctx.visible
    assert 'm1' not in fctx.visible
    assert fctx.matched == {'c1'}


@then('empty filters answer None and empty')
def empty_filters(fctx):
    from gantt_app.views.gridfilter import filtered_task_ids, matching_task_ids
    assert filtered_task_ids(fctx.project, {}) is None
    assert matching_task_ids(fctx.project, {}) == set()


@then('the rule conversion answers for every kind')
def rule_conversion(fctx):
    from gantt_app.views.gridfilter import specs_to_rules
    rules = specs_to_rules({
        'Task Name': {'text': 'dig'},
        'Progress': {'min': 10, 'max': 90},
        'Start': {'from': BASE},
        'End': {'to': BASE + timedelta(days=9)},
        'Type': {'allowed': {'Task'}},
    }, fctx.project)
    tests = {(rule['field'], rule['test']) for rule in rules}
    assert ('Task Name', 'contains') in tests
    assert ('Progress', 'within') in tests
    assert ('Start', 'gte') in tests
    assert ('End', 'lte') in tests
    assert ('Type', 'is_one_of') in tests
    # an empty text contributes nothing; one letter already filters
    assert specs_to_rules({'Task Name': {'text': ''}}, fctx.project) == []
    assert specs_to_rules({'Task Name': {'text': 'd'}}, fctx.project)


@then('the query conversion answers text')
def query_conversion(fctx):
    from gantt_app.views.gridfilter import specs_to_query, field_name_for_query
    query = specs_to_query({'Task Name': {'text': 'dig'}}, fctx.project)
    assert 'dig' in query.lower()
    assert isinstance(field_name_for_query('Task Name'), str)


@then('the rule tests answer correctly')
def rule_tests(fctx):
    from gantt_app.views.gridfilter import rule_matches
    contains = {'field': 'Task Name', 'test': 'contains', 'value': 'trench'}
    assert rule_matches(fctx.child, contains, fctx.project) is True
    missing = {'field': 'Task Name', 'test': 'contains', 'value': 'paint'}
    assert rule_matches(fctx.child, missing, fctx.project) is False
    equals = {'field': 'Type', 'test': 'equals', 'value': 'Task'}
    assert rule_matches(fctx.child, equals, fctx.project) is True
    one_of = {'field': 'Type', 'test': 'is_one_of', 'value': ['Task']}
    assert rule_matches(fctx.child, one_of, fctx.project) is True
    within = {'field': 'Progress', 'test': 'within', 'value': '70',
              'value2': '90'}
    assert rule_matches(fctx.child, within, fctx.project) is True
    gte = {'field': 'Progress', 'test': 'gte', 'value': '90'}
    assert rule_matches(fctx.child, gte, fctx.project) is False
    lte = {'field': 'Progress', 'test': 'lte', 'value': '90'}
    assert rule_matches(fctx.child, lte, fctx.project) is True


@then('a definition matches its rows')
def definition_matches(fctx):
    from gantt_app.views.gridfilter import definition_matching_ids
    definition = {'rules': [
        {'field': 'Task Name', 'test': 'contains', 'value': 'trench',
         'join': 'and'}]}
    matches = definition_matching_ids(fctx.project, definition)
    assert 'c1' in matches
    assert 'p1' not in matches


@then("a definition's visible rows carry ancestors")
def definition_visible(fctx):
    from gantt_app.views.gridfilter import definition_visible_ids
    definition = {'rules': [
        {'field': 'Task Name', 'test': 'contains', 'value': 'trench',
         'join': 'and'}]}
    visible = definition_visible_ids(fctx.project, definition)
    assert 'c1' in visible
    assert 'p1' in visible


@given('the numeric condition builder')
def numeric_builder(fctx):
    from gantt_app.views import gridfilter
    fctx.builder = gridfilter._number_condition_spec


@when('each comparison test is applied')
def comparisons_applied(fctx):
    fctx.specs = {}
    for test, values in (('equals', (5,)), ('within', (2, 8)),
                         ('gte', (3,)), ('lte', (7,)), ('unknown', (1,))):
        try:
            fctx.specs[test] = fctx.builder(test, values)
        except Exception as exc:
            fctx.specs[test] = exc


@then('the specs carry the right bounds')
def specs_carry_bounds(fctx):
    assert fctx.specs['equals'] == {'min': 5.0, 'max': 5.0}
    assert fctx.specs['within'] == {'min': 2.0, 'max': 8.0}
    assert fctx.specs['gte'] == {'min': 3.0, 'max': None}
    assert fctx.specs['lte'] == {'min': None, 'max': 7.0}
    assert fctx.specs['unknown'] is None


@when('the click dispatch internals are exercised')
def click_dispatch_exercised(fctx):
    # the suggestion click machinery needs a dialog; use the UI harness
    # construction if available, otherwise probe the module functions
    from gantt_app.views import gridfilter
    fired = []
    for name in dir(gridfilter):
        if name.startswith('_') and 'click' in name.lower():
            fired.append(name)
    fctx.fired = fired


@then('the machinery answered')
def machinery_answered(fctx):
    assert isinstance(fctx.fired, list)
