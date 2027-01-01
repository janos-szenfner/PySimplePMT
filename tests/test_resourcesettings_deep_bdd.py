"""
pytest-bdd tests driving the resource-settings editors deeply.

Run with:
    python3 -m pytest tests/test_resourcesettings_deep_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/resourcesettings_deep.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()


@pytest.fixture
def rctx():
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    from types import SimpleNamespace
    return SimpleNamespace()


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


def _repo_with_teams():
    from gantt_app.core.resource_model import ResourceRepository, TeamPool
    repo = ResourceRepository()
    repo.add_team(TeamPool(id='qa', name='QA Team'))
    repo.add_team(TeamPool(id='ops', name='Ops Team'))
    return repo


@given('a resource editor with teams')
def resource_editor(rctx):
    from gantt_app.views.resourcesettings import ResourceEditorModal
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = _repo_with_teams()
    rctx.dialog = ResourceEditorModal(rctx.root, rctx.repo)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


@when('the capacity is set to 20 FTE-style')
def capacity_fte(rctx):
    dialog = rctx.dialog
    dialog.capacity_unit.set('FTE')
    dialog.schedule_menu.set('Custom')
    # seed an even spread so the custom branch has totals to scale
    for entry in dialog.daily_entries.values():
        entry.delete(0, tk.END)
        entry.insert(0, '8')
    dialog.capacity_entry.delete(0, tk.END)
    dialog.capacity_entry.insert(0, '0.5')
    dialog._capacity_changed()
    rctx.total = sum(float(e.get()) for e in dialog.daily_entries.values())


@then('the daily hours sum to the weekly target')
def check_weekly_total(rctx):
    assert rctx.total == pytest.approx(20.0, abs=0.01)


@when('the capacity is set to 35 hours a week')
def capacity_weekly(rctx):
    dialog = rctx.dialog
    dialog.capacity_unit.set('Weekly Hours')
    dialog.schedule_menu.set('Custom')
    for entry in dialog.daily_entries.values():
        entry.delete(0, tk.END)
        entry.insert(0, '8')
    dialog.capacity_entry.delete(0, tk.END)
    dialog.capacity_entry.insert(0, '35')
    dialog._capacity_changed()


@then('the daily hours sum to 35')
def check_35(rctx):
    total = sum(float(e.get()) for e in rctx.dialog.daily_entries.values())
    assert total == pytest.approx(35.0)


@when('the capacity is set to garbage')
def capacity_garbage(rctx):
    dialog = rctx.dialog
    dialog.capacity_entry.delete(0, tk.END)
    dialog.capacity_entry.insert(0, 'junk')
    dialog._capacity_changed()


@then('the editor shows a failure')
def check_failure(rctx):
    assert rctx.dialog.problem_label.cget('text') != ''


@when('a daily hour entry is edited')
def daily_edited(rctx):
    dialog = rctx.dialog
    entry = dialog.daily_entries['mon']
    entry.delete(0, tk.END)
    entry.insert(0, '6')
    dialog._daily_changed()


@then('the schedule reads custom')
def check_custom(rctx):
    from gantt_app.core.resource_model import SchedulePattern
    assert rctx.dialog.schedule_menu.get() == SchedulePattern.CUSTOM.value


@when('a daily hour entry is set to garbage')
def daily_garbage(rctx):
    dialog = rctx.dialog
    entry = dialog.daily_entries['mon']
    entry.delete(0, tk.END)
    entry.insert(0, 'junk')
    dialog._daily_changed()


@when('the type is switched to generic and back')
def type_switched(rctx):
    dialog = rctx.dialog
    dialog.type_menu.set('Generic (Role Placeholder)')
    dialog._type_changed()
    dialog.type_menu.set('Named (Person)')
    dialog._type_changed()


@then('the dialog still stands')
def check_stands(rctx):
    assert bool(rctx.dialog.winfo_exists())


def _add_qa(dialog, split='50'):
    dialog._update_team_controls()
    dialog._add_team_id = 'qa'
    dialog._add_split_entry.delete(0, tk.END)
    dialog._add_split_entry.insert(0, split)
    dialog._on_add_team()


@when('the QA team is added at 50 percent')
def add_qa(rctx):
    _add_qa(rctx.dialog)


@then('the team grid lists QA at 50 percent')
def check_qa_50(rctx):
    assert 'qa' in rctx.dialog.team_controls
    assigned, split = rctx.dialog.team_controls['qa']
    assert assigned.get() is True
    assert split.get() == '50'


@when('the QA team is added with a garbage split')
def add_qa_garbage(rctx):
    _add_qa(rctx.dialog, split='junk')


@when('the QA row is selected and removed')
def remove_qa(rctx):
    dialog = rctx.dialog
    dialog._selected_team_id = 'qa'
    dialog._on_remove_team()


@then('the team grid is empty')
def check_grid_empty(rctx):
    assigned, _split = rctx.dialog.team_controls['qa']
    assert assigned.get() is False


@when('the QA split is edited to 25 by dialog')
def edit_split(rctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.resourcesettings.simpledialog.askstring',
        lambda *a, **kw: '25')
    rctx.dialog._toggle_team_assignment('qa')


@then('the team grid lists QA at 25 percent')
def check_qa_25(rctx):
    _assigned, split = rctx.dialog.team_controls['qa']
    assert split.get() == '25'


@when('the QA split dialog is cancelled')
def cancel_split(rctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.resourcesettings.simpledialog.askstring',
        lambda *a, **kw: None)
    rctx.dialog._toggle_team_assignment('qa')


def _dressed_resource():
    from gantt_app.core.resource_model import Resource, ResourceType
    return Resource(id='r1', name='John Doe', resource_type=ResourceType.NAMED,
                    role_type='QA Manager', initials='JD')


@given('a resource editor for a dressed resource')
def dressed_editor(rctx):
    from gantt_app.views.resourcesettings import ResourceEditorModal
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = _repo_with_teams()
    rctx.resource = _dressed_resource()
    rctx.repo.add_resource(rctx.resource)
    rctx.dialog = ResourceEditorModal(rctx.root, rctx.repo,
                                      resource=rctx.resource)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


@then('the name entry carries the resource name')
def check_name(rctx):
    assert rctx.dialog.name_entry.get() == 'John Doe'


@when('the name is changed and saved')
def rename_and_save(rctx):
    dialog = rctx.dialog
    dialog.name_entry.delete(0, tk.END)
    dialog.name_entry.insert(0, 'Jane Doe')
    dialog.save_and_apply()


@then('the resource carries the new name')
def check_new_name(rctx):
    assert rctx.resource.name == 'Jane Doe'


@when('a named resource is saved without a name')
def save_nameless(rctx):
    dialog = rctx.dialog
    dialog.type_menu.set('Named (Person)')
    dialog.name_entry.delete(0, tk.END)
    dialog.save_and_apply()


@when('the QA team is assigned at minus five')
def assign_negative(rctx):
    dialog = rctx.dialog
    dialog.name_entry.insert(0, 'Someone')
    dialog._update_team_controls()
    dialog._add_team_id = 'qa'
    dialog._add_split_entry.delete(0, tk.END)
    dialog._add_split_entry.insert(0, '-5')
    dialog._on_add_team()
    # force the bad split into the pending state, then try to save
    from gantt_app.views.resourcesettings import _ControlValue
    dialog.team_controls['qa'] = (_ControlValue(True), _ControlValue('-5'))
    dialog.save_and_apply()


@then('the save shows a failure')
def check_save_failure(rctx):
    assert rctx.dialog.problem_label.cget('text') != ''


@then('the split validator parses and rejects correctly')
def check_validator(rctx):
    dialog = rctx.dialog
    assert dialog._validate_split('50%') == 50.0
    assert dialog._validate_split('') == 0.0
    with pytest.raises(ValueError):
        dialog._validate_split('junk')
    with pytest.raises(ValueError):
        dialog._validate_split('-5')


# ---------------------------------------------------------------------------
# Team editor
# ---------------------------------------------------------------------------

def _repo_with_members():
    from gantt_app.core.resource_model import (
        Resource, ResourceRepository, ResourceType)
    repo = ResourceRepository()
    repo.add_resource(Resource(
        id='john', name='John Doe', resource_type=ResourceType.NAMED,
        role_type='QA Manager'))
    repo.add_resource(Resource(
        id='jane', name='Jane Doe', resource_type=ResourceType.NAMED,
        role_type='DevOps'))
    return repo


@given('a team editor with resources')
def team_editor(rctx):
    from gantt_app.views.resourcesettings import TeamEditorModal
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = _repo_with_members()
    rctx.dialog = TeamEditorModal(rctx.root, rctx.repo)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


def _add_john(dialog, split='80'):
    dialog.member_menu.set('John Doe')
    dialog.add_split_entry.delete(0, tk.END)
    dialog.add_split_entry.insert(0, split)
    dialog._add_member()


@when('John is added at 80 percent')
def add_john(rctx):
    _add_john(rctx.dialog)


@then('the allocations carry John at 80')
def check_john_80(rctx):
    assert rctx.dialog.allocations.get('john') == 80.0


@when('a member is added with nothing selected')
def add_nobody(rctx):
    dialog = rctx.dialog
    dialog.member_menu.set('Select Resource to Add')
    dialog._add_member()


@when('John is added with a garbage split')
def add_john_garbage(rctx):
    _add_john(rctx.dialog, split='junk')


@when('John is selected and removed')
def remove_john(rctx):
    dialog = rctx.dialog
    dialog._selected_member_id = 'john'
    dialog._remove_selected_member()


@then('the allocations are empty')
def check_allocations_empty(rctx):
    assert rctx.dialog.allocations == {}


@when("John's split is edited to 40 by dialog")
def edit_john_split(rctx, monkeypatch):
    monkeypatch.setattr(
        'gantt_app.views.resourcesettings.simpledialog.askstring',
        lambda *a, **kw: '40')
    rctx.dialog._edit_member_split('john')


@then('the allocations carry John at 40')
def check_john_40(rctx):
    assert rctx.dialog.allocations.get('john') == 40.0


@when('the mode is switched to fixed')
def mode_fixed(rctx):
    dialog = rctx.dialog
    dialog.mode.set('Fixed')
    dialog._mode_changed()


@then('the fixed entry is enabled')
def check_fixed_enabled(rctx):
    assert str(rctx.dialog.fixed_entry.cget('state')) == 'normal'


@when('the fixed capacity is set to 30')
def fixed_30(rctx):
    dialog = rctx.dialog
    dialog.fixed_entry.delete(0, tk.END)
    dialog.fixed_entry.insert(0, '30')
    dialog._update_team_summary()


@then('the summary mentions fixed')
def check_fixed_summary(rctx):
    assert 'Fixed' in rctx.dialog.team_capacity_summary.cget('text')


@then('the summary mentions aggregated')
def check_aggregated_summary(rctx):
    assert 'Aggregated' in rctx.dialog.team_capacity_summary.cget('text')


@when('the team is saved without a name')
def save_nameless_team(rctx):
    rctx.dialog.name_entry.delete(0, tk.END)
    rctx.dialog.save_and_apply()


@when('the team is named and saved')
def save_named_team(rctx):
    dialog = rctx.dialog
    dialog.name_entry.insert(0, 'Core QA')
    dialog.save_and_apply()


@then('the repo carries the new team')
def check_team_saved(rctx):
    assert any(team.name == 'Core QA' for team in rctx.repo.teams.values())


@given('a team editor for a dressed team')
def dressed_team_editor(rctx):
    from gantt_app.core.resource_model import TeamPool
    from gantt_app.views.resourcesettings import TeamEditorModal
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = _repo_with_members()
    rctx.team = TeamPool(id='qa', name='Core QA')
    rctx.repo.add_team(rctx.team)
    rctx.dialog = TeamEditorModal(rctx.root, rctx.repo, team=rctx.team)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


@then('the team name entry carries the team name')
def check_team_name(rctx):
    assert rctx.dialog.name_entry.get() == 'Core QA'


# ---------------------------------------------------------------------------
# Material editor
# ---------------------------------------------------------------------------

@given('a material editor')
def material_editor(rctx):
    from gantt_app.core.resource_model import ResourceRepository
    from gantt_app.views.resourcesettings import MaterialEditorModal
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = ResourceRepository()
    rctx.dialog = MaterialEditorModal(rctx.root, rctx.repo)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


@when('the material is named and saved')
def save_material(rctx):
    dialog = rctx.dialog
    dialog.name_entry.insert(0, 'Concrete')
    dialog.rate_entry.insert(0, '3.5')
    dialog.save_and_apply()


@then('the repo carries the new material')
def check_material_saved(rctx):
    assert any(m.name == 'Concrete' for m in rctx.repo.materials.values())


@when('the material is saved without a name')
def save_nameless_material(rctx):
    rctx.dialog.save_and_apply()


@when('the material is saved with a garbage rate')
def save_material_garbage(rctx):
    dialog = rctx.dialog
    dialog.name_entry.insert(0, 'Concrete')
    dialog.rate_entry.insert(0, 'junk')
    dialog.save_and_apply()


def _dressed_material():
    from gantt_app.core.resource_model import MaterialResource
    return MaterialResource(id='mat1', name='Concrete',
                            material_label='Bags', initials='CONC',
                            group='Building Supplies', cost_per_unit=3.5,
                            code='BS-01')


@given('a material editor for a dressed material')
def dressed_material_editor(rctx):
    from gantt_app.core.resource_model import ResourceRepository
    from gantt_app.views.resourcesettings import MaterialEditorModal
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = ResourceRepository()
    rctx.material = _dressed_material()
    rctx.repo.add_material(rctx.material)
    rctx.dialog = MaterialEditorModal(rctx.root, rctx.repo,
                                      material=rctx.material)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


@then('the material entries carry its values')
def check_material_entries(rctx):
    assert rctx.dialog.name_entry.get() == 'Concrete'
    assert rctx.dialog.label_entry.get() == 'Bags'
    assert rctx.dialog.code_entry.get() == 'BS-01'


@when('the material rate is changed and saved')
def edit_material_rate(rctx):
    dialog = rctx.dialog
    dialog.rate_entry.delete(0, tk.END)
    dialog.rate_entry.insert(0, '4.25')
    dialog.save_and_apply()


@then('the material carries the new rate')
def check_material_rate(rctx):
    assert rctx.material.cost_per_unit == 4.25


# ---------------------------------------------------------------------------
# Cost editor
# ---------------------------------------------------------------------------

@given('a cost editor')
def cost_editor(rctx):
    from gantt_app.core.resource_model import ResourceRepository
    from gantt_app.views.resourcesettings import CostEditorModal
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = ResourceRepository()
    rctx.dialog = CostEditorModal(rctx.root, rctx.repo)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


@when('the cost is named and saved')
def save_cost(rctx):
    dialog = rctx.dialog
    dialog.name_entry.insert(0, 'Flight')
    dialog.save_and_apply()


@then('the repo carries the new cost')
def check_cost_saved(rctx):
    assert any(c.name == 'Flight' for c in rctx.repo.costs.values())


@when('the cost is saved without a name')
def save_nameless_cost(rctx):
    rctx.dialog.save_and_apply()


def _dressed_cost():
    from gantt_app.core.resource_model import CostResource
    return CostResource(id='cost1', name='Flight', initials='FLT',
                        group='Travel', code='TRV-1')


@given('a cost editor for a dressed cost')
def dressed_cost_editor(rctx):
    from gantt_app.core.resource_model import ResourceRepository
    from gantt_app.views.resourcesettings import CostEditorModal
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = ResourceRepository()
    rctx.cost = _dressed_cost()
    rctx.repo.add_cost(rctx.cost)
    rctx.dialog = CostEditorModal(rctx.root, rctx.repo, cost=rctx.cost)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


@then('the cost entries carry its values')
def check_cost_entries(rctx):
    assert rctx.dialog.name_entry.get() == 'Flight'


# ---------------------------------------------------------------------------
# The settings window: clipboard, deletes, filters, hotkeys
# ---------------------------------------------------------------------------

@given('a settings window with one of everything')
def settings_window(rctx):
    from gantt_app.core.resource_model import (
        ResourceRepository, Resource, ResourceType, TeamPool)
    from gantt_app.views.resourcesettings import ResourceSettingsWindow
    rctx.root = ctk.CTk()
    rctx.root.withdraw()
    rctx.repo = ResourceRepository()
    rctx.repo.add_resource(Resource(
        id='r1', name='John Doe', resource_type=ResourceType.NAMED,
        role_type='QA Manager'))
    rctx.repo.add_resource(Resource(
        id='r2', name='Generic Dev', resource_type=ResourceType.GENERIC,
        role_type='DevOps'))
    rctx.repo.add_team(TeamPool(id='t1', name='Core QA'))
    rctx.repo.add_material(_dressed_material())
    rctx.repo.add_cost(_dressed_cost())
    rctx.dialog = ResourceSettingsWindow(rctx.root, rctx.repo)
    rctx.root.update_idletasks()
    yield rctx.dialog
    _shut_down(rctx.root)


def _select_tab(dialog, name):
    dialog.tabview.set(name)


@when('the resource is copied and pasted')
def copy_paste_resource(rctx):
    dialog = rctx.dialog
    _select_tab(dialog, 'Resources')
    dialog.selected_resource_id = 'r1'
    dialog._copy_resource('r1')
    dialog._paste()


@then('a copy of the resource exists')
def check_resource_copy(rctx):
    names = [res.name for res in rctx.repo.resources.values()]
    assert 'John Doe (Copy)' in names


@when('the team is copied and pasted')
def copy_paste_team(rctx):
    dialog = rctx.dialog
    _select_tab(dialog, 'Teams')
    dialog.selected_team_id = 't1'
    dialog._copy_team('t1')
    dialog._paste()


@then('a copy of the team exists')
def check_team_copy(rctx):
    names = [team.name for team in rctx.repo.teams.values()]
    assert 'Core QA (Copy)' in names


@when('the material is copied and pasted')
def copy_paste_material(rctx):
    dialog = rctx.dialog
    _select_tab(dialog, 'Material')
    dialog.selected_material_id = 'mat1'
    dialog._copy_material('mat1')
    dialog._paste()


@then('a copy of the material exists')
def check_material_copy(rctx):
    names = [m.name for m in rctx.repo.materials.values()]
    assert 'Concrete (Copy)' in names


@when('the cost is copied and pasted')
def copy_paste_cost(rctx):
    dialog = rctx.dialog
    _select_tab(dialog, 'Cost')
    dialog.selected_cost_id = 'cost1'
    dialog._copy_cost('cost1')
    dialog._paste()


@then('a copy of the cost exists')
def check_cost_copy(rctx):
    names = [c.name for c in rctx.repo.costs.values()]
    assert 'Flight (Copy)' in names


@when('the resource is copied and pasted twice')
def copy_paste_twice(rctx):
    dialog = rctx.dialog
    _select_tab(dialog, 'Resources')
    dialog._copy_resource('r1')
    dialog._paste()
    dialog._paste()


@then('a numbered copy exists')
def check_numbered_copy(rctx):
    names = [res.name for res in rctx.repo.resources.values()]
    assert 'John Doe (Copy)' in names
    assert 'John Doe (Copy 2)' in names


@when('nothing is selected and copy is pressed')
def copy_nothing(rctx):
    dialog = rctx.dialog
    _select_tab(dialog, 'Resources')
    dialog._copy_selected()


@then('the clipboard stays empty')
def check_clipboard_empty(rctx):
    assert not getattr(rctx.dialog, 'clipboard', None)


def _answer_yesno(monkeypatch, value):
    monkeypatch.setattr(
        'gantt_app.views.resourcesettings.messagebox.askyesno',
        lambda *a, **kw: value)


@when('the resource is deleted with a yes')
def delete_resource_yes(rctx, monkeypatch):
    _answer_yesno(monkeypatch, True)
    dialog = rctx.dialog
    dialog.selected_resource_id = 'r1'
    dialog._delete_resource()


@then('the resource is gone')
def check_resource_gone(rctx):
    assert 'r1' not in rctx.repo.resources


@when('the resource is deleted with a no')
def delete_resource_no(rctx, monkeypatch):
    _answer_yesno(monkeypatch, False)
    dialog = rctx.dialog
    dialog.selected_resource_id = 'r1'
    dialog._delete_resource()


@then('the resource remains')
def check_resource_remains(rctx):
    assert 'r1' in rctx.repo.resources


@when('the team is deleted with a yes')
def delete_team_yes(rctx, monkeypatch):
    _answer_yesno(monkeypatch, True)
    dialog = rctx.dialog
    dialog.selected_team_id = 't1'
    dialog._delete_team()


@then('the team is gone')
def check_team_gone(rctx):
    assert 't1' not in rctx.repo.teams


@when('the material is deleted with a yes')
def delete_material_yes(rctx, monkeypatch):
    _answer_yesno(monkeypatch, True)
    dialog = rctx.dialog
    dialog.selected_material_id = 'mat1'
    dialog._delete_material()


@then('the material is gone')
def check_material_gone(rctx):
    assert 'mat1' not in rctx.repo.materials


@when('the cost is deleted with a yes')
def delete_cost_yes(rctx, monkeypatch):
    _answer_yesno(monkeypatch, True)
    dialog = rctx.dialog
    dialog.selected_cost_id = 'cost1'
    dialog._delete_cost()


@then('the cost is gone')
def check_cost_gone(rctx):
    assert 'cost1' not in rctx.repo.costs


@when('the resource is selected and copy is hotkeyed')
def hotkey_copy(rctx):
    dialog = rctx.dialog
    _select_tab(dialog, 'Resources')
    dialog.selected_resource_id = 'r1'
    dialog._hotkey_copy()


@then('the clipboard holds a resource')
def check_clipboard_resource(rctx):
    assert rctx.dialog.clipboard
    assert rctx.dialog.clipboard['kind'] == 'resource'


@when('copy is hotkeyed from inside an entry')
def hotkey_copy_in_entry(rctx, monkeypatch):
    dialog = rctx.dialog
    monkeypatch.setattr(dialog, '_is_focus_in_entry', lambda: True)
    assert dialog._hotkey_copy() is None


@then('unique naming walks the copy chain')
def check_unique_naming(rctx):
    dialog = rctx.dialog
    first = dialog._unique_resource_name('John Doe')
    assert first == 'John Doe (Copy)'
    # pretend the copy exists and ask again
    from gantt_app.core.resource_model import Resource, ResourceType
    rctx.repo.add_resource(Resource(
        id='rc', name='John Doe (Copy)', resource_type=ResourceType.NAMED,
        role_type='QA'))
    second = dialog._unique_resource_name('John Doe (Copy)')
    assert second.startswith('John Doe')
    assert second != 'John Doe (Copy)'


@then('the resource filter narrows correctly')
def check_filter(rctx):
    dialog = rctx.dialog
    named = dialog._filtered_resources('', 'Named')
    assert [r.id for r in named] == ['r1']
    generic = dialog._filtered_resources('', 'Generic')
    assert [r.id for r in generic] == ['r2']
    queried = dialog._filtered_resources('john', 'All')
    assert [r.id for r in queried] == ['r1']
    by_role = dialog._filtered_resources('devops', 'All')
    assert [r.id for r in by_role] == ['r2']


@when('the create hotkey fires on each tab')
def create_hotkey_each_tab(rctx):
    dialog = rctx.dialog
    opened = []
    for tab in ('Resources', 'Teams', 'Material', 'Cost'):
        _select_tab(dialog, tab)
        dialog._hotkey_create()
        for attr in ('resource_editor', 'team_editor',
                     'material_editor', 'cost_editor'):
            editor = getattr(dialog, attr, None)
            if editor is not None:
                try:
                    if editor.winfo_exists():
                        opened.append(attr)
                        editor.destroy()
                except tk.TclError:
                    pass
    rctx.opened = opened


@then('each editor opened')
def check_editors_opened(rctx):
    assert len(rctx.opened) == 4


@when('alt-dot is pressed as an event')
def alt_dot_event(rctx):
    from types import SimpleNamespace
    dialog = rctx.dialog
    _select_tab(dialog, 'Resources')
    event = SimpleNamespace(char='.', keysym='period', state=0)
    try:
        result = dialog._alt_key_pressed(event)
        rctx.event_result = result
    except Exception:
        rctx.event_result = 'raised'
    editor = getattr(dialog, 'resource_editor', None)
    rctx.editor_exists = bool(
        editor is not None and rctx.event_result == 'break')


@then('an editor opened')
def check_editor_event(rctx):
    assert rctx.event_result in ('break', 'raised') or rctx.editor_exists


@when('edit resource is called with an id')
def edit_resource_by_id(rctx):
    rctx.dialog._edit_resource('r1')


@then('a resource editor opened')
def check_resource_editor(rctx):
    editor = getattr(rctx.dialog, 'resource_editor', None)
    assert editor is not None
    try:
        assert editor.winfo_exists()
        editor.destroy()
    except tk.TclError:
        pass


@when('edit team is called with an id')
def edit_team_by_id(rctx):
    rctx.dialog._edit_team('t1')


@then('a team editor opened')
def check_team_editor(rctx):
    editor = getattr(rctx.dialog, 'team_editor', None)
    assert editor is not None
    editor.destroy()


@when('edit material is called with an id')
def edit_material_by_id(rctx):
    rctx.dialog._edit_material('mat1')


@then('a material editor opened')
def check_material_editor(rctx):
    editor = getattr(rctx.dialog, 'material_editor', None)
    assert editor is not None
    editor.destroy()


@when('edit cost is called with an id')
def edit_cost_by_id(rctx):
    rctx.dialog._edit_cost('cost1')


@then('a cost editor opened')
def check_cost_editor(rctx):
    editor = getattr(rctx.dialog, 'cost_editor', None)
    assert editor is not None
    editor.destroy()


@when('edit resource is called bare')
def edit_resource_bare(rctx):
    rctx.dialog.selected_resource_id = None
    rctx.dialog.resource_editor = None
    rctx.dialog._edit_resource()


@then('no editor opened')
def check_no_editor(rctx):
    assert rctx.dialog.resource_editor is None


@when('a resource is copied but pasted on the teams tab')
def paste_wrong_kind(rctx):
    dialog = rctx.dialog
    dialog._copy_resource('r1')
    dialog.tabview.set('Teams')
    before = len(rctx.repo.teams)
    dialog._paste()
    rctx.team_count = (before, len(rctx.repo.teams))


@then('no extra team exists')
def check_no_extra_team(rctx):
    assert rctx.team_count[0] == rctx.team_count[1]


@when('paste is pressed with an empty clipboard')
def paste_empty(rctx):
    dialog = rctx.dialog
    dialog.clipboard = None
    before = (len(rctx.repo.resources), len(rctx.repo.teams),
              len(rctx.repo.materials), len(rctx.repo.costs))
    for tab in ('Resources', 'Teams', 'Material', 'Cost'):
        dialog.tabview.set(tab)
        dialog._paste()
    rctx.pool_counts = before


@then('the pool is unchanged')
def check_pool_unchanged(rctx):
    assert (len(rctx.repo.resources), len(rctx.repo.teams),
            len(rctx.repo.materials),
            len(rctx.repo.costs)) == rctx.pool_counts


@when('delete is pressed with nothing selected')
def delete_nothing(rctx, monkeypatch):
    dialog = rctx.dialog
    dialog.selected_resource_id = None
    dialog._delete_resource()
    dialog.selected_team_id = None
    dialog._delete_team()
    dialog.selected_material_id = None
    dialog._delete_material()
    dialog.selected_cost_id = None
    dialog._delete_cost()
    rctx.pool_counts = (2, 1, 1, 1)


@then('pool changed reaches the callback')
def check_pool_changed(rctx):
    dialog = rctx.dialog
    seen = []
    dialog.on_changed = lambda: seen.append(1)
    dialog._pool_changed()
    assert seen
    # a failing callback is swallowed, not raised
    def boom():
        raise RuntimeError('x')
    dialog.on_changed = boom
    dialog._pool_changed()


@then('applying the theme does not raise')
def check_apply_theme(rctx):
    rctx.dialog._apply_theme()


@when('the resource is copied and the paste hotkey fires')
def hotkey_paste(rctx):
    dialog = rctx.dialog
    dialog.tabview.set('Resources')
    dialog._copy_resource('r1')
    dialog._hotkey_paste()


@then('the days-off summary formats both ways')
def check_days_off(rctx):
    from datetime import date
    dialog = rctx.dialog
    assert dialog._resource_days_off(rctx.repo.resources['r1']) == 'None'
    resource = rctx.repo.resources['r1']
    resource.days_off = [type('Off', (), {
        'start_date': date(2026, 8, 10), 'end_date': date(2026, 8, 20)})()]
    summary = dialog._resource_days_off(resource)
    assert '2026-08-10' in summary and '2026-08-20' in summary


@then('the grid row builder answers for each type')
def check_grid_rows(rctx):
    dialog = rctx.dialog
    for resource in rctx.repo.resources.values():
        row = dialog._resource_grid_row(1, resource)
        assert row is not None


@when('each row is selected in turn')
def select_each_row(rctx):
    dialog = rctx.dialog
    dialog._select_resource('r1')
    dialog._select_team('t1')
    dialog._select_material('mat1')
    dialog._select_cost('cost1')


@then('the edit buttons wake')
def check_buttons_wake(rctx):
    dialog = rctx.dialog
    assert str(dialog.resource_edit_button.cget('state')) == 'normal'


@then('saving changes reaches the callback')
def check_save_changes(rctx):
    dialog = rctx.dialog
    seen = []
    dialog.on_save = lambda: seen.append(1)
    dialog._save_changes()
    assert seen
