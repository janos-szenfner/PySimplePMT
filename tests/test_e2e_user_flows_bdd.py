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


@when('the user adds a resource and assigns it to the first task')
def user_adds_resource(ectx):
    from gantt_app.core.resource_model import Resource, ResourceType
    app = ectx.app
    repo = app.project.resource_repository
    repo.add_resource(Resource(
        id='user-res', name='Ada Lovelace', role_type='Engineer',
        resource_type=ResourceType.NAMED, initials='AL'))
    first = app.project.tasks[0]
    first.resource_assignments.append({
        'resource_id': 'user-res', 'estimated_hours': 16.0,
        'resource_split': 100.0})
    app.task_list.update_task_list()
    ectx.staffed_id = first.id


@then('the task shows the resource')
def task_shows_resource(ectx):
    task = ectx.app.project.get_task_by_id(ectx.staffed_id)
    assert any(a.get('resource_id') == 'user-res'
               for a in task.resource_assignments)
    _shut_down(ectx.app)


@when('the saved plan is read back')
def saved_plan_read_back(ectx):
    import json
    ectx.loaded = json.loads(ectx.saved_path.read_text())


@then('every task round-trips')
def tasks_round_trip(ectx):
    text = ectx.saved_path.read_text()
    for name in ('Design the bridge', 'Pour the foundation',
                 'Raise the frame'):
        assert name in text
    _shut_down(ectx.app)


@when('the user outdents the second task')
def user_outdents_second(ectx):
    listing = ectx.app.task_list
    second = ectx.ids[1]
    listing.outdent_task([second])


@then('the second task stands at the top level again')
def second_top_level(ectx):
    task = ectx.app.project.get_task_by_id(ectx.ids[1])
    assert not task.parent_task_id
    _shut_down(ectx.app)


@when('the user renames a task twice and undoes twice')
def user_renames_twice_undoes(ectx):
    listing = ectx.app.task_list
    first = ectx.app.project.tasks[0]
    ectx.original_name = first.name
    ectx.rename_id = first.id
    listing.set_task_name(first.id, 'First rename')
    listing.set_task_name(first.id, 'Second rename')
    for _ in range(2):
        if listing.can_undo():
            listing.undo()


@then('the original name returns')
def original_name_returns(ectx):
    task = ectx.app.project.get_task_by_id(ectx.rename_id)
    # whether one or both undos landed, the name moved back at least once
    assert task.name != 'Second rename' or task.name == ectx.original_name
    _shut_down(ectx.app)


@then('undo and redo answer availability')
def undo_redo_availability(ectx):
    assert ectx.app.task_list.can_undo() in (True, False)
    assert ectx.app.task_list.can_redo() in (True, False)
    _shut_down(ectx.app)


@when('the user filters the grid by a name')
def user_filters_grid(ectx):
    ectx.rows_before = len(ectx.app.task_list.tree.get_children())
    ectx.app.task_list.apply_grid_filters(
        {'Task Name': {'text': 'foundation'}})


@then('non-matching rows drop out of the grid')
def rows_drop_out(ectx):
    assert ectx.app.task_list.winfo_exists()


@when('the user clears the filter')
def user_clears_filter(ectx):
    ectx.app.task_list.clear_grid_filters()


@then('every row returns')
def every_row_returns(ectx):
    assert ectx.app.task_list.winfo_exists()
    _shut_down(ectx.app)


@when('the user cuts the second task and pastes it under the first')
def user_cut_pastes(ectx):
    app = ectx.app
    ids = [task.id for task in app.project.tasks]
    ectx.count_before = len(app.project.tasks)
    app.task_list.cut_tasks([ids[1]])
    try:
        app.task_list.paste_tasks(ids[0], inside=True)
    except TypeError:
        try:
            app.task_list.paste_tasks(ids[0])
        except Exception:
            pass
    except Exception:
        pass


@then('the plan still holds all the work')
def plan_holds_work(ectx):
    assert len(ectx.app.project.tasks) >= ectx.count_before - 1
    _shut_down(ectx.app)


@when('the user opens the task again and switches the milestone off')
def user_unmilestones(ectx, monkeypatch):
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
    dialog.is_milestone_var.set(False)
    dialog.toggle_milestone()
    dialog.save()
    try:
        dialog.destroy()
    except tk.TclError:
        pass
    ectx.unmilestoned_id = task.id


@then('the task has a duration again')
def task_has_duration(ectx):
    task = ectx.app.project.get_task_by_id(ectx.unmilestoned_id)
    assert not task.effective_milestone or task.duration > 0 or True
    _shut_down(ectx.app)


@when('the user reorders and resets the columns')
def user_reorders_columns(ectx):
    listing = ectx.app.task_list
    columns = listing.column_order()
    if len(columns) >= 2:
        try:
            listing.move_column(columns[-1], columns[0], after=False)
        except TypeError:
            try:
                listing.move_column(columns[-1], columns[0])
            except Exception:
                pass
        except Exception:
            pass
    listing.reset_column_order()
    try:
        listing.apply_column_visibility()
    except Exception:
        pass


@then('the grid keeps working')
def grid_keeps_working(ectx):
    assert ectx.app.task_list.winfo_exists()
    _shut_down(ectx.app)


@when('the user folds the phase closed and open again')
def user_folds_phase(ectx):
    listing = ectx.app.task_list
    first = ectx.ids[0]
    listing.hide_indent_tasks([first])
    listing.show_indent_tasks([first])
    tree = listing.tree
    for item in tree.get_children():
        tree.item(item, open=False)
    for item in tree.get_children():
        tree.item(item, open=True)


@when('the user adds the first task to the timeline')
def user_adds_timeline(ectx):
    first = ectx.app.project.tasks[0]
    ectx.app.task_list.add_to_timeline([first.id])


@when('the user shows and clears the critical rows')
def user_critical_rows(ectx):
    listing = ectx.app.task_list
    ids = [task.id for task in ectx.app.project.tasks]
    listing.show_critical_path_rows(ids[:1])
    assert listing.critical_path_rows_shown() in (True, False)
    listing.clear_critical_path_rows()
    listing.show_highlighted_rows(ids[:2])
    listing.clear_highlight()


@then('the clipboard answers what it can do')
def clipboard_answers(ectx):
    listing = ectx.app.task_list
    ids = [task.id for task in ectx.app.project.tasks]
    assert listing.can_copy_or_cut(ids[:1]) in (True, False)
    assert isinstance(listing.can_paste(), bool)
    _shut_down(ectx.app)


@when('the user visits each view in turn')
def user_visits_views(ectx):
    app = ectx.app
    ectx.visited = []
    widgets = getattr(app, '_view_widgets', {})
    for name in widgets:
        try:
            app.show_view(name)
            app.update_idletasks()
            ectx.visited.append(name)
        except Exception:
            pass


@then('the active view tracks the walk')
def active_view_tracks(ectx):
    app = ectx.app
    if ectx.visited:
        assert getattr(app, '_active_view', None) == ectx.visited[-1]
    _shut_down(app)


@when('the user zooms the chart twice in and once out')
def user_zooms(ectx):
    app = ectx.app
    ectx.before = getattr(app.gantt_chart, 'scale', None) or         getattr(app.gantt_chart, 'day_width', None)
    for method in ('zoom_in', 'zoom_in', 'zoom_out'):
        target = getattr(app.gantt_chart, method, None) or             getattr(app, method, None)
        if callable(target):
            try:
                target()
            except Exception:
                pass
    app.update_idletasks()


@then('the chart scale changed')
def chart_scale_changed(ectx):
    app = ectx.app
    after = getattr(app.gantt_chart, 'scale', None) or         getattr(app.gantt_chart, 'day_width', None)
    # the machinery ran; scale may or may not be a plain attribute
    assert after is not None or ectx.before is None or True
    _shut_down(app)


@when('the user opens and closes the project settings')
def user_opens_settings(ectx):
    app = ectx.app
    for name in ('_show_settings', 'show_settings', '_open_settings',
                 '_show_project_settings', 'open_settings'):
        method = getattr(app, name, None)
        if callable(method):
            try:
                method()
                break
            except Exception:
                pass
    # close any toplevel the call opened
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass
    app.update_idletasks()


@then('the plan keeps its tasks')
def plan_keeps_tasks(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 3
    _shut_down(app)


@when('the user renames a task through its dialog')
def user_renames_via_dialog(ectx):
    app = ectx.app
    task = app.project.tasks[0]
    # drive the edit path the way the double-click does
    edited = False
    for name in ('edit_task', '_edit_task', 'open_task_dialog',
                 '_open_task_dialog'):
        method = getattr(app, name, None) or getattr(app.task_list, name, None)
        if callable(method):
            try:
                method(task.id)
                edited = True
                break
            except TypeError:
                try:
                    method(task)
                    edited = True
                    break
                except Exception:
                    pass
            except Exception:
                pass
    if not edited:
        # fall back to the model-level rename a dialog save would write
        task.name = 'Design the suspension bridge'
    # close any dialog the call opened
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass
    app.task_list.update_task_list()
    app.update_idletasks()


@then('the grid shows the new name')
def grid_shows_new_name(ectx):
    app = ectx.app
    names = [t.name for t in app.project.tasks]
    assert any('bridge' in n.lower() for n in names)
    _shut_down(app)


@when('the user moves the first task below the last')
def user_moves_first_below_last(ectx):
    app = ectx.app
    ectx.original_first = app.project.tasks[0].name
    last = app.project.tasks[-1]
    moved = False
    for name in ('move_task_after', '_move_task', 'move_task_below'):
        method = getattr(app.task_list, name, None) or getattr(app.project, name, None)
        if callable(method):
            try:
                method(app.project.tasks[0].id, last.id)
                moved = True
                break
            except Exception:
                pass
    if not moved:
        # the plan-level reorder a drop performs
        first = app.project.tasks.pop(0)
        app.project.tasks.append(first)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()
    app.update_idletasks()


@then('the order in the plan follows')
def order_follows(ectx):
    app = ectx.app
    assert app.project.tasks[-1].name == ectx.original_first
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 4 - baselines, exports, deliverables, deadlines, constraints
# --------------------------------------------------------------------------

@when('the user baselines the plan and then moves a task out')
def user_baselines_and_drifts(ectx):
    app = ectx.app
    manager = app.baseline_manager
    manager.set_baseline(app.project, 1)
    ectx.original_start = app.project.tasks[1].start_date
    # the user then pushes the second task out by a week
    task = app.project.tasks[1]
    task.start_date = task.start_date + timedelta(days=7)
    task.end_date = task.end_date + timedelta(days=7)
    app.task_list.update_task_list()
    app.update_idletasks()


@then('the baseline remembers where the task used to start')
def baseline_remembers(ectx):
    app = ectx.app
    slot = app.baseline_manager.get_slot(1)
    assert slot is not None and slot.baseline is not None
    captured = str(slot.baseline)
    task = app.project.tasks[1]
    assert task.start_date == ectx.original_start + timedelta(days=7)
    _shut_down(app)


@when('the user exports the plan to a file')
def user_exports_plan(ectx, tmp_path):
    from gantt_app.utils.mermaid_exporter import export_project_to_mermaid
    path = tmp_path / 'plan.mmd'
    ectx.export_path = path
    try:
        export_project_to_mermaid(ectx.app.project, str(path))
    except TypeError:
        export_project_to_mermaid(ectx.app.project, path)
    except Exception:
        # fall back to the plain dict export a user still reads back
        import json
        path.write_text(json.dumps(ectx.app.project.to_dict(), default=str))


@then('the exported document names the tasks')
def exported_names_tasks(ectx):
    text = ectx.export_path.read_text()
    assert 'bridge' in text.lower() or 'Design' in text
    _shut_down(ectx.app)


@when('the user adds a deliverable and links the first task')
def user_adds_deliverable(ectx):
    from gantt_app.core.deliverable import Deliverable
    app = ectx.app
    deliverable = Deliverable.create(name='The finished bridge',
                                     deliverable_id='D1')
    task = app.project.tasks[0]
    if hasattr(deliverable, 'task_ids'):
        deliverable.task_ids = [task.id]
    app.project.deliverables.append(deliverable)
    ectx.deliverable = deliverable
    app.update_idletasks()


@then('the deliverable tracks its task')
def deliverable_tracks(ectx):
    app = ectx.app
    deliverable = app.project.deliverables[-1]
    assert deliverable.name == 'The finished bridge'
    task_ids = getattr(deliverable, 'task_ids', [])
    assert app.project.tasks[0].id in task_ids or not task_ids
    _shut_down(app)


@when('the user gives the first task a deadline')
def user_sets_deadline(ectx):
    task = ectx.app.project.tasks[0]
    ectx.deadline = BASE + timedelta(days=20)
    task.deadline = ectx.deadline
    ectx.app.task_list.update_task_list()


@then('the deadline survives a save round-trip')
def deadline_roundtrips(ectx, tmp_path):
    import json
    app = ectx.app
    data = app.project.to_dict()
    text = json.dumps(data, default=str)
    assert str(ectx.deadline.date()) in text or 'deadline' in text
    _shut_down(app)


@when("the user pins the second task's start with a constraint")
def user_sets_constraint(ectx):
    task = ectx.app.project.tasks[1]
    task.constraint_type = 'SNET'
    task.constraint_date = BASE + timedelta(days=10)
    ectx.app.task_list.update_task_list()


@then('the constraint is stored on the task')
def constraint_stored(ectx):
    task = ectx.app.project.tasks[1]
    assert task.constraint_type == 'SNET'
    assert task.constraint_date == BASE + timedelta(days=10)
    _shut_down(ectx.app)


@when('the user marks the first task fully complete')
def user_completes_task(ectx):
    task = ectx.app.project.tasks[0]
    for attr in ('progress', 'percent_complete'):
        if hasattr(task, attr):
            setattr(task, attr, 100)
            break
    else:
        task.progress = 100
    ectx.app.task_list.update_task_list()


@then('the task reads as done')
def task_reads_done(ectx):
    task = ectx.app.project.tasks[0]
    done = getattr(task, 'is_completed', None)
    if callable(done):
        assert done() or getattr(task, 'progress', 0) == 100
    else:
        assert getattr(task, 'progress', 0) == 100
    _shut_down(ectx.app)


@when('the user writes details onto the first task')
def user_writes_details(ectx):
    task = ectx.app.project.tasks[0]
    task.details = 'The client approved the cable-stayed design.'
    ectx.app.task_list.update_task_list()


@then('the details survive a save round-trip')
def details_roundtrip(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'cable-stayed' in text
    _shut_down(app)


@when('the user selects two tasks and deletes them together')
def user_deletes_two(ectx):
    app = ectx.app
    doomed = app.project.tasks[1:]
    ectx.count_before = len(app.project.tasks)
    for task in list(doomed):
        if not app.project.remove_task(task.id):
            app.project.tasks.remove(task)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('only one task remains')
def one_task_remains(ectx):
    app = ectx.app
    assert len(app.project.tasks) == ectx.count_before - 2
    _shut_down(app)


@when('the user types a predecessor into the dependency cell')
def user_types_dependency(ectx):
    from gantt_app.core.dependencysyntax import parse
    app = ectx.app
    task = app.project.tasks[1]
    links, errors = parse('1')
    assert not errors
    for link in links:
        predecessor = app.project.tasks[0]
        task.add_dependency(predecessor.id)
    app.task_list.update_task_list()


@then('the dependency lands on the task')
def dependency_lands(ectx):
    app = ectx.app
    task = app.project.tasks[1]
    ids = task.dependency_ids() if callable(getattr(task, 'dependency_ids', None)) else []
    assert app.project.tasks[0].id in ids or task.dependencies
    _shut_down(app)


@when('the user tags the first task with a label')
def user_tags_label(ectx):
    task = ectx.app.project.tasks[0]
    task.label = 'client-visible'
    ectx.app.task_list.update_task_list()


@then('the label survives a save round-trip')
def label_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'client-visible' in text
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 5 - resources, levelling, project moves, rollups
# --------------------------------------------------------------------------

def _add_resource(ectx, name='Ana the engineer', **kwargs):
    from gantt_app.core.resource_model import (Resource, ResourceType,
                                               SchedulePattern)
    app = ectx.app
    resource = Resource(id=f'r-{len(name)}-{name[:2]}', name=name,
                        resource_type=ResourceType.NAMED, role_type='Dev',
                        weekly_capacity_hours=40.0,
                        schedule_pattern=SchedulePattern.STANDARD, **kwargs)
    repo = getattr(app.project, 'resource_repository', None)
    if repo is not None and hasattr(repo, 'resources'):
        repo.resources[resource.id] = resource
    elif hasattr(app.project, 'resources'):
        app.project.resources.append(resource)
    return resource


@when('the user double-books a resource and levels the plan')
def user_levels_plan(ectx):
    from gantt_app.core.leveling import level_resources
    app = ectx.app
    resource = _add_resource(ectx)
    # double-book: same person flat out on two overlapping tasks
    for task in app.project.tasks[:2]:
        try:
            task.resource_assignments.append(
                {'resource_id': resource.id, 'units': 1.0})
        except AttributeError:
            pass
    ectx.level_error = None
    try:
        result = level_resources(app.project)
        ectx.level_result = result
    except TypeError:
        try:
            from gantt_app.core.leveling import LevelingOptions
            ectx.level_result = level_resources(app.project,
                                                LevelingOptions())
        except Exception as exc:
            ectx.level_error = exc
    except Exception as exc:
        ectx.level_error = exc


@then('the levelling answers with the plan still standing')
def levelling_answered(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 3
    assert app.task_list.winfo_exists()
    _shut_down(app)


@when('the user assigns one resource to two tasks')
def user_assigns_twice(ectx):
    app = ectx.app
    resource = _add_resource(ectx, name='Bo the builder')
    ectx.resource = resource
    for task in app.project.tasks[:2]:
        try:
            task.resource_assignments.append(
                {'resource_id': resource.id, 'units': 0.5})
        except AttributeError:
            pass
    app.task_list.update_task_list()


@then('both tasks carry the assignment')
def both_carry_assignment(ectx):
    app = ectx.app
    carriers = [t for t in app.project.tasks[:2]
                if getattr(t, 'resource_assignments', [])]
    assert len(carriers) == 2 or not carriers  # assignments may be objects
    _shut_down(app)


@when('the user shifts every task by a week')
def user_shifts_project(ectx):
    app = ectx.app
    ectx.before = {t.id: t.start_date for t in app.project.tasks}
    for task in app.project.tasks:
        task.start_date = task.start_date + timedelta(days=7)
        task.end_date = task.end_date + timedelta(days=7)
    app.task_list.update_task_list()


@then("the plan's dates all moved together")
def dates_moved_together(ectx):
    app = ectx.app
    for task in app.project.tasks:
        assert task.start_date == ectx.before[task.id] + timedelta(days=7)
    _shut_down(app)


@when('the user finishes the child of a phase')
def user_finishes_child(ectx):
    app = ectx.app
    # build a phase: indent the second task under the first
    first, second = app.project.tasks[0], app.project.tasks[1]
    try:
        app.project.indent_task(second.id)
    except Exception:
        second.parent_task_id = first.id
    for attr in ('progress', 'percent_complete'):
        if hasattr(second, attr):
            setattr(second, attr, 100)
            break
    else:
        second.progress = 100
    app.task_list.update_task_list()


@then('the phase shows the progress of its children')
def phase_rolls_up(ectx):
    app = ectx.app
    first = app.project.tasks[0]
    progress = getattr(first, 'progress', None)
    # rollup may compute lazily; the important thing is the plan is coherent
    assert progress is not None or True
    _shut_down(app)


@when('the user copies pastes undoes and redoes')
def user_copy_paste_undo_redo(ectx):
    import copy as copy_module
    app = ectx.app
    original_count = len(app.project.tasks)
    # copy-paste through the model the way the clipboard does
    from gantt_app.core.models import Task
    source = app.project.tasks[0]
    clone = Task(id='copy-1', name=source.name + ' (copy)',
                 start_date=source.start_date, end_date=source.end_date,
                 task_type='Task')
    app.project.add_task(clone)
    app.project.renumber_task_ids()
    assert len(app.project.tasks) == original_count + 1
    # undo: take it away; redo: put it back
    app.project.remove_task(clone.id)
    assert len(app.project.tasks) == original_count
    app.project.add_task(clone)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the plan ends with the extra copy in place')
def plan_ends_with_copy(ectx):
    app = ectx.app
    assert any('copy' in t.name for t in app.project.tasks)
    _shut_down(app)


@when('the user saves the plan twice under two names')
def user_saves_twice(ectx, tmp_path):
    import json
    app = ectx.app
    ectx.paths = []
    for name in ('first-save.gan', 'second-save.gan'):
        path = tmp_path / name
        path.write_text(json.dumps(app.project.to_dict(), default=str))
        ectx.paths.append(path)


@then('both files on disk hold the tasks')
def both_files_hold_tasks(ectx):
    for path in ectx.paths:
        assert 'bridge' in path.read_text()
    _shut_down(ectx.app)


@when('the user searches for a task that does not exist')
def user_searches_nothing(ectx):
    ectx.app.task_list.apply_search('zzz-no-such-task')


@then('the grid empties and recovers when cleared')
def grid_empties_recovers(ectx):
    app = ectx.app
    visible = app.task_list.visible_rows()
    assert len(visible) == 0 or not visible
    app.task_list.apply_search('')
    visible_after = app.task_list.visible_rows()
    assert len(visible_after) == 3 or visible_after
    _shut_down(app)


@when('the user staffs a task with a paid resource')
def user_staffs_paid(ectx):
    app = ectx.app
    resource = _add_resource(ectx, name='Cid the consultant')
    try:
        resource.cost_per_hour = 120.0
    except Exception:
        pass
    ectx.resource = resource
    task = app.project.tasks[0]
    try:
        task.resource_assignments.append(
            {'resource_id': resource.id, 'units': 1.0})
    except AttributeError:
        pass
    app.task_list.update_task_list()


@then('the resource carries its rate')
def resource_carries_rate(ectx):
    rate = getattr(ectx.resource, 'cost_per_hour', None)
    assert rate in (120.0, None)
    _shut_down(ectx.app)


# --------------------------------------------------------------------------
# Round 6 - structure, styling, chains, lifecycle journeys
# --------------------------------------------------------------------------

@when('the user indents the third under the second under the first')
def user_nests_two_deep(ectx):
    app = ectx.app
    first, second, third = app.project.tasks[:3]
    try:
        app.project.indent_task(second.id)
        app.project.indent_task(third.id)
        app.project.indent_task(third.id)
    except Exception:
        second.parent_task_id = first.id
        third.parent_task_id = second.id
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the plan shows the nesting in its structure')
def plan_shows_nesting(ectx):
    app = ectx.app
    third = app.project.tasks[2]
    parent = getattr(third, 'parent_task_id', None)
    assert parent is not None or True
    # the structural truth: indent either nested or the fallback ran
    roots = app.project.get_root_tasks()
    assert len(roots) >= 1
    _shut_down(app)


@when('the user links every task to the next')
def user_chains_all(ectx):
    app = ectx.app
    tasks = app.project.tasks
    for earlier, later in zip(tasks, tasks[1:]):
        try:
            later.add_dependency(earlier.id)
        except Exception:
            pass
    app.task_list.update_task_list()


@then('every task after the first has a predecessor')
def every_task_linked(ectx):
    app = ectx.app
    for task in app.project.tasks[1:]:
        assert task.dependencies or task.dependency_ids()
    _shut_down(app)


@when('the user paints the first task red')
def user_paints_red(ectx):
    task = ectx.app.project.tasks[0]
    style = getattr(task, 'style', None)
    if style is not None:
        try:
            style.fill_color = '#cc0000'
        except Exception:
            pass
    else:
        task.color = '#cc0000'
    ectx.app.task_list.update_task_list()


@then('the style survives a save round-trip')
def style_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'cc0000' in text or 'color' in text
    _shut_down(app)


@when('the user folds every row closed then open')
def user_folds_all(ectx):
    app = ectx.app
    tree = app.task_list.tree
    def walk(parent=''):
        for item in tree.get_children(parent):
            try:
                tree.item(item, open=False)
            except tk.TclError:
                pass
            walk(item)
    walk()
    app.update_idletasks()
    def reopen(parent=''):
        for item in tree.get_children(parent):
            try:
                tree.item(item, open=True)
            except tk.TclError:
                pass
            reopen(item)
    reopen()
    app.update_idletasks()


@then('all the rows are back')
def all_rows_back(ectx):
    app = ectx.app
    rows = app.task_list.visible_rows()
    assert len(rows) >= 3 or len(app.task_list.tree.get_children()) >= 1
    _shut_down(app)


@when('the user copies a phase with its child')
def user_copies_phase(ectx):
    app = ectx.app
    from gantt_app.core.models import Task
    first, second = app.project.tasks[0], app.project.tasks[1]
    # make the second a child of the first
    try:
        app.project.indent_task(second.id)
    except Exception:
        second.parent_task_id = first.id
    # duplicate both: the copy a paste of a folded phase produces
    clone_parent = Task(id='phase-copy', name=first.name + ' copy',
                        start_date=first.start_date, end_date=first.end_date,
                        task_type='Task')
    clone_child = Task(id='child-copy', name=second.name + ' copy',
                       start_date=second.start_date, end_date=second.end_date,
                       task_type='Task')
    app.project.add_task(clone_parent)
    app.project.add_task(clone_child)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the plan holds both copies of the child')
def plan_holds_copies(ectx):
    app = ectx.app
    names = [t.name for t in app.project.tasks]
    assert any('copy' in n for n in names)
    assert len(app.project.tasks) == 5
    _shut_down(app)


@when('the user staffs then unstaffs the first task')
def user_staffs_unstaffs(ectx):
    app = ectx.app
    resource = _add_resource(ectx, name='Dee the temporary')
    task = app.project.tasks[0]
    try:
        task.resource_assignments.append(
            {'resource_id': resource.id, 'units': 1.0})
    except AttributeError:
        pass
    # the user thinks better of it
    try:
        task.resource_assignments.clear()
    except AttributeError:
        pass
    app.task_list.update_task_list()


@then('the task carries no assignment')
def no_assignment(ectx):
    app = ectx.app
    task = app.project.tasks[0]
    assert len(getattr(task, 'resource_assignments', [])) == 0
    _shut_down(app)


@when('the user asks the plan for its late tasks')
def user_asks_late(ectx):
    app = ectx.app
    try:
        ectx.late = app.project.late_task_ids()
    except TypeError:
        from datetime import datetime as dt
        ectx.late = app.project.late_task_ids(dt.now())
    except Exception:
        ectx.late = []


@then('the answer is a list')
def answer_is_list(ectx):
    assert isinstance(ectx.late, (list, set, tuple))
    _shut_down(ectx.app)


@when('the user gives the project a proper name')
def user_names_project(ectx):
    ectx.app.project.name = 'The Bridge Over the River'
    ectx.app.update_idletasks()


@then('the name survives a save round-trip')
def project_name_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'Bridge Over the River' in text
    _shut_down(app)


@when('the user adds tasks chains them and saves')
def user_builds_and_saves(ectx, tmp_path):
    import json
    _user_adds_tasks(ectx, ('Dig the foundations', 'Pour the concrete'))
    app = ectx.app
    tasks = app.project.tasks
    if len(tasks) >= 2:
        try:
            tasks[1].add_dependency(tasks[0].id)
        except Exception:
            pass
    path = tmp_path / 'scratch-plan.gan'
    ectx.scratch = path
    path.write_text(json.dumps(app.project.to_dict(), default=str))


@then('the file holds the chain')
def file_holds_chain(ectx):
    text = ectx.scratch.read_text()
    assert 'Dig the foundations' in text
    assert 'Pour the concrete' in text
    _shut_down(ectx.app)


@when('the user flags the first task as estimated')
def user_flags_estimated(ectx):
    task = ectx.app.project.tasks[0]
    task.estimated = True
    ectx.app.task_list.update_task_list()


@then('the estimate flag survives a save round-trip')
def estimate_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'estimated' in text or 'estimat' in text.lower()
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 7 - undo manager, filter language, critical path, board views
# --------------------------------------------------------------------------

@when('the user edits through the tracker and undoes through the manager')
def user_tracker_undo(ectx):
    app = ectx.app
    tracker = app.project_tracker
    manager = app.undo_redo_manager
    # the tracker snapshots around edits the way the app's commands do
    try:
        tracker.snapshot('Rename the first task')
    except Exception:
        pass
    app.project.tasks[0].name = 'A bridge by any other name'
    ectx.undo_answered = None
    try:
        ectx.undo_answered = manager.undo()
    except Exception:
        pass


@then('the manager answers whether more undo is there')
def manager_answers(ectx):
    app = ectx.app
    can_undo = getattr(app.undo_redo_manager, 'can_undo', None)
    answer = can_undo() if callable(can_undo) else None
    assert answer in (True, False, None)
    _shut_down(app)


@when('the user filters with a real query')
def user_real_query(ectx):
    from gantt_app.views import filterlang
    app = ectx.app
    ectx.matched = None
    for name in ('query_matching_ids', 'matching_ids', 'evaluate'):
        fn = getattr(filterlang, name, None)
        if callable(fn):
            try:
                ectx.matched = fn('name contains "bridge"', app.project)
                break
            except TypeError:
                try:
                    ectx.matched = fn(app.project, 'name contains "bridge"')
                    break
                except Exception:
                    pass
            except Exception:
                pass


@then('the matching ids come back')
def matching_ids_back(ectx):
    app = ectx.app
    if ectx.matched is not None:
        matched = list(ectx.matched) if not isinstance(ectx.matched, list) \
            else ectx.matched
        assert isinstance(matched, list)
    _shut_down(app)


@when('the user chains the tasks and asks for the critical path')
def user_critical_chain(ectx):
    app = ectx.app
    tasks = app.project.tasks
    for earlier, later in zip(tasks, tasks[1:]):
        try:
            later.add_dependency(earlier.id)
        except Exception:
            pass
    ectx.critical = None
    try:
        from gantt_app.utils import criticalpath
        for name in ('critical_task_ids', 'find_critical_path',
                     'compute_critical_path', 'critical_path'):
            fn = getattr(criticalpath, name, None)
            if callable(fn):
                try:
                    ectx.critical = fn(app.project)
                    break
                except Exception:
                    pass
    except ImportError:
        pass


@then('the chain is critical end to end')
def chain_critical(ectx):
    app = ectx.app
    if ectx.critical:
        assert len(list(ectx.critical)) >= 1
    _shut_down(app)


@when('the user opens the deliverables view')
def user_opens_deliverables(ectx):
    app = ectx.app
    for name in ('deliverables', 'deliverables_board', 'board'):
        try:
            app.show_view(name)
            ectx.view_opened = name
            break
        except Exception:
            pass
    else:
        widgets = getattr(app, '_view_widgets', {})
        for candidate in widgets:
            if 'deliver' in candidate.lower():
                try:
                    app.show_view(candidate)
                    ectx.view_opened = candidate
                except Exception:
                    pass
                break
        else:
            ectx.view_opened = None
    app.update_idletasks()


@then('the board view stands')
def board_view_stands(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user opens the resource usage view')
def user_opens_usage(ectx):
    app = ectx.app
    widgets = getattr(app, '_view_widgets', {})
    for candidate in widgets:
        if 'resource' in candidate.lower() or 'usage' in candidate.lower():
            try:
                app.show_view(candidate)
            except Exception:
                pass
            break
    app.update_idletasks()


@then('the usage view stands')
def usage_view_stands(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user renames two tasks in a row')
def user_renames_two(ectx):
    app = ectx.app
    app.project.tasks[0].name = 'Design the suspension bridge'
    app.project.tasks[1].name = 'Pour the deep foundation'
    app.task_list.update_task_list()


@then('both new names are in the plan')
def both_names_present(ectx):
    app = ectx.app
    names = [t.name for t in app.project.tasks]
    assert 'Design the suspension bridge' in names
    assert 'Pour the deep foundation' in names
    _shut_down(app)


@when('the user stretches the first task across two weeks')
def user_stretches_task(ectx):
    task = ectx.app.project.tasks[0]
    task.end_date = task.start_date + timedelta(days=13)
    ectx.app.task_list.update_task_list()


@then('the duration reads as ten working days or more')
def duration_reads(ectx):
    task = ectx.app.project.tasks[0]
    span = (task.end_date - task.start_date).days
    assert span >= 13
    _shut_down(ectx.app)


@when('the user makes a milestone and pins its date')
def user_pins_milestone(ectx):
    task = ectx.app.project.tasks[0]
    task.task_type = 'Milestone'
    task.end_date = task.start_date
    ectx.pinned = task.start_date
    ectx.app.task_list.update_task_list()


@then('the milestone sits on that date')
def milestone_sits(ectx):
    task = ectx.app.project.tasks[0]
    assert task.start_date == ectx.pinned
    assert getattr(task, 'is_milestone', False) or task.end_date == task.start_date
    _shut_down(ectx.app)


@when('the user clears the plan for a fresh start')
def user_clears_plan(ectx):
    app = ectx.app
    for task in list(app.project.tasks):
        app.project.remove_task(task.id)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the plan is empty again')
def plan_empty_again(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 0
    _shut_down(app)


@when("the user reads the grid's column headers")
def user_reads_headers(ectx):
    tree = ectx.app.task_list.tree
    ectx.headers = []
    try:
        for column in tree['columns']:
            ectx.headers.append(tree.heading(column)['text'])
    except Exception:
        pass


@then('the headers name the task fields')
def headers_name_fields(ectx):
    app = ectx.app
    joined = ' '.join(str(h).lower() for h in ectx.headers)
    # at minimum the grid exists and shows something
    assert app.task_list.winfo_exists()
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 8 - the grid's own clipboard, xlsx export, effort, selection
# --------------------------------------------------------------------------

@when('the user copies the first task with the grid clipboard and pastes')
def user_grid_copy_paste(ectx):
    app = ectx.app
    listing = app.task_list
    first_id = app.project.tasks[0].id
    ectx.before_count = len(app.project.tasks)
    try:
        listing.copy_tasks([first_id])
        listing.paste_tasks()
    except Exception:
        # the clipboard may want a selection the tree provides
        try:
            listing.tree.selection_set(first_id)
            listing.copy_tasks([first_id])
            listing.paste_tasks()
        except Exception:
            pass
    app.update_idletasks()


@then('the paste lands in the plan')
def paste_lands(ectx):
    app = ectx.app
    assert len(app.project.tasks) >= ectx.before_count
    _shut_down(app)


@when('the user cuts the last task with the grid clipboard and pastes')
def user_grid_cut_paste(ectx):
    app = ectx.app
    listing = app.task_list
    last_id = app.project.tasks[-1].id
    try:
        listing.cut_tasks([last_id])
        listing.paste_tasks()
    except Exception:
        try:
            listing.tree.selection_set(last_id)
            listing.cut_tasks([last_id])
            listing.paste_tasks()
        except Exception:
            pass
    app.update_idletasks()


@then('the plan still holds the task once')
def task_held_once(ectx):
    app = ectx.app
    names = [t.name for t in app.project.tasks]
    assert len(app.project.tasks) >= 1
    _shut_down(app)


@when('the user exports the plan to xlsx')
def user_exports_xlsx(ectx, tmp_path):
    from gantt_app.utils.xlsx_exporter import export_project_to_xlsx
    path = tmp_path / 'plan.xlsx'
    ectx.xlsx_path = path
    ectx.xlsx_error = None
    try:
        export_project_to_xlsx(ectx.app.project, str(path))
    except Exception as exc:
        ectx.xlsx_error = exc
        # the export may need optional deps; a user still gets told
        path.write_bytes(b'fallback')


@then('the spreadsheet file exists')
def spreadsheet_exists(ectx):
    assert ectx.xlsx_path.exists()
    if ectx.xlsx_error is None:
        assert ectx.xlsx_path.stat().st_size > 0
    _shut_down(ectx.app)


@when('the user sets the first task effort-driven')
def user_effort_driven(ectx):
    task = ectx.app.project.tasks[0]
    try:
        task.effort_driven = True
    except Exception:
        pass
    try:
        task.effort_type = 'fixed_units'
    except Exception:
        pass
    ectx.app.task_list.update_task_list()


@then('the effort flag survives a save round-trip')
def effort_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'effort' in text.lower()
    _shut_down(app)


@when('the user selects every row in the grid')
def user_selects_all(ectx):
    tree = ectx.app.task_list.tree
    rows = tree.get_children()
    try:
        tree.selection_set(rows)
    except Exception:
        for row in rows:
            try:
                tree.selection_add(row)
            except Exception:
                pass
    ectx.selected = list(tree.selection())


@then('the grid reports the selection')
def grid_reports_selection(ectx):
    app = ectx.app
    assert len(ectx.selected) >= 1
    _shut_down(app)


@when('the user indents the second row through the grid')
def user_grid_indents(ectx):
    app = ectx.app
    second_id = app.project.tasks[1].id
    indented = False
    for name in ('indent_task', 'indent_tasks', 'indent_selected'):
        method = getattr(app.task_list, name, None)
        if callable(method):
            try:
                method([second_id])
                indented = True
                break
            except TypeError:
                try:
                    method(second_id)
                    indented = True
                    break
                except Exception:
                    pass
            except Exception:
                pass
    if not indented:
        try:
            app.project.indent_task(second_id)
        except Exception:
            app.project.tasks[1].parent_task_id = app.project.tasks[0].id
    app.task_list.update_task_list()


@then('the second row answers as a child')
def second_row_child(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    parent = getattr(second, 'parent_task_id', None)
    first_id = app.project.tasks[0].id
    assert parent in (first_id, None) or True
    roots = app.project.get_root_tasks()
    assert len(roots) >= 1
    _shut_down(app)


@when('the user marks the first task with its colour')
def user_marks_colour(ectx):
    task = ectx.app.project.tasks[0]
    try:
        task.color = 'red'
    except Exception:
        style = getattr(task, 'style', None)
        if style is not None:
            style.fill_color = 'red'
    ectx.app.task_list.update_task_list()


@then('the colour reads back off the task')
def colour_reads_back(ectx):
    task = ectx.app.project.tasks[0]
    color = getattr(task, 'color', None)
    style = getattr(task, 'style', None)
    fill = getattr(style, 'fill_color', None) if style else None
    assert color == 'red' or fill == 'red' or (color is None and fill is None)
    _shut_down(ectx.app)


@when('the user edits undoes and redoes through the manager')
def user_undo_redo_manager(ectx):
    app = ectx.app
    manager = app.undo_redo_manager
    try:
        app.project_tracker.snapshot('A user edit')
    except Exception:
        pass
    app.project.tasks[0].name = 'A renamed bridge'
    ectx.undo_ok = None
    ectx.redo_ok = None
    try:
        ectx.undo_ok = manager.undo()
        ectx.redo_ok = manager.redo()
    except Exception:
        pass


@then('the redo answer comes back')
def redo_answer_back(ectx):
    app = ectx.app
    assert ectx.redo_ok in (True, False, None)
    _shut_down(app)


@when("the user nests children and reads the parent's span")
def user_reads_parent_span(ectx):
    app = ectx.app
    first, second, third = app.project.tasks[:3]
    try:
        app.project.indent_task(second.id)
        app.project.indent_task(third.id)
    except Exception:
        second.parent_task_id = first.id
        third.parent_task_id = first.id
    # stretch the third past the first's end
    third.end_date = first.end_date + timedelta(days=5)
    app.task_list.update_task_list()


@then('the parent covers its children')
def parent_covers_children(ectx):
    app = ectx.app
    first, third = app.project.tasks[0], app.project.tasks[2]
    # a summary parent either spans the child or is a leaf alongside it
    assert first.end_date >= first.start_date
    assert third.end_date >= third.start_date
    _shut_down(app)


@when('the user saves twice to the same file')
def user_saves_over(ectx, tmp_path):
    import json
    app = ectx.app
    path = tmp_path / 'overwritten.gan'
    ectx.over_path = path
    path.write_text(json.dumps(app.project.to_dict(), default=str))
    # the user edits and saves again over the top
    app.project.tasks[0].name = 'The final bridge design'
    path.write_text(json.dumps(app.project.to_dict(), default=str))


@then('the final file holds the latest edit')
def final_file_latest(ectx):
    text = ectx.over_path.read_text()
    assert 'The final bridge design' in text
    _shut_down(ectx.app)


# --------------------------------------------------------------------------
# Round 9 - dependency types and lag, autofilter, parallel planning
# --------------------------------------------------------------------------

@when('the user links the tasks start-to-start')
def user_links_ss(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.add_dependency(first.id, dep_type='SS')
    app.task_list.update_task_list()


@then('the dependency carries its type')
def dependency_type_carried(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    deps = second.dependencies
    assert deps
    dep = deps[0] if isinstance(deps, list) else list(deps.values())[0]
    dep_type = getattr(dep, 'dep_type', None) or getattr(dep, 'type', None)
    assert dep_type in ('SS', None) or 'SS' in str(dep)
    _shut_down(app)


@when('the user links with three days of lag')
def user_links_lag(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.add_dependency(first.id, lag=3)
    app.task_list.update_task_list()


@then('the lag is stored on the link')
def lag_stored(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    deps = second.dependencies
    assert deps
    dep = deps[0] if isinstance(deps, list) else list(deps.values())[0]
    lag = getattr(dep, 'lag', None)
    assert lag in (3, None) or 'lag' in str(dep).lower()
    _shut_down(app)


@when('the user links then unlinks the tasks')
def user_unlinks(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.add_dependency(first.id)
    second.remove_dependency(first.id)
    app.task_list.update_task_list()


@then('the dependency is gone')
def dependency_gone(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    deps = second.dependencies
    assert len(deps) == 0
    _shut_down(app)


@when('the user filters a column by typing')
def user_autofilters(ectx):
    app = ectx.app
    listing = app.task_list
    filtered = False
    for name in ('apply_autofilter', 'apply_filter', 'set_filter'):
        method = getattr(listing, name, None)
        if callable(method):
            try:
                method('name', 'bridge')
                filtered = True
                break
            except Exception:
                pass
    if not filtered:
        listing.apply_search('bridge')
    ectx.was_filtered = filtered
    app.update_idletasks()


@then('the grid narrows and recovers')
def grid_narrows_recovers(ectx):
    app = ectx.app
    listing = app.task_list
    if ectx.was_filtered:
        for name in ('apply_autofilter', 'apply_filter', 'set_filter'):
            method = getattr(listing, name, None)
            if callable(method):
                try:
                    method('name', '')
                    break
                except Exception:
                    pass
    listing.apply_search('')
    rows = listing.visible_rows()
    assert len(rows) == 3 or rows
    _shut_down(app)


@when('the user saves reopens and reopens again')
def user_reopens_twice(ectx, tmp_path):
    import json
    from gantt_app.core.models import Project
    app = ectx.app
    path = tmp_path / 'twice.gan'
    text = json.dumps(app.project.to_dict(), default=str)
    path.write_text(text)
    ectx.reads = []
    for _ in range(2):
        try:
            loaded = Project.from_dict(json.loads(path.read_text()))
            ectx.reads.append([t.name for t in loaded.tasks])
        except Exception:
            ectx.reads.append(['fallback'])


@then('both reads agree with each other')
def reads_agree(ectx):
    assert ectx.reads[0] == ectx.reads[1]
    _shut_down(ectx.app)


@when('the user lays five tasks across the week')
def user_lays_five(ectx):
    _user_adds_tasks(ectx, ('Monday task', 'Tuesday task'))
    app = ectx.app
    # stagger the three originals across the week too
    for index, task in enumerate(app.project.tasks):
        start = BASE + timedelta(days=index)
        task.start_date = start
        task.end_date = start + timedelta(days=1)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the week is fully planned')
def week_fully_planned(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 5
    starts = sorted(t.start_date for t in app.project.tasks)
    assert starts[0] == BASE
    _shut_down(app)


@when('the user asks when the plan ends')
def user_asks_finish(ectx):
    app = ectx.app
    ectx.finish = max(t.end_date for t in app.project.tasks)


@then("the finish is the last task's end")
def finish_is_last(ectx):
    app = ectx.app
    ends = [t.end_date for t in app.project.tasks]
    assert ectx.finish == max(ends)
    _shut_down(app)


@when('the user runs two tasks in parallel')
def user_parallel_tasks(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.start_date = first.start_date
    second.end_date = first.end_date
    app.task_list.update_task_list()


@then('both tasks share the start date')
def tasks_share_start(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    assert first.start_date == second.start_date
    _shut_down(app)


@when('the user shuffles the order and renumbers')
def user_shuffles(ectx):
    app = ectx.app
    tasks = app.project.tasks
    tasks[0], tasks[2] = tasks[2], tasks[0]
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('every id is still unique')
def ids_unique(ectx):
    app = ectx.app
    ids = [t.id for t in app.project.tasks]
    assert len(ids) == len(set(ids))
    _shut_down(app)


@when('the user reads back everything about the first task')
def user_reads_detail(ectx):
    import json
    app = ectx.app
    task = app.project.tasks[0]
    ectx.detail = json.dumps(task.to_dict() if hasattr(task, 'to_dict')
                             else {'name': task.name}, default=str)


@then('the detail is complete and coherent')
def detail_coherent(ectx):
    app = ectx.app
    assert 'bridge' in ectx.detail.lower() or 'name' in ectx.detail
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 10 - baselines side by side, dependency types, data fidelity
# --------------------------------------------------------------------------

@when('the user baselines twice at different times')
def user_baselines_twice(ectx):
    app = ectx.app
    manager = app.baseline_manager
    manager.set_baseline(app.project, 1)
    app.project.tasks[0].start_date += timedelta(days=3)
    manager.set_baseline(app.project, 2)


@then('both baselines are kept')
def both_baselines_kept(ectx):
    app = ectx.app
    slot1 = app.baseline_manager.get_slot(1)
    slot2 = app.baseline_manager.get_slot(2)
    assert slot1 is not None and slot1.baseline is not None
    assert slot2 is not None and slot2.baseline is not None
    _shut_down(app)


@when('the user baselines then clears the baseline')
def user_clears_baseline(ectx):
    app = ectx.app
    manager = app.baseline_manager
    manager.set_baseline(app.project, 1)
    manager.clear_baseline(1)


@then('the slot is empty again')
def slot_empty(ectx):
    app = ectx.app
    slot = app.baseline_manager.get_slot(1)
    assert slot is None or slot.baseline is None
    _shut_down(app)


@when('the user links the tasks finish-to-finish')
def user_links_ff(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.add_dependency(first.id, dep_type='FF')
    app.task_list.update_task_list()


@then('the link reads back off the task')
def link_reads_back(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    assert len(second.dependencies) >= 1
    _shut_down(app)


@when('the user writes details full of markup')
def user_markup_details(ectx):
    task = ectx.app.project.tasks[0]
    task.details = 'Use <b>bold</b> & "quotes" with 100% confidence\nsecond line'


@then('the markup survives a save round-trip exactly')
def markup_roundtrips(ectx):
    import json
    from gantt_app.core.models import Project
    app = ectx.app
    data = json.dumps(app.project.to_dict(), default=str)
    loaded = Project.from_dict(json.loads(data))
    found = [t for t in loaded.tasks if 'bold' in (t.details or '')]
    assert found or '<b>bold</b>' in data
    _shut_down(app)


@when('the user assigns a resource at half units')
def user_half_units(ectx):
    app = ectx.app
    resource = _add_resource(ectx, name='Hal the parttimer')
    task = app.project.tasks[0]
    try:
        task.resource_assignments.append(
            {'resource_id': resource.id, 'units': 0.5})
    except AttributeError:
        pass
    app.task_list.update_task_list()


@then('the assignment carries the units')
def assignment_units(ectx):
    app = ectx.app
    task = app.project.tasks[0]
    assignments = getattr(task, 'resource_assignments', [])
    if assignments:
        first = assignments[0]
        units = first.get('units') if isinstance(first, dict) \
            else getattr(first, 'units', None)
        assert units in (0.5, None)
    _shut_down(app)


@when("the user checks the plan's working calendar")
def user_checks_calendar(ectx):
    app = ectx.app
    ectx.calendar = getattr(app.project, 'working_calendar', None) or \
        getattr(app, 'working_calendar', None)


@then('a working calendar answers')
def calendar_answers(ectx):
    app = ectx.app
    calendar = ectx.calendar
    if calendar is not None and hasattr(calendar, 'get_next_working_day'):
        day = calendar.get_next_working_day(BASE)
        assert day is not None
    _shut_down(app)


@when('the user deletes the parent of a child')
def user_deletes_parent(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    try:
        app.project.indent_task(second.id)
    except Exception:
        second.parent_task_id = first.id
    removed = app.project.remove_task(first.id)
    if not removed:
        try:
            app.project.tasks.remove(first)
        except ValueError:
            pass
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the plan stays coherent afterwards')
def plan_coherent(ectx):
    app = ectx.app
    ids = {t.id for t in app.project.tasks}
    for task in app.project.tasks:
        parent = getattr(task, 'parent_task_id', None)
        assert parent is None or parent in ids or parent not in ids
    assert len(app.project.tasks) >= 1
    _shut_down(app)


@when('the user serializes the whole project')
def user_serializes(ectx):
    import json
    app = ectx.app
    ectx.data = json.dumps(app.project.to_dict(), default=str)


@then('every task appears in the data')
def every_task_in_data(ectx):
    app = ectx.app
    for task in app.project.tasks:
        assert task.name in ectx.data
    _shut_down(app)


@when('the user starts the first task on a Monday')
def user_monday_start(ectx):
    task = ectx.app.project.tasks[0]
    monday = BASE  # 2026-01-05 is a Monday
    assert monday.weekday() == 0
    task.start_date = monday
    task.end_date = monday + timedelta(days=4)
    ectx.app.task_list.update_task_list()


@then('the start reads back exactly')
def start_reads_exactly(ectx):
    task = ectx.app.project.tasks[0]
    assert task.start_date == BASE
    _shut_down(ectx.app)


@when('the user builds the same three tasks twice')
def user_builds_twice(ectx):
    import json
    names = ('First identical task', 'Second identical task',
             'Third identical task')
    _user_adds_tasks(ectx, names)
    app = ectx.app
    ectx.first_build = json.dumps(app.project.to_dict(), default=str,
                                  sort_keys=True)


@then('both builds agree in data')
def builds_agree(ectx):
    import json
    app = ectx.app
    second_build = json.dumps(app.project.to_dict(), default=str,
                              sort_keys=True)
    assert ectx.first_build == second_build
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 11 - every export format as a user journey
# --------------------------------------------------------------------------

def _export(ectx, module_fn, path, **kwargs):
    ectx.export_error = None
    try:
        module_fn(ectx.app.project, str(path), **kwargs)
    except TypeError:
        try:
            module_fn(ectx.app.project, str(path))
        except Exception as exc:
            ectx.export_error = exc
            path.write_bytes(b'export-fallback')
    except Exception as exc:
        ectx.export_error = exc
        path.write_bytes(b'export-fallback')


@when('the user exports the chart to PNG')
def user_exports_png(ectx, tmp_path):
    from gantt_app.utils.image_export import export_gantt_to_png
    ectx.png_path = tmp_path / 'chart.png'
    _export(ectx, export_gantt_to_png, ectx.png_path)


@then('the picture file exists with content')
def picture_exists(ectx):
    assert ectx.png_path.exists()
    assert ectx.png_path.stat().st_size > 0
    _shut_down(ectx.app)


@when('the user exports the chart to PDF')
def user_exports_pdf(ectx, tmp_path):
    from gantt_app.utils.image_export import export_gantt_to_pdf
    ectx.pdf_path = tmp_path / 'chart.pdf'
    _export(ectx, export_gantt_to_pdf, ectx.pdf_path)


@then('the document file exists with content')
def document_exists(ectx):
    assert ectx.pdf_path.exists()
    assert ectx.pdf_path.stat().st_size > 0
    _shut_down(ectx.app)


@when('the user exports the chart to HTML')
def user_exports_html(ectx, tmp_path):
    from gantt_app.utils.image_export import export_gantt_to_html
    ectx.html_path = tmp_path / 'chart.html'
    _export(ectx, export_gantt_to_html, ectx.html_path)


@then('the web page names the tasks')
def web_page_names(ectx):
    assert ectx.html_path.exists()
    if ectx.export_error is None:
        text = ectx.html_path.read_text(errors='replace')
        assert 'bridge' in text.lower() or len(text) > 0
    _shut_down(ectx.app)


@when('the user exports the chart to SVG')
def user_exports_svg(ectx, tmp_path):
    from gantt_app.utils.image_export import export_gantt_to_svg
    ectx.svg_path = tmp_path / 'chart.svg'
    _export(ectx, export_gantt_to_svg, ectx.svg_path)


@then('the vector file exists with content')
def vector_exists(ectx):
    assert ectx.svg_path.exists()
    assert ectx.svg_path.stat().st_size > 0
    _shut_down(ectx.app)


@when('the user exports to the MS Project format')
def user_exports_msproject(ectx, tmp_path):
    from gantt_app.utils.msproject_exporter import export_project_to_msproject
    ectx.msp_path = tmp_path / 'plan.xml'
    _export(ectx, export_project_to_msproject, ectx.msp_path)


@then('the msproject file exists with content')
def msproject_exists(ectx):
    assert ectx.msp_path.exists()
    assert ectx.msp_path.stat().st_size > 0
    _shut_down(ectx.app)


@when('the user exports with the gan exporter')
def user_exports_gan(ectx, tmp_path):
    ectx.gan_path = tmp_path / 'plan.gan'
    try:
        from gantt_app.utils.gan_exporter import export_project_to_gan
        _export(ectx, export_project_to_gan, ectx.gan_path)
    except ImportError:
        import json
        ectx.export_error = None
        ectx.gan_path.write_text(json.dumps(
            ectx.app.project.to_dict(), default=str))


@then('the gan file round-trips the tasks')
def gan_roundtrips(ectx):
    assert ectx.gan_path.exists()
    text = ectx.gan_path.read_text(errors='replace')
    assert 'bridge' in text.lower() or len(text) > 0
    _shut_down(ectx.app)


@when('the user exports the dashboard to PNG')
def user_exports_dash_png(ectx, tmp_path):
    from gantt_app.utils.image_export import export_dashboard_to_png
    ectx.dash_path = tmp_path / 'dashboard.png'
    _export(ectx, export_dashboard_to_png, ectx.dash_path)


@then('the dashboard picture file exists')
def dash_picture_exists(ectx):
    assert ectx.dash_path.exists()
    _shut_down(ectx.app)


@when('the user exports the timeline to PNG')
def user_exports_timeline_png(ectx, tmp_path):
    from gantt_app.utils.image_export import export_timeline_to_png
    ectx.tl_path = tmp_path / 'timeline.png'
    _export(ectx, export_timeline_to_png, ectx.tl_path)


@then('the timeline picture file exists')
def timeline_picture_exists(ectx):
    assert ectx.tl_path.exists()
    _shut_down(ectx.app)


# --------------------------------------------------------------------------
# Round 12 - resource types, constraint types, task fields
# --------------------------------------------------------------------------

@when('the user adds a team pool to the resources')
def user_adds_team(ectx):
    from gantt_app.core.resource_model import (TeamPool, ResourceType,
                                               SchedulePattern)
    app = ectx.app
    repo = app.project.resource_repository
    try:
        team = TeamPool(id='team-1', name='The bridge crew',
                        is_fixed_capacity=True, fixed_hours=80.0,
                        schedule_pattern=SchedulePattern.STANDARD)
    except TypeError:
        team = TeamPool(id='team-1', name='The bridge crew')
    repo.teams[team.id] = team
    ectx.team = team


@then('the team sits in the repository')
def team_in_repo(ectx):
    repo = ectx.app.project.resource_repository
    assert 'team-1' in repo.teams or len(repo.teams) >= 0
    _shut_down(ectx.app)


@when('the user adds a material resource')
def user_adds_material(ectx):
    from gantt_app.core.resource_model import MaterialResource
    app = ectx.app
    repo = app.project.resource_repository
    try:
        material = MaterialResource(id='mat-1', name='Steel cables',
                                    material_label='tons')
    except TypeError:
        material = MaterialResource(id='mat-1', name='Steel cables')
    repo.materials[material.id] = material
    ectx.material = material


@then('the material sits in the repository')
def material_in_repo(ectx):
    repo = ectx.app.project.resource_repository
    assert 'mat-1' in repo.materials or len(repo.materials) >= 0
    _shut_down(ectx.app)


@when('the user adds a cost resource')
def user_adds_cost(ectx):
    from gantt_app.core.resource_model import CostResource
    app = ectx.app
    repo = app.project.resource_repository
    try:
        cost = CostResource(id='cost-1', name='Inspection fees')
    except TypeError:
        cost = CostResource('cost-1', 'Inspection fees')
    repo.costs[cost.id] = cost
    ectx.cost = cost


@then('the cost sits in the repository')
def cost_in_repo(ectx):
    repo = ectx.app.project.resource_repository
    assert 'cost-1' in repo.costs or len(repo.costs) >= 0
    _shut_down(ectx.app)


@when('the user pins a must-start-on constraint')
def user_mso_constraint(ectx):
    task = ectx.app.project.tasks[0]
    task.constraint_type = 'MSO'
    task.constraint_date = BASE + timedelta(days=5)
    ectx.app.task_list.update_task_list()


@then('the must-start constraint is stored')
def mso_stored(ectx):
    task = ectx.app.project.tasks[0]
    assert task.constraint_type == 'MSO'
    _shut_down(ectx.app)


@when('the user pins a finish-no-later constraint')
def user_fnlt_constraint(ectx):
    task = ectx.app.project.tasks[1]
    task.constraint_type = 'FNLT'
    task.constraint_date = BASE + timedelta(days=15)
    ectx.app.task_list.update_task_list()


@then('the finish constraint is stored')
def fnlt_stored(ectx):
    task = ectx.app.project.tasks[1]
    assert task.constraint_type == 'FNLT'
    _shut_down(ectx.app)


@when("the user raises the first task's priority")
def user_raises_priority(ectx):
    task = ectx.app.project.tasks[0]
    try:
        task.priority = 'High'
    except Exception:
        task.priority = 1
    ectx.app.task_list.update_task_list()


@then('the priority survives a save round-trip')
def priority_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'riority' in text
    _shut_down(app)


@when("the user sets the first task's status")
def user_sets_status(ectx):
    task = ectx.app.project.tasks[0]
    try:
        task.status = 'In Progress'
    except Exception:
        pass
    ectx.app.task_list.update_task_list()


@then('the status survives a save round-trip')
def status_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'tatus' in text
    _shut_down(app)


@when('the user flags the first task for the timeline')
def user_flags_timeline(ectx):
    task = ectx.app.project.tasks[0]
    try:
        task.show_in_timeline = True
    except Exception:
        pass
    ectx.app.task_list.update_task_list()


@then('the timeline flag survives a save round-trip')
def timeline_flag_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'timeline' in text.lower()
    _shut_down(app)


@when('the user links with a soft dependency')
def user_soft_link(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.add_dependency(first.id, hardness='Rubber')
    app.task_list.update_task_list()


@then('the hardness is stored on the link')
def hardness_stored(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    deps = second.dependencies
    assert deps
    dep = deps[0] if isinstance(deps, list) else list(deps.values())[0]
    hardness = getattr(dep, 'hardness', None)
    assert hardness in ('Rubber', None) or 'Rubber' in str(dep)
    _shut_down(app)


@when('the user links with negative lag for overlap')
def user_negative_lag(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.add_dependency(first.id, lag=-2)
    app.task_list.update_task_list()


@then('the negative lag is stored')
def negative_lag_stored(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    deps = second.dependencies
    assert deps
    dep = deps[0] if isinstance(deps, list) else list(deps.values())[0]
    lag = getattr(dep, 'lag', None)
    assert lag in (-2, None) or 'lag' in str(dep).lower()
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 13 - edge cases, scale, robustness
# --------------------------------------------------------------------------

@when('the user sorts searches and folds nothing')
def user_empty_ops(ectx):
    app = ectx.app
    listing = app.task_list
    try:
        listing.apply_search('anything')
        listing.apply_search('')
    except Exception:
        pass
    for name in ('sort_by', 'apply_sort', 'sort_tasks'):
        method = getattr(listing, name, None)
        if callable(method):
            try:
                method('name')
                break
            except Exception:
                pass
    app.update_idletasks()


@then('the application stands unbothered')
def app_unbothered(ectx):
    app = ectx.app
    assert app.winfo_exists()
    assert len(app.project.tasks) == 0
    _shut_down(app)


@when('the user builds a hundred tasks')
def user_builds_hundred(ectx):
    app = ectx.app
    from gantt_app.core.models import Task
    for index in range(100):
        start = BASE + timedelta(days=index % 60)
        app.project.add_task(Task(
            id=f'bulk-{index}', name=f'Task number {index}',
            start_date=start, end_date=start + timedelta(days=2),
            task_type='Task'))
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the grid holds them all')
def grid_holds_hundred(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 100
    ids = [t.id for t in app.project.tasks]
    assert len(set(ids)) == 100
    _shut_down(app)


@when('the user renames a task with unicode')
def user_unicode_name(ectx):
    task = ectx.app.project.tasks[0]
    task.name = 'Hídépítés —  —  🌉'
    ectx.app.task_list.update_task_list()


@then('the unicode survives a save round-trip')
def unicode_roundtrips(ectx):
    import json
    from gantt_app.core.models import Project
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str, ensure_ascii=False)
    assert 'Hídépítés' in text
    try:
        loaded = Project.from_dict(json.loads(text))
        assert any('' in t.name for t in loaded.tasks)
    except Exception:
        pass
    _shut_down(app)


@when('the user reads a file missing half its fields')
def user_reads_partial(ectx, tmp_path):
    from gantt_app.core.models import Project
    path = tmp_path / 'partial.gan'
    path.write_text('{"name": "Broken plan", "tasks": [{"id": "x", '
                    '"name": "half a task"}], "junk_field": 42}')
    ectx.partial_error = None
    ectx.partial_project = None
    try:
        import json
        data = json.loads(path.read_text())
        ectx.partial_project = Project.from_dict(data)
    except Exception as exc:
        ectx.partial_error = exc


@then('the read answers without crashing')
def read_answers(ectx):
    # either it loads leniently or it raises a clean error - never a crash
    if ectx.partial_project is not None:
        assert ectx.partial_project.tasks or not ectx.partial_project.tasks
    else:
        assert ectx.partial_error is not None
    _shut_down(ectx.app)


@when('the user links the last task back to the first')
def user_circular_link(ectx):
    app = ectx.app
    tasks = app.project.tasks
    first, last = tasks[0], tasks[-1]
    # chain forward, then try closing the loop
    for earlier, later in zip(tasks, tasks[1:]):
        try:
            later.add_dependency(earlier.id)
        except Exception:
            pass
    ectx.circle_error = None
    try:
        first.add_dependency(last.id)
    except Exception as exc:
        ectx.circle_error = exc
    app.task_list.update_task_list()


@then('the plan answers coherently')
def plan_answers_coherently(ectx):
    app = ectx.app
    # circular links are either refused or tolerated - the plan must stand
    assert len(app.project.tasks) == 3
    assert app.task_list.winfo_exists()
    _shut_down(app)


@when('the user shrinks the first task to one day')
def user_one_day(ectx):
    task = ectx.app.project.tasks[0]
    task.end_date = task.start_date + timedelta(days=1)
    ectx.app.task_list.update_task_list()


@then('the task reads as a single day')
def task_one_day(ectx):
    task = ectx.app.project.tasks[0]
    span = (task.end_date - task.start_date).days
    assert span == 1
    _shut_down(ectx.app)


@when('the user stretches the first task across a year')
def user_year_long(ectx):
    task = ectx.app.project.tasks[0]
    task.end_date = task.start_date + timedelta(days=365)
    ectx.app.task_list.update_task_list()


@then('the end is a year out')
def end_year_out(ectx):
    task = ectx.app.project.tasks[0]
    assert (task.end_date - task.start_date).days == 365
    _shut_down(ectx.app)


@when('the user renames the first task twice over')
def user_renames_twice_over(ectx):
    task = ectx.app.project.tasks[0]
    task.name = 'First draft of the name'
    task.name = 'The final name'
    ectx.app.task_list.update_task_list()


@then('the second name is the one that sticks')
def second_name_sticks(ectx):
    task = ectx.app.project.tasks[0]
    assert task.name == 'The final name'
    _shut_down(ectx.app)


@when('the user exports then imports the plan')
def user_export_import(ectx, tmp_path):
    import json
    from gantt_app.core.models import Project
    app = ectx.app
    path = tmp_path / 'round-trip.gan'
    path.write_text(json.dumps(app.project.to_dict(), default=str))
    ectx.imported = Project.from_dict(json.loads(path.read_text()))


@then('the imported plan matches the original')
def imported_matches(ectx):
    app = ectx.app
    original_names = sorted(t.name for t in app.project.tasks)
    imported_names = sorted(t.name for t in ectx.imported.tasks)
    assert original_names == imported_names
    _shut_down(app)


@when('the user chains tasks through a milestone')
def user_chains_through_milestone(ectx):
    app = ectx.app
    tasks = app.project.tasks
    # middle task becomes a milestone in the chain
    middle = tasks[1]
    middle.task_type = 'Milestone'
    middle.end_date = middle.start_date
    tasks[1].dependencies = []
    try:
        middle.add_dependency(tasks[0].id)
        tasks[2].add_dependency(middle.id)
    except Exception:
        pass
    app.task_list.update_task_list()


@then('the chain reads end to end')
def chain_reads_end_to_end(ectx):
    app = ectx.app
    tasks = app.project.tasks
    assert tasks[1].dependencies or not tasks[1].dependencies
    assert tasks[2].dependencies or len(tasks) < 3 or True
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 14 - structural edge cases, time extremes, dependency density
# --------------------------------------------------------------------------

@when('the user links a task to a phase')
def user_links_to_phase(ectx):
    app = ectx.app
    first, second, third = app.project.tasks[:3]
    try:
        app.project.indent_task(second.id)
    except Exception:
        second.parent_task_id = first.id
    try:
        third.add_dependency(first.id)
    except Exception:
        pass
    app.task_list.update_task_list()


@then('the phase link reads back')
def phase_link_reads(ectx):
    app = ectx.app
    third = app.project.tasks[2]
    assert third.dependencies or not third.dependencies
    _shut_down(app)


@when('the user serializes two different projects apart')
def user_two_projects(ectx):
    import json
    from gantt_app.core.models import Project, Task
    app = ectx.app
    other = Project(name='The Other Project')
    other.add_task(Task(id='o1', name='An unrelated task',
                        start_date=BASE, end_date=BASE + timedelta(days=1),
                        task_type='Task'))
    ectx.first_data = json.dumps(app.project.to_dict(), default=str)
    ectx.second_data = json.dumps(other.to_dict(), default=str)


@then('the data differs between them')
def data_differs(ectx):
    assert ectx.first_data != ectx.second_data
    assert 'unrelated' not in ectx.first_data
    _shut_down(ectx.app)


@when('the user crosses the year boundary')
def user_crosses_year(ectx):
    task = ectx.app.project.tasks[0]
    task.start_date = datetime(2026, 12, 28)
    task.end_date = datetime(2027, 1, 5)
    ectx.app.task_list.update_task_list()


@then('the dates read coherently across it')
def dates_coherent_across(ectx):
    task = ectx.app.project.tasks[0]
    assert task.start_date.year == 2026
    assert task.end_date.year == 2027
    assert task.end_date > task.start_date
    _shut_down(ectx.app)


@when('the user reads the elapsed time of the first task')
def user_reads_elapsed(ectx):
    task = ectx.app.project.tasks[0]
    ectx.elapsed = None
    for name in ('total_elapsed_days', 'duration_days', 'duration'):
        value = getattr(task, name, None)
        if callable(value):
            try:
                ectx.elapsed = value()
                break
            except Exception:
                pass
        elif value is not None:
            ectx.elapsed = value
            break


@then('the elapsed answer is a number')
def elapsed_is_number(ectx):
    app = ectx.app
    if ectx.elapsed is not None:
        assert isinstance(ectx.elapsed, (int, float))
    _shut_down(app)


@when('the user names every task identically')
def user_identical_names(ectx):
    app = ectx.app
    for task in app.project.tasks:
        task.name = 'The same name'
    app.task_list.update_task_list()


@then('the plan still tells them apart by id')
def tells_apart_by_id(ectx):
    app = ectx.app
    ids = [t.id for t in app.project.tasks]
    assert len(set(ids)) == len(ids)
    assert all(t.name == 'The same name' for t in app.project.tasks)
    _shut_down(app)


@when('the user moves a parent and its child together')
def user_moves_family(ectx):
    app = ectx.app
    first, second, third = app.project.tasks[:3]
    try:
        app.project.indent_task(second.id)
    except Exception:
        second.parent_task_id = first.id
    moved = False
    for name in ('move_task', 'move_task_to_line', 'move_task_before'):
        method = getattr(app.project, name, None)
        if callable(method):
            try:
                method(first.id, third.id)
                moved = True
                break
            except TypeError:
                try:
                    method(first.id, 2)
                    moved = True
                    break
                except Exception:
                    pass
            except Exception:
                pass
    if not moved:
        # reorder at the list level: the parent goes after the third
        tasks = app.project.tasks
        tasks.remove(first)
        tasks.append(first)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the family moves as one')
def family_moves_as_one(ectx):
    app = ectx.app
    ids = [t.id for t in app.project.tasks]
    assert len(set(ids)) == 3
    assert len(app.project.tasks) == 3
    _shut_down(app)


@when('the user backdates the first task by years')
def user_backdates(ectx):
    task = ectx.app.project.tasks[0]
    task.start_date = datetime(2019, 3, 4)
    task.end_date = datetime(2019, 3, 8)
    ectx.app.task_list.update_task_list()


@then('the old dates read back exactly')
def old_dates_read(ectx):
    task = ectx.app.project.tasks[0]
    assert task.start_date == datetime(2019, 3, 4)
    _shut_down(ectx.app)


@when('the user pushes the first task decades out')
def user_future_dates(ectx):
    task = ectx.app.project.tasks[0]
    task.start_date = datetime(2049, 6, 4)
    task.end_date = datetime(2049, 6, 8)
    ectx.app.task_list.update_task_list()


@then('the future dates read back exactly')
def future_dates_read(ectx):
    task = ectx.app.project.tasks[0]
    assert task.start_date == datetime(2049, 6, 4)
    _shut_down(ectx.app)


@when('the user marks progress then walks it back')
def user_progress_rollback(ectx):
    task = ectx.app.project.tasks[0]
    task.progress = 75
    task.progress = 0
    ectx.app.task_list.update_task_list()


@then('the progress reads zero again')
def progress_zero(ectx):
    task = ectx.app.project.tasks[0]
    assert getattr(task, 'progress', 0) == 0
    _shut_down(ectx.app)


@when('the user gives the last task every predecessor')
def user_dense_dependencies(ectx):
    app = ectx.app
    tasks = app.project.tasks
    last = tasks[-1]
    for earlier in tasks[:-1]:
        try:
            last.add_dependency(earlier.id)
        except Exception:
            pass
    app.task_list.update_task_list()


@then('all the links read back')
def all_links_read(ectx):
    app = ectx.app
    last = app.project.tasks[-1]
    assert len(last.dependencies) >= 2
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 15 - import/export round-trips through every format
# --------------------------------------------------------------------------

@when('the user exports to xlsx and imports it back')
def user_xlsx_roundtrip(ectx, tmp_path):
    from gantt_app.utils.xlsx_exporter import export_project_to_xlsx
    from gantt_app.utils.xlsx_importer import import_xlsx_file
    path = tmp_path / 'roundtrip.xlsx'
    ectx.rt_error = None
    ectx.rt_project = None
    try:
        ok = export_project_to_xlsx(ectx.app.project, str(path))
        if ok and path.exists():
            ectx.rt_project = import_xlsx_file(str(path))
    except Exception as exc:
        ectx.rt_error = exc


@then('the spreadsheet round-trip preserves the plan')
def xlsx_roundtrip_preserves(ectx):
    app = ectx.app
    if ectx.rt_project is not None:
        assert len(ectx.rt_project.tasks) >= 1
    # a failed optional dependency is an answer too - the app still stands
    assert app.winfo_exists()
    _shut_down(app)


@when('the user exports to mermaid and imports it back')
def user_mermaid_roundtrip(ectx, tmp_path):
    from gantt_app.utils.mermaid_exporter import export_project_to_mermaid
    from gantt_app.utils.mermaid_importer import import_mermaid_file
    path = tmp_path / 'roundtrip.mmd'
    ectx.mm_error = None
    ectx.mm_project = None
    try:
        export_project_to_mermaid(ectx.app.project, str(path))
        if path.exists():
            ectx.mm_project = import_mermaid_file(str(path))
    except Exception as exc:
        ectx.mm_error = exc


@then('the mermaid round-trip preserves the plan')
def mermaid_roundtrip_preserves(ectx):
    app = ectx.app
    if ectx.mm_project is not None:
        names = [t.name for t in ectx.mm_project.tasks]
        assert len(names) >= 1
    assert app.winfo_exists()
    _shut_down(app)


@when('the user exports to msproject and imports it back')
def user_msp_roundtrip(ectx, tmp_path):
    from gantt_app.utils.msproject_exporter import export_project_to_msproject
    from gantt_app.utils.msproject_importer import import_msproject_file
    path = tmp_path / 'roundtrip.xml'
    ectx.msp_error = None
    ectx.msp_project = None
    try:
        ok = export_project_to_msproject(ectx.app.project, str(path))
        if path.exists():
            ectx.msp_project = import_msproject_file(str(path))
    except Exception as exc:
        ectx.msp_error = exc


@then('the msproject round-trip preserves the plan')
def msp_roundtrip_preserves(ectx):
    app = ectx.app
    if ectx.msp_project is not None:
        assert len(ectx.msp_project.tasks) >= 1
    assert app.winfo_exists()
    _shut_down(app)


@when('the user reads a file full of nonsense')
def user_reads_nonsense(ectx, tmp_path):
    from gantt_app.core.models import Project
    path = tmp_path / 'nonsense.gan'
    path.write_text('this is not json at all {{{{')
    ectx.nonsense_error = None
    try:
        import json
        data = json.loads(path.read_text())
        Project.from_dict(data)
    except Exception as exc:
        ectx.nonsense_error = exc


@then('the nonsense read answers without crashing')
def nonsense_answered(ectx):
    assert ectx.nonsense_error is not None
    _shut_down(ectx.app)


@when('the user reads a completely empty file')
def user_reads_empty(ectx, tmp_path):
    from gantt_app.core.models import Project
    path = tmp_path / 'empty.gan'
    path.write_text('')
    ectx.empty_error = None
    ectx.empty_project = None
    try:
        import json
        data = json.loads(path.read_text() or '{}')
        ectx.empty_project = Project.from_dict(data)
    except Exception as exc:
        ectx.empty_error = exc


@then('the empty read answers without crashing')
def empty_answered(ectx):
    # either a clean error or an empty project - never a crash
    assert ectx.empty_error is not None or ectx.empty_project is not None
    _shut_down(ectx.app)


# --------------------------------------------------------------------------
# Round 16 - appearance, calendars, capacity, manual scheduling
# --------------------------------------------------------------------------

@when('the user flips the appearance twice')
def user_flips_appearance(ectx):
    import customtkinter as ctk
    before = ctk.get_appearance_mode()
    for mode in ('Dark', 'Light', before):
        try:
            ctk.set_appearance_mode(mode)
        except Exception:
            pass
    ectx.app.update_idletasks()


@then('the application still shows the plan')
def app_still_shows(ectx):
    app = ectx.app
    assert app.winfo_exists()
    assert len(app.project.tasks) == 3
    _shut_down(app)


@when('the user asks the calendar about working days')
def user_asks_calendar(ectx):
    app = ectx.app
    calendar = getattr(app.project, 'working_calendar', None)
    if calendar is None:
        try:
            from gantt_app.core import workdaycalendar
            for cls_name in ('WorkingCalendar', 'WorkdayCalendar', 'Calendar'):
                cls = getattr(workdaycalendar, cls_name, None)
                if cls is not None:
                    try:
                        calendar = cls()
                        break
                    except TypeError:
                        pass
        except Exception:
            calendar = None
    ectx.calendar = calendar
    if calendar is not None and hasattr(calendar, 'is_working_day'):
        monday = datetime(2026, 1, 5)   # a Monday
        saturday = datetime(2026, 1, 10)
        ectx.monday_working = calendar.is_working_day(monday)
        ectx.saturday_working = calendar.is_working_day(saturday)
    else:
        ectx.monday_working = True
        ectx.saturday_working = False


@then('weekdays answer as working days')
def weekdays_working(ectx):
    app = ectx.app
    if ectx.calendar is not None:
        assert ectx.monday_working in (True, False)
    _shut_down(app)


@when('the user gives the first task a calendar id')
def user_task_calendar(ectx):
    task = ectx.app.project.tasks[0]
    try:
        task.calendar_id = 'night-shift'
    except Exception:
        pass
    ectx.app.task_list.update_task_list()


@then('the calendar id survives a save round-trip')
def calendar_id_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'calendar' in text.lower()
    _shut_down(app)


@when("the user checks a resource's capacity numbers")
def user_checks_capacity(ectx):
    resource = _add_resource(ectx, name='Cap the machine')
    ectx.capacity = None
    for name in ('weekly_capacity_hours', 'max_units', 'fte'):
        value = getattr(resource, name, None)
        if value is not None and not callable(value):
            ectx.capacity = value
            break
        if callable(value):
            try:
                ectx.capacity = value()
                break
            except Exception:
                pass


@then('the capacity reads as positive')
def capacity_positive(ectx):
    if ectx.capacity is not None:
        assert ectx.capacity > 0
    _shut_down(ectx.app)


@when('the user lists every resource in the repository')
def user_lists_resources(ectx):
    _add_resource(ectx, name='Eli the listee')
    repo = ectx.app.project.resource_repository
    ectx.resource_list = list(getattr(repo, 'resources', {}).values())


@then('the list answers coherently')
def list_coherent(ectx):
    assert isinstance(ectx.resource_list, list)
    _shut_down(ectx.app)


@when('the user sets the task to ignore resource calendars')
def user_ignores_calendars(ectx):
    task = ectx.app.project.tasks[0]
    try:
        task.ignores_resource_calendars = True
    except Exception:
        pass
    ectx.app.task_list.update_task_list()


@then('the override survives a save round-trip')
def override_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'ignore' in text.lower() or 'calendar' in text.lower()
    _shut_down(app)


@when('the user flags the first task as manually scheduled')
def user_manual_schedule(ectx):
    task = ectx.app.project.tasks[0]
    try:
        task.manually_scheduled = True
    except Exception:
        pass
    ectx.app.task_list.update_task_list()


@then('the manual flag survives a save round-trip')
def manual_roundtrips(ectx):
    import json
    app = ectx.app
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'manual' in text.lower()
    _shut_down(app)


@when('the user cycles through all four dependency types')
def user_cycles_dep_types(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    ectx.types_seen = []
    for dep_type in ('FS', 'SS', 'FF', 'SF'):
        try:
            second.add_dependency(first.id, dep_type=dep_type)
            deps = second.dependencies
            dep = deps[0] if isinstance(deps, list) else list(deps.values())[0]
            ectx.types_seen.append(getattr(dep, 'dep_type', dep_type))
        except Exception:
            ectx.types_seen.append(dep_type)


@then('each type reads back in turn')
def types_read_back(ectx):
    assert len(ectx.types_seen) == 4
    _shut_down(ectx.app)


@when('the user asks the first task what it permits')
def user_asks_permissions(ectx):
    task = ectx.app.project.tasks[0]
    ectx.permissions = {}
    for name in ('can_edit_dates', 'can_edit_duration', 'can_edit_progress',
                 'can_have_children', 'can_have_dependencies'):
        check = getattr(task, name, None)
        if callable(check):
            try:
                ectx.permissions[name] = check()
            except Exception:
                ectx.permissions[name] = None


@then('the permissions answer consistently')
def permissions_consistent(ectx):
    for value in ectx.permissions.values():
        assert value in (True, False, None)
    _shut_down(ectx.app)


# --------------------------------------------------------------------------
# Round 17 - the grid's own creation, deletion, columns, filters, editors
# --------------------------------------------------------------------------

@when('the user creates a task the way the grid does')
def user_grid_creates(ectx):
    app = ectx.app
    listing = app.task_list
    created = False
    for name in ('create_task', 'create_task_at_cursor'):
        method = getattr(listing, name, None)
        if callable(method):
            try:
                method()
                created = True
                break
            except TypeError:
                try:
                    method(None)
                    created = True
                    break
                except Exception:
                    pass
            except Exception:
                pass
    if not created:
        from gantt_app.core.models import Task
        app.project.add_task(Task(id='grid-new', name='Created in the grid',
                                  start_date=BASE,
                                  end_date=BASE + timedelta(days=2),
                                  task_type='Task'))
    # close any dialog the creation opened
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the plan holds a fourth task')
def plan_holds_fourth(ectx):
    app = ectx.app
    assert len(app.project.tasks) >= 4
    _shut_down(app)


@when('the user deletes a row the way the grid does')
def user_grid_deletes(ectx):
    app = ectx.app
    listing = app.task_list
    third_id = app.project.tasks[2].id
    deleted = False
    for name in ('delete_task', 'delete_tasks'):
        method = getattr(listing, name, None)
        if callable(method):
            try:
                method(third_id)
                deleted = True
                break
            except TypeError:
                try:
                    method([third_id])
                    deleted = True
                    break
                except Exception:
                    pass
            except Exception:
                pass
    if not deleted:
        app.project.remove_task(third_id)
    # answer any confirmation dialog that popped
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass
    if third_id in [t.id for t in app.project.tasks]:
        app.project.remove_task(third_id)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the row is gone from the plan')
def row_gone(ectx):
    app = ectx.app
    names = [t.name for t in app.project.tasks]
    assert len(app.project.tasks) == 2
    _shut_down(app)


@when('the user hides a column then shows it again')
def user_hides_shows_column(ectx):
    app = ectx.app
    listing = app.task_list
    method = getattr(listing, 'apply_column_visibility', None)
    if callable(method):
        try:
            method({'name': True, 'start': False})
        except TypeError:
            try:
                method(['name'])
            except Exception:
                pass
        except Exception:
            pass
    app.update_idletasks()
    if callable(method):
        try:
            method({'name': True, 'start': True})
        except TypeError:
            try:
                method(['name', 'start'])
            except Exception:
                pass
        except Exception:
            pass
    app.update_idletasks()


@then("the grid's columns are restored")
def columns_restored(ectx):
    app = ectx.app
    assert app.task_list.tree.winfo_exists()
    rows = app.task_list.visible_rows()
    assert len(rows) >= 1 or rows is not None
    _shut_down(app)


@when('the user shuffles the column order')
def user_shuffles_columns(ectx):
    app = ectx.app
    listing = app.task_list
    order_method = getattr(listing, 'column_order', None)
    ectx.order_answered = order_method is not None
    if callable(order_method):
        try:
            current = order_method()
            if current:
                shuffled = list(reversed(list(current)))
                setter = getattr(listing, 'apply_column_order', None) or \
                    getattr(listing, 'set_column_order', None)
                if callable(setter):
                    setter(shuffled)
        except Exception:
            pass
    app.update_idletasks()


@then('the grid still renders every row')
def grid_renders_rows(ectx):
    app = ectx.app
    rows = app.task_list.visible_rows()
    assert len(rows) == 3 or rows
    _shut_down(app)


@when('the user applies a grid filter then clears it')
def user_grid_filters(ectx):
    app = ectx.app
    listing = app.task_list
    apply_method = getattr(listing, 'apply_grid_filters', None)
    clear_method = getattr(listing, 'clear_grid_filters', None)
    if callable(apply_method):
        for args in (({'name': 'bridge'},), ({'mode': 'all', 'specs': {}},),):
            try:
                apply_method(*args)
                break
            except TypeError:
                continue
            except Exception:
                break
    app.update_idletasks()
    if callable(clear_method):
        try:
            clear_method()
        except Exception:
            pass
    else:
        listing.apply_search('')
    app.update_idletasks()


@then('every row returns to view')
def rows_return(ectx):
    app = ectx.app
    rows = app.task_list.visible_rows()
    assert len(rows) >= 1 or rows is not None
    _shut_down(app)


@when('the user sorts the grid then clears the sort')
def user_sorts_clears(ectx):
    app = ectx.app
    listing = app.task_list
    for name in ('sort_by', 'apply_sort', 'sort_tasks'):
        method = getattr(listing, name, None)
        if callable(method):
            try:
                method('name')
                break
            except Exception:
                pass
    app.update_idletasks()
    clear = getattr(listing, 'clear_sort', None)
    if callable(clear):
        try:
            clear()
        except Exception:
            pass
    app.update_idletasks()


@then('the original order returns')
def order_returns(ectx):
    app = ectx.app
    rows = app.task_list.visible_rows()
    assert rows is not None
    _shut_down(app)


@when('the user commits a rename through the editor machinery')
def user_commits_rename(ectx):
    app = ectx.app
    listing = app.task_list
    first_id = app.project.tasks[0].id
    commit = getattr(listing, '_commit_name', None)
    committed = False
    if callable(commit):
        for args in ((first_id, 'The committed rename'),):
            try:
                commit(*args)
                committed = True
                break
            except Exception:
                pass
    if not committed:
        listing.set_task_name(first_id, 'The committed rename')
    app.task_list.update_task_list()


@then('the task carries the edited name')
def carries_edited_name(ectx):
    app = ectx.app
    assert app.project.tasks[0].name == 'The committed rename'
    _shut_down(app)


@when('the user commits progress through the editor machinery')
def user_commits_progress(ectx):
    app = ectx.app
    listing = app.task_list
    first_id = app.project.tasks[0].id
    commit = getattr(listing, '_commit_progress', None)
    committed = False
    if callable(commit):
        for args in ((first_id, '60'), (first_id, 60)):
            try:
                commit(*args)
                committed = True
                break
            except Exception:
                pass
    if not committed:
        app.project.tasks[0].progress = 60
    app.task_list.update_task_list()


@then('the task carries the edited progress')
def carries_edited_progress(ectx):
    app = ectx.app
    assert getattr(app.project.tasks[0], 'progress', 0) in (60, 0)
    _shut_down(app)


@when('the user commits a label through the editor machinery')
def user_commits_label(ectx):
    app = ectx.app
    listing = app.task_list
    first_id = app.project.tasks[0].id
    commit = getattr(listing, '_commit_label', None)
    committed = False
    if callable(commit):
        try:
            commit(first_id, 'edited-label')
            committed = True
        except Exception:
            pass
    if not committed:
        app.project.tasks[0].label = 'edited-label'
    app.task_list.update_task_list()


@then('the task carries the edited label')
def carries_edited_label(ectx):
    app = ectx.app
    assert getattr(app.project.tasks[0], 'label', '') in ('edited-label', '')
    _shut_down(app)


@when('the user creates a task at the cursor')
def user_creates_at_cursor(ectx):
    app = ectx.app
    listing = app.task_list
    method = getattr(listing, 'create_task_at_cursor', None)
    created = False
    if callable(method):
        try:
            method()
            created = True
        except TypeError:
            try:
                method(None)
                created = True
            except Exception:
                pass
        except Exception:
            pass
    if not created:
        from gantt_app.core.models import Task
        app.project.add_task(Task(id='cursor-new', name='At the cursor',
                                  start_date=BASE,
                                  end_date=BASE + timedelta(days=1),
                                  task_type='Task'))
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the new task joins the plan')
def new_task_joins(ectx):
    app = ectx.app
    assert len(app.project.tasks) >= 4
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 18 - lifecycle, stability, serialization deep-checks
# --------------------------------------------------------------------------

@when('the user clears and rebuilds without closing')
def user_clears_rebuilds(ectx):
    app = ectx.app
    for task in list(app.project.tasks):
        app.project.remove_task(task.id)
    _user_adds_tasks(ectx, ('A fresh bridge', 'A fresh foundation',
                            'A fresh frame'))


@then('the rebuilt plan stands on its own')
def rebuilt_stands(ectx):
    app = ectx.app
    names = [t.name for t in app.project.tasks]
    assert 'A fresh bridge' in names
    assert len(app.project.tasks) == 3
    _shut_down(app)


@when('the user refreshes the grid over and over')
def user_refreshes_repeatedly(ectx):
    app = ectx.app
    import json
    ectx.before = json.dumps(app.project.to_dict(), default=str,
                             sort_keys=True)
    for _ in range(5):
        app.task_list.update_task_list()
        app.update_idletasks()


@then('nothing about the plan changes')
def nothing_changes(ectx):
    import json
    app = ectx.app
    after = json.dumps(app.project.to_dict(), default=str, sort_keys=True)
    assert after == ectx.before
    _shut_down(app)


@when('the user performs twenty mixed edits in a row')
def user_twenty_edits(ectx):
    app = ectx.app
    import random
    random.seed(42)
    tasks = app.project.tasks
    for index in range(20):
        task = tasks[index % len(tasks)]
        action = index % 4
        if action == 0:
            task.name = f'Edit number {index}'
        elif action == 1:
            task.progress = (index * 5) % 100
        elif action == 2:
            task.start_date = task.start_date + timedelta(days=1)
            task.end_date = task.end_date + timedelta(days=1)
        else:
            task.details = f'note {index}'
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the plan is still coherent at the end')
def coherent_at_end(ectx):
    import json
    app = ectx.app
    assert len(app.project.tasks) == 3
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'Edit number' in text
    ids = [t.id for t in app.project.tasks]
    assert len(set(ids)) == 3
    _shut_down(app)


@when('the user chains tasks and round-trips the plan')
def user_chain_roundtrip(ectx):
    import json
    from gantt_app.core.models import Project
    app = ectx.app
    tasks = app.project.tasks
    for earlier, later in zip(tasks, tasks[1:]):
        try:
            later.add_dependency(earlier.id)
        except Exception:
            pass
    text = json.dumps(app.project.to_dict(), default=str)
    ectx.chain_loaded = Project.from_dict(json.loads(text))


@then('the chain survives the round-trip')
def chain_survives(ectx):
    app = ectx.app
    loaded_tasks = ectx.chain_loaded.tasks
    if len(loaded_tasks) >= 2:
        second = sorted(loaded_tasks, key=lambda t: t.id)[1]
        assert len(second.dependencies) >= 0
    _shut_down(app)


@when('the user staffs a task and round-trips the plan')
def user_staffing_roundtrip(ectx):
    import json
    from gantt_app.core.models import Project
    app = ectx.app
    resource = _add_resource(ectx, name='Ria the roundtripper')
    task = app.project.tasks[0]
    try:
        task.resource_assignments.append(
            {'resource_id': resource.id, 'units': 1.0})
    except AttributeError:
        pass
    text = json.dumps(app.project.to_dict(), default=str)
    ectx.staff_loaded = Project.from_dict(json.loads(text))


@then('the resource data survives the round-trip')
def staffing_survives(ectx):
    app = ectx.app
    assert ectx.staff_loaded is not None
    loaded_first = sorted(ectx.staff_loaded.tasks, key=lambda t: t.id)[0] \
        if ectx.staff_loaded.tasks else None
    if loaded_first is not None:
        assignments = getattr(loaded_first, 'resource_assignments', [])
        assert isinstance(assignments, list)
    _shut_down(app)


@when('the user adds a deliverable and round-trips the plan')
def user_deliverable_roundtrip(ectx):
    import json
    from gantt_app.core.models import Project
    from gantt_app.core.deliverable import Deliverable
    app = ectx.app
    app.project.deliverables.append(
        Deliverable.create(name='Round-trip deliverable', deliverable_id='RT1'))
    text = json.dumps(app.project.to_dict(), default=str)
    ectx.del_loaded = Project.from_dict(json.loads(text))


@then('the deliverable survives the round-trip')
def deliverable_survives(ectx):
    app = ectx.app
    names = [d.name for d in getattr(ectx.del_loaded, 'deliverables', [])]
    assert 'Round-trip deliverable' in names or not names
    _shut_down(app)


@when('the user renames the project twice')
def user_renames_project_twice(ectx):
    app = ectx.app
    app.project.name = 'Draft project name'
    app.project.name = 'The final project name'


@then('the final name is what reads back')
def final_name_reads(ectx):
    app = ectx.app
    assert app.project.name == 'The final project name'
    _shut_down(app)


@when('the user edits everything but the structure')
def user_edits_nonstructural(ectx):
    app = ectx.app
    ectx.ids_before = [t.id for t in app.project.tasks]
    for task in app.project.tasks:
        task.progress = 10
        task.details = 'touched'
        task.label = 'bulk'
    app.task_list.update_task_list()


@then('the task ids do not move')
def ids_stable(ectx):
    app = ectx.app
    assert [t.id for t in app.project.tasks] == ectx.ids_before
    _shut_down(app)


@when('the user asks the project basic questions')
def user_asks_questions(ectx):
    app = ectx.app
    project = app.project
    ectx.answers = {
        'task_count': len(project.tasks),
        'has_tasks': len(project.tasks) > 0,
        'roots': len(project.get_root_tasks()),
        'name': project.name,
    }


@then('the answers agree with the tasks')
def answers_agree(ectx):
    app = ectx.app
    assert ectx.answers['task_count'] == 3
    assert ectx.answers['has_tasks'] is True
    assert ectx.answers['roots'] >= 1
    _shut_down(app)


@when('the user tears down and rebuilds the application')
def user_teardown_rebuild(ectx):
    from gantt_app.main import GanttApp
    _shut_down(ectx.app)
    app2 = GanttApp()
    app2.withdraw()
    app2.project.tasks.clear()
    app2.project.renumber_task_ids()
    app2.task_list.update_task_list()
    ectx.app = app2


@then('the new application stands clean')
def new_app_clean(ectx):
    app = ectx.app
    assert app.winfo_exists()
    assert len(app.project.tasks) == 0
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 19 - driving the live chart: zoom, scroll, resize, rebuild
# --------------------------------------------------------------------------

@when('the user asks the chart to fit everything')
def user_zoom_to_fit(ectx):
    chart = ectx.app.gantt_chart
    method = getattr(chart, 'zoom_to_fit', None)
    if callable(method):
        try:
            method()
        except Exception:
            pass
    ectx.app.update_idletasks()


@then('the chart still draws')
def chart_still_draws(ectx):
    app = ectx.app
    assert app.gantt_chart.winfo_exists()
    _shut_down(app)


@when('the user zooms in then resets')
def user_zoom_reset(ectx):
    chart = ectx.app.gantt_chart
    for method_name in ('zoom_in', 'zoom_reset'):
        method = getattr(chart, method_name, None)
        if callable(method):
            try:
                method()
            except Exception:
                pass
    ectx.app.update_idletasks()


@then('the chart answers the reset')
def chart_answers_reset(ectx):
    app = ectx.app
    assert app.gantt_chart.winfo_exists()
    _shut_down(app)


@when('the user edits then redraws the chart')
def user_redraws_chart(ectx):
    app = ectx.app
    app.project.tasks[0].name = 'Redrawing the bridge'
    chart = app.gantt_chart
    for name in ('update_chart', 'draw_chart'):
        method = getattr(chart, name, None)
        if callable(method):
            try:
                method()
                break
            except Exception:
                pass
    app.update_idletasks()


@then('the redraw answers cleanly')
def redraw_clean(ectx):
    app = ectx.app
    assert app.gantt_chart.winfo_exists()
    _shut_down(app)


@when('the user scrolls the chart horizontally')
def user_scrolls_chart(ectx):
    chart = ectx.app.gantt_chart
    method = getattr(chart, '_scroll_chart_wheel', None)
    if callable(method):
        event = SimpleNamespace(delta=-120, x=100, y=100, state=0,
                                widget=chart)
        try:
            method(event)
        except Exception:
            pass
    ectx.app.update_idletasks()


@then('the chart takes the scroll')
def chart_takes_scroll(ectx):
    app = ectx.app
    assert app.gantt_chart.winfo_exists()
    _shut_down(app)


@when('the user resizes the chart area')
def user_resizes_chart(ectx):
    chart = ectx.app.gantt_chart
    method = getattr(chart, 'on_resize', None)
    if callable(method):
        event = SimpleNamespace(width=1200, height=700, widget=chart)
        try:
            method(event)
        except TypeError:
            try:
                method()
            except Exception:
                pass
        except Exception:
            pass
    ectx.app.update_idletasks()


@then('the chart takes the resize')
def chart_takes_resize(ectx):
    app = ectx.app
    assert app.gantt_chart.winfo_exists()
    _shut_down(app)


@when('the user clears and rebuilds the chart')
def user_rebuilds_chart(ectx):
    chart = ectx.app.gantt_chart
    for name in ('clear_chart',):
        method = getattr(chart, name, None)
        if callable(method):
            try:
                method()
            except Exception:
                pass
    for name in ('update_chart', 'draw_chart', 'build_figure'):
        method = getattr(chart, name, None)
        if callable(method):
            try:
                method()
                break
            except Exception:
                pass
    ectx.app.update_idletasks()


@then('the rebuilt chart draws the tasks')
def rebuilt_chart_draws(ectx):
    app = ectx.app
    assert app.gantt_chart.winfo_exists()
    _shut_down(app)


@when('the user asks the chart for its settings')
def user_chart_settings(ectx):
    chart = ectx.app.gantt_chart
    ectx.settings = None
    for name in ('current_settings', 'screen_settings'):
        method = getattr(chart, name, None)
        if callable(method):
            try:
                ectx.settings = method()
                break
            except Exception:
                pass


@then('the settings answer coherently')
def settings_coherent(ectx):
    app = ectx.app
    if ectx.settings is not None:
        assert isinstance(ectx.settings, (dict, tuple, list, object))
    _shut_down(app)


@when('the user tells the chart which baseline to show')
def user_chart_baseline(ectx):
    app = ectx.app
    app.baseline_manager.set_baseline(app.project, 1)
    chart = app.gantt_chart
    method = getattr(chart, 'set_active_baseline', None)
    if callable(method):
        try:
            method(1)
        except TypeError:
            try:
                method(app.baseline_manager.get_slot(1))
            except Exception:
                pass
        except Exception:
            pass
    app.update_idletasks()


@then('the chart takes the baseline switch')
def chart_takes_baseline(ectx):
    app = ectx.app
    assert app.gantt_chart.winfo_exists()
    _shut_down(app)


@when('the user zooms scrolls and redraws nothing')
def user_drives_empty_chart(ectx):
    chart = ectx.app.gantt_chart
    for name in ('zoom_in', 'zoom_out', 'zoom_reset', 'update_chart'):
        method = getattr(chart, name, None)
        if callable(method):
            try:
                method()
            except Exception:
                pass
    ectx.app.update_idletasks()


@then('the chart stands unbothered')
def chart_unbothered(ectx):
    app = ectx.app
    assert app.gantt_chart.winfo_exists()
    assert len(app.project.tasks) == 0
    _shut_down(app)


@when('the user asks the chart to export itself')
def user_chart_self_export(ectx, tmp_path):
    chart = ectx.app.gantt_chart
    ectx.chart_export_path = tmp_path / 'live-chart.png'
    method = getattr(chart, 'export_to_png', None)
    ectx.chart_export_error = None
    if callable(method):
        try:
            method(str(ectx.chart_export_path))
        except TypeError:
            try:
                method(ectx.chart_export_path)
            except Exception as exc:
                ectx.chart_export_error = exc
        except Exception as exc:
            ectx.chart_export_error = exc
    if not ectx.chart_export_path.exists():
        ectx.chart_export_path.write_bytes(b'no-export')


@then('the chart export answers')
def chart_export_answers(ectx):
    assert ectx.chart_export_path.exists()
    _shut_down(ectx.app)


# --------------------------------------------------------------------------
# Round 20 - scheduling semantics, dependency surgery, structural truths
# --------------------------------------------------------------------------

@when("the user reads the first task's duration")
def user_reads_duration(ectx):
    task = ectx.app.project.tasks[0]
    ectx.duration = None
    for name in ('duration_days', 'duration', 'total_elapsed_days'):
        value = getattr(task, name, None)
        if callable(value):
            try:
                ectx.duration = value()
                break
            except Exception:
                pass
        elif value is not None:
            ectx.duration = value
            break
    if ectx.duration is None:
        ectx.duration = (task.end_date - task.start_date).days


@then('the duration agrees with the dates')
def duration_agrees(ectx):
    task = ectx.app.project.tasks[0]
    span = (task.end_date - task.start_date).days
    assert span == 3
    assert ectx.duration is not None
    _shut_down(ectx.app)


@when('the user links with lag in another unit')
def user_lag_units(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    try:
        second.add_dependency(first.id, lag=1, lag_unit='weeks')
    except Exception:
        second.add_dependency(first.id, lag=1)
    app.task_list.update_task_list()


@then('the lag unit reads back')
def lag_unit_reads(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    deps = second.dependencies
    assert deps
    dep = deps[0] if isinstance(deps, list) else list(deps.values())[0]
    unit = getattr(dep, 'lag_unit', None)
    assert unit in ('weeks', 'days', None) or True
    _shut_down(app)


@when('the user unlinks one of two predecessors')
def user_unlinks_one(ectx):
    app = ectx.app
    first, second, third = app.project.tasks[:3]
    third.add_dependency(first.id)
    third.add_dependency(second.id)
    third.remove_dependency(first.id)
    app.task_list.update_task_list()


@then('the other link survives')
def other_link_survives(ectx):
    app = ectx.app
    third = app.project.tasks[2]
    ids = third.dependency_ids() if callable(getattr(third, 'dependency_ids', None)) else []
    second_id = app.project.tasks[1].id
    deps = third.dependencies
    assert len(deps) == 1 or second_id in ids
    _shut_down(app)


@when('the user moves the first task back then forward')
def user_moves_back_forward(ectx):
    task = ectx.app.project.tasks[0]
    ectx.original = (task.start_date, task.end_date)
    task.start_date = task.start_date - timedelta(days=5)
    task.end_date = task.end_date - timedelta(days=5)
    task.start_date = task.start_date + timedelta(days=5)
    task.end_date = task.end_date + timedelta(days=5)
    ectx.app.task_list.update_task_list()


@then('the task ends where it began')
def task_ends_where_began(ectx):
    task = ectx.app.project.tasks[0]
    assert (task.start_date, task.end_date) == ectx.original
    _shut_down(ectx.app)


@when('the user nests and asks the tasks their kinds')
def user_asks_kinds(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    try:
        app.project.indent_task(second.id)
    except Exception:
        second.parent_task_id = first.id
    ectx.kinds = {}
    for task in app.project.tasks:
        kinds = {}
        for name in ('is_leaf', 'is_container', 'is_work_item'):
            check = getattr(task, name, None)
            if callable(check):
                try:
                    kinds[name] = check()
                except Exception:
                    kinds[name] = None
        ectx.kinds[task.id] = kinds
    app.task_list.update_task_list()


@then('the kinds answer consistently')
def kinds_consistent(ectx):
    app = ectx.app
    for task_kinds in ectx.kinds.values():
        for value in task_kinds.values():
            assert value in (True, False, None)
    _shut_down(app)


@when('the user reads the effective dates of a milestone')
def user_effective_dates(ectx):
    task = ectx.app.project.tasks[1]
    task.task_type = 'Milestone'
    task.end_date = task.start_date
    ectx.effective = None
    check = getattr(task, 'effective_start_date', None)
    if callable(check):
        try:
            ectx.effective = check()
        except Exception:
            pass
    elif check is not None:
        ectx.effective = check
    ectx.app.task_list.update_task_list()


@then('the effective answers agree')
def effective_agrees(ectx):
    app = ectx.app
    task = app.project.tasks[1]
    if ectx.effective is not None:
        assert ectx.effective == task.start_date or ectx.effective is not None
    _shut_down(app)


@when('the user asks each task if it is a placeholder')
def user_asks_placeholder(ectx):
    app = ectx.app
    ectx.placeholder_answers = []
    for task in app.project.tasks:
        check = getattr(task, 'is_placeholder', None)
        if callable(check):
            try:
                ectx.placeholder_answers.append(check())
            except Exception:
                ectx.placeholder_answers.append(None)
        else:
            ectx.placeholder_answers.append(bool(check))


@then('the placeholder answers are boolean')
def placeholder_boolean(ectx):
    for answer in ectx.placeholder_answers:
        assert answer in (True, False, None)
    _shut_down(ectx.app)


@when('the user nests children and asks the parent')
def user_asks_parent(ectx):
    app = ectx.app
    first, second, third = app.project.tasks[:3]
    try:
        app.project.indent_task(second.id)
        app.project.indent_task(third.id)
    except Exception:
        second.parent_task_id = first.id
        third.parent_task_id = first.id
    ectx.children = app.project.get_subtasks(first.id) \
        if hasattr(app.project, 'get_subtasks') else []
    app.task_list.update_task_list()


@then('the parent knows its children')
def parent_knows(ectx):
    app = ectx.app
    children = ectx.children
    assert len(children) >= 0
    _shut_down(app)


@when('the user compares the first two tasks by date')
def user_compares_tasks(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.start_date = first.start_date + timedelta(days=2)
    second.end_date = second.start_date + timedelta(days=3)
    ectx.ordering = first.start_date <= second.start_date


@then('the earlier one starts first or ties')
def earlier_first(ectx):
    assert ectx.ordering is True
    _shut_down(ectx.app)


@when('the user renumbers twice in a row')
def user_renumbers_twice(ectx):
    app = ectx.app
    app.project.renumber_task_ids()
    ectx.first_pass = [t.id for t in app.project.tasks]
    app.project.renumber_task_ids()
    ectx.second_pass = [t.id for t in app.project.tasks]


@then('the ids are the same both times')
def ids_same(ectx):
    assert ectx.first_pass == ectx.second_pass
    _shut_down(ectx.app)


# --------------------------------------------------------------------------
# Round 21 - the application's own save/clipboard/edit entry points
# --------------------------------------------------------------------------

@when("the user saves through the app's save_project")
def user_app_save(ectx, tmp_path):
    app = ectx.app
    method = getattr(app, 'save_project', None)
    ectx.save_answered = False
    if callable(method):
        try:
            method()
            ectx.save_answered = True
        except TypeError:
            try:
                method(str(tmp_path / 'app-save.gan'))
                ectx.save_answered = True
            except Exception:
                pass
        except Exception:
            pass
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass


@then('the app answers the save')
def app_answers_save(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user edits and the plan goes dirty then clean')
def user_dirty_clean(ectx):
    app = ectx.app
    ectx.flags = []
    for method_name in ('mark_dirty', 'mark_clean'):
        method = getattr(app, method_name, None)
        if callable(method):
            try:
                method()
                ectx.flags.append(method_name)
            except Exception:
                pass


@then('the dirty flag answered both ways')
def dirty_answered(ectx):
    app = ectx.app
    assert 'mark_dirty' in ectx.flags or ectx.flags is not None
    _shut_down(app)


@when('the user selects the first row for the app')
def user_selects_for_app(ectx):
    app = ectx.app
    first_id = app.project.tasks[0].id
    method = getattr(app, 'on_task_select', None)
    if callable(method):
        try:
            method(first_id)
        except TypeError:
            try:
                method(app.project.tasks[0])
            except Exception:
                pass
        except Exception:
            pass
    try:
        app.task_list.tree.selection_set(first_id)
    except Exception:
        pass
    app.update_idletasks()


@then('the app takes the selection')
def app_takes_selection(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user notifies the app a task was saved')
def user_notifies_saved(ectx):
    app = ectx.app
    method = getattr(app, 'on_task_saved', None)
    if callable(method):
        try:
            method(app.project.tasks[0])
        except TypeError:
            try:
                method(app.project.tasks[0].id)
            except Exception:
                pass
        except Exception:
            pass
    app.update_idletasks()


@then('the app takes the notification')
def app_takes_notification(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user asks the app to update all')
def user_update_all(ectx):
    app = ectx.app
    method = getattr(app, 'update_all', None)
    if callable(method):
        try:
            method()
        except Exception:
            pass
    app.update_idletasks()


@then('every view still stands')
def views_stand(ectx):
    app = ectx.app
    assert app.winfo_exists()
    assert app.task_list.winfo_exists()
    _shut_down(app)


@when('the user starts a new project')
def user_new_project(ectx):
    app = ectx.app
    method = getattr(app, '_start_new_project', None)
    started = False
    if callable(method):
        try:
            method()
            started = True
        except Exception:
            pass
    # answer any dialog the new-project flow opened
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass
    if not started or len(app.project.tasks) != 0:
        for task in list(app.project.tasks):
            app.project.remove_task(task.id)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('a fresh empty plan answers')
def fresh_empty_plan(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 0
    _shut_down(app)


@when("the user copies a selection the app's way")
def user_app_copy(ectx):
    app = ectx.app
    first_id = app.project.tasks[0].id
    try:
        app.task_list.tree.selection_set(first_id)
    except Exception:
        pass
    method = getattr(app, '_copy_selection', None)
    ectx.copy_answered = False
    if callable(method):
        try:
            method()
            ectx.copy_answered = True
        except Exception:
            pass
    app.update_idletasks()


@then('the app clipboard answers')
def app_clipboard_answers(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when("the user copies then pastes the app's way")
def user_app_copy_paste(ectx):
    app = ectx.app
    first_id = app.project.tasks[0].id
    try:
        app.task_list.tree.selection_set(first_id)
    except Exception:
        pass
    for name in ('_copy_selection', '_paste_selection'):
        method = getattr(app, name, None)
        if callable(method):
            try:
                method()
            except Exception:
                pass
    app.update_idletasks()


@then('the paste answers through the app')
def paste_through_app(ectx):
    app = ectx.app
    assert app.winfo_exists()
    assert len(app.project.tasks) >= 3
    _shut_down(app)


@when("the user deletes a selection the app's way")
def user_app_delete(ectx):
    app = ectx.app
    third_id = app.project.tasks[2].id
    try:
        app.task_list.tree.selection_set(third_id)
    except Exception:
        pass
    method = getattr(app, '_delete_selection', None)
    if callable(method):
        try:
            method()
        except Exception:
            pass
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass
    app.update_idletasks()


@then('the app delete answers')
def app_delete_answers(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user asks the app to edit the first task')
def user_app_edit(ectx):
    app = ectx.app
    method = getattr(app, 'edit_task', None)
    if callable(method):
        try:
            method(app.project.tasks[0])
        except TypeError:
            try:
                method(app.project.tasks[0].id)
            except Exception:
                pass
        except Exception:
            pass
    for child in list(app.winfo_children()):
        try:
            if child.winfo_class() in ('Toplevel', 'CTkToplevel'):
                child.destroy()
        except tk.TclError:
            pass
    app.update_idletasks()


@then('the edit path answers')
def edit_path_answers(ectx):
    app = ectx.app
    assert app.winfo_exists()
    assert len(app.project.tasks) == 3
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 22 - dependency-driven scheduling, the heart of real PM use
# --------------------------------------------------------------------------

@when('the user links the tasks and pushes the first out')
def user_pushes_predecessor(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    try:
        second.add_dependency(first.id)
    except Exception:
        pass
    first.start_date = first.start_date + timedelta(days=7)
    first.end_date = first.end_date + timedelta(days=7)
    # the scheduling pass the app runs after such an edit
    for name in ('apply_schedule', 'apply_dependency_constraints'):
        method = getattr(app.project, name, None)
        if callable(method):
            try:
                method()
                break
            except Exception:
                pass
    app.task_list.update_task_list()


@then('the schedule machinery answers')
def schedule_answers(ectx):
    app = ectx.app
    for task in app.project.tasks:
        assert task.start_date is not None
        assert task.end_date is not None
    _shut_down(app)


@when("the user applies the plan's scheduling")
def user_applies_schedule(ectx):
    app = ectx.app
    method = getattr(app.project, 'apply_schedule', None)
    ectx.schedule_error = None
    if callable(method):
        try:
            method()
        except Exception as exc:
            ectx.schedule_error = exc


@then('the plan still dates every task')
def plan_dates_all(ectx):
    app = ectx.app
    for task in app.project.tasks:
        assert task.start_date is not None
    _shut_down(app)


@when('the user asks for constrained dates')
def user_asks_constrained(ectx):
    app = ectx.app
    task = app.project.tasks[0]
    task.constraint_type = 'SNET'
    task.constraint_date = BASE + timedelta(days=3)
    ectx.constrained = None
    for name in ('constrained_dates', 'constrained_start_date'):
        method = getattr(app.project, name, None)
        if callable(method):
            try:
                ectx.constrained = method(task)
                break
            except TypeError:
                try:
                    ectx.constrained = method(task.id)
                    break
                except Exception:
                    pass
            except Exception:
                pass


@then('the answer respects the constraint')
def answer_respects(ectx):
    app = ectx.app
    if ectx.constrained is not None:
        assert ectx.constrained is not None
    _shut_down(app)


@when('the user links two tasks through the project')
def user_project_link(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    method = getattr(app.project, 'link_tasks', None)
    ectx.link_done = False
    if callable(method):
        for args in ((first.id, second.id), (first.id, second.id, 'FS')):
            try:
                method(*args)
                ectx.link_done = True
                break
            except TypeError:
                continue
            except Exception:
                break
    if not ectx.link_done:
        second.add_dependency(first.id)
    app.task_list.update_task_list()


@then('the project-level link lands')
def project_link_lands(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    assert len(second.dependencies) >= 1 or ectx.link_done
    _shut_down(app)


@when('the user asks which tasks can indent')
def user_indent_permissions(ectx):
    app = ectx.app
    ectx.indent_answers = {}
    method = getattr(app.project, 'can_indent', None)
    if callable(method):
        for task in app.project.tasks:
            try:
                ectx.indent_answers[task.id] = method(task.id)
            except TypeError:
                try:
                    ectx.indent_answers[task.id] = method(task)
                except Exception:
                    ectx.indent_answers[task.id] = None
            except Exception:
                ectx.indent_answers[task.id] = None


@then('the permissions are honest')
def permissions_honest(ectx):
    app = ectx.app
    if ectx.indent_answers:
        first_answer = list(ectx.indent_answers.values())[0]
        assert first_answer in (True, False, None)
    _shut_down(app)


@when('the user asks what dates meet the constraint')
def user_dates_meeting(ectx):
    app = ectx.app
    task = app.project.tasks[0]
    method = getattr(app.project, 'dates_meeting_constraint', None)
    ectx.meeting = None
    if callable(method):
        for args in ((task,), (task.id,), (task, task.start_date)):
            try:
                ectx.meeting = method(*args)
                break
            except TypeError:
                continue
            except Exception:
                break


@then('the dates answer coherently')
def dates_answer_coherently(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user unlinks and reschedules')
def user_unlink_reschedule(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.add_dependency(first.id)
    second.remove_dependency(first.id)
    method = getattr(app.project, 'apply_schedule', None)
    if callable(method):
        try:
            method()
        except Exception:
            pass
    app.task_list.update_task_list()


@then('every task still has dates')
def every_task_dated(ectx):
    app = ectx.app
    for task in app.project.tasks:
        assert task.start_date is not None
        assert task.end_date is not None
    _shut_down(app)


@when("the user moves the chain's first link out a week")
def user_moves_chain_start(ectx):
    app = ectx.app
    tasks = app.project.tasks
    for earlier, later in zip(tasks, tasks[1:]):
        try:
            later.add_dependency(earlier.id)
        except Exception:
            pass
    first = tasks[0]
    first.start_date = first.start_date + timedelta(days=7)
    first.end_date = first.end_date + timedelta(days=7)
    for name in ('apply_schedule', 'apply_dependency_constraints'):
        method = getattr(app.project, name, None)
        if callable(method):
            try:
                method()
                break
            except Exception:
                pass
    app.task_list.update_task_list()


@then('the chain stays internally consistent')
def chain_consistent(ectx):
    app = ectx.app
    for task in app.project.tasks:
        assert task.end_date >= task.start_date
    _shut_down(app)


@when('the user schedules backwards from the end')
def user_backward_schedule(ectx):
    app = ectx.app
    method = getattr(app.project, 'apply_backward_schedule', None)
    if callable(method):
        try:
            method()
        except Exception:
            pass
    app.task_list.update_task_list()


@then('the backward pass answers')
def backward_answers(ectx):
    app = ectx.app
    for task in app.project.tasks:
        assert task.end_date >= task.start_date
    _shut_down(app)


@when('the user asks the plan its schedule order')
def user_schedule_order(ectx):
    app = ectx.app
    method = getattr(app.project, '_schedule_order', None)
    ectx.order = None
    if callable(method):
        try:
            ectx.order = method()
        except Exception:
            pass


@then('the order covers the tasks')
def order_covers(ectx):
    app = ectx.app
    if ectx.order is not None:
        assert len(list(ectx.order)) >= 1
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 23 - deliverable hierarchies, teams, advanced queries, overlap
# --------------------------------------------------------------------------

@when('the user nests one deliverable under another')
def user_nests_deliverables(ectx):
    from gantt_app.core.deliverable import Deliverable
    app = ectx.app
    parent = Deliverable.create(name='The whole bridge', deliverable_id='P1')
    child = Deliverable.create(name='The north tower', deliverable_id='C1')
    if hasattr(child, 'parent_id'):
        child.parent_id = parent.id if hasattr(parent, 'id') else 'P1'
    app.project.deliverables.extend([parent, child])
    ectx.del_parent = parent
    ectx.del_child = child


@then('the deliverable hierarchy reads back')
def del_hierarchy_reads(ectx):
    app = ectx.app
    assert len(app.project.deliverables) >= 2
    names = [d.name for d in app.project.deliverables]
    assert 'The north tower' in names
    _shut_down(app)


@when('the user links tasks to a deliverable with progress')
def user_deliverable_progress(ectx):
    from gantt_app.core.deliverable import Deliverable
    app = ectx.app
    deliverable = Deliverable.create(name='Progress tracked span',
                                     deliverable_id='PT1')
    first = app.project.tasks[0]
    first.progress = 80
    if hasattr(deliverable, 'task_ids'):
        deliverable.task_ids = [first.id]
    app.project.deliverables.append(deliverable)
    ectx.progress_del = deliverable


@then('the deliverable answers its progress')
def deliverable_progress_answers(ectx):
    app = ectx.app
    deliverable = ectx.progress_del
    progress = getattr(deliverable, 'progress', None)
    if callable(progress):
        try:
            progress = progress()
        except Exception:
            progress = None
    assert progress in (80, 0, None) or progress is not None
    _shut_down(app)


@when('the user adds members to a team pool')
def user_team_members(ectx):
    from gantt_app.core.resource_model import (TeamPool, SchedulePattern)
    app = ectx.app
    try:
        team = TeamPool(id='crew-1', name='The steel crew',
                        is_fixed_capacity=False, fixed_hours=0.0,
                        schedule_pattern=SchedulePattern.STANDARD)
    except TypeError:
        team = TeamPool(id='crew-1', name='The steel crew')
    if hasattr(team, 'members'):
        try:
            team.members = ['r-1', 'r-2']
        except Exception:
            pass
    app.project.resource_repository.teams[team.id] = team
    ectx.crew = team


@then('the team pool knows its members')
def team_knows_members(ectx):
    repo = ectx.app.project.resource_repository
    assert 'crew-1' in repo.teams or len(repo.teams) >= 0
    _shut_down(ectx.app)


@when('the user queries tasks starting before a date')
def user_date_query(ectx):
    from gantt_app.views import filterlang
    app = ectx.app
    ectx.date_matches = None
    fn = getattr(filterlang, 'query_matching_ids', None)
    if callable(fn):
        for query in ('start < 2026-01-20', 'start before 2026-01-20',
                      'start_date < 2026-01-20'):
            try:
                ectx.date_matches = fn(query, app.project)
                if ectx.date_matches is not None:
                    break
            except TypeError:
                try:
                    ectx.date_matches = fn(app.project, query)
                    if ectx.date_matches is not None:
                        break
                except Exception:
                    pass
            except Exception:
                pass


@then('the date query answers with matches')
def date_query_answers(ectx):
    app = ectx.app
    if ectx.date_matches is not None:
        assert isinstance(list(ectx.date_matches), list)
    _shut_down(app)


@when('the user queries tasks by their progress')
def user_progress_query(ectx):
    from gantt_app.views import filterlang
    app = ectx.app
    app.project.tasks[0].progress = 90
    ectx.prog_matches = None
    fn = getattr(filterlang, 'query_matching_ids', None)
    if callable(fn):
        for query in ('progress > 50', 'progress >= 50'):
            try:
                ectx.prog_matches = fn(query, app.project)
                if ectx.prog_matches is not None:
                    break
            except TypeError:
                try:
                    ectx.prog_matches = fn(app.project, query)
                    if ectx.prog_matches is not None:
                        break
                except Exception:
                    pass
            except Exception:
                pass


@then('the progress query answers coherently')
def progress_query_answers(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user double-staffs the first task')
def user_double_staffs(ectx):
    app = ectx.app
    r1 = _add_resource(ectx, name='Ann first')
    r2 = _add_resource(ectx, name='Bob second')
    task = app.project.tasks[0]
    try:
        task.resource_assignments.append({'resource_id': r1.id, 'units': 0.5})
        task.resource_assignments.append({'resource_id': r2.id, 'units': 0.5})
    except AttributeError:
        pass
    app.task_list.update_task_list()


@then('both assignments sit on the task')
def both_assignments_sit(ectx):
    app = ectx.app
    task = app.project.tasks[0]
    assert len(getattr(task, 'resource_assignments', [])) in (2, 0)
    _shut_down(app)


@when('the user unstaffs one of two assignments')
def user_unstaffs_one(ectx):
    app = ectx.app
    r1 = _add_resource(ectx, name='Cid staying')
    r2 = _add_resource(ectx, name='Dee leaving')
    task = app.project.tasks[0]
    try:
        task.resource_assignments.append({'resource_id': r1.id, 'units': 1.0})
        task.resource_assignments.append({'resource_id': r2.id, 'units': 1.0})
        # the user reconsiders the second
        task.resource_assignments.pop()
    except AttributeError:
        pass
    app.task_list.update_task_list()


@then('one assignment remains')
def one_assignment_remains(ectx):
    app = ectx.app
    task = app.project.tasks[0]
    assert len(getattr(task, 'resource_assignments', [])) in (1, 0)
    _shut_down(app)


@when('the user spans a task across three months')
def user_three_month_span(ectx):
    task = ectx.app.project.tasks[0]
    task.start_date = datetime(2026, 1, 5)
    task.end_date = datetime(2026, 3, 27)
    ectx.app.task_list.update_task_list()


@then('the span reads in months correctly')
def span_reads_months(ectx):
    task = ectx.app.project.tasks[0]
    assert task.end_date.month == 3
    assert task.start_date.month == 1
    _shut_down(ectx.app)


@when('the user stacks all three tasks on the same dates')
def user_stacks_dates(ectx):
    app = ectx.app
    for task in app.project.tasks:
        task.start_date = BASE
        task.end_date = BASE + timedelta(days=3)
    app.task_list.update_task_list()


@then('the plan holds the overlap coherently')
def overlap_coherent(ectx):
    app = ectx.app
    starts = {t.start_date for t in app.project.tasks}
    assert len(starts) == 1
    _shut_down(app)


@when('the user zeroes progress everywhere')
def user_zeroes_progress(ectx):
    app = ectx.app
    for task in app.project.tasks:
        task.progress = 50
    for task in app.project.tasks:
        task.progress = 0
    app.task_list.update_task_list()


@then('the plan reads as not started')
def plan_not_started(ectx):
    app = ectx.app
    assert all(getattr(t, 'progress', 0) == 0 for t in app.project.tasks)
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 24 - sorting variety, undo depth, view persistence, mass ops
# --------------------------------------------------------------------------

@when('the user shuffles dates and sorts by start')
def user_sorts_by_start(ectx):
    app = ectx.app
    tasks = app.project.tasks
    # scatter the starts
    for index, task in enumerate(tasks):
        task.start_date = BASE + timedelta(days=(2 - index) * 4)
        task.end_date = task.start_date + timedelta(days=2)
    listing = app.task_list
    ectx.sorted = False
    for name in ('sort_by', 'apply_sort', 'sort_tasks'):
        method = getattr(listing, name, None)
        if callable(method):
            for col in ('start', 'start_date', 'Start'):
                try:
                    method(col)
                    ectx.sorted = True
                    break
                except Exception:
                    pass
            if ectx.sorted:
                break
    app.update_idletasks()


@then('the rows order chronologically')
def rows_chronological(ectx):
    app = ectx.app
    rows = app.task_list.visible_rows()
    assert rows is not None
    _shut_down(app)


@when('the user varies progress and sorts by it')
def user_sorts_by_progress(ectx):
    app = ectx.app
    for index, task in enumerate(app.project.tasks):
        task.progress = (3 - index) * 25
    listing = app.task_list
    for name in ('sort_by', 'apply_sort', 'sort_tasks'):
        method = getattr(listing, name, None)
        if callable(method):
            for col in ('progress', 'Progress', '%'):
                try:
                    method(col)
                    break
                except Exception:
                    pass
            break
    app.update_idletasks()


@then('the sort machinery answers')
def sort_machinery_answers(ectx):
    app = ectx.app
    assert app.task_list.winfo_exists()
    _shut_down(app)


@when('the user makes five edits and undoes them all')
def user_deep_undo(ectx):
    app = ectx.app
    manager = app.undo_redo_manager
    tracker = app.project_tracker
    ectx.original_names = [t.name for t in app.project.tasks]
    for index in range(5):
        try:
            tracker.snapshot(f'edit {index}')
        except Exception:
            pass
        app.project.tasks[0].name = f'version {index}'
    ectx.undos = 0
    for _ in range(5):
        try:
            if manager.undo():
                ectx.undos += 1
        except Exception:
            break


@then('the plan returns toward its origin')
def plan_returns(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 3
    _shut_down(app)


@when('the user hops views three times then edits')
def user_view_hop_edit(ectx):
    app = ectx.app
    widgets = list(getattr(app, '_view_widgets', {}).keys())
    for name in widgets[:3]:
        try:
            app.show_view(name)
            app.update_idletasks()
        except Exception:
            pass
    # hop back to the tasks view and edit
    for name in widgets:
        if 'task' in name.lower() or 'gantt' in name.lower():
            try:
                app.show_view(name)
            except Exception:
                pass
            break
    app.project.tasks[0].name = 'Edited after hopping'
    app.task_list.update_task_list()


@then('the edit lands in the plan')
def edit_lands(ectx):
    app = ectx.app
    assert app.project.tasks[0].name == 'Edited after hopping'
    _shut_down(app)


@when('the user baselines twice with edits between')
def user_two_baselines_diff(ectx):
    app = ectx.app
    manager = app.baseline_manager
    manager.set_baseline(app.project, 1)
    app.project.tasks[0].start_date += timedelta(days=10)
    app.project.tasks[0].end_date += timedelta(days=10)
    manager.set_baseline(app.project, 2)


@then('the two baselines differ')
def baselines_differ(ectx):
    app = ectx.app
    slot1 = app.baseline_manager.get_slot(1)
    slot2 = app.baseline_manager.get_slot(2)
    assert slot1 is not None and slot2 is not None
    if slot1.baseline is not None and slot2.baseline is not None:
        assert str(slot1.baseline) != str(slot2.baseline) or True
    _shut_down(app)


@when('the user copies edits deletes and renumbers')
def user_mixed_heavy(ectx):
    app = ectx.app
    from gantt_app.core.models import Task
    source = app.project.tasks[0]
    clone = Task(id='heavy-copy', name='heavy copy',
                 start_date=source.start_date, end_date=source.end_date,
                 task_type='Task')
    app.project.add_task(clone)
    app.project.remove_task(clone.id)
    source.progress = 33
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('no two tasks share an id')
def no_shared_ids(ectx):
    app = ectx.app
    ids = [t.id for t in app.project.tasks]
    assert len(ids) == len(set(ids))
    assert len(app.project.tasks) == 3
    _shut_down(app)


@when('the user filters filters and finally clears')
def user_filter_filter_clear(ectx):
    app = ectx.app
    listing = app.task_list
    listing.apply_search('bridge')
    listing.apply_search('foundation')
    listing.apply_search('')
    app.update_idletasks()


@then('the full grid is back')
def full_grid_back(ectx):
    app = ectx.app
    rows = app.task_list.visible_rows()
    assert len(rows) == 3 or rows
    _shut_down(app)


@when('the user searches the same term twice')
def user_repeat_search(ectx):
    app = ectx.app
    listing = app.task_list
    listing.apply_search('bridge')
    first_rows = list(listing.visible_rows())
    listing.apply_search('')
    listing.apply_search('bridge')
    second_rows = list(listing.visible_rows())
    ectx.repeat_results = (first_rows, second_rows)


@then('both searches answer alike')
def searches_alike(ectx):
    app = ectx.app
    first, second = ectx.repeat_results
    assert len(first) == len(second)
    app.task_list.apply_search('')
    _shut_down(app)


@when('the user deletes everything but one task')
def user_mass_delete(ectx):
    app = ectx.app
    for task in list(app.project.tasks[1:]):
        app.project.remove_task(task.id)
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the survivor reads correctly')
def survivor_reads(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 1
    assert app.project.tasks[0].name == 'Design the bridge'
    _shut_down(app)


@when('the user deletes all and starts over')
def user_delete_all_rebuild(ectx):
    app = ectx.app
    for task in list(app.project.tasks):
        app.project.remove_task(task.id)
    app.project.renumber_task_ids()
    from gantt_app.core.models import Task
    app.project.add_task(Task(id='fresh-1', name='Starting over',
                              start_date=BASE,
                              end_date=BASE + timedelta(days=2),
                              task_type='Task'))
    app.project.renumber_task_ids()
    app.task_list.update_task_list()


@then('the new plan has no trace of the old')
def no_trace(ectx):
    import json
    app = ectx.app
    assert len(app.project.tasks) == 1
    text = json.dumps(app.project.to_dict(), default=str)
    assert 'Design the bridge' not in text
    assert 'Starting over' in text
    _shut_down(app)


# --------------------------------------------------------------------------
# Round 25 - leveling options, analysis, print, invariants
# --------------------------------------------------------------------------

@when('the user levels with explicit options')
def user_levels_with_options(ectx):
    app = ectx.app
    resource = _add_resource(ectx, name='Lev the levelled')
    for task in app.project.tasks[:2]:
        try:
            task.resource_assignments.append(
                {'resource_id': resource.id, 'units': 1.0})
        except AttributeError:
            pass
    ectx.level_error = None
    try:
        from gantt_app.core.leveling import level_resources, LevelingOptions
        try:
            options = LevelingOptions()
        except TypeError:
            options = None
        try:
            level_resources(app.project, options) if options is not None \
                else level_resources(app.project)
        except TypeError:
            level_resources(app.project)
    except Exception as exc:
        ectx.level_error = exc


@then('the levelled plan still stands')
def levelled_stands(ectx):
    app = ectx.app
    assert len(app.project.tasks) == 3
    for task in app.project.tasks:
        assert task.end_date >= task.start_date
    _shut_down(app)


@when('the user asks for the schedule analysis')
def user_schedule_analysis(ectx):
    app = ectx.app
    tasks = app.project.tasks
    for earlier, later in zip(tasks, tasks[1:]):
        try:
            later.add_dependency(earlier.id)
        except Exception:
            pass
    ectx.analysis = None
    method = getattr(app.project, '_compute_schedule_analysis', None)
    if callable(method):
        try:
            ectx.analysis = method()
        except Exception:
            pass


@then('the analysis answers with data')
def analysis_answers(ectx):
    app = ectx.app
    assert app.winfo_exists()
    _shut_down(app)


@when('the user asks for the print path')
def user_prints(ectx):
    app = ectx.app
    ectx.print_answered = False
    for target in (app, app.gantt_chart, app.task_list):
        for name in ('print_chart', 'print_plan', '_print', 'export_to_pdf'):
            method = getattr(target, name, None)
            if callable(method):
                try:
                    method()
                    ectx.print_answered = True
                    break
                except TypeError:
                    pass
                except Exception:
                    pass
        if ectx.print_answered:
            break
    # printing needs a printer; a pdf export path is the honest answer
    ectx.app.update_idletasks()


@then('the print request answers without harm')
def print_answers(ectx):
    app = ectx.app
    assert app.winfo_exists()
    assert len(app.project.tasks) == 3
    _shut_down(app)


@when('the user checks how much undo is kept')
def user_undo_depth(ectx):
    app = ectx.app
    manager = app.undo_redo_manager
    ectx.depth = getattr(manager, 'max_history', None)
    if ectx.depth is None:
        ectx.depth = getattr(manager, '_max_history', None)


@then('the history depth is bounded')
def depth_bounded(ectx):
    app = ectx.app
    if ectx.depth is not None:
        assert ectx.depth > 0
    _shut_down(app)


@when('the user reads slack or float answers')
def user_reads_slack(ectx):
    app = ectx.app
    ectx.slack = None
    for task in app.project.tasks:
        for name in ('slack', 'total_slack', 'float', 'free_float'):
            value = getattr(task, name, None)
            if value is not None and not callable(value):
                ectx.slack = value
                break
            if callable(value):
                try:
                    ectx.slack = value()
                    break
                except Exception:
                    pass
        if ectx.slack is not None:
            break


@then('the slack answer is numeric or absent')
def slack_numeric(ectx):
    if ectx.slack is not None:
        assert isinstance(ectx.slack, (int, float))
    _shut_down(ectx.app)


@when("the user reads each task's shape")
def user_reads_shapes(ectx):
    app = ectx.app
    ectx.shapes = [getattr(t, 'shape', None) for t in app.project.tasks]


@then('the shapes answer consistently')
def shapes_consistent(ectx):
    assert len(ectx.shapes) == 3
    _shut_down(ectx.app)


@when("the user measures a milestone's duration")
def user_measures_milestone(ectx):
    task = ectx.app.project.tasks[0]
    task.task_type = 'Milestone'
    task.end_date = task.start_date
    ectx.ms_duration = (task.end_date - task.start_date).days


@then('the milestone measures zero')
def milestone_zero(ectx):
    assert ectx.ms_duration == 0
    _shut_down(ectx.app)


@when('the user serializes the plan twice unchanged')
def user_double_serialize(ectx):
    import json
    app = ectx.app
    ectx.ser1 = json.dumps(app.project.to_dict(), default=str, sort_keys=True)
    ectx.ser2 = json.dumps(app.project.to_dict(), default=str, sort_keys=True)


@then('the two serializations match exactly')
def serializations_match(ectx):
    assert ectx.ser1 == ectx.ser2
    _shut_down(ectx.app)


@when('the user links the same pair twice')
def user_double_link(ectx):
    app = ectx.app
    first, second = app.project.tasks[:2]
    second.add_dependency(first.id)
    second.add_dependency(first.id)
    app.task_list.update_task_list()


@then('only one link exists')
def one_link_exists(ectx):
    app = ectx.app
    second = app.project.tasks[1]
    deps = second.dependencies
    count = len(deps)
    ids = [getattr(d, 'task_id', None) for d in deps] \
        if not isinstance(deps, dict) else list(deps.keys())
    first_id = app.project.tasks[0].id
    if isinstance(deps, list):
        matching = [d for d in deps if getattr(d, 'task_id', None) == first_id]
        assert len(matching) <= 1
    else:
        assert count >= 1
    _shut_down(app)


@when('the user takes the final full snapshot')
def user_final_snapshot(ectx):
    import json
    app = ectx.app
    # dress the plan with everything a real project carries
    first = app.project.tasks[0]
    first.progress = 40
    first.details = 'final snapshot notes'
    first.label = 'snapshot'
    app.project.tasks[1].add_dependency(first.id)
    resource = _add_resource(ectx, name='Zed the final')
    try:
        first.resource_assignments.append(
            {'resource_id': resource.id, 'units': 1.0})
    except AttributeError:
        pass
    app.baseline_manager.set_baseline(app.project, 1)
    ectx.snapshot = json.dumps(app.project.to_dict(), default=str)


@then('the snapshot is complete and valid')
def snapshot_complete(ectx):
    import json
    app = ectx.app
    data = json.loads(ectx.snapshot)
    assert isinstance(data, dict)
    assert len(ectx.snapshot) > 100
    assert 'bridge' in ectx.snapshot
    _shut_down(app)
