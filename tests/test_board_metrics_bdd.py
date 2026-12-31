"""
pytest-bdd tests for the arithmetic behind the dashboard and timeline
panels (gantt_app/utils/boardrender.py).

Run with:
    python3 -m pytest tests/test_board_metrics_bdd.py -q

The drawn panels and the exports are pinned in tests/test_boards.py;
what is pinned here is the arithmetic they draw with, which had no test
at all. Nothing needs a display.
"""
from datetime import datetime
from types import SimpleNamespace

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from gantt_app.utils.boardrender import (
    _add_months, _lane_subtrack, _spread_callout, clip_to_width,
    duration_by_type, kpi_metrics, weighted_progress,
)

scenarios('features/board_metrics.feature')


@pytest.fixture
def ctx():
    return SimpleNamespace(rows=[], result=None, ends=None, sub=None,
                           landing=None, clipped=None, pen=None)


def _row(duration=0, progress=0, level=1, type_='Task',
         milestone=False, status=''):
    """One dashboard row, the way dashboard_rows writes it."""
    return {'ID': 'x', 'Name': 'x', 'Type': type_, 'Milestone': milestone,
            'Status': status, 'Duration': duration, 'Progress': progress,
            'Level': level, 'Cost': 0.0}


# ---- weighted progress -----------------------------------------------------

@given('top-level rows of 8 days at 0 percent and 2 days at 100 percent')
def rows_weighted(ctx):
    ctx.rows = [_row(8, 0), _row(2, 100)]


@given('a top-level row of 4 days at 50 percent with a child at 100 percent')
def rows_with_child(ctx):
    ctx.rows = [_row(4, 50), _row(3, 100, level=2)]


@given('top-level rows of 0 days at 80 percent')
def rows_durationless(ctx):
    ctx.rows = [_row(0, 80), _row(0, 80)]


@when('the weighted progress is worked out')
def weigh(ctx):
    ctx.result = weighted_progress(ctx.rows)


@then(parsers.parse('the weighted progress is {percent:d} percent'))
def check_weighted(ctx, percent):
    assert ctx.result == pytest.approx(float(percent))


# ---- duration by type -------------------------------------------------------

@given('rows of two 3-day Tasks and one 2-day Phase')
def rows_two_types(ctx):
    ctx.rows = [_row(3, type_='Task'), _row(3, type_='Task'),
                _row(2, type_='Phase')]


@given('a 0-day milestone row typed as a Task')
def rows_milestone(ctx):
    ctx.rows = [_row(0, type_='Task', milestone=True)]


@given('rows of a 2-day Task and a 3-day Phase and a 1-day Milestone flag')
def rows_three_types(ctx):
    ctx.rows = [_row(2, type_='Task'), _row(3, type_='Phase'),
                _row(1, type_='Task', milestone=True)]


@when('the durations are totalled by type')
def total_by_type(ctx):
    ctx.result = duration_by_type(ctx.rows)


@then(parsers.parse('the {kind} slice is {days:d} days'))
def check_slice(ctx, kind, days):
    assert dict(ctx.result)[kind] == days


@then('the Milestone slice is present')
def check_milestone_slice(ctx):
    assert 'Milestone' in dict(ctx.result)


@then('the slices come in the order Phase, Task, Milestone')
def check_slice_order(ctx):
    assert [kind for kind, _total in ctx.result] == [
        'Phase', 'Task', 'Milestone']


# ---- KPI metrics ------------------------------------------------------------

@given('rows with one blank status and one Estimated status')
def rows_two_statuses(ctx):
    ctx.rows = [_row(1, status=''), _row(1, status='Estimated')]


@given('rows with one blank status one Estimated and one Inactive')
def rows_three_statuses(ctx):
    ctx.rows = [_row(1, status=''), _row(1, status='Estimated'),
                _row(1, status='Inactive')]


@given('a top-level row of 4 days with a 3-day child')
def rows_scope(ctx):
    ctx.rows = [_row(4), _row(3, level=2)]


@when('the KPI metrics are worked out')
def kpis(ctx):
    ctx.result = kpi_metrics(ctx.rows)


@then(parsers.parse('the completion is {percent:d} percent'))
def check_completion(ctx, percent):
    assert ctx.result['completion'] == pytest.approx(float(percent))


@then(parsers.parse('the active share is {percent:g} percent'))
def check_active(ctx, percent):
    assert ctx.result['active_share'] == pytest.approx(float(percent))


@then(parsers.parse('the estimated share is {percent:g} percent'))
def check_estimated(ctx, percent):
    assert ctx.result['estimated_share'] == pytest.approx(float(percent))


@then('the three shares sum to 100 percent')
def check_shares_sum(ctx):
    total = (ctx.result['active_share'] + ctx.result['estimated_share']
             + ctx.result['inactive_share'])
    assert total == pytest.approx(100.0)


@then(parsers.parse('the total scope is {days:d} days'))
def check_scope(ctx, days):
    assert ctx.result['total_scope'] == days


# ---- clipping ---------------------------------------------------------------

class _MeasuringPen:
    """A pen whose characters are all the same width."""

    def __init__(self, per_char):
        self.per_char = per_char

    def text_width(self, text, _size, bold=False):
        return len(text) * self.per_char


@given('a pen measuring 10 pixels per character')
def measuring_pen(ctx):
    ctx.pen = _MeasuringPen(10)


@when(parsers.parse('"{text}" is clipped to {pixels:d} pixels'))
def clip(ctx, text, pixels):
    ctx.clipped = clip_to_width(ctx.pen, text, 12, pixels)


@then(parsers.parse('the clipped text is "{text}"'))
def check_clipped(ctx, text):
    assert ctx.clipped == text


@then('the clipped text ends with the ellipsis')
def check_ellipsis(ctx):
    assert ctx.clipped.endswith('…')
    assert len(ctx.clipped) > 1


@then(parsers.parse('the clipped text fits in {pixels:d} pixels'))
def check_fits(ctx, pixels):
    assert ctx.pen.text_width(ctx.clipped, 12) <= pixels


@then('the clipped text is empty')
def check_clipped_empty(ctx):
    assert ctx.clipped == ''


# ---- month arithmetic -------------------------------------------------------

@when(parsers.parse('{months:d} months are added to March 2026'))
def add_to_march(ctx, months):
    ctx.landing = _add_months(datetime(2026, 3, 1), months)


@when(parsers.parse('{months:d} months are added to November 2026'))
def add_to_november(ctx, months):
    ctx.landing = _add_months(datetime(2026, 11, 1), months)


@when(parsers.parse('{months:d} month is added to January 31st 2026'))
def add_to_january(ctx, months):
    ctx.landing = _add_months(datetime(2026, 1, 31), months)


@then(parsers.parse('the month lands on {month_name} {year:d}'))
def check_landing(ctx, month_name, year):
    names = ['January', 'February', 'March', 'April', 'May', 'June',
             'July', 'August', 'September', 'October', 'November',
             'December']
    assert ctx.landing.year == year
    assert ctx.landing.month == names.index(month_name) + 1


@then('the day of the landing date is 1')
def check_first(ctx):
    assert ctx.landing.day == 1


# ---- lane packing -----------------------------------------------------------

@given('a lane whose first bar ends at 100')
def lane_one_bar(ctx):
    ctx.ends = [100.0]


@given('a lane whose first two bars end at 100')
def lane_two_bars(ctx):
    ctx.ends = [100.0, 100.0]


@when(parsers.parse('a bar starting at {start:d} asks for a sub-lane'))
def ask_subtrack(ctx, start):
    ctx.sub = _lane_subtrack(ctx.ends, float(start))


@then(parsers.parse('it is given sub-lane {sub:d}'))
def check_subtrack(ctx, sub):
    assert ctx.sub == sub


@then(parsers.parse('it is given at most sub-lane {sub:d}'))
def check_subtrack_cap(ctx, sub):
    assert ctx.sub <= sub


# ---- callout spreading -------------------------------------------------------

@when('a callout at 200 is spread with no neighbours')
def spread_lonely(ctx):
    ctx.result = _spread_callout(200, [], 1000)


@when('a callout at 200 is spread with a neighbour at 200')
def spread_crowded(ctx):
    ctx.used = [200]
    ctx.result = _spread_callout(200, ctx.used, 1000)


@when('a callout at 890 is spread with no neighbours in a panel ending at 900')
def spread_at_edge(ctx):
    ctx.result = _spread_callout(890, [], 900)


@then('it stays within reach of 200')
def check_lonely(ctx):
    assert ctx.result == 200


@then('it lands at least 120 away from the neighbour')
def check_spread(ctx):
    assert abs(ctx.result - 200) >= 120 or ctx.result == 200 + 120


@then('it lands at or before 790')
def check_edge(ctx):
    assert ctx.result <= 790
