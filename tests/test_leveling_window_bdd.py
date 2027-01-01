"""
pytest-bdd tests for the levelling preview window.

Run with:
    python3 -m pytest tests/test_leveling_window_bdd.py -q

Needs a display; skips where there is none.
"""
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest
import customtkinter as ctk
from pytest_bdd import given, scenarios, then, when

scenarios('features/leveling_window.feature')


def _display_available() -> bool:
    try:
        root = tk.Tk()
    except Exception:
        return False
    root.destroy()
    return True


HAVE_DISPLAY = _display_available()
DAY = datetime(2026, 3, 2)


def _move():
    return SimpleNamespace(
        task_name='Dig', old_start=DAY, new_start=DAY,
        delay_days=2, new_finish=DAY)


def _issue():
    return SimpleNamespace(resource_name='Jane', day=DAY,
                           over_by=2.5, detail='over booked')


def _plan(**overrides):
    plan = SimpleNamespace(
        moves=[_move()], unresolved=[_issue()],
        overallocations_found=3, finish_slipped=True,
        skipped=['hard'], gave_up=False)
    for key, value in overrides.items():
        setattr(plan, key, value)
    return plan


@pytest.fixture
def lctx():
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    ctx = SimpleNamespace()
    ctx.root = ctk.CTk()
    ctx.root.withdraw()
    yield ctx
    try:
        for child in list(ctx.root.children.values()):
            try:
                child.destroy()
            except Exception:
                pass
        ctx.root.destroy()
    except Exception:
        pass
    from gantt_app.views.leveling import LevelingPreviewWindow
    LevelingPreviewWindow._open_window = None


def _open_window(lctx, monkeypatch, plan):
    from gantt_app.core.models import Project
    from gantt_app.views.leveling import LevelingPreviewWindow
    from gantt_app.views.leveling import show_leveling_preview
    monkeypatch.setattr('gantt_app.views.leveling.preview',
                        lambda project, options: plan)
    window = show_leveling_preview(
        lctx.root, Project(name='P'),
        apply_callback=lambda p: lctx.received.append(p))
    lctx.root.update_idletasks()
    return window


@given('a levelling window over a full plan')
def full_plan_window(lctx, monkeypatch):
    lctx.received = []
    lctx.window = _open_window(lctx, monkeypatch, _plan())


@then('the moves table has rows')
def moves_rows(lctx):
    assert lctx.window.tree.get_children()


@then('the unresolved table has rows')
def unresolved_rows(lctx):
    assert lctx.window.unresolved_tree.get_children()


@then('the summary mentions slipping and skipping')
def summary_slipping(lctx):
    text = lctx.window.summary_label.cget('text')
    assert 'slip' in text and 'skipped' in text


@given('a levelling window over a clean plan')
def clean_plan_window(lctx, monkeypatch):
    lctx.received = []
    lctx.window = _open_window(
        lctx, monkeypatch,
        _plan(moves=[], unresolved=[], overallocations_found=0))


@then('the summary says nothing to level')
def summary_clean(lctx):
    assert 'nothing to level' in lctx.window.summary_label.cget('text')


@given('a levelling window over a tidy plan')
def tidy_plan_window(lctx, monkeypatch):
    lctx.received = []
    lctx.window = _open_window(
        lctx, monkeypatch,
        _plan(finish_slipped=False, skipped=[], unresolved=[]))


@then('the summary says the finish is unchanged')
def summary_unchanged(lctx):
    assert 'unchanged' in lctx.window.summary_label.cget('text')


@when('apply is pressed')
def press_apply(lctx):
    lctx.window._apply()
    lctx.root.update_idletasks()


@then('the callback received the plan')
def callback_got_plan(lctx):
    assert len(lctx.received) == 1
    assert lctx.received[0].moves


@then('the window is gone')
def window_gone(lctx):
    try:
        exists = bool(lctx.window.winfo_exists())
    except tk.TclError:
        exists = False
    assert not exists


@when('the preview is opened again')
def reopen(lctx, monkeypatch):
    from gantt_app.core.models import Project
    from gantt_app.views.leveling import show_leveling_preview
    monkeypatch.setattr('gantt_app.views.leveling.preview',
                        lambda project, options: _plan())
    lctx.again = show_leveling_preview(lctx.root, Project(name='P'))


@then('it is the same window')
def same_window(lctx):
    assert lctx.again is lctx.window


@given('a levelling window over a capped plan')
def capped_plan_window(lctx, monkeypatch):
    lctx.received = []
    lctx.window = _open_window(lctx, monkeypatch, _plan(gave_up=True))


@then('the summary mentions the pass cap')
def summary_capped(lctx):
    assert 'pass cap' in lctx.window.summary_label.cget('text')


@when('the window is destroyed')
def destroy_window(lctx):
    lctx.window.destroy()
    lctx.root.update_idletasks()


@then('no open window is remembered')
def no_open_window(lctx):
    from gantt_app.views.leveling import LevelingPreviewWindow
    assert LevelingPreviewWindow._open_window is not lctx.window
