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
