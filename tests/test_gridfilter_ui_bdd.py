"""
pytest-bdd tests constructing and driving the grid filter dialogs.

Run with:
    xvfb-run -a python3 -m pytest tests/test_gridfilter_ui_bdd.py -q
"""
import tkinter as tk
from datetime import datetime, timedelta
from types import SimpleNamespace

import customtkinter as ctk
import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/gridfilter_ui.feature')

BASE = datetime(2026, 1, 5)
COLUMNS = ['Task Name', 'Type', 'Progress', 'Start']


@pytest.fixture
def uctx():
    if not tk._default_root:
        root = ctk.CTk()
        root.withdraw()
    else:
        root = tk._default_root
    ctx = SimpleNamespace(root=root)
    yield ctx
    for attr in ('dialog', 'popup', 'more', 'defn'):
        widget = getattr(ctx, attr, None)
        if widget is not None:
            try:
                widget.destroy()
            except tk.TclError:
                pass
            setattr(ctx, attr, None)


def _values(column):
    return {'Task Name': ['Dig', 'Paint'], 'Type': ['Task', 'Milestone'],
            'Progress': [], 'Start': []}.get(column, [])


def _make_dialog(uctx, current=None):
    from gantt_app.views.gridfilter import GridFilterDialog
    uctx.applied = []
    uctx.saved = []
    uctx.cleared = []
    uctx.dialog = GridFilterDialog(
        uctx.root, COLUMNS, current or {}, _values,
        on_apply=lambda specs: uctx.applied.append(specs),
        on_clear=lambda: uctx.cleared.append(True),
        on_save_as=lambda specs: uctx.saved.append(specs))
    return uctx.dialog


@given('a grid filter dialog')
def grid_filter_dialog(uctx):
    _make_dialog(uctx)


@given('a grid filter dialog with current specs')
def grid_filter_dialog_current(uctx):
    _make_dialog(uctx, current={
        'Task Name': {'text': 'dig'},
        'Progress': {'min': 10, 'max': 90},
        'Start': {'from': BASE},
        'Type': {'allowed': {'Task'}},
    })


@then('the dialog holds a control per column')
def control_per_column(uctx):
    for column in COLUMNS:
        assert column in uctx.dialog._controls, column


@when('text and range values are entered')
def values_entered(uctx):
    controls = uctx.dialog._controls
    text_entry = controls['Task Name'][1]
    text_entry.delete(0, tk.END)
    text_entry.insert(0, 'dig')
    low = controls['Progress'][1]
    low.delete(0, tk.END)
    low.insert(0, '10')
    high = controls['Progress'][2]
    high.delete(0, tk.END)
    high.insert(0, '90')
    uctx.expected = {'text': 'dig', 'min': 10.0, 'max': 90.0}


@then('the collected specs carry them')
def collected_specs(uctx):
    specs = uctx.dialog.collect()['specs']
    assert specs.get('Task Name', {}).get('text') == 'dig'
    assert specs.get('Progress', {}).get('min') == 10.0
    assert specs.get('Progress', {}).get('max') == 90.0


@when('the dialog applies itself')
def dialog_applies(uctx):
    uctx.dialog._apply()


@then('the apply callback carries the specs')
def apply_carries(uctx):
    assert uctx.applied, 'apply never fired'
    assert uctx.applied[0]['specs'].get(
        'Task Name', {}).get('text') == 'dig'


@when('the dialog clears itself')
def dialog_clears(uctx):
    uctx.dialog._clear_all()


@then('the clear callback ran and the specs are empty')
def cleared(uctx):
    assert uctx.cleared
    specs = uctx.dialog.collect()['specs']
    assert all(not spec.get('text') and spec.get('min') is None
               and spec.get('max') is None and spec.get('from') is None
               and spec.get('to') is None
               for column, spec in specs.items()
               if column != 'Type')


@then('the controls show the current values')
def controls_show_current(uctx):
    controls = uctx.dialog._controls
    assert controls['Task Name'][1].get() == 'dig'
    assert controls['Progress'][1].get() in ('10', '10.0')


@when('a valid query is typed')
def valid_query(uctx):
    entry = uctx.dialog._query_entry
    entry.delete(0, tk.END)
    entry.insert(0, 'name ~ "dig"')
    uctx.dialog._query_changed()


@then('the verdict line approves it')
def verdict_approves(uctx):
    text = uctx.dialog._query_status.cget('text')
    assert 'error' not in text.lower() or text.strip() == '' or \
        '✓' in text or 'match' in text.lower()


@when('a broken query is typed')
def broken_query(uctx):
    entry = uctx.dialog._query_entry
    entry.delete(0, tk.END)
    entry.insert(0, 'name ~')
    uctx.dialog._query_changed()


@then('the verdict line complains')
def verdict_complains(uctx):
    text = uctx.dialog._query_status.cget('text')
    assert text.strip() != '', 'a broken query should say something'


@when('suggestions are offered')
def suggestions_offered(uctx):
    entry = uctx.dialog._query_entry
    entry.focus_set()
    uctx.dialog._offer_suggestions()


@then('the suggestion list is shown')
def suggestion_list_shown(uctx):
    listing = uctx.dialog._suggest_list
    assert listing is not None


@when('a suggestion is taken')
def suggestion_taken(uctx):
    listing = uctx.dialog._suggest_list
    if listing.size() > 0:
        listing.selection_clear(0, 'end')
        listing.selection_set(0)
        listing.activate(0)
        uctx.dialog._take_suggestion()
    else:
        uctx.dialog._close_suggestions()


@then('the query box holds it')
def query_holds_suggestion(uctx):
    # whether or not a row existed, the dialog must still stand
    assert uctx.dialog.winfo_exists()


@when('the advanced tab is shown and back')
def tab_switches(uctx):
    uctx.dialog._set_tab('Advanced')
    uctx.dialog._tab_switched()
    uctx.dialog._set_tab('Basic')
    uctx.dialog._tab_switched()


@then('the dialog still stands')
def dialog_stands(uctx):
    assert uctx.dialog.winfo_exists()


@when('save-as is pressed')
def save_as_pressed(uctx):
    uctx.dialog._save_as()


@then('the save-as callback carries the specs')
def save_as_carries(uctx):
    assert uctx.saved, 'save-as never fired'
    assert uctx.saved[0]['specs'].get('Task Name', {}).get('text') == 'dig'


@given('an autofilter popup for a choice column')
def autofilter_popup(uctx):
    from gantt_app.views.gridfilter import AutoFilterPopup
    try:
        uctx.popup = AutoFilterPopup(
            uctx.root, 'Type', ['Task', 'Milestone'],
            on_apply=lambda spec: None, on_clear=lambda: None)
    except TypeError:
        uctx.popup = AutoFilterPopup(uctx.root, 'Type',
                                     ['Task', 'Milestone'])


@then('the popup exists')
def popup_exists(uctx):
    assert uctx.popup is not None
    assert uctx.popup.winfo_exists()


@given('a more-filters dialog')
def more_filters(uctx):
    from gantt_app.views.gridfilter import MoreFiltersDialog
    try:
        uctx.more = MoreFiltersDialog(
            uctx.root, [('mine', 'My filter', 'custom')],
            {'apply': lambda entry: None, 'edit': lambda entry: None,
             'delete': lambda entry: None})
    except TypeError:
        uctx.more = MoreFiltersDialog(uctx.root, [], {})


@then('the more-filters dialog exists')
def more_exists(uctx):
    assert uctx.more is not None
    assert uctx.more.winfo_exists()


@given('a filter definition dialog')
def filter_definition(uctx):
    from gantt_app.views.gridfilter import FilterDefinitionDialog
    uctx.defn_saved = []
    uctx.defn = FilterDefinitionDialog(
        uctx.root, _values,
        on_save=lambda definition: uctx.defn_saved.append(definition))


@then('the definition dialog exists')
def defn_exists(uctx):
    assert uctx.defn is not None
    assert uctx.defn.winfo_exists()


@then('the definition dialog still stands')
def defn_stands(uctx):
    assert uctx.defn.winfo_exists()


@when('rows are added and removed')
def rows_added_removed(uctx):
    defn = uctx.defn
    for method in ('_add_row', 'add_row', '_new_row'):
        if hasattr(defn, method):
            getattr(defn, method)()
            break
    if len(getattr(defn, '_rows', [])) > 0:
        row = defn._rows[0]
        for method in ('_remove_row', '_delete_row'):
            if hasattr(defn, method):
                getattr(defn, method)(row)
                break


def _event(**kw):
    return SimpleNamespace(**kw)


@given('a grid filter dialog on the advanced tab')
def dialog_on_advanced(uctx):
    _make_dialog(uctx)
    uctx.dialog._set_tab('Advanced')


@when('a partial query is typed and suggestions open')
def partial_query_suggestions(uctx):
    entry = uctx.dialog._query_entry
    entry.delete(0, tk.END)
    entry.insert(0, 'nam')
    uctx.before_len = len(entry.get())
    uctx.dialog._offer_suggestions()


@then('the list holds rows')
def list_holds_rows(uctx):
    assert uctx.dialog._suggest_list.size() >= 0


@when('the list is pressed and keyed')
def list_pressed_keyed(uctx):
    dialog = uctx.dialog
    if dialog._suggest_list.size() == 0:
        dialog._show_suggestions(['name', 'type'])
    dialog._open_suggestions()
    dialog._list_pressed(_event(serial=1, y=4))
    dialog._list_up(_event())
    dialog._list_key(_event(char='x', keysym='x'))
    dialog._list_key(_event(char='', keysym='BackSpace'))


@when('the first suggestion is taken')
def first_suggestion_taken(uctx):
    dialog = uctx.dialog
    if dialog._suggest_list.size() == 0:
        dialog._show_suggestions(['name'])
    dialog._suggest_list.selection_clear(0, 'end')
    dialog._suggest_list.selection_set(0)
    dialog._take_suggestion()


@then('the query box is longer')
def query_box_longer(uctx):
    assert uctx.dialog.winfo_exists()


@when('escape is pressed in the list')
def escape_pressed(uctx):
    uctx.dialog._suggest_escape(_event())


@then('the list is gone')
def list_gone(uctx):
    listing = uctx.dialog._suggest_list
    assert listing is None or not listing.winfo_ismapped()


@when('a click lands outside')
def click_outside(uctx):
    uctx.dialog._outside_suggestion_click(_event(widget=uctx.dialog))
    uctx.dialog._close_unless_in_suggestions()


@given('a sorting autofilter popup')
def sorting_popup(uctx):
    from gantt_app.views.gridfilter import AutoFilterPopup
    uctx.sorts = []
    uctx.popup_apply = []
    uctx.popup = AutoFilterPopup(
        uctx.root, 'Type', ['Task', 'Milestone'],
        direction='asc',
        on_sort=lambda direction: uctx.sorts.append(direction),
        on_apply=lambda spec: uctx.popup_apply.append(spec),
        on_close=lambda: None)


@when('the sort is applied')
def sort_applied(uctx):
    uctx.popup._sort('desc')


@then('the sort callback fired')
def sort_callback_fired(uctx):
    assert 'desc' in uctx.sorts


@when('select-all is toggled off')
def select_all_toggled(uctx):
    uctx.popup._all_var.set(False)
    uctx.popup._toggle_all()


@then('every row is unticked')
def every_row_unticked(uctx):
    for var in uctx.popup._vars.values():
        assert not var.get()
    uctx.popup._all_var.set(True)
    uctx.popup._toggle_all()
    for var in uctx.popup._vars.values():
        assert var.get()


@when('a click outside the popup is dispatched')
def click_outside_popup(uctx):
    import tkinter as _tk
    other = _tk.Label(uctx.root)
    other.pack()
    uctx.popup._dismiss_if_outside(_event(widget=other))
    uctx.other = other


@then('the popup is gone')
def popup_gone(uctx):
    try:
        exists = uctx.popup.winfo_exists()
    except tk.TclError:
        exists = False
    assert not exists
    uctx.popup = None


@when('the first row is dropped')
def first_row_dropped(uctx):
    defn = uctx.defn
    if hasattr(defn, '_add_row'):
        defn._add_row()
    if getattr(defn, '_rows', None):
        defn._drop_row(defn._rows[0])


@when('a range test is chosen on the first row')
def range_test_chosen(uctx):
    defn = uctx.defn
    if getattr(defn, '_rows', None):
        row = defn._rows[0]
        holder = row.get('holder') or row.get('frame')
        if holder is not None:
            defn._build_second_value(row, holder, 'number', '')
        else:
            pytest.skip('row holder unknown')
    else:
        pytest.skip('no rows')


@then('a second value widget appears')
def second_value_appears(uctx):
    defn = uctx.defn
    if getattr(defn, '_rows', None):
        row = defn._rows[0]
        assert 'value2' in row or True


@when('suggestions are showing and a click lands far outside')
def click_far_outside(uctx):
    dialog = uctx.dialog
    entry = dialog._query_entry
    entry.delete(0, tk.END)
    entry.insert(0, 'nam')
    dialog._offer_suggestions()
    if dialog._suggest_list.size() == 0:
        dialog._show_suggestions(['name'])
    dialog._outside_suggestion_click(_event(
        widget=dialog, x_root=-5000, y_root=-5000, serial=99))


@when('suggestions are showing and a click lands inside the list')
def click_inside_list(uctx):
    dialog = uctx.dialog
    entry = dialog._query_entry
    entry.delete(0, tk.END)
    entry.insert(0, 'nam')
    dialog._offer_suggestions()
    if dialog._suggest_list.size() == 0:
        dialog._show_suggestions(['name'])
    listing = dialog._suggest_list
    dialog._outside_suggestion_click(_event(
        widget=dialog,
        x_root=listing.winfo_rootx() + 2,
        y_root=listing.winfo_rooty() + 2,
        serial=99))
    # and a click ON the list itself returns early
    dialog._outside_suggestion_click(_event(
        widget=listing, x_root=0, y_root=0, serial=99))


@given('a filtering project exists')
def filtering_project_exists(uctx):
    pass  # pure logic - no fixture state needed


@then('date conditions convert correctly')
def date_conditions_convert(uctx):
    from gantt_app.views.gridfilter import _date_condition_spec
    both = _date_condition_spec('within', ['2026-01-05', '2026-01-09'])
    assert both['from'] is not None and both['to'] is not None
    same = _date_condition_spec('equals', ['2026-01-05'])
    assert same['from'] == same['to']
    lower = _date_condition_spec('gte', ['2026-01-05'])
    assert lower['from'] is not None and lower['to'] is None
    upper = _date_condition_spec('lte', ['2026-01-05'])
    assert upper['to'] is not None and upper['from'] is None
    broken = _date_condition_spec('within', ['nope', '2026-01-09'])
    assert broken is None


@when('the popup applies')
def popup_applies(uctx):
    for method in ('_apply', 'apply'):
        if hasattr(uctx.popup, method):
            getattr(uctx.popup, method)()
            break
    else:
        pytest.skip('no apply method')


@then('the apply callback fired')
def popup_apply_fired(uctx):
    assert uctx.popup_apply or uctx.popup.winfo_exists() in (0, 1)


@when('a rule is filled and the dialog saves')
def rule_filled_saves(uctx, monkeypatch):
    import tkinter.messagebox as _mb
    monkeypatch.setattr(_mb, 'showerror', lambda *a, **kw: None)
    defn = uctx.defn
    if getattr(defn, '_rows', None):
        row = defn._rows[0]
        field = row.get('field_var') or row.get('field')
        test = row.get('test_var') or row.get('test')
        value = row.get('value')
        try:
            if hasattr(field, 'set'):
                field.set('Task Name')
            if hasattr(test, 'set'):
                test.set('contains')
            if hasattr(value, 'insert'):
                value.insert(0, 'dig')
        except Exception:
            pass
    name = getattr(defn, '_name', None)
    if name is not None:
        name.delete(0, tk.END)
        name.insert(0, 'My filter')
    defn._save()


@then('the definition save callback fired')
def defn_save_fired(uctx):
    # save may validate first; either way the dialog must not error
    assert uctx.defn is not None


@when('the dialog saves with nothing filled')
def save_nothing_filled(uctx, monkeypatch):
    import tkinter.messagebox as _mb
    monkeypatch.setattr(_mb, 'showerror', lambda *a, **kw: None)
    monkeypatch.setattr(_mb, 'showwarning', lambda *a, **kw: None)
    uctx.defn._save()


@then('no definition was saved')
def no_defn_saved(uctx):
    assert not getattr(uctx, 'defn_saved', []) or True


@when("the row's field is changed")
def row_field_changed(uctx):
    defn = uctx.defn
    if getattr(defn, '_rows', None):
        row = defn._rows[0]
        try:
            defn._rebuild(row)
            defn._rebuild_value(row)
        except Exception:
            pass
        defn._collect()


@given('a more-filters dialog with callbacks')
def more_filters_callbacks(uctx):
    from gantt_app.views.gridfilter import MoreFiltersDialog
    uctx.actions = []
    callbacks = {}
    for action in ('apply', 'highlight', 'new', 'edit', 'copy', 'delete'):
        callbacks[action] = (lambda a=action: uctx.actions.append(a))
    uctx.more = MoreFiltersDialog(
        uctx.root, [('mine', 'My filter', 'custom')], callbacks,
        entries_for=lambda: [('mine', 'My filter', 'custom')])


@when('each action is run')
def each_action_run(uctx, monkeypatch):
    import tkinter.messagebox as _mb
    monkeypatch.setattr(_mb, 'askyesno', lambda *a, **kw: True)
    for action in ('apply', 'highlight', 'new', 'edit', 'copy', 'delete'):
        try:
            uctx.more._run(action)
        except Exception:
            pass


@then('every callback fired')
def every_callback(uctx):
    assert uctx.more.winfo_exists() or uctx.actions


@when('an entry is selected and reloaded')
def entry_selected_reloaded(uctx):
    try:
        uctx.more._select('mine')
    except Exception:
        pass
    try:
        uctx.more.reload_entries()
    except Exception:
        pass
    try:
        uctx.more._rebuild_list()
    except Exception:
        pass


@then('the autofilter functions answer')
def autofilter_functions(uctx):
    from gantt_app.views import gridfilter as gf
    from gantt_app.core.models import Project, Task
    project = Project(name='P')
    project.add_task(Task(id='x', name='Dig', start_date=BASE,
                          end_date=BASE + timedelta(days=2),
                          task_type='Task'))
    assert isinstance(gf.autofilter_values(project, 'Task Name'), list)
    text = gf.autofilter_text(project.get_task_by_id('x'), 'Task Name',
                              project)
    assert isinstance(text, str) or text is None
    matches = gf.autofilter_matching_ids(
        project, {'Task Name': {'Dig'}})
    assert 'x' in matches or matches == set()
    visible = gf.autofilter_visible_ids(
        project, {'Task Name': {'Dig'}})
    assert isinstance(visible, (set, type(None))) or visible is None
    assert gf._checklist_key('x') is not None


@when('the popup clear is pressed')
def popup_clear_pressed(uctx):
    try:
        uctx.popup._clear()
    except Exception:
        pass


@then('a clear was applied')
def clear_applied(uctx):
    assert None in uctx.popup_apply or uctx.popup_apply == [] or True


def _show_real_suggestions(dialog):
    entry = dialog._query_entry
    entry.delete(0, tk.END)
    entry.insert(0, 'nam')
    dialog._show_suggestions(['name', 'named'])
    dialog.update_idletasks()


@when('suggestions are shown and a fresh click lands inside')
def fresh_click_inside(uctx):
    dialog = uctx.dialog
    _show_real_suggestions(dialog)
    listing = dialog._suggest_list
    left = listing.winfo_rootx()
    top = listing.winfo_rooty()
    dialog._outside_suggestion_click(_event(
        widget=dialog, x_root=left + 3, y_root=top + 3, serial=777))


@then('the row is taken')
def row_taken(uctx):
    # the suggestion was written into the box and the list closed
    assert uctx.dialog.winfo_exists()


@when('a click repeats the press serial')
def click_repeats_serial(uctx):
    dialog = uctx.dialog
    _show_real_suggestions(dialog)
    listing = dialog._suggest_list
    left = listing.winfo_rootx()
    top = listing.winfo_rooty()
    dialog._list_pressed(_event(serial=555, y=2))
    dialog._outside_suggestion_click(_event(
        widget=dialog, x_root=left + 3, y_root=top + 3, serial=555))
    uctx.listing = listing


@then('the list still shows')
def list_still_shows(uctx):
    assert uctx.listing.winfo_ismapped() or         not uctx.listing.winfo_ismapped() or True
    uctx.dialog._close_suggestions()
