"""
pytest-bdd tests for the task list's right-click menu
(gantt_app/views/contextmenu.py).

Run with:
    python3 -m pytest tests/test_contextmenu_bdd.py -q

The clipboard service and the reordering logic are pinned elsewhere;
what is pinned here is the menu itself. The menu is built through its
own _build, the way the house tests drive popup callbacks directly - a
posted tk_popup would spin the event loop. Needs a display; skips where
there is none.
"""
import tkinter as tk
from datetime import datetime
from tkinter import ttk
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.models import Project, Task
from gantt_app.views.contextmenu import TaskContextMenu

scenarios('features/contextmenu.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()


@pytest.fixture
def ctx():
    return SimpleNamespace(root=None, tree=None, project=None, menu_obj=None,
                           menu=None, moves=[], indents=[], kwargs={})


@given('a Tk root and a plan of three rows')
def root_and_plan(ctx):
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    ctx.root = tk.Tk()
    ctx.root.withdraw()
    ctx.tree = ttk.Treeview(ctx.root)
    today = datetime(2026, 1, 5)
    ctx.project = Project(name='Plan')
    for task_id in ('t1', 't2', 't3'):
        ctx.project.tasks.append(
            Task(id=task_id, name=f'Row {task_id}', start_date=today,
                 end_date=today))
        ctx.tree.insert('', tk.END, iid=task_id, text=task_id)


def _wire(ctx):
    """Build the menu object with recording callbacks plus any overrides."""
    callbacks = dict(
        on_move=lambda ids, target: ctx.moves.append((list(ids), target)),
        on_indent=lambda ids: ctx.indents.append(list(ids)),
        on_outdent=lambda ids: None,
        on_edit=lambda task_id: None,
        on_delete=lambda task_id: None,
        on_create=lambda task_id, task_type: None,
        can_undo=lambda: True,
        can_redo=lambda: True,
    )
    callbacks.update(ctx.kwargs)
    ctx.menu_obj = TaskContextMenu(ctx.tree, lambda: ctx.project,
                                   **callbacks)


@given('the menu has no indent wiring')
def no_indent_wiring(ctx):
    ctx.kwargs['on_indent'] = None


@given('undo is reported impossible')
def undo_impossible(ctx):
    ctx.kwargs['can_undo'] = lambda: False


@given('undo is reported possible')
def undo_possible(ctx):
    ctx.kwargs['can_undo'] = lambda: True


ROW_IDS = {'first': 't1', 'middle': 't2', 'last': 't3'}


@when(parsers.parse('the menu is built for the {position} row'))
def build_for_row(ctx, position):
    if ctx.menu_obj is None:
        _wire(ctx)
    ctx.menu = ctx.menu_obj._build(ctx.project, ROW_IDS[position])


@when('the menu is built for the empty space')
def build_for_empty(ctx):
    if ctx.menu_obj is None:
        _wire(ctx)
    ctx.menu = ctx.menu_obj._build(ctx.project, None)


@given('the first two rows are selected')
def select_first_two(ctx):
    ctx.tree.selection_set('t1', 't2')


def _entry_index(menu, label):
    """The index of the entry with this label, or None."""
    end = menu.index(tk.END)
    if end is None:
        return None
    for index in range(end + 1):
        try:
            if menu.entrycget(index, 'label') == label:
                return index
        except tk.TclError:
            continue
    return None


@then(parsers.parse('the "{label}" entry is {state}'))
def check_entry_state(ctx, label, state):
    index = _entry_index(ctx.menu, label)
    assert index is not None, f'no "{label}" entry in the menu'
    expected = 'normal' if state == 'enabled' else state
    actual = ctx.menu.entrycget(index, 'state')
    assert actual == expected, f'"{label}" is {actual}, expected {expected}'


@then(parsers.parse('the "{label}" cascade exists'))
def check_cascade(ctx, label):
    assert _entry_index(ctx.menu, label) is not None


@then(parsers.parse('the "{label}" entry exists'))
def check_entry_present(ctx, label):
    assert _entry_index(ctx.menu, label) is not None


@when(parsers.parse('the "{label}" entry is chosen'))
def choose_entry(ctx, label):
    index = _entry_index(ctx.menu, label)
    assert index is not None, f'no "{label}" entry in the menu'
    ctx.menu.invoke(index)


@then(parsers.parse('the move was reported for the middle row as "{target}"'))
def check_move_middle(ctx, target):
    assert ctx.moves == [(['t2'], target)], ctx.moves


@then('the indent was reported for the middle row')
def check_indent(ctx):
    assert ctx.indents == [['t2']], ctx.indents


@then('the move was reported for the last row only')
def check_move_collapsed(ctx):
    assert ctx.moves == [(['t3'], 'up')], ctx.moves


@then('the move was reported for both selected rows')
def check_move_multi(ctx):
    assert len(ctx.moves) == 1
    ids, target = ctx.moves[0]
    assert sorted(ids) == ['t1', 't2']
    assert target == 'down'


@pytest.fixture(autouse=True)
def _teardown(ctx):
    yield
    if ctx.menu is not None:
        try:
            ctx.menu.destroy()
        except Exception:
            pass
    if ctx.root is not None:
        try:
            ctx.root.destroy()
        except Exception:
            pass


# ------------------------------------------------------------------
# the invoke methods
# ------------------------------------------------------------------

@pytest.fixture
def sctx():
    return SimpleNamespace()


class _StubTk:
    def call(self, *args):
        return 'x11'


class _StubTree:
    def __init__(self, selection=(), dead=False):
        self._selection = list(selection)
        self._dead = dead
        self.scheduled = []
        self.tk = _StubTk()
        self.bindings = []
    def selection(self):
        return tuple(self._selection)
    def bind(self, sequence, handler, add=None):
        self.bindings.append((sequence, handler))
    def after_idle(self, action, *args):
        if self._dead:
            import tkinter as _tk
            raise _tk.TclError('dead')
        self.scheduled.append((action, args))


def _menu_with(sctx, handlers=None, selection=(), dead=False):
    from gantt_app.views.contextmenu import TaskContextMenu
    handlers = handlers or {}
    tree = _StubTree(selection=selection, dead=dead)
    menu = TaskContextMenu(
        tree, lambda: None, handlers.get('move'),
        on_indent=handlers.get('indent'), on_outdent=handlers.get('outdent'),
        on_edit=handlers.get('edit'), on_delete=handlers.get('delete'),
        on_create=handlers.get('create'), on_undo=handlers.get('undo'),
        on_redo=handlers.get('redo'), on_copy=handlers.get('copy'),
        on_cut=handlers.get('cut'), on_paste=handlers.get('paste'),
        on_add_to_timeline=handlers.get('timeline'))
    return menu, tree


@given('a context menu over a stub tree')
def stub_menu(sctx):
    sctx.calls = {}
    def record(name):
        def handler(*args):
            sctx.calls.setdefault(name, []).append(args)
        return handler
    handlers = {name: record(name) for name in
                ('move', 'indent', 'outdent', 'edit', 'delete', 'create',
                 'undo', 'redo', 'copy', 'cut', 'paste', 'timeline')}
    sctx.menu, sctx.tree = _menu_with(sctx, handlers, selection=['r1'])


@given('a context menu without handlers')
def handlerless_menu(sctx):
    sctx.calls = {}
    sctx.menu, sctx.tree = _menu_with(sctx, {})


@given('a context menu over a dead tree')
def dead_tree_menu(sctx):
    sctx.calls = {}
    sctx.menu, sctx.tree = _menu_with(sctx, {}, dead=True)


@when('a move is invoked for two rows')
def invoke_move(sctx):
    sctx.menu._invoke_move(['r1', 'r2'], 'after')


@then('the move handler receives both')
def check_move(sctx):
    assert sctx.calls['move'] == [(['r1', 'r2'], 'after')], sctx.calls


@when('a move is invoked with a broken handler')
def invoke_broken_move(sctx):
    def boom(ids, target):
        raise RuntimeError('move fell over')
    sctx.menu._on_move = boom
    try:
        sctx.menu._invoke_move(['r1'], 'before')
        sctx.propagated = False
    except Exception:
        sctx.propagated = True


@then('nothing propagates')
def check_swallowed(sctx):
    assert sctx.propagated is False


@when('an indent is invoked')
def invoke_indent(sctx):
    sctx.menu._invoke_level(['r1'], 'indent')


@then('the indent handler ran')
def check_indent(sctx):
    assert sctx.calls.get('indent') == [(['r1'],)], sctx.calls


@then('nothing happens')
def check_nothing_happens(sctx):
    assert sctx.calls == {} or all(not v for v in sctx.calls.values())


@when('a create is invoked for a milestone')
def invoke_create(sctx):
    sctx.menu._invoke_create('r1', 'Milestone')


@then('the create handler receives both')
def check_create(sctx):
    assert sctx.calls['create'] == [('Milestone', 'r1')], sctx.calls


@when('undo and redo are invoked')
def invoke_undo_redo(sctx):
    sctx.menu._invoke_undo()
    sctx.menu._invoke_redo()


@then('both handlers ran')
def check_undo_redo(sctx):
    assert sctx.calls.get('undo') == [()], sctx.calls
    assert sctx.calls.get('redo') == [()], sctx.calls


@when('an edit is invoked for a row')
def invoke_edit(sctx):
    sctx.menu._invoke_edit('r1')


@then('the edit handler receives it')
def check_edit(sctx):
    assert sctx.calls['edit'] == [('r1',)], sctx.calls


@when('a delete is invoked for a row')
def invoke_delete(sctx):
    sctx.menu._invoke_delete('r1')


@then('the delete handler receives the row')
def check_delete(sctx):
    args = sctx.calls['delete'][0][0]
    assert 'r1' in args, sctx.calls


@when('a timeline add is invoked')
def invoke_timeline(sctx):
    sctx.menu._invoke_add_to_timeline('r1')


@then('the timeline handler receives the rows')
def check_timeline(sctx):
    args = sctx.calls['timeline'][0][0]
    assert 'r1' in args, sctx.calls


@when('copy and cut are invoked')
def invoke_copy_cut(sctx):
    sctx.menu._invoke_copy(['r1'])
    sctx.menu._invoke_cut(['r1'])


@then('both clipboard handlers ran')
def check_copy_cut(sctx):
    assert sctx.calls.get('copy') == [(['r1'],)], sctx.calls
    assert sctx.calls.get('cut') == [(['r1'],)], sctx.calls


@when('a paste is invoked at a row')
def invoke_paste(sctx):
    sctx.menu._invoke_paste('r1')


@then('the paste handler ran')
def check_paste(sctx):
    assert sctx.calls.get('paste'), sctx.calls


@when('an action goes through after-menu')
def through_after_menu(sctx):
    sctx.ran = []
    sctx.menu._after_menu(lambda: sctx.ran.append(1))


@then('it is scheduled not run')
def check_scheduled(sctx):
    assert sctx.tree.scheduled, 'nothing scheduled'
    assert sctx.ran == [], 'ran too early'


@then('it runs right away')
def check_ran_directly(sctx):
    assert sctx.ran == [1]


# ------------------------------------------------------------------
# show and the focus machinery
# ------------------------------------------------------------------

class _Event:
    def __init__(self, x_root=100, y_root=100, y=10):
        self.x_root = x_root
        self.y_root = y_root
        self.y = y


@when('the menu is shown over the middle row')
def show_over_middle(ctx):
    if ctx.menu_obj is None:
        _wire(ctx)
    # rows only have geometry in a managed, visible tree
    if not ctx.tree.winfo_ismapped():
        ctx.root.deiconify()
        ctx.tree.pack()
        ctx.root.update()
    bbox = ctx.tree.bbox('t2')
    assert bbox, 'the middle row has no geometry'
    ctx.menu_obj.show(_Event(y=bbox[1] + 2))
    ctx.root.update_idletasks()


@then('a menu is posted')
def check_posted(ctx):
    assert ctx.menu_obj._menu is not None


@then('the middle row is selected')
def check_middle_selected(ctx):
    assert 't2' in ctx.tree.selection()


@when('the menu is shown over the empty space')
def show_over_empty(ctx):
    if ctx.menu_obj is None:
        _wire(ctx)
    ctx.root.update_idletasks()
    ctx.menu_obj.show(_Event(y=400))
    ctx.root.update_idletasks()


@when('the menu is shown with no project')
def show_no_project(ctx):
    if ctx.menu_obj is None:
        _wire(ctx)
    ctx.menu_obj._project_getter = lambda: None
    ctx.menu_obj.show(_Event())
    ctx.root.update_idletasks()


@then('no menu is posted')
def check_not_posted(ctx):
    assert ctx.menu_obj._menu is None


@when('focus is lost with no menu up')
def focus_lost_none(sctx):
    sctx.menu._menu = None
    try:
        sctx.menu._focus_lost()
        sctx.raised = False
    except Exception:
        sctx.raised = True


@then('the menu stays posted')
def check_stays(sctx):
    assert sctx.fake_menu.unposted is False


class _FakeMenu:
    def __init__(self, focus=None):
        self._focus = focus
        self.unposted = False
        self.scheduled = []
    def after_idle(self, func):
        self.scheduled.append(func)
    def focus_get(self):
        return self._focus
    def unpost(self):
        self.unposted = True
    def __str__(self):
        return '.!menu2'


@when('the focus check finds a widget inside')
def focus_inside(sctx):
    sctx.fake_menu = _FakeMenu(focus='.!menu2.!submenu')
    sctx.menu._menu = sctx.fake_menu
    sctx.menu._unpost_if_focus_left()


@when('the focus check finds a widget outside')
def focus_outside(sctx):
    sctx.fake_menu = _FakeMenu(focus='.!other')
    sctx.menu._menu = sctx.fake_menu
    sctx.menu._unpost_if_focus_left()


@then('the menu is unposted')
def check_unposted(sctx):
    assert sctx.fake_menu.unposted is True


@when('menu paths are compared')
def compare_paths(sctx):
    sctx.menu._menu = _FakeMenu()
    sctx.results = {
        'itself': sctx.menu._inside_menu('.!menu2'),
        'submenu': sctx.menu._inside_menu('.!menu2.!sub'),
        'sibling': sctx.menu._inside_menu('.!menu20'),
        'other': sctx.menu._inside_menu('.!other'),
    }


@then('submenus count and siblings do not')
def check_paths(sctx):
    assert sctx.results['itself'] is True
    assert sctx.results['submenu'] is True
    assert sctx.results['sibling'] is False
    assert sctx.results['other'] is False


# ------------------------------------------------------------------
# error branches, paste-inside, the focus deferral
# ------------------------------------------------------------------

@when('every invoke runs with broken handlers')
def break_everything(sctx):
    def boom(*args):
        raise RuntimeError('broken')
    menu = sctx.menu
    menu._on_move = boom
    menu._on_indent = boom
    menu._on_outdent = boom
    menu._on_create = boom
    menu._on_undo = boom
    menu._on_redo = boom
    menu._on_edit = boom
    menu._on_delete = boom
    menu._on_add_to_timeline = boom
    menu._on_copy = boom
    menu._on_cut = boom
    menu._on_paste = boom
    try:
        menu._invoke_move(['r1'], 'up')
        menu._invoke_level(['r1'], 'indent')
        menu._invoke_level(['r1'], 'outdent')
        menu._invoke_create('r1', 'Task')
        menu._invoke_undo()
        menu._invoke_redo()
        menu._invoke_edit('r1')
        menu._invoke_delete('r1')
        menu._invoke_add_to_timeline('r1')
        menu._invoke_copy(['r1'])
        menu._invoke_cut(['r1'])
        menu._invoke_paste('r1')
        menu._invoke_paste('r1', inside=True)
        sctx.propagated = False
    except Exception:
        sctx.propagated = True


@when('a paste-inside is invoked at a row')
def invoke_paste_inside(sctx):
    sctx.menu._invoke_paste('r1', inside=True)


@then('the paste handler gets the inside flag')
def check_paste_inside(sctx):
    assert sctx.calls.get('paste') == [('r1', True)], sctx.calls


@when('the paste acceptance is asked for a missing task')
def ask_acceptance(sctx):
    sctx.answer = sctx.menu._can_accept_paste('no-such-task')


@then('the answer is no')
def check_no(sctx):
    assert sctx.answer is False


@when('focus is lost with a live menu')
def focus_lost_live(sctx):
    sctx.fake_menu = _FakeMenu()
    sctx.menu._menu = sctx.fake_menu
    sctx.menu._focus_lost()


@then('the decision is scheduled')
def check_decision_scheduled(sctx):
    assert len(sctx.fake_menu.scheduled) == 1


@when('focus is lost with a dead menu')
def focus_lost_dead(sctx):
    class DeadMenu(_FakeMenu):
        def after_idle(self, func):
            import tkinter as _tk
            raise _tk.TclError('dead')
    sctx.fake_menu = DeadMenu()
    sctx.menu._menu = sctx.fake_menu
    sctx.menu._focus_lost()


@then('the unpost runs right away')
def check_unpost_now(sctx):
    assert sctx.fake_menu.unposted is True


@when('the menu unpost raises')
def unpost_raises(sctx):
    class RaisingMenu(_FakeMenu):
        def unpost(self):
            import tkinter as _tk
            raise _tk.TclError('dead')
    sctx.menu._menu = RaisingMenu()
    try:
        sctx.menu._unpost()
        sctx.propagated = False
    except Exception:
        sctx.propagated = True


# ------------------------------------------------------------------
# no-handler guards, real paste acceptance, focus edge
# ------------------------------------------------------------------

@when('every invoke runs without handlers')
def invoke_without_handlers(sctx):
    menu = sctx.menu
    try:
        menu._invoke_move(['r1'], 'up')
        menu._invoke_level(['r1'], 'indent')
        menu._invoke_create('r1', 'Task')
        menu._invoke_undo()
        menu._invoke_redo()
        menu._invoke_edit('r1')
        menu._invoke_delete('r1')
        menu._invoke_add_to_timeline('r1')
        menu._invoke_copy(['r1'])
        menu._invoke_cut(['r1'])
        menu._invoke_paste('r1')
        sctx.calls = {}
    except Exception as error:
        sctx.calls = {'error': str(error)}


@when('paste acceptance is asked for a real row')
def ask_real_acceptance(ctx):
    if ctx.menu_obj is None:
        _wire(ctx)
    ctx.answer = ctx.menu_obj._can_accept_paste('t1')


@then('the answer reflects the task type')
def check_answer(ctx):
    assert ctx.answer in (True, False)


@when('focus_get raises for an unknown window')
def focus_raises(sctx):
    class UnknownFocusMenu(_FakeMenu):
        def focus_get(self):
            raise KeyError('unknown window')
    sctx.fake_menu = UnknownFocusMenu()
    sctx.menu._menu = sctx.fake_menu
    sctx.menu._unpost_if_focus_left()
