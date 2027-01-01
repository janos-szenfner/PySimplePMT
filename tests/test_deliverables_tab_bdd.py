"""
pytest-bdd tests for the deliverables checklist tabs.

Run with:
    python3 -m pytest tests/test_deliverables_tab_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from datetime import datetime, timedelta

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/deliverables_tab_module.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()


@pytest.fixture
def dctx():
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    from types import SimpleNamespace
    ctx = SimpleNamespace()
    ctx.root = ctk.CTk()
    ctx.root.withdraw()
    yield ctx
    try:
        for child in list(ctx.root.children.values()):
            try:
                child.destroy()
            except Exception:
                pass
        ctx.root.destroy()
    except Exception:
        pass


BASE = datetime(2026, 1, 1)


@given('a project with deliverables and a member task')
def project_with_deliverables(dctx):
    from gantt_app.core.models import Project, Task
    from gantt_app.core.deliverable import Deliverable
    project = Project(name='P')
    task = Task(id='t1', name='Dig', start_date=BASE,
                end_date=BASE + timedelta(days=3))
    project.add_task(task)
    member = Deliverable(id='d1', name='Foundation', task_ids=['t1'])
    other = Deliverable(id='d2', name='Frame', task_ids=[])
    project.deliverables = [member, other]
    dctx.project = project
    dctx.task = task


@given('a project without deliverables')
def project_without_deliverables(dctx):
    from gantt_app.core.models import Project, Task
    project = Project(name='P')
    dctx.project = project
    dctx.task = Task(id='t1', name='Dig', start_date=BASE)


@when('the task deliverables tab is built')
def build_task_tab(dctx):
    from gantt_app.views.deliverables_tab import TaskDeliverablesTab
    dctx.tab = TaskDeliverablesTab(dctx.root, dctx.project,
                                   task_id=dctx.task.id)
    dctx.root.update_idletasks()


@then('the member deliverable starts ticked')
def member_tick(dctx):
    assert dctx.tab._vars['d1'].get() is True


@then('the other deliverable starts unticked')
def other_untick(dctx):
    assert dctx.tab._vars['d2'].get() is False


@then('the placeholder shows instead')
def placeholder(dctx):
    assert dctx.tab._vars == {}


@when('the tab is built for no task')
def build_tab_no_task(dctx):
    from gantt_app.views.deliverables_tab import TaskDeliverablesTab
    dctx.tab = TaskDeliverablesTab(dctx.root, dctx.project, task_id=None)


@then('nothing starts ticked')
def nothing_ticked(dctx):
    assert not any(var.get() for var in dctx.tab._vars.values())


@then('selected ids match the ticks')
def selected_ids_match(dctx):
    assert dctx.tab.selected_ids() == {'d1'}
    dctx.tab._vars['d2'].set(True)
    assert dctx.tab.selected_ids() == {'d1', 'd2'}


@when('the deliverable tasks tab is built')
def build_deliverable_tab(dctx):
    from gantt_app.views.deliverables_tab import DeliverableTasksTab
    dctx.tab = DeliverableTasksTab(dctx.root, dctx.project, 'd1')
    dctx.root.update_idletasks()


@then('the member task starts ticked')
def member_task_ticked(dctx):
    assert dctx.tab._vars['t1'].get() is True
    assert dctx.tab.selected_ids() == {'t1'}


@when('the deliverable tab is built for an empty project')
def build_deliverable_tab_empty(dctx):
    from gantt_app.core.models import Project
    from gantt_app.views.deliverables_tab import DeliverableTasksTab
    empty = Project(name='Empty')
    empty.deliverables = list(dctx.project.deliverables)
    dctx.tab = DeliverableTasksTab(dctx.root, empty, 'd1')


@then('its placeholder shows instead')
def empty_placeholder(dctx):
    assert dctx.tab._vars == {}
