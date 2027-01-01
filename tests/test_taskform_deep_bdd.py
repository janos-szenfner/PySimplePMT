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
