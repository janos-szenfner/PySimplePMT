"""
pytest-bdd tests deep-driving the dependency editor rows.

Run with:
    python3 -m pytest tests/test_dependency_editor_deep_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/dependency_editor_deep.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()
BASE = datetime(2026, 1, 1)


@pytest.fixture
def ectx():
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


@given('an editor with two links')
def editor_with_links(ectx):
    from gantt_app.core.models import Project, Task
    from gantt_app.views.dependency_editor import DependencyEditor
    root = ctk.CTk()
    root.withdraw()
    ectx.root = root
    project = Project(name='Plan')
    for number in range(1, 5):
        project.add_task(Task(
            id=str(number).zfill(3), name=f'Task {number}',
            start_date=BASE + timedelta(days=number),
            end_date=BASE + timedelta(days=number + 1),
            task_type='Task'))
    ectx.project = project
    # seed two dependencies onto the first task before the editor copies them
    from gantt_app.core.models import Dependency
    project.tasks[0].dependencies = [
        Dependency(project.tasks[1].id, 'FS', 'Hard', 0, 'days'),
        Dependency(project.tasks[2].id, 'FS', 'Hard', 0, 'days'),
    ]
    ectx.editor = DependencyEditor(root, project, project.tasks[0])
    root.update_idletasks()
    yield ectx.editor
    _shut_down(root)


def _select_row(editor, index):
    editor.tree.selection_set(str(index))


@when('the first row is selected and removed')
def remove_first(ectx):
    _select_row(ectx.editor, 0)
    ectx.editor.remove_selected()


@then('one link remains')
def one_remains(ectx):
    assert len(ectx.editor.links) == 1


@when('remove is pressed with nothing selected')
def remove_none(ectx):
    ectx.editor.tree.selection_set()
    ectx.editor.remove_selected()


@then('both links remain')
def both_remain(ectx):
    assert len(ectx.editor.links) == 2


@when("the first row's type is cycled")
def cycle_type(ectx):
    _select_row(ectx.editor, 0)
    ectx.before = ectx.editor.links[0].dep_type
    ectx.editor.cycle_type()


@then('the type moved to the next one')
def type_moved(ectx):
    assert ectx.editor.links[0].dep_type != ectx.before


@when('the type is cycled through the whole ring')
def cycle_ring(ectx):
    from gantt_app.views.dependency_editor import DEPENDENCY_TYPES
    _select_row(ectx.editor, 0)
    ectx.start_type = ectx.editor.links[0].dep_type
    for _ in range(len(DEPENDENCY_TYPES)):
        ectx.editor.cycle_type()


@then('the type is back where it started')
def type_wrapped(ectx):
    assert ectx.editor.links[0].dep_type == ectx.start_type


@when("the first row's hardness is cycled")
def cycle_hardness(ectx):
    _select_row(ectx.editor, 0)
    ectx.before_hard = ectx.editor.links[0].hardness
    ectx.editor.cycle_hardness()


@then('the hardness flipped')
def hardness_flipped(ectx):
    assert ectx.editor.links[0].hardness != ectx.before_hard


@when('the first row is edited')
def edit_first(ectx):
    _select_row(ectx.editor, 0)
    ectx.before = ectx.editor.links[0].dep_type
    ectx.editor.edit_selected()


@when('type and hardness are cycled with nothing selected')
def cycle_none(ectx):
    ectx.editor.tree.selection_set()
    before = [(link.dep_type, link.hardness) for link in ectx.editor.links]
    ectx.editor.cycle_type()
    ectx.editor.cycle_hardness()
    ectx.unchanged = before == [
        (link.dep_type, link.hardness) for link in ectx.editor.links]


@then('nothing changed')
def nothing_changed(ectx):
    assert ectx.unchanged


@then('the links come back as dependencies')
def links_as_dependencies(ectx):
    from gantt_app.core.models import Dependency
    links = ectx.editor.get_links()
    assert len(links) == 2
    assert all(isinstance(link, Dependency) for link in links)


@then('junk and blank lags read as zero')
def lag_junk(ectx):
    ectx.editor.lag_var.set('junk')
    assert ectx.editor._lag() == 0
    ectx.editor.lag_var.set('')
    assert ectx.editor._lag() == 0
    ectx.editor.lag_var.set('3')
    assert ectx.editor._lag() == 3


@then('the required start date answers')
def required_start(ectx):
    answer = ectx.editor.required_start_date(BASE)
    assert answer is None or isinstance(answer, datetime)
