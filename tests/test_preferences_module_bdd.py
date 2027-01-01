"""
pytest-bdd tests for the application preferences module.

Run with:
    python3 -m pytest tests/test_preferences_module_bdd.py -q

No display needed - the module is pure file logic.
"""
import json
from types import SimpleNamespace

import pytest
from pytest_bdd import given, scenarios, then, when

scenarios('features/preferences_module.feature')


@pytest.fixture
def pctx():
    return SimpleNamespace()


@given('a temporary settings directory')
def temp_settings(pctx, tmp_path, monkeypatch):
    from gantt_app.views import theme
    monkeypatch.setattr(theme, 'settings_directory', lambda: tmp_path)
    pctx.dir = tmp_path
    pctx.file = tmp_path / theme.SETTINGS_FILE


def _load_prefs():
    from gantt_app.views import preferences
    return preferences


@then('the calendar library is the presets')
def library_is_presets(pctx):
    prefs = _load_prefs()
    from gantt_app.core.calendarregistry import default_registry
    loaded = prefs.load_calendar_library()
    expected = default_registry()
    assert [c.name for c in loaded] == \
        [c.name for c in expected]


@then('the baseline slot preferences are empty')
def slots_empty(pctx):
    assert _load_prefs().load_baseline_slot_preferences() == {}


@when('the settings file is filled with junk')
def junk_file(pctx):
    pctx.file.write_text('not json at all {{{', encoding='utf-8')


@when('the settings file holds a list')
def list_file(pctx):
    pctx.file.write_text('[1, 2, 3]', encoding='utf-8')


@when('the calendar library is saved')
def save_library(pctx):
    prefs = _load_prefs()
    from gantt_app.core.calendarregistry import default_registry
    pctx.registry = default_registry()
    assert prefs.save_calendar_library(pctx.registry)


@then('the file carries the calendars key')
def file_has_calendars(pctx):
    data = json.loads(pctx.file.read_text(encoding='utf-8'))
    assert 'calendars' in data


@then('loading them back answers the same library')
def library_roundtrip(pctx):
    prefs = _load_prefs()
    loaded = prefs.load_calendar_library()
    assert [c.name for c in loaded] == \
        [c.name for c in pctx.registry]


@when('baseline preferences are saved on top')
def save_slots(pctx):
    prefs = _load_prefs()
    pctx.slots = {1: {'name': 'Tender', 'color': '#ff0000'},
                  2: {'name': 'Contract', 'color': '#00ff00'}}
    assert prefs.save_baseline_slot_preferences(pctx.slots)


@then('the file still carries the calendars key')
def file_still_has_calendars(pctx):
    data = json.loads(pctx.file.read_text(encoding='utf-8'))
    assert 'calendars' in data
    assert 'baseline_slots' in data


@when('the calendars key holds junk')
def junk_calendars(pctx):
    pctx.file.write_text(json.dumps({'calendars': {'not': 'a registry'}}),
                         encoding='utf-8')


@then('the calendar library is empty')
def library_empty(pctx):
    loaded = _load_prefs().load_calendar_library()
    assert len(loaded) == 0


@then('loading them answers the same entries')
def slots_roundtrip(pctx):
    loaded = _load_prefs().load_baseline_slot_preferences()
    assert loaded == pctx.slots


@when('the slots key carries bad entries')
def bad_slots(pctx):
    data = {'baseline_slots': {
        '1': {'name': 'Good', 'color': '#111111'},
        'x': {'name': 'Bad'},
        '99': {'name': 'Too high'},
        '2': 'not a dict',
    }}
    pctx.file.write_text(json.dumps(data), encoding='utf-8')


@then('only the good slots load')
def only_good_slots(pctx):
    loaded = _load_prefs().load_baseline_slot_preferences()
    assert list(loaded) == [1]
    assert loaded[1]['name'] == 'Good'


@when('preferences are applied to a baseline manager')
def apply_to_manager(pctx):
    from gantt_app.core.baselines import BaselineManager
    manager = BaselineManager()
    pctx.manager = manager
    pctx.applied = _load_prefs().apply_baseline_slot_preferences(
        manager, {1: {'name': 'Tender', 'color': '#abcdef'}})


@then('the slot carries the stored name and colour')
def slot_overlaid(pctx):
    assert pctx.applied is True
    slot = pctx.manager.get_slot(1)
    assert slot.display_name == 'Tender'
    assert slot.color == '#abcdef'


@then('applying to nothing answers False')
def apply_none(pctx):
    assert _load_prefs().apply_baseline_slot_preferences(None) is False


@then('applying empty preferences answers False')
def apply_empty(pctx):
    from gantt_app.core.baselines import BaselineManager
    assert _load_prefs().apply_baseline_slot_preferences(
        BaselineManager(), {}) is False
