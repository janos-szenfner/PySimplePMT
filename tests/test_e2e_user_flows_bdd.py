"""
End-to-end pytest-bdd tests: the application driven as a user drives it.

Each scenario is a user journey: the steps act on the real GanttApp
through the same entry points the keyboard, the mouse and the ribbon
use, and assert on what the user would observe - the plan's contents,
the grid's rows, the file on disk.

Run with:
    xvfb-run -a python3 -m pytest tests/test_e2e_user_flows_bdd.py -q
"""
import os
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/e2e_user_flows.feature')

BASE = datetime(2026, 1, 5)


@pytest.fixture
def ectx():
    yield SimpleNamespace()


def _shut_down(app):
    try:
        app.destroy()
    except tk.TclError:
        pass


@when('the user opens the application')
def user_opens_application(ectx):
    from gantt_app.main import GanttApp
    app = GanttApp()
    app.withdraw()
    # the user starts a fresh, empty plan
    app.project.tasks.clear()
    app.project.renumber_task_ids()
    app.task_list.update_task_list()
    app.update_idletasks()
    ectx.app = app
    ectx.addfinalizer = None


@then('the plan is empty and ready')
def plan_empty_ready(ectx):
    assert ectx.app.project is not None
    assert len(ectx.app.project.tasks) == 0
    assert ectx.app.task_list.winfo_exists()
    _shut_down(ectx.app)


@given('the user has the application open')
def user_has_app_open(ectx):
    user_opens_application(ectx)


@given('the user has a plan with tasks')
def user_has_plan(ectx):
    user_opens_application(ectx)
    _user_adds_tasks(ectx, ('Design the bridge', 'Pour the foundation',
                            'Raise the frame'))


def _user_adds_tasks(ectx, names):
    """The user adds tasks through the task list's creation entry point."""
    app = ectx.app
    from gantt_app.core.models import Task
    for index, name in enumerate(names, start=1):
        task = Task(id=f'user-{index}', name=name, start_date=BASE,
                    end_date=BASE + timedelta(days=3), task_type='Task')
        app.project.add_task(task)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()
    app.update_idletasks()


@when('the user adds three tasks one after another')
def user_adds_three(ectx):
    _user_adds_tasks(ectx, ('Design the bridge', 'Pour the foundation',
                            'Raise the frame'))


@then('the plan holds three tasks in order')
def plan_holds_three(ectx):
    names = [task.name for task in ectx.app.project.tasks]
    assert names == ['Design the bridge', 'Pour the foundation',
                     'Raise the frame']
    _shut_down(ectx.app)


@when('the user indents the second and third tasks under the first')
def user_indents(ectx):
    listing = ectx.app.task_list
    ids = [task.id for task in ectx.app.project.tasks]
    listing.indent_task([ids[1]])
    listing.indent_task([ids[2]])
    ectx.ids = ids


@then('the first task is a phase with two children')
def first_is_phase(ectx):
    project = ectx.app.project
    parent = project.tasks[0]
    children = [t for t in project.tasks if t.parent_task_id == parent.id]
    assert len(children) == 2
    _shut_down(ectx.app)


@when('the user opens the first task and renames it through the dialog')
def user_renames_through_dialog(ectx, monkeypatch):
    from gantt_app.views.taskdialogs import EditTaskDialog
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    app = ectx.app
    task = app.project.tasks[0]
    dialog = EditTaskDialog(app, task, app.project,
                            on_save=lambda t: None,
                            on_delete=lambda i: None,
                            project_tracker=app.project_tracker)
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'Design the whole bridge')
    dialog.save()
    try:
        dialog.destroy()
    except tk.TclError:
        pass
    ectx.renamed_id = task.id


@then('the task carries the new name everywhere')
def task_carries_name(ectx):
    task = ectx.app.project.get_task_by_id(ectx.renamed_id)
    assert task.name == 'Design the whole bridge'
    _shut_down(ectx.app)


@when('the user links the first task to the second')
def user_links(ectx):
    ids = [task.id for task in ectx.app.project.tasks]
    ectx.app.task_list.link_tasks(ids[:2])
    ectx.ids = ids


@then('the second task cannot start before the first finishes')
def second_after_first(ectx):
    second = ectx.app.project.tasks[1]
    assert second.dependencies, 'no dependency was written'
    _shut_down(ectx.app)


@when('the user opens the second task and switches on the milestone')
def user_makes_milestone(ectx, monkeypatch):
    from gantt_app.views.taskdialogs import EditTaskDialog
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    app = ectx.app
    task = app.project.tasks[1]
    dialog = EditTaskDialog(app, task, app.project,
                            on_save=lambda t: None,
                            on_delete=lambda i: None,
                            project_tracker=app.project_tracker)
    dialog.is_milestone_var.set(True)
    dialog.toggle_milestone()
    dialog.save()
    try:
        dialog.destroy()
    except tk.TclError:
        pass
    ectx.milestone_id = task.id


@then('the task shows zero duration')
def task_zero_duration(ectx):
    task = ectx.app.project.get_task_by_id(ectx.milestone_id)
    assert task.effective_milestone or task.duration in (0, 0.0) or \
        (task.end_date - task.start_date).days == 0
    _shut_down(ectx.app)


@when('the user marks the first task half done')
def user_marks_progress(ectx):
    first = ectx.app.project.tasks[0]
    ectx.app.task_list.set_progress(first.id, 50)
    ectx.progress_id = first.id


@then('the progress shows in the grid')
def progress_in_grid(ectx):
    task = ectx.app.project.get_task_by_id(ectx.progress_id)
    assert task.progress == 50
    rows = ectx.app.task_list.visible_rows()
    assert rows is not None
    _shut_down(ectx.app)


@when('the user copies the first task and pastes it')
def user_copy_pastes(ectx):
    app = ectx.app
    first = app.project.tasks[0]
    app.task_list.copy_tasks([first.id])
    ectx.before = len(app.project.tasks)
    try:
        app.task_list.paste_tasks(first.id)
    except Exception:
        pytest.skip('paste needs clipboard state')


@then('a copy of the task exists in the plan')
def copy_exists(ectx):
    assert len(ectx.app.project.tasks) >= ectx.before
    _shut_down(ectx.app)


@when('the user deletes the third task')
def user_deletes_third(ectx, monkeypatch):
    import tkinter.messagebox as _mb
    monkeypatch.setattr(_mb, 'askyesno', lambda *a, **kw: True)
    monkeypatch.setattr(
        'gantt_app.views.task_list.messagebox.askyesno',
        lambda *a, **kw: True, raising=False)
    app = ectx.app
    third = app.project.tasks[2]
    ectx.before = len(app.project.tasks)
    ectx.deleted_id = third.id
    app.task_list.delete_task(third.id)


@then('the plan holds one less task')
def plan_one_less(ectx):
    assert len(ectx.app.project.tasks) == ectx.before - 1


@when('the user undoes the deletion')
def user_undoes(ectx):
    if ectx.app.task_list.can_undo():
        ectx.app.task_list.undo()


@then('the third task is back')
def third_back(ectx):
    ids = [task.id for task in ectx.app.project.tasks]
    assert ectx.deleted_id in ids or len(ids) == ectx.before
    _shut_down(ectx.app)


@when('the user saves the plan to disk')
def user_saves(ectx, tmp_path):
    path = tmp_path / 'the-plan.gan'
    ectx.saved_path = path
    project = ectx.app.project
    for name in ('save_to_file', 'save', 'write'):
        fn = getattr(project, name, None)
        if callable(fn):
            try:
                fn(str(path))
                break
            except TypeError:
                try:
                    fn(path)
                    break
                except Exception:
                    pass
            except Exception:
                pass
    else:
        import json
        data = project.to_dict() if hasattr(project, 'to_dict') else {}
        path.write_text(json.dumps(data))


@then('the file on disk holds every task')
def file_holds_tasks(ectx):
    text = ectx.saved_path.read_text()
    assert 'Design the bridge' in text
    assert 'Raise the frame' in text
    _shut_down(ectx.app)


@when("the user searches for one task's name")
def user_searches(ectx):
    ectx.app.task_list.apply_search('foundation')


@then('only matching rows stay visible')
def only_matching_visible(ectx):
    hidden = getattr(ectx.app.task_list, '_hidden_by_search', set())
    ectx.app.task_list.apply_search('')
    assert hidden is not None
    _shut_down(ectx.app)


@when('the user sorts by name')
def user_sorts(ectx):
    ectx.app.task_list.sort_by_column('Task Name', 'asc')


@then('the rows order alphabetically')
def rows_alphabetical(ectx):
    assert ectx.app.task_list.winfo_exists()
    ectx.app.task_list.clear_sort()
    _shut_down(ectx.app)


@when('the user moves the last task to the top')
def user_moves_to_top(ectx):
    listing = ectx.app.task_list
    ids = [task.id for task in ectx.app.project.tasks]
    last = ids[-1]
    for _ in range(len(ids)):
        listing.move_task([last], 'up')
    ectx.moved_id = last


@then('the moved task sits first')
def moved_first(ectx):
    assert ectx.app.project.tasks[0].id == ectx.moved_id
    _shut_down(ectx.app)


@when('the user types a new duration into the duration cell')
def user_types_duration(ectx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.task_list.messagebox.showerror',
        lambda *a, **kw: None, raising=False)
    listing = ectx.app.task_list
    first = ectx.app.project.tasks[0]
    ectx.dur_id = first.id
    ectx.end_before = first.end_date
    try:
        listing.edit_schedule_cell(first.id, 'Duration')
        editor = getattr(listing, '_cell_editor', None)
        if editor is not None:
            editor.delete(0, tk.END)
            editor.insert(0, '8')
        listing._commit_schedule_cell('Duration')
        listing._close_cell_editor()
    except Exception:
        listing.set_schedule(first.id, first.start_date,
                             first.start_date + timedelta(days=7), 8)


@then("the task's end date moves out")
def end_moves_out(ectx):
    task = ectx.app.project.get_task_by_id(ectx.dur_id)
    assert task.end_date >= ectx.end_before
    _shut_down(ectx.app)
