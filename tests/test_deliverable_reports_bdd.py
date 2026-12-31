"""
pytest-bdd tests for the deliverable reports panel
(gantt_app/views/deliverable_reports.py).

Run with:
    python3 -m pytest tests/test_deliverable_reports_bdd.py -q

The health rules are pinned in test_deliverables_health_bdd.py; what is
pinned here is the panel itself, which no test referenced before. The
counting and constants need no display; the window scenarios skip where
there is none.
"""
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.deliverable import Deliverable
from gantt_app.core.models import Project
from gantt_app.views.deliverable_reports import (
    HEALTH_COLORS, HEALTH_LABELS, HEALTH_ORDER, DeliverableReportsDialog,
)

scenarios('features/deliverable_reports.feature')


@pytest.fixture
def ctx():
    return SimpleNamespace(project=None, counts=None, panel=None,
                           root=None)


def _display_available() -> bool:
    try:
        import tkinter
        root = tkinter.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()


def _deliverable(deliverable_id, name, progress=0, status='Not Started',
                 due=None):
    item = Deliverable.create(name=name, deliverable_id=deliverable_id)
    item.progress = progress
    item.status = status
    if due is not None:
        item.due_date = due
    return item


# ---- the counting -----------------------------------------------------------

@given('deliverables one done one overdue one on track and one not started')
def plan_one_each(ctx):
    today = datetime.now()
    ctx.project = Project(name='Plan')
    ctx.project.deliverables = [
        _deliverable('001', 'Done one', progress=100),
        _deliverable('002', 'Late one',
                     due=today - timedelta(days=3)),
        _deliverable('003', 'Going one', progress=40,
                     status='In Progress',
                     due=today + timedelta(days=10)),
        _deliverable('004', 'Fresh one',
                     due=today + timedelta(days=10)),
    ]


@given('a plan with no deliverables')
def plan_empty(ctx):
    ctx.project = Project(name='Plan')
    ctx.project.deliverables = []


@when('the report counts them by health')
def count_health(ctx):
    ctx.counts = DeliverableReportsDialog._health_counts(
        ctx.project.deliverables)


@then(parsers.parse('the counts hold {n:d} {state}'))
def check_count(ctx, n, state):
    key = state.replace(' ', '_')
    assert ctx.counts.get(key, 0) == n, \
        f'{key}: {ctx.counts.get(key, 0)} != {n}'


@then('the counts are empty')
def check_counts_empty(ctx):
    assert ctx.counts == {}


# ---- the constants -----------------------------------------------------------

@then('every counted health state is labelled')
def check_labels():
    for state in HEALTH_ORDER:
        assert state in HEALTH_LABELS, f'{state} has no label'


@then('every counted health state is coloured')
def check_colours():
    for state in HEALTH_ORDER:
        assert state in HEALTH_COLORS, f'{state} has no colour'


@then('the health order holds 5 states')
def check_order_length():
    assert len(HEALTH_ORDER) == 5
    assert len(set(HEALTH_ORDER)) == 5


@then('the health order covers every labelled state')
def check_order_covers_labels():
    assert set(HEALTH_ORDER) == set(HEALTH_LABELS)


# ---- the window ---------------------------------------------------------------

@given('a Tk root window')
def tk_root(ctx):
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    import customtkinter as ctk
    ctx.root = ctk.CTk()
    ctx.root.withdraw()


@given('a plan with two deliverables')
def plan_two(ctx):
    today = datetime.now()
    ctx.project = Project(name='Plan')
    ctx.project.deliverables = [
        _deliverable('001', 'First', progress=100),
        _deliverable('002', 'Second', progress=20,
                     status='In Progress',
                     due=today + timedelta(days=5)),
    ]


@given('a plan with a done deliverable and an overdue one')
def plan_done_and_late(ctx):
    today = datetime.now()
    ctx.project = Project(name='Plan')
    ctx.project.deliverables = [
        _deliverable('001', 'Finished', progress=100),
        _deliverable('002', 'Behind', due=today - timedelta(days=2)),
    ]


def _the_report_tree(panel):
    """The treeview inside the panel, wherever it was gridded."""
    found = []

    def walk(widget):
        if widget.winfo_class() == 'Treeview':
            found.append(widget)
        for child in widget.winfo_children():
            walk(child)

    walk(panel)
    return found[0] if found else None


@when('the reports panel is opened')
def open_panel(ctx):
    ctx.panel = DeliverableReportsDialog(ctx.root, ctx.project)
    ctx.root.update_idletasks()


@then(parsers.parse('the report table holds {n:d} rows'))
def check_row_count(ctx, n):
    tree = _the_report_tree(ctx.panel)
    assert tree is not None, 'no treeview in the panel'
    rows = tree.get_children()
    assert len(rows) == n, f'{len(rows)} rows != {n}'


def _all_health_labels(tree):
    labels = []

    def collect(item):
        labels.append(tree.set(item, 'Health'))
        for child in tree.get_children(item):
            collect(child)

    for row in tree.get_children():
        collect(row)
    return labels


@then(parsers.parse('a row reads "{label}"'))
def check_health_label(ctx, label):
    tree = _the_report_tree(ctx.panel)
    assert label in _all_health_labels(tree), \
        f'{_all_health_labels(tree)} has no {label}'


@then(parsers.parse('the first row is numbered "{number}"'))
def check_first_number(ctx, number):
    tree = _the_report_tree(ctx.panel)
    rows = tree.get_children()
    assert tree.set(rows[0], 'No') == number


@then(parsers.parse('the second row is numbered "{number}"'))
def check_second_number(ctx, number):
    tree = _the_report_tree(ctx.panel)
    rows = tree.get_children()
    assert tree.set(rows[1], 'No') == number


@then('the panel is closed')
def close_panel(ctx):
    if ctx.panel is not None:
        try:
            ctx.panel.destroy()
        except Exception:
            pass
        ctx.panel = None
    if ctx.root is not None:
        try:
            ctx.root.update_idletasks()
        except Exception:
            pass


@pytest.fixture(autouse=True)
def _teardown(ctx):
    yield
    if ctx.panel is not None:
        try:
            ctx.panel.destroy()
        except Exception:
            pass
    if ctx.root is not None:
        try:
            ctx.root.destroy()
        except Exception:
            pass
