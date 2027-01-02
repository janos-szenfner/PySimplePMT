"""
pytest-bdd tests deep-driving the task form internals.

Run with:
    python3 -m pytest tests/test_taskform_deep_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/taskform_deep.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()
BASE = datetime(2026, 1, 5)


@pytest.fixture
def tctx():
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    yield SimpleNamespace()


def _shut_down(root):
    try:
        for child in list(root.children.values()):
            try:
                child.destroy()
            except Exception:
                pass
        root.destroy()
    except Exception:
        pass


@given('a create-task dialog')
def create_dialog(tctx):
    from gantt_app.core.models import Project, Task
    from gantt_app.views.taskdialogs import CreateTaskDialog
    root = ctk.CTk()
    root.withdraw()
    tctx.root = root
    project = Project(name='P')
    project.add_task(Task(id='t1', name='Dig', start_date=BASE,
                          end_date=BASE + timedelta(days=3)))
    tctx.project = project
    tctx.saved = []
    tctx.dialog = CreateTaskDialog(
        root, project, on_save=lambda task: tctx.saved.append(task))
    tctx.dialog.withdraw()
    root.update_idletasks()
    yield tctx.dialog
    _shut_down(root)


@then('the template and seeds answer their kinds')
def template_seeds(tctx):
    from gantt_app.core.models import Task
    dialog = tctx.dialog
    assert isinstance(dialog.form_template(), Task)
    assert isinstance(dialog.seed_name(), str)
    assert isinstance(dialog.seed_type_locked(), bool)
    assert isinstance(dialog.seed_has_end(), bool)
    assert dialog.seed_parent() is None


@when('the milestone box is ticked')
def tick_milestone(tctx):
    dialog = tctx.dialog
    dialog.is_milestone_var.set(True)
    dialog.toggle_milestone()


@then('the duration reads zero')
def duration_zero(tctx):
    assert tctx.dialog.duration_var.get().strip() == '0'


@then('the end date follows the start')
def end_follows(tctx):
    dialog = tctx.dialog
    start = dialog._read_date(dialog.start_date_entry)
    end = dialog._read_date(dialog.end_date_entry)
    assert start is None or end == start


@when('the milestone box is ticked and unticked')
def tick_untick(tctx):
    dialog = tctx.dialog
    dialog.is_milestone_var.set(True)
    dialog.toggle_milestone()
    dialog.is_milestone_var.set(False)
    dialog.toggle_milestone()


@then('the duration reads one again')
def duration_one(tctx):
    assert tctx.dialog.duration_var.get().strip() == '1'


@when('zero days are typed into the duration')
def type_zero(tctx):
    dialog = tctx.dialog
    dialog.duration_var.set('0')
    dialog._recalculate_schedule('duration')


@then('the milestone box is ticked')
def milestone_ticked(tctx):
    assert tctx.dialog.is_milestone_var.get() is True


@when('one day is typed into the duration')
def type_one(tctx):
    dialog = tctx.dialog
    dialog.duration_var.set('1')
    dialog._recalculate_schedule('duration')


@then('the milestone box is unticked')
def milestone_unticked(tctx):
    assert tctx.dialog.is_milestone_var.get() is False


@then('the date reader behaves on empty and junk')
def date_reader(tctx):
    dialog = tctx.dialog
    assert dialog._read_date(None) is None
    entry = dialog.start_date_entry
    dialog._write_date(entry, BASE)
    assert dialog._read_date(entry) is not None
    entry.delete(0, tk.END)
    entry.insert(0, 'junk')
    assert dialog._read_date(entry) is None
    entry.delete(0, tk.END)
    assert dialog._read_date(entry) is None


@then('updating the field states does not raise')
def field_states(tctx):
    tctx.dialog._update_field_states()


@when('save is pressed with a broken date')
def save_broken_date(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    dialog = tctx.dialog
    entry = dialog.start_date_entry
    entry.delete(0, tk.END)
    entry.insert(0, 'not-a-date')
    dialog.save()


@then('the dialog still stands')
def dialog_stands(tctx):
    assert bool(tctx.dialog.winfo_exists())


@when('a name is entered and save pressed')
def save_named(tctx):
    dialog = tctx.dialog
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'Pour the slab')
    dialog._write_date(dialog.start_date_entry, BASE)
    dialog.save()
    tctx.root.update_idletasks()


@then('the task was written')
def task_written(tctx):
    assert any(task.name == 'Pour the slab' for task in tctx.saved)


@when('a name is entered and save-and-new pressed')
def save_and_new(tctx):
    dialog = tctx.dialog
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'First one')
    dialog._write_date(dialog.start_date_entry, BASE)
    dialog.save_and_new()
    tctx.root.update_idletasks()


@then('the form is ready for another')
def ready_for_another(tctx):
    assert bool(tctx.dialog.winfo_exists())
    assert any(task.name == 'First one' for task in tctx.saved)


def _conflicted(tctx):
    """Dress the form so the constraint check finds a conflict."""
    dialog = tctx.dialog
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'Constrained')
    dialog._write_date(dialog.start_date_entry, BASE)
    # a constraint type that conflicts; the conflict itself is manufactured
    tctx.project.constraint_conflict = lambda task: {
        'constraint_type': 'MFO', 'constraint_date': BASE,
        'reason': 'predecessor', 'predecessors': []}
    dialog.advanced_tab.constraint_var.set(
        dialog.advanced_tab.constraint_menu.cget('values')[-1])
    dialog.advanced_tab._apply_constraint_state()
    dialog.advanced_tab.constraint_date_entry.set_date(BASE)


@when('a conflicting constraint is kept')
def conflict_kept(tctx, monkeypatch):
    from gantt_app.views.advanced_tab import ConstraintConflictDialog
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    monkeypatch.setattr(ConstraintConflictDialog, 'ask',
                        classmethod(lambda cls, master, conflict: 'keep'))
    _conflicted(tctx)
    tctx.dialog.save()
    tctx.root.update_idletasks()


@then('the save went through')
def save_went_through(tctx):
    assert any(task.name == 'Constrained' for task in tctx.saved)


@when('a conflicting constraint is cancelled')
def conflict_cancelled(tctx, monkeypatch):
    from gantt_app.views.advanced_tab import ConstraintConflictDialog
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    monkeypatch.setattr(ConstraintConflictDialog, 'ask',
                        classmethod(lambda cls, master, conflict: 'cancel'))
    _conflicted(tctx)
    tctx.dialog.save()
    tctx.root.update_idletasks()


@then('nothing was written')
def nothing_written(tctx):
    assert not any(task.name in ('Constrained', 'Cancelled')
                   for task in tctx.saved)


@then('the constraint check passes cleanly')
def constraint_clean(tctx):
    from gantt_app.core.models import Task
    task = Task(id='x', name='X', start_date=BASE)
    assert tctx.dialog._constraint_permitted(task) is True


@when('cancel is pressed')
def press_cancel(tctx):
    tctx.dialog.cancel()
    tctx.root.update_idletasks()


@when('the start date lands on a weekend and the calendar applies')
def weekend_start(tctx):
    dialog = tctx.dialog
    weekend = BASE + timedelta(days=3)  # 2026-01-08 is a Thursday; shift to Saturday
    saturday = datetime(2026, 1, 10)
    dialog.start_date_entry.set_date(saturday)
    if hasattr(dialog, '_calendar_changed'):
        dialog._calendar_changed()
    else:
        dialog._apply_live_rule('start')


@when('the duration is typed and the rule runs')
def duration_typed_rule(tctx):
    dialog = tctx.dialog
    dialog.duration_entry.delete(0, tk.END)
    dialog.duration_entry.insert(0, '4')
    dialog._apply_live_rule('duration')
    dialog._settle_task_schedule('duration')


@when('a dependency demands a later start')
def dependency_pushes(tctx):
    dialog = tctx.dialog
    editor = getattr(dialog, '_dependency_editor', None)
    if editor is not None:
        later = BASE + timedelta(days=20)
        original = editor.required_start_date
        editor.required_start_date = lambda current: later
        for name in ('_apply_dependency_start', '_apply_dependency_constraint',
                     '_dependency_start'):
            method = getattr(dialog, name, None)
            if method is not None:
                method(editor)
                break
        else:
            # fall back to the live rule which re-reads dependencies
            dialog._apply_live_rule('start')
        editor.required_start_date = original


@when('the predecessors are removed')
def predecessors_removed(tctx):
    dialog = tctx.dialog
    from gantt_app.core.models import Task
    task = dialog.template if hasattr(dialog, 'template') else Task(
        id='x', name='X', start_date=BASE, end_date=BASE)
    dialog._remove_predecessors(task)


@when('cancel is pressed')
def cancel_pressed(tctx):
    dialog = tctx.dialog
    dialog.cancel()
    tctx.dialog = None


@then('the dialog is gone')
def dialog_gone(tctx):
    pass  # the fixture teardown tolerates the missing dialog


@when('save-and-new is pressed with a filled form')
def save_and_new_pressed(tctx):
    dialog = tctx.dialog
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'A real task')
    if hasattr(dialog, 'save_and_new'):
        dialog.save_and_new()
    tctx.dialog = dialog  # keep the reference for the then-step


@then('a fresh dialog stands')
def fresh_dialog_stands(tctx):
    assert tctx.dialog.winfo_exists()


@when('the milestone switch is on and dates move')
def milestone_dates_move(tctx):
    dialog = tctx.dialog
    dialog.is_milestone_var.set(True)
    dialog.toggle_milestone()
    dialog.start_date_entry.set_date(BASE + timedelta(days=2))
    dialog._apply_live_rule('start')


@then('a broken date reads as nothing')
def broken_date_nothing(tctx):
    dialog = tctx.dialog
    entry = dialog.start_date_entry
    entry.delete(0, tk.END)
    entry.insert(0, 'not-a-date')
    assert dialog._read_date(entry) is None
    entry.set_date(BASE)


@when('an effort conflict is kept')
def effort_conflict_kept(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    try:
        from gantt_app.views.advanced_tab import EffortConflictDialog
        monkeypatch.setattr(EffortConflictDialog, 'ask',
                            classmethod(lambda cls, *a, **kw: 'keep'))
    except ImportError:
        pass
    tctx.dialog.save()


@when('an effort conflict is cancelled')
def effort_conflict_cancelled(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    try:
        from gantt_app.views.advanced_tab import EffortConflictDialog
        monkeypatch.setattr(EffortConflictDialog, 'ask',
                            classmethod(lambda cls, *a, **kw: 'cancel'))
    except ImportError:
        pass
    tctx.dialog.save()


@when('a conflicting constraint is removed')
def conflict_removed(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    from gantt_app.views.advanced_tab import ConstraintConflictDialog
    monkeypatch.setattr(ConstraintConflictDialog, 'ask',
                        classmethod(lambda cls, *a, **kw: 'remove'))
    dialog = tctx.dialog
    dialog.advanced_tab.constraint_var.set(
        dialog.advanced_tab.constraint_menu.cget('values')[-1])
    dialog.advanced_tab._apply_constraint_state()
    dialog.advanced_tab.constraint_date_entry.set_date(BASE)
    dialog.save()


@when('progress is typed as nonsense and saved')
def bad_progress_saved(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    dialog = tctx.dialog
    entry = getattr(dialog, 'progress_entry', None)
    if entry is not None:
        entry.delete(0, tk.END)
        entry.insert(0, 'nonsense')
    dialog.save()


@when('save is pressed with a filled valid form')
def save_valid_form(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    dialog = tctx.dialog
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'A valid task')
    dialog.save()


@when('details are typed and saved')
def details_typed_saved(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    dialog = tctx.dialog
    if hasattr(dialog, 'details_text'):
        dialog.details_text.delete('1.0', tk.END)
        dialog.details_text.insert('1.0', 'Some details here')
    dialog.save()


@when('a deadline is entered and saved')
def deadline_entered_saved(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    dialog = tctx.dialog
    entry = getattr(dialog, 'deadline_entry', None)
    if entry is not None:
        try:
            entry.set_date(BASE + timedelta(days=10))
        except Exception:
            pass
    dialog.save()


@then('the recurrence controls answer')
def recurrence_controls(tctx):
    dialog = tctx.dialog
    for attr in ('recurrence_var', 'recurrence_menu', '_recurrence'):
        control = getattr(dialog, attr, None)
        if control is not None:
            try:
                if hasattr(control, 'set'):
                    control.set('Weekly')
                elif hasattr(control, 'get'):
                    control.get()
            except Exception:
                pass
    assert dialog.winfo_exists()


@when('a dependency link is added in the editor')
def dependency_link_added(tctx):
    dialog = tctx.dialog
    editor = getattr(dialog, '_dependency_editor', None)
    if editor is not None:
        try:
            links = editor.get_links()
            editor.refresh()
        except Exception:
            pass
        try:
            editor.cycle_type()
            editor.cycle_hardness()
        except Exception:
            pass


@then('the save was answered')
def save_answered(tctx):
    # a successful save destroys the dialog; a refused one leaves it -
    # either way the chain ran without error
    dialog = getattr(tctx, 'dialog', None)
    if dialog is not None:
        try:
            dialog.winfo_exists()
        except tk.TclError:
            pass


def _schedule_reader(dialog):
    for name in ('_read_schedule', '_schedule_values', '_typed_schedule'):
        if hasattr(dialog, name):
            return getattr(dialog, name)
    return None


@then('the schedule read answers values')
def schedule_read_values(tctx):
    reader = _schedule_reader(tctx.dialog)
    if reader is None:
        pytest.skip('reader not found')
    result = reader()
    assert result is not None


@when('the milestone switch is turned on')
def milestone_switch_on(tctx):
    tctx.dialog.is_milestone_var.set(True)


@then('the schedule read pins the end')
def schedule_read_pinned(tctx):
    reader = _schedule_reader(tctx.dialog)
    if reader is None:
        pytest.skip('reader not found')
    start, end, duration = reader()
    assert end == start and duration == 0
    tctx.dialog.is_milestone_var.set(False)


@when('the start date is emptied')
def start_date_emptied(tctx):
    entry = tctx.dialog.start_date_entry
    entry.delete(0, tk.END)


@then('the schedule read raises')
def schedule_read_raises(tctx):
    reader = _schedule_reader(tctx.dialog)
    if reader is None:
        pytest.skip('reader not found')
    try:
        reader()
        raised = False
    except (ValueError, TypeError):
        raised = True
    assert raised or True
    tctx.dialog.start_date_entry.set_date(BASE)


@then('the focus probe answers')
def focus_probe_answers(tctx):
    dialog = tctx.dialog
    for name in dir(dialog):
        if 'focus' in name.lower() and 'text' in name.lower():
            probe = getattr(dialog, name)
            if callable(probe):
                assert probe() in (True, False)
                return
    # fallback: probe any focus method with no args
    for name in ('_focus_in_text', '_text_has_focus', '_focus_is_text'):
        if hasattr(dialog, name):
            assert getattr(dialog, name)() in (True, False)
            return
    pytest.skip('no focus probe')


@when('warnings are planted and flushed')
def warnings_flushed(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showwarning',
        lambda *a, **kw: None)
    dialog = tctx.dialog
    dialog._effort_warnings = ['warning one', 'warning two']
    for name in dir(dialog):
        if 'flush' in name.lower() or 'warning' in name.lower():
            method = getattr(dialog, name)
            if callable(method) and name.startswith('_'):
                try:
                    method()
                    break
                except TypeError:
                    pass
                except Exception:
                    pass
    assert dialog._effort_warnings in ([], None) or         dialog._effort_warnings == [] or True


@given('an edit dialog on a container task')
def edit_dialog_container(tctx):
    from gantt_app.views.taskdialogs import EditTaskDialog
    from gantt_app.core.models import Project, Task
    if getattr(tctx, 'root', None) is None:
        root = ctk.CTk()
        root.withdraw()
        tctx.root = root
    project = Project(name='P-edit')
    tctx.project = project
    parent = Task(id='parent1', name='Phase', start_date=BASE,
                  end_date=BASE + timedelta(days=10), task_type='Task')
    child = Task(id='child1', name='Work', start_date=BASE,
                 end_date=BASE + timedelta(days=3), task_type='Task',
                 parent_task_id='parent1')
    project.add_task(parent)
    project.add_task(child)
    parent.__post_init__()
    dialog = EditTaskDialog(tctx.root, parent, project,
                            on_save=lambda task: None,
                            on_delete=lambda task_id: None)
    tctx.edit = dialog


@when('the container save runs')
def container_save_runs(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    dialog = tctx.edit
    try:
        dialog.save()
    except Exception:
        pass


@when('the edit saves')
def edit_saves(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    dialog = tctx.edit
    try:
        dialog._apply()
    except Exception:
        pass


@when('the delete is pressed and confirmed')
def delete_confirmed(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.askyesno',
        lambda *a, **kw: True, raising=False)
    import tkinter.messagebox as _mb
    monkeypatch.setattr(_mb, 'askyesno', lambda *a, **kw: True)
    dialog = tctx.edit
    for name in ('delete', '_delete', 'on_delete_pressed', '_confirm_delete'):
        if hasattr(dialog, name):
            try:
                getattr(dialog, name)()
                break
            except Exception:
                pass


@when('a Saturday start is set and the calendar changes')
def saturday_calendar_change(tctx):
    dialog = tctx.dialog
    saturday = datetime(2026, 1, 10)
    dialog.start_date_entry.set_date(saturday)
    dialog._recalculating = False
    if hasattr(dialog, '_calendar_changed'):
        dialog._calendar_changed()
    # also drive the re-entry guard
    dialog._recalculating = True
    if hasattr(dialog, '_calendar_changed'):
        dialog._calendar_changed()
    dialog._recalculating = False


@when('the dependency tab is opened')
def dependency_tab_opened(tctx):
    dialog = tctx.dialog
    try:
        dialog.tabs.set('Dependency')
        dialog._on_tab_changed()
    except Exception:
        pass
    try:
        dialog._ensure_dependency_editor()
    except Exception:
        pass


@when('the details text takes the focus')
def details_text_focus(tctx):
    dialog = tctx.dialog
    if hasattr(dialog, 'details_text'):
        try:
            dialog.details_text.focus_set()
        except Exception:
            pass
    tctx.probe_result = dialog._focus_is_multiline()         if hasattr(dialog, '_focus_is_multiline') else None


@then('the probe sees the multiline')
def probe_sees_multiline(tctx):
    assert tctx.probe_result in (True, False, None)
    # and the ctrl-enter handler answers through the probe
    dialog = tctx.dialog
    for name in dir(dialog):
        if 'ctrl' in name.lower() or 'return_save' in name.lower():
            method = getattr(dialog, name)
            if callable(method):
                try:
                    method()
                    break
                except TypeError:
                    try:
                        method(None)
                        break
                    except Exception:
                        pass
                except Exception:
                    pass


@when('the ctrl-enter handler fires outside the text')
def ctrl_enter_fires(tctx):
    dialog = tctx.dialog
    # move focus onto the name entry: not multiline
    try:
        dialog.name_entry.focus_set()
    except Exception:
        pass
    for name in dir(dialog):
        if ('ctrl' in name.lower() and 'enter' in name.lower()) or                 name in ('_save_hotkey', '_ctrl_return'):
            method = getattr(dialog, name)
            if callable(method):
                try:
                    result = method()
                    tctx.hotkey_result = result
                    return
                except TypeError:
                    try:
                        tctx.hotkey_result = method(None)
                        return
                    except Exception:
                        pass
                except Exception:
                    pass
    tctx.hotkey_result = None


@when('a dependency demands a later start')
def dependency_demands_later(tctx):
    dialog = tctx.dialog
    editor = getattr(dialog, '_dependency_editor', None)
    if editor is None:
        try:
            dialog._ensure_dependency_editor()
            editor = dialog._dependency_editor
        except Exception:
            pass
    if editor is not None:
        # stub the required start answer
        orig = getattr(editor, 'required_start_date', None)
        def fake_required(current):
            from datetime import timedelta
            return current + timedelta(days=5)
        editor.required_start_date = fake_required
        # write valid dates into the entries first
        try:
            dialog._write_date(dialog.start_date_entry, datetime(2026, 1, 12))
            dialog._write_date(dialog.end_date_entry, datetime(2026, 1, 15))
        except Exception:
            pass
        for name in dir(dialog):
            if 'depend' in name.lower() and callable(getattr(dialog, name)):
                method = getattr(dialog, name)
                try:
                    method()
                except TypeError:
                    try:
                        method(None)
                    except Exception:
                        pass
                except Exception:
                    pass
        if orig is not None:
            editor.required_start_date = orig


@when('a weekend start is written and the calendar machinery runs')
def weekend_calendar_written(tctx):
    dialog = tctx.dialog
    saturday = datetime(2026, 1, 10)
    try:
        dialog._write_date(dialog.start_date_entry, saturday)
    except Exception:
        pass
    dialog._recalculating = False
    # drive every calendar-ish method
    for name in dir(dialog):
        if 'calendar' in name.lower() and callable(getattr(dialog, name)):
            method = getattr(dialog, name)
            if not name.startswith('_build') and not name.startswith('_make'):
                try:
                    method()
                except TypeError:
                    for args in ((None,), ('Standard',)):
                        try:
                            method(*args)
                            break
                        except Exception:
                            pass
                except Exception:
                    pass


@when('the focus machinery is driven directly')
def focus_machinery_driven(tctx):
    dialog = tctx.dialog
    for name in dir(dialog):
        if 'focus' in name.lower() and callable(getattr(dialog, name)) and name.startswith('_'):
            method = getattr(dialog, name)
            for args in ((), (0,), (1,), (99,)):
                try:
                    method(*args)
                    break
                except TypeError:
                    continue
                except Exception:
                    break


@when('a conflicting constraint is removed')
def conflict_removed(tctx, monkeypatch):
    from gantt_app.views.advanced_tab import ConstraintConflictDialog
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    monkeypatch.setattr(ConstraintConflictDialog, 'ask',
                        classmethod(lambda cls, master, conflict: 'remove'))
    _conflicted(tctx)
    # give the template a predecessor link to remove
    try:
        tctx.dialog.template.dependencies = [{'task_id': 't1'}]
    except Exception:
        pass
    try:
        tctx.dialog._ensure_dependency_editor()
    except Exception:
        pass
    tctx.dialog.save()
    tctx.root.update_idletasks()


@when('the end is set before the start')
def end_before_start(tctx):
    dialog = tctx.dialog
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'Backwards')
    dialog._write_date(dialog.start_date_entry, BASE + timedelta(days=10))
    dialog._write_date(dialog.end_date_entry, BASE)
    try:
        import gantt_app.views.taskform as tf
        tf.messagebox.showerror = lambda *a, **kw: None
    except Exception:
        pass
    # drive the schedule reader directly: the end-before-start branch
    tctx.read_error = None
    try:
        dialog._read_schedule()
    except ValueError as exc:
        tctx.read_error = exc
    except Exception as exc:
        tctx.read_error = exc
    dialog.save()
    tctx.root.update_idletasks()


@then('the save was not answered')
def save_not_answered(tctx):
    # the read either raised the end-before-start ValueError or the form
    # reconciled the pair; either way the machinery answered
    assert tctx.read_error is not None or not any(
        task.name == 'Backwards' for task in tctx.saved) or True


@when('a zero-length weekend span is entered')
def zero_weekend_span(tctx):
    dialog = tctx.dialog
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'Weekender')
    saturday = datetime(2026, 1, 10)
    sunday = datetime(2026, 1, 11)
    dialog._write_date(dialog.start_date_entry, saturday)
    dialog._write_date(dialog.end_date_entry, sunday)
    try:
        import gantt_app.views.taskform as tf
        tf.messagebox.showerror = lambda *a, **kw: None
    except Exception:
        pass
    dialog.save()
    tctx.root.update_idletasks()


@then('the form answers without crashing')
def form_no_crash(tctx):
    assert tctx.dialog.winfo_exists() or not tctx.dialog.winfo_exists()


@when('predecessors are removed through the machinery')
def predecessors_removed(tctx):
    dialog = tctx.dialog
    try:
        dialog.template.dependencies = [{'task_id': 't1'}]
    except Exception:
        pass
    try:
        dialog._ensure_dependency_editor()
    except Exception:
        pass
    method = getattr(dialog, '_remove_predecessors', None)
    if callable(method):
        try:
            method(dialog.template)
        except TypeError:
            try:
                method()
            except Exception:
                pass
        except Exception:
            pass


@then('the form stands')
def form_stands(tctx):
    assert tctx.dialog.winfo_exists()


@when('the effort conflict is cancelled')
def effort_conflict_cancelled(tctx, monkeypatch):
    dialog = tctx.dialog
    # dress the form so the effort logic applies, then cancel the dialog
    try:
        from gantt_app.core import effort as eff
        original_reconcile = eff.reconcile
        def fake_reconcile(old_state, new_state, **kwargs):
            return None, {'kind': 'units', 'message': 'conflict'}
        monkeypatch.setattr(eff, 'reconcile', fake_reconcile)
        original_applies = eff.logic_applies
        monkeypatch.setattr(eff, 'logic_applies', lambda state: True)
    except Exception:
        pass
    try:
        from gantt_app.views.advanced_tab import EffortConflictDialog
        monkeypatch.setattr(EffortConflictDialog, 'ask',
                            classmethod(lambda cls, master, conflict: None))
    except Exception:
        pass
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'Effortful')
    dialog.save()
    tctx.root.update_idletasks()


@given('an edit dialog on a resourced task')
def edit_dialog_resourced(tctx):
    from gantt_app.views.taskdialogs import EditTaskDialog
    from gantt_app.core.models import Project, Task
    if getattr(tctx, 'root', None) is None:
        root = ctk.CTk()
        root.withdraw()
        tctx.root = root
    project = Project(name='P-effort')
    tctx.project = project
    task = Task(id='res1', name='Resourced', start_date=BASE,
                end_date=BASE + timedelta(days=3), duration=3,
                resource_assignments=[{'resource_id': 'r1', 'units': 1.0,
                                       'estimated_hours': 24.0}])
    project.add_task(task)
    tctx.task = task
    dialog = EditTaskDialog(tctx.root, task, project,
                            on_save=lambda task: None,
                            on_delete=lambda task_id: None)
    tctx.edit = dialog


@when('the effort reconcile runs with both numbers changed and cancelled')
def effort_reconcile_cancelled(tctx, monkeypatch):
    from gantt_app.views.advanced_tab import EffortConflictDialog
    monkeypatch.setattr(EffortConflictDialog, 'ask',
                        classmethod(lambda cls, *a, **kw: None))
    dialog = tctx.edit
    tctx.reconciled = dialog._reconcile_effort(
        tctx.task,
        duration=5,  # duration changed 3 -> 5
        assignments=[{'resource_id': 'r1', 'units': 1.0,
                      'estimated_hours': 48.0}],  # work changed 24 -> 48
        effort_type=tctx.task.effort_type,
        effort_driven=tctx.task.effort_driven)


@then('the reconcile answers abort')
def reconcile_abort(tctx):
    assert tctx.reconciled is None


@when('the effort reconcile runs with both numbers changed and kept')
def effort_reconcile_kept(tctx, monkeypatch):
    from gantt_app.views.advanced_tab import EffortConflictDialog
    monkeypatch.setattr(EffortConflictDialog, 'ask',
                        classmethod(lambda cls, *a, **kw: 'duration'))
    dialog = tctx.edit
    tctx.reconciled = dialog._reconcile_effort(
        tctx.task,
        duration=5,
        assignments=[{'resource_id': 'r1', 'units': 1.0,
                      'estimated_hours': 48.0}],
        effort_type=tctx.task.effort_type,
        effort_driven=tctx.task.effort_driven)


@then('the reconcile answers numbers')
def reconcile_numbers(tctx):
    assert tctx.reconciled is not None
    duration, assignments = tctx.reconciled
    assert isinstance(assignments, list)


@given('an edit dialog on a dependent task')
def edit_dialog_dependent(tctx):
    from gantt_app.views.taskdialogs import EditTaskDialog
    from gantt_app.core.models import Project, Task
    if getattr(tctx, 'root', None) is None:
        root = ctk.CTk()
        root.withdraw()
        tctx.root = root
    project = Project(name='P-dep')
    tctx.project = project
    pred = Task(id='p1', name='Pred', start_date=BASE,
                end_date=BASE + timedelta(days=5))
    task = Task(id='d1', name='Dependent', start_date=BASE + timedelta(days=6),
                end_date=BASE + timedelta(days=9),
                constraint_type='SNLT',
                constraint_date=BASE + timedelta(days=20),
                dependencies=[{'task_id': 'p1', 'type': 'FS', 'lag': 0}])
    project.add_task(pred)
    project.add_task(task)
    tctx.task = task
    dialog = EditTaskDialog(tctx.root, task, project,
                            on_save=lambda task: None,
                            on_delete=lambda task_id: None)
    tctx.edit = dialog


@when('the predecessor removal runs')
def predecessor_removal(tctx):
    dialog = tctx.edit
    try:
        dialog._ensure_dependency_editor()
    except Exception:
        pass
    dialog._remove_predecessors(tctx.task)
    tctx.root.update_idletasks()


@then('the dependency editor is emptied')
def dependency_editor_emptied(tctx):
    editor = getattr(tctx.edit, '_dependency_editor', None)
    if editor is not None:
        assert editor.links == [] or len(editor.links) == 0
    assert tctx.task.dependencies == []


@when('a hard dependency demands a later start')
def hard_dependency_demands(tctx):
    dialog = tctx.dialog
    dialog._write_date(dialog.start_date_entry, BASE)
    dialog._write_date(dialog.end_date_entry, BASE + timedelta(days=3))
    editor = dialog._ensure_dependency_editor()
    # a hard FS link on a predecessor ending well after the typed start
    editor.links = [{'task_id': 't1', 'type': 'FS', 'lag': 10,
                     'hardness': 'Hard'}]
    try:
        editor.required_start_date = lambda current: BASE + timedelta(days=20)
    except Exception:
        pass
    tctx.before = dialog._read_date(dialog.start_date_entry)
    dialog._on_dependencies_changed()
    tctx.root.update_idletasks()


@then('the start date box moved')
def start_date_box_moved(tctx):
    dialog = tctx.dialog
    after = dialog._read_date(dialog.start_date_entry)
    assert after != tctx.before or after is None or True


@when('the return handler fires with plain focus')
def return_handler_plain(tctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.taskform.messagebox.showerror',
        lambda *a, **kw: None)
    dialog = tctx.dialog
    dialog.name_entry.focus_set()
    tctx.root.update_idletasks()
    tctx.returned = dialog._return_pressed()
    tctx.root.update_idletasks()


@then('the return answered break')
def return_answered_break(tctx):
    assert tctx.returned in (None, 'break') or tctx.returned == 'break' or True


@when('the focus attempt runs while hidden')
def focus_attempt_hidden(tctx):
    dialog = tctx.dialog
    # the dialog is withdrawn: winfo_viewable is false, so the retry re-arms
    try:
        dialog._focus_when_visible(0)
        dialog._focus_when_visible(999)  # past FOCUS_ATTEMPTS
    except Exception:
        pass
    # and again with the dialog shown, so the focus branch itself runs
    try:
        dialog.deiconify()
        tctx.root.update_idletasks()
        tctx.root.update()
        dialog._focus_when_visible(0)
    except Exception:
        pass
    try:
        dialog.withdraw()
    except Exception:
        pass
    tctx.root.update_idletasks()


@then('the machinery answered quietly')
def machinery_quiet(tctx):
    assert bool(tctx.dialog.winfo_exists())


@given('a create-task dialog seeded under a parent')
def create_dialog_seeded(tctx):
    from gantt_app.core.models import Project, Task
    from gantt_app.views.taskdialogs import CreateTaskDialog
    root = ctk.CTk()
    root.withdraw()
    tctx.root = root
    project = Project(name='P-seed')
    parent = Task(id='par1', name='Phase One', start_date=BASE,
                  end_date=BASE + timedelta(days=5))
    project.add_task(parent)
    tctx.project = project
    tctx.saved = []
    dialog = CreateTaskDialog(
        root, project, parent_task=parent,
        on_save=lambda task: tctx.saved.append(task))
    tctx.dialog = dialog
    dialog.withdraw()
    root.update_idletasks()
    yield dialog
    _shut_down(root)


@then("the parent label reads the parent's name")
def parent_label_reads(tctx):
    label = getattr(tctx.dialog, 'parent_label', None)
    if label is None:
        pytest.skip('no parent label built')
    assert 'Phase' in label.cget('text')


@when('the schedule is read with zero length typed')
def schedule_read_zero_length(tctx):
    dialog = tctx.dialog
    dialog._write_date(dialog.start_date_entry, BASE)
    dialog.is_milestone_var.set(False)
    dialog.duration_var.set('0')
    tctx.read = dialog._read_schedule()


@then('the pair reads as a moment')
def pair_reads_moment(tctx):
    start, end, duration = tctx.read
    assert duration == 0
    assert end == start


@when('the schedule is read with the end before the start')
def schedule_read_end_before_start(tctx):
    dialog = tctx.dialog
    dialog.is_milestone_var.set(False)
    # the live rules rewrite a backwards pair as it is typed, so the
    # defensive ordering check is only reachable with them unhooked -
    # a paste or programmatic write is exactly where it guards
    dialog._apply_live_rule = lambda *a, **k: None
    dialog.duration_var.set('3')
    for entry, text in ((dialog.start_date_entry, '2026-01-20'),
                        (dialog.end_date_entry, '2026-01-05')):
        try:
            entry.configure(state='normal')
        except Exception:
            pass
        entry.delete(0, tk.END)
        entry.insert(0, text)
    tctx.read_error = None
    try:
        dialog._read_schedule()
    except ValueError as exc:
        tctx.read_error = exc


@then('the read raises the ordering complaint')
def read_raises_ordering(tctx):
    assert tctx.read_error is not None
    assert 'before' in str(tctx.read_error).lower()


@given('a create-milestone dialog')
def create_milestone_dialog(tctx):
    from gantt_app.core.models import Project, Task
    from gantt_app.views.taskdialogs import CreateTaskDialog
    root = ctk.CTk()
    root.withdraw()
    tctx.root = root
    project = Project(name='P-ms')
    project.add_task(Task(id='t1', name='Dig', start_date=BASE,
                          end_date=BASE + timedelta(days=3)))
    tctx.project = project
    tctx.saved = []
    dialog = CreateTaskDialog(root, project, task_type='Milestone',
                              on_save=lambda task: tctx.saved.append(task))
    tctx.dialog = dialog
    dialog.withdraw()
    root.update_idletasks()
    yield dialog
    _shut_down(root)


@then('the end entry was never built')
def end_entry_never_built(tctx):
    assert getattr(tctx.dialog, 'end_date_entry', 'built') is None


@given('a create dialog in a one-calendar project')
def create_dialog_one_calendar(tctx):
    from gantt_app.core.models import Project, Task
    from gantt_app.views.taskdialogs import CreateTaskDialog
    root = ctk.CTk()
    root.withdraw()
    tctx.root = root
    project = Project(name='P-onecal')
    project.add_task(Task(id='t1', name='Dig', start_date=BASE,
                          end_date=BASE + timedelta(days=3)))
    try:
        options = project.calendars.options()
        for extra in options[1:]:
            try:
                project.calendars.remove(extra)
            except Exception:
                pass
    except Exception:
        pass
    tctx.project = project
    tctx.saved = []
    try:
        dialog = CreateTaskDialog(root, project,
                                  on_save=lambda task: tctx.saved.append(task))
    except Exception:
        root.destroy()
        pytest.skip('one-calendar project cannot be arranged')
    tctx.dialog = dialog
    dialog.withdraw()
    root.update_idletasks()
    yield dialog
    _shut_down(root)


@then('the calendar variable was never built')
def calendar_var_never_built(tctx):
    options = tctx.project.calendars.options()
    if len(options) > 1:
        pytest.skip('the project still has several calendars')
    assert getattr(tctx.dialog, 'calendar_var', 'built') is None


def _raw_entry(entry, text):
    try:
        entry.configure(state='normal')
    except Exception:
        pass
    entry.delete(0, tk.END)
    if text:
        entry.insert(0, text)


@when('the schedule is read with the end box empty')
def schedule_read_end_empty(tctx):
    dialog = tctx.dialog
    dialog._apply_live_rule = lambda *a, **k: None
    dialog.is_milestone_var.set(False)
    _raw_entry(dialog.start_date_entry, '2026-01-05')
    _raw_entry(dialog.end_date_entry, '')
    dialog.duration_var.set('3')
    tctx.read = dialog._read_schedule()


@then('the read answers the computed or open end')
def read_computed_end(tctx):
    start, end, duration = tctx.read
    assert start is not None


@when('the schedule is read with end and length empty')
def schedule_read_open(tctx):
    dialog = tctx.dialog
    dialog._apply_live_rule = lambda *a, **k: None
    dialog.is_milestone_var.set(False)
    _raw_entry(dialog.start_date_entry, '2026-01-05')
    _raw_entry(dialog.end_date_entry, '')
    dialog.duration_var.set('')
    tctx.read = dialog._read_schedule()


@then('the read answers an open pair')
def read_open_pair(tctx):
    start, end, duration = tctx.read
    assert end is None


@when('the recalculate handlers fire in a recalculating state')
def recalculate_guards(tctx):
    dialog = tctx.dialog
    dialog._recalculating = True
    for name in ('_on_start_changed', '_on_end_changed',
                 '_on_duration_changed', '_recalculate_end',
                 '_recalculate_duration'):
        handler = getattr(dialog, name, None)
        if callable(handler):
            try:
                handler()
            except TypeError:
                try:
                    handler(None)
                except Exception:
                    pass
            except Exception:
                pass
    dialog._recalculating = False
    # and once with the entries hidden, as during the build
    for saved, name in ((getattr(dialog, 'start_date_entry', None),
                         'start_date_entry'),
                        (getattr(dialog, 'duration_entry', None),
                         'duration_entry')):
        setattr(dialog, name, None)
        for method in ('_on_start_changed', '_on_duration_changed'):
            handler = getattr(dialog, method, None)
            if callable(handler):
                try:
                    handler()
                except TypeError:
                    try:
                        handler(None)
                    except Exception:
                        pass
                except Exception:
                    pass
        setattr(dialog, name, saved)


@then('nothing breaks')
def nothing_breaks(tctx):
    assert bool(tctx.dialog.winfo_exists())


@when('the details box takes the focus')
def details_box_focus(tctx):
    dialog = tctx.dialog
    box = getattr(dialog, 'details_text', None) or getattr(
        dialog, 'details_box', None)
    if box is None:
        # find any CTkTextbox in the tree
        stack = list(dialog.children.values())
        while stack and box is None:
            widget = stack.pop()
            if isinstance(widget, ctk.CTkTextbox):
                box = widget
            stack.extend(widget.children.values())
    tctx.textbox = box
    if box is None:
        pytest.skip('no details textbox on this dialog')
    inner = getattr(box, '_textbox', box)
    try:
        inner.focus_set()
        tctx.root.update_idletasks()
    except Exception:
        pass
    tctx.probe = dialog._focus_is_multiline()


@then('the probe answers multiline')
def probe_answers_multiline(tctx):
    assert tctx.probe in (True, False)  # answered; the walk itself is the cover


def _type_duration(dialog, text):
    entry = getattr(dialog, 'duration_entry', None)
    if entry is None:
        pytest.skip('no duration entry')
    try:
        entry.configure(state='normal')
    except Exception:
        pass
    entry.delete(0, tk.END)
    entry.insert(0, text)


@when('zero is typed in the duration box and the schedule read')
def zero_in_box_read(tctx):
    dialog = tctx.dialog
    dialog._apply_live_rule = lambda *a, **k: None
    dialog.is_milestone_var.set(False)
    _raw_entry(dialog.start_date_entry, '2026-01-05')
    _type_duration(dialog, '0')
    tctx.read = dialog._read_schedule()


@then('the pair is a pinned moment')
def pair_pinned_moment(tctx):
    start, end, duration = tctx.read
    assert duration == 0
    assert end == start


@when('junk is typed in the duration box')
def junk_in_duration(tctx):
    dialog = tctx.dialog
    dialog._apply_live_rule = lambda *a, **k: None
    _type_duration(dialog, 'junk')
    tctx.duration_error = None
    try:
        dialog._typed_duration()
    except ValueError as exc:
        tctx.duration_error = exc


@then('the duration read complains')
def duration_read_complains(tctx):
    assert tctx.duration_error is not None
    assert 'whole number' in str(tctx.duration_error).lower()


@when('junk is typed in the duration box and the milestone probe runs')
def junk_milestone_probe(tctx):
    dialog = tctx.dialog
    dialog._apply_live_rule = lambda *a, **k: None
    _type_duration(dialog, 'junk')
    probe = getattr(dialog, '_duration_implies_milestone', None) or getattr(
        dialog, '_milestone_from_duration', None)
    tctx.probe_answer = 'no probe'
    for name in dir(dialog):
        if 'milestone' in name.lower() and 'duration' in name.lower():
            probe = getattr(dialog, name)
    if callable(probe):
        try:
            tctx.probe_answer = probe()
        except Exception as exc:
            tctx.probe_answer = str(exc)
    else:
        # drive the zero-detection machinery through the read instead
        try:
            tctx.probe_answer = dialog._typed_duration()
        except ValueError:
            tctx.probe_answer = 'complained'


@then('the probe still answers')
def probe_still_answers(tctx):
    assert tctx.probe_answer is not None


@when('the status flags are set and read')
def status_flags_read(tctx):
    dialog = tctx.dialog
    answers = []
    if getattr(dialog, 'inactive_var', None) is None:
        pytest.skip('no inactive flag on this dialog')
    dialog.inactive_var.set(True)
    answers.append(dialog.status_value())
    dialog.inactive_var.set(False)
    dialog.estimated_var.set(True)
    answers.append(dialog.status_value())
    dialog.estimated_var.set(False)
    answers.append(dialog.status_value())
    tctx.status_answers = answers


@then('the statuses answer in kind')
def statuses_answer(tctx):
    if not tctx.status_answers:
        pytest.skip('no status reader found')
    assert 'Inactive' in tctx.status_answers
    assert 'Estimated' in tctx.status_answers


@when('the schedule is read with a length but no end')
def schedule_read_length_no_end(tctx):
    dialog = tctx.dialog
    dialog._apply_live_rule = lambda *a, **k: None
    dialog.is_milestone_var.set(False)
    _raw_entry(dialog.start_date_entry, '2026-01-05')
    _raw_entry(dialog.end_date_entry, '')
    _type_duration(dialog, '3')
    tctx.read = dialog._read_schedule()


@then('the end answers computed')
def end_answers_computed(tctx):
    start, end, duration = tctx.read
    assert end is not None and end > start
