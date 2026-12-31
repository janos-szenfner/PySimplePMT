"""
pytest-bdd tests for the baseline set/clear dialogs
(gantt_app/views/baselinedialog.py).

Run with:
    python3 -m pytest tests/test_baselinedialog_bdd.py -q

The manager behind the dialogs is pinned in baselines.feature; what is
pinned here is the dialogs' own behaviour. Needs a display; skips where
there is none. The confirmation boxes are faked.
"""
import tkinter as tk
from datetime import datetime
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.core.baselines import BaselineManager
from gantt_app.core.models import Project, Task

scenarios('features/baselinedialog.feature')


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
    if not HAVE_DISPLAY:
        pytest.skip('needs a display')
    import customtkinter as ctk

    ctx = SimpleNamespace(infos=[], errors=[], confirm_answer=True,
                          confirm_asked=[], rollup_seen=[], dialog=None)
    root = ctk.CTk()
    root.withdraw()
    ctx.root = root
    yield ctx
    if ctx.dialog is not None:
        try:
            ctx.dialog.destroy()
        except Exception:
            pass
    try:
        root.destroy()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def _fake_boxes(ctx, monkeypatch):
    from gantt_app.views import baselinedialog
    monkeypatch.setattr(baselinedialog.messagebox, 'showinfo',
                        lambda *a: ctx.infos.append(a))
    monkeypatch.setattr(baselinedialog.messagebox, 'askyesno',
                        lambda *a: (ctx.confirm_asked.append(a),
                                    ctx.confirm_answer)[1])


@given('a Tk root and a project with a baseline manager')
def project_with_manager(ctx):
    ctx.project = Project(name='Plan')
    today = datetime(2026, 1, 5)
    ctx.project.tasks = [Task(id='t1', name='One', start_date=today,
                              end_date=today)]
    ctx.manager = BaselineManager()


@given('slot 2 is the active baseline')
def make_slot2_active(ctx):
    ctx.manager.set_baseline(ctx.project, 2, set_active=True)


@given('baseline 1 is captured')
def capture_baseline1(ctx):
    ctx.manager.set_baseline(ctx.project, 1, set_active=False)


@when('the set dialog is opened')
def open_set(ctx):
    from gantt_app.views.baselinedialog import BaselineSetDialog
    ctx.dialog = BaselineSetDialog(ctx.root, ctx.project, ctx.manager)
    ctx.root.update_idletasks()


@when('the clear dialog is opened')
def open_clear(ctx):
    from gantt_app.views.baselinedialog import BaselineClearDialog
    ctx.dialog = BaselineClearDialog(ctx.root, ctx.project, ctx.manager)
    ctx.root.update_idletasks()


@then("the chosen slot is slot 2's label")
def check_slot2(ctx):
    label = ctx.manager.slots[1].status_label()
    assert ctx.dialog._slot_var.get() == label


@when('the roll-up box is ticked')
def tick_rollup(ctx):
    ctx.dialog._rollup_var.set(True)


@when('OK is pressed')
def press_ok(ctx, monkeypatch):
    _spy_rollup(ctx, monkeypatch)
    ctx.dialog._on_ok()


@when('OK is pressed with the confirmation answered no')
def press_ok_no(ctx):
    ctx.confirm_answer = False
    ctx.dialog._on_ok()


@when('OK is pressed with the confirmation answered yes')
def press_ok_yes(ctx):
    ctx.confirm_answer = True
    ctx.dialog._on_ok()


def _spy_rollup(ctx, monkeypatch):
    """Record the rollup flag the capture is asked for."""
    real = ctx.manager.set_baseline

    def spy(project, number, **kwargs):
        ctx.rollup_seen.append(kwargs.get('rollup'))
        return real(project, number, **kwargs)

    monkeypatch.setattr(ctx.manager, 'set_baseline', spy)


@then('baseline 1 is set')
def check_set(ctx):
    assert ctx.manager.get_slot(1).is_set


@then('no slot is active')
def check_inactive(ctx):
    assert ctx.manager.active_slot_number is None


@then('the capture was asked to roll up')
def check_rollup(ctx):
    assert ctx.rollup_seen == [True]


@then('baseline 1 is still set')
def check_still_set(ctx):
    assert ctx.manager.get_slot(1).is_set


@then('baseline 1 is unset')
def check_unset(ctx):
    assert not ctx.manager.get_slot(1).is_set


@then('the already-unset box was shown')
def check_unset_box(ctx):
    assert any('already unset' in str(args) for args in ctx.infos)


@then('no confirmation was asked')
def check_no_confirm(ctx):
    assert ctx.confirm_asked == []
