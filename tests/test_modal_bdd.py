"""
pytest-bdd tests for the grab retry logic (gantt_app/views/modal.py).

Run with:
    python3 -m pytest tests/test_modal_bdd.py -q

The window is a stand-in whose viewability the test controls, so
nothing here needs a display. The grab handover itself is pinned in
test_dialog_chrome_bdd.py.
"""
import tkinter as tk
from types import SimpleNamespace

import pytest
from pytest_bdd import given, scenarios, then, when

from gantt_app.views import modal

scenarios('features/modal.feature')


class _StandInWindow:
    """A window whose existence, viewability and grab the test controls."""

    def __init__(self, exists=True, viewable=False):
        self._exists = exists
        self._viewable = viewable
        self.grabbed = False
        self.scheduled = []

    def winfo_exists(self):
        return self._exists

    def winfo_viewable(self):
        if not self._viewable:
            raise tk.TclError('window is not viewable')
        return True

    def grab_set(self):
        self.grabbed = True

    def after(self, ms, callback, *args):
        self.scheduled.append((ms, callback, args))
        return len(self.scheduled)


@pytest.fixture
def ctx():
    return SimpleNamespace(window=None)


@given('a stand-in window that is viewable')
def viewable(ctx):
    ctx.window = _StandInWindow(viewable=True)


@given('a stand-in window that is not yet viewable')
def not_yet(ctx):
    ctx.window = _StandInWindow(viewable=False)


@given('a stand-in window that is never viewable')
def never(ctx):
    ctx.window = _StandInWindow(viewable=False)


@given('a stand-in window that does not exist')
def gone(ctx):
    ctx.window = _StandInWindow(exists=False)


@when('the grab is requested')
def request_grab(ctx):
    modal.grab_when_visible(ctx.window)


@when('the grab is requested at the last attempt')
def request_last(ctx):
    modal.grab_when_visible(ctx.window, attempt=modal.MAX_ATTEMPTS)


@then('the grab was set')
def grabbed(ctx):
    assert ctx.window.grabbed


@then('no grab was set')
def not_grabbed(ctx):
    assert not ctx.window.grabbed


@then('a retry was scheduled')
def retry_scheduled(ctx):
    assert len(ctx.window.scheduled) == 1
    ms, callback, args = ctx.window.scheduled[0]
    assert ms == modal.RETRY_DELAY_MS
    assert callback is modal.grab_when_visible


@then('no retry was scheduled')
def no_retry(ctx):
    assert ctx.window.scheduled == []
