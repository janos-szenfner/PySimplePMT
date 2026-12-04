"""
Browser-free static rendering of the Gantt chart.

WHY THIS MODULE EXISTS:
======================
Plotly draws the interactive chart in the window, but turning a Plotly figure
into a PNG or PDF means Kaleido, and Kaleido works by driving a real Chrome or
Chromium over the DevTools protocol. When no browser is installed it downloads
one - a few hundred megabytes, at runtime, over the network.

That is unacceptable for an application that must work entirely from what it
ships with, so static export is drawn here instead. Nothing is downloaded and
no browser, no system library and no font file is required.

DEVELOPMENT NOTES:
------------------
Layout is computed once into a list of primitives, then handed to one of two
emitters:

  * render_svg   - plain text, true vector, zero dependencies
  * render_image - a PIL image, used for PNG and PDF

Splitting it this way keeps a single source of truth for the geometry. The
alternative, drawing the chart twice, is exactly how the view and the two old
exporters drifted apart.

Pillow is the only dependency and it is already required by customtkinter.
Text uses ImageFont.load_default(size=...), which returns a scalable font
built into Pillow, so no font file has to be found or shipped.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import (
    TYPE_CHECKING, Any, Callable, Dict, List, Optional, Tuple,
)
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont

from gantt_app.core.models import HARD_CONSTRAINTS, Project, Task

if TYPE_CHECKING:
    # The overlay is drawn from a baseline's snapshots; named for the
    # checkers, quoted in the signatures so nothing here needs it run.
    from gantt_app.core.baselines import ProjectBaseline
from gantt_app.utils.chart_figure import _merged_settings, calculate_date_range
from gantt_app.core.workdaycalendar import as_date
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


#: Layout metrics, in pixels.
ROW_HEIGHT = 34
MIN_ROW_HEIGHT = 8
BAR_HEIGHT = 20
MARGIN_LEFT = 220
MARGIN_RIGHT = 60
#: Room above the first row, for the title and the calendar strip.
#:
#: The strip is two tiers - a month band and a row of day cells - and it
#: sits at the top now rather than under the chart, where a reader had to
#: look away from the bars to read a date. gantt_chart floors its
#: row alignment at this, so the panes go slightly out of line rather than
#: drawing bars over the dates; see GanttChart._first_row_offset.
MARGIN_TOP = 63

#: Room below the last row. Small now: the dates used to live down here.
MARGIN_BOTTOM = 30

#: Where the chart's title sits, as the centre of its line. Above the
#: calendar strip and clear of it; see HEADER_MONTH_HEIGHT for the budget.
TITLE_BASELINE = 12

#: The two tiers of the strip, in pixels, measured up from the plot top.
#:
#: Sized so the title and both tiers fit inside MARGIN_TOP, which is what
#: keeps the chart's rows level with the task list's. The list reserves
#: about 63px above its first row - a heading label and the column titles -
#: and the chart floors its row alignment at MARGIN_TOP, so a strip needing
#: more than that does not make the chart taller: it pushes every bar down
#: and out of line with the list beside it, which is what a first attempt
#: at 24 and 28 did.
HEADER_MONTH_HEIGHT = 18
HEADER_CELL_HEIGHT = 22
MIN_WIDTH = 900
MILESTONE_RADIUS = 9

#: How far the tapered ends of a summary bracket reach back along the span.
SUMMARY_FOOT = 7

#: How far back along the span a Phase's arrow head reaches, as a fraction of
#: the bar's height. A head about three quarters as long as the bar is tall
#: reads as a point rather than as a bar somebody has nicked the corner off.
PHASE_HEAD_RATIO = 0.75

LABEL_CHARS = 28

#: Outline shapes a summary row can be drawn in; see _summary_outline.
SHAPE_BRACKET = 'bracket'
SHAPE_PHASE = 'phase'


@dataclass
class RowPlan:
    """
    The rows to draw, and the geometry that lines them up with a task list.

    WHY THIS EXISTS:
    ================
    On its own the chart chooses its own rows, in its own order, at its own
    height, and prints the task's name down the left of it. Beside the task
    list that is three ways of disagreeing with the grid the reader is
    looking at: a row folded away in the list still had a bar, a row height
    of 34 against the list's 26 drifted a whole row out of step every four
    tasks, and the names appeared twice.

    Handed one of these, the chart draws exactly the rows it is given, in the
    order given, at the height given - so a bar sits on the same line as the
    task it belongs to, which is how a plan is read.

    ATTRIBUTES:
    -----------
    tasks : List[Task]
        The rows, top to bottom. Whatever the list is showing.
    row_height : int
        Pixels per row, matching the grid's.
    top_margin : int
        Pixels above the first row, so row one starts level with the grid's.
    label_width : int
        Room down the left for the chart's own task names. Zero beside a
        task list, which is already showing them.
    """

    tasks: List[Task]
    row_height: int
    top_margin: int = MARGIN_TOP
    label_width: int = 0
    #: Indexes into ``tasks`` of the rows picked in the list, so the chart
    #: can mark where the selection sits while it is scrolled (issue #119).
    selected: Tuple[int, ...] = ()


@dataclass
class ChartLayout:
    """Geometry for one rendered chart, in pixels."""

    width: int
    height: int
    settings: Dict[str, Any]
    bars: List[Dict[str, Any]] = field(default_factory=list)
    #: Tasks that have sub-tasks, drawn as a spanning bracket
    summaries: List[Dict[str, Any]] = field(default_factory=list)
    milestones: List[Dict[str, Any]] = field(default_factory=list)
    #: The (y0, y1) of each selected row's band - the horizontal guide that
    #: keeps the picked row readable across the chart's width (issue #119).
    guide_bands: List[Tuple[float, float]] = field(default_factory=list)
    dependencies: List[Tuple[float, float, float, float]] = field(default_factory=list)
    #: Deadline and constraint markers drawn over the bars; see the Advanced
    #: tab (REQ-UI-041). Each is a dict carrying its kind, anchor and colour.
    markers: List[Dict[str, Any]] = field(default_factory=list)
    row_labels: List[Tuple[float, str]] = field(default_factory=list)
    date_ticks: List[Tuple[float, str]] = field(default_factory=list)
    #: The band across the top: (x0, x1, label). It carries the unit
    #: containing the cells - months over days and weeks, years over
    #: anything coarser - and the years themselves on the 'year' floor.
    month_bands: List[Tuple[float, float, str]] = field(default_factory=list)
    #: The cells under it: (x0, x1, label, is_today, is_working, starts_unit).
    #:
    #: One per unit where the cells are wide enough to label - a day, a
    #: week, a month, a quarter or a half-year - and none at all on the
    #: 'year' floor, where the band is the header; see _header_mode. The
    #: label is the day of the month in the two finest modes; the month
    #: and the year live in the band above, which is what lets a cell be
    #: 22px wide rather than the 82px a full date needed.
    day_cells: List[Tuple[float, float, str, bool, bool, bool]] = field(
        default_factory=list)
    #: Which unit the header's cells are in - one of HEADER_UNITS.
    header_mode: str = 'month'
    #: The left and right edges of the plotting area, which the header's
    #: closing rules run between.
    plot_left: float = 0.0
    plot_right: float = 0.0
    top_margin: int = MARGIN_TOP
    title: str = ""
    empty_message: Optional[str] = None
    min_date: Optional[datetime] = None
    total_days: int = 1


def _shorten(text: str, limit: int = LABEL_CHARS) -> str:
    """Trim a label to fit the left margin."""
    return text if len(text) <= limit else text[:limit - 1] + '...'


def _is_inactive(task: Task) -> bool:
    """Whether a task is marked Inactive, and so kept off the chart."""
    return getattr(task, 'status', 'Active') == 'Inactive'


#: Advanced-tab marker colours (REQ-UI-041).
DEADLINE_ON_TRACK = '#2ECC71'
DEADLINE_SLIPPED = '#E74C3C'
CONSTRAINT_BLUE = '#3498DB'
CONSTRAINT_RED = '#E74C3C'


def _add_advanced_markers(layout: 'ChartLayout', task: Task, centre: float,
                          bar_height: float, x_for: Callable,
                          x_center: Callable) -> bool:
    """
    Append this task's deadline and constraint markers to the layout.

    RETURNS:
    --------
    bool
        Whether the task has a deadline its forecast finish overruns - the
        caller draws such a bar with a red outline.

    DEVELOPMENT NOTES:
    ------------------
    Markers carry pixel geometry and a colour, never glyphs: the renderer
    draws each as canvas/PIL primitives (a triangle, a bracket, a padlock),
    so nothing depends on a font that has the arrow or the lock in it.
    """
    y_top = centre - bar_height / 2
    y_bottom = centre + bar_height / 2
    start_x = x_for(task.start_date)
    end = task.end_date or task.start_date
    end_x = max(x_for(end + timedelta(days=1)), start_x + 2)

    slipped = False
    deadline = getattr(task, 'deadline', None)
    if deadline is not None:
        finish = as_date(end)
        due = as_date(deadline)
        slipped = finish > due
        variance = (due - finish).days
        layout.markers.append({
            'kind': 'deadline',
            'task_id': task.id,
            'x': x_center(deadline),
            'y_top': y_top,
            'y_bottom': y_bottom,
            'color': DEADLINE_SLIPPED if slipped else DEADLINE_ON_TRACK,
            'dashed': slipped,
            'tooltip': (f"Deadline: {due.isoformat()} | "
                        f"Variance: {variance:+d} days"),
        })

    _add_constraint_marker(layout, task, start_x, end_x, y_top, y_bottom)
    return slipped


def _add_constraint_marker(layout: 'ChartLayout', task: Task, start_x: float,
                           end_x: float, y_top: float, y_bottom: float) -> None:
    """Append a soft or hard constraint marker for one task."""
    ctype = getattr(task, 'constraint_type', 'NA')
    if ctype in ('NA', 'ASAP'):
        return
    starts = ctype in ('SNET', 'SNLT', 'MSO')
    anchor = start_x if starts else end_x
    if ctype in HARD_CONSTRAINTS:
        layout.markers.append({
            'kind': 'constraint_lock', 'task_id': task.id,
            'x': anchor, 'y_top': y_top, 'y_bottom': y_bottom,
            'color': CONSTRAINT_RED,
            'tooltip': f"{ctype} constraint",
        })
        return

    # ALAP and the No-Later constraints face right (]); the
    # No-Earlier ones face left ([).
    facing = 'left' if ctype in ('SNET', 'FNET') else 'right'
    if ctype == 'ALAP':
        anchor, facing = end_x, 'right'
    layout.markers.append({
        'kind': 'constraint_bracket', 'task_id': task.id,
        'x': anchor, 'y_top': y_top, 'y_bottom': y_bottom,
        'color': CONSTRAINT_BLUE, 'facing': facing,
        'tooltip': f"{ctype} constraint",
    })


def _get_visible_tasks(project: Project) -> List[Task]:
    """
    Get tasks that should be visible in the Gantt chart.

    Only returns tasks where show_in_timeline is True (default) and whose
    status is not Inactive - a task set aside carries no bar.

    PARAMETERS:
    -----------
    project : Project
        The project containing tasks.

    RETURNS:
    --------
    List[Task]
        List of tasks with show_in_timeline set to True, in the order the
        task list displays them - the "No." sequence the plan is read by
        (issue #64), so a rendered file puts the rows where the screen did.
    """
    return [task for task in project.display_order()
            if task.show_in_timeline and not _is_inactive(task)
            # An empty placeholder row has nothing to print - no gap is
            # left for it in a file the way the screen keeps its row
            # (issue #115)
            and not getattr(task, 'is_placeholder', False)
            and task.start_date is not None]


def _summary_outline(summary: Dict[str, Any]) -> List[Tuple[float, float]]:
    """
    Corner points of the shape drawn for a task that has sub-tasks.

    PARAMETERS:
    -----------
    summary : Dict[str, Any]
        A `ChartLayout.summaries` entry. Its 'shape' decides which outline is
        returned; anything without one gets the bracket.

    RETURNS:
    --------
    List[Tuple[float, float]]
        A closed polygon. For a Phase, a full-height bar drawn to a point at
        its right-hand end. For anything else, a thin spine across the span
        with a tapered foot dropping below each end.

    DEVELOPMENT NOTES:
    ------------------
    Two shapes, because a plan has two kinds of parent and they are read
    differently. A Phase is the top of the plan - the reader wants to see
    where it runs to, so it is drawn as a solid bar ending in an arrow head
    pointing at its finish. A Phase, or a plain Task that happens to
    have sub-tasks, brackets the work beneath it, which is the thin spine with
    feet that every Gantt tool uses.

    Both emitters share this so the on-screen chart and the exports cannot
    drift apart.

    Each is clamped for a short span: a bracket spanning a day or two collapses
    to a wedge, and a phase to a plain triangle, rather than folding through
    itself.
    """
    x0, x1 = summary['x0'], summary['x1']
    y0, y1 = summary['y0'], summary['y1']
    height = y1 - y0

    if summary.get('shape') == SHAPE_PHASE:
        head = min(height * PHASE_HEAD_RATIO, max(x1 - x0, 1))
        return [
            (x0, y0),
            (x1 - head, y0),
            (x1, y0 + height / 2),
            (x1 - head, y1),
            (x0, y1),
        ]

    spine = y0 + height * 0.45          # the bar itself stays thin
    foot = min(SUMMARY_FOOT, max((x1 - x0) / 2, 1))

    return [
        (x0, y0),
        (x1, y0),
        (x1, y1),
        (x1 - foot, spine),
        (x0 + foot, spine),
        (x0, y1),
    ]


def _bar_radius(bar: Dict[str, Any]) -> float:
    """
    How rounded a bar's corners are, in chart pixels.

    Rectangle asks for square ends and Rounded for a pill. Anything else -
    Default, or a shape a newer file knows and this version does not - gets
    the slight round every bar has always carried (issue #69: the editor's
    box set a shape nothing read until now).
    """
    shape = bar.get('shape')
    if shape == 'Rectangle':
        return 0.0
    if shape == 'Rounded':
        return (bar['y1'] - bar['y0']) / 2
    return 2.0


#: What one day cell needs, in pixels: the widest day number plus padding.
#:
#: A cell is delimited by rules on either side, so it needs padding rather
#: than the wide gap free-floating text needs to read as separate. That is
#: why a day cell fits in about 22px where "2026-08-17" needed 82 - the
#: month and the year moved up into the band.
HEADER_CELL_PAD_PX = 10

#: The units the header's lower tier steps through as room runs out, finest
#: to coarsest. 'day' gives every day a cell; 'year' is the floor - there is
#: nothing coarser to fall back on, so its band simply goes unlabelled when
#: even a year cannot carry its name.
HEADER_UNITS = ('day', 'week', 'month', 'quarter', 'half', 'year')

#: How many days one cell of each unit spans, and the label it has to fit.
_UNIT_DAYS = {'day': 1, 'week': 7, 'month': 30.44,
              'quarter': 91.31, 'half': 182.62, 'year': 365.25}
_UNIT_LABEL = {'day': '22', 'week': '22', 'month': 'Sep',
               'quarter': 'Q3', 'half': 'H2', 'year': '2026'}

#: How many months the month-sized units run for - the only units whose
#: length is counted that way rather than in days.
_UNIT_MONTHS = {'month': 1, 'quarter': 3, 'half': 6}


def _measure_px(text: str, font_size: int) -> float:
    """The pixel width of a header label at the cell font size."""
    font = _font(max(6, int(font_size) - 2))
    try:
        return font.getbbox(text)[2]
    except AttributeError:                  # very old Pillow
        return font.getsize(text)[0]


def _unit_label_px(unit: str, font_size: int) -> float:
    """How much room one cell of the unit needs, at a given font size."""
    return _measure_px(_UNIT_LABEL[unit], font_size) + HEADER_CELL_PAD_PX


def _header_mode(days: int, plot_span: float, font_size: int) -> str:
    """
    Which header the available room allows.

    RETURNS:
    --------
    str
        The finest of HEADER_UNITS whose cells can still carry their
        labels - 'day' when every day can carry its own number, 'year'
        when nothing finer fits.
    """
    if days <= 0 or plot_span <= 0:
        return 'month'

    per_day = plot_span / days
    for unit in HEADER_UNITS:
        if per_day * _UNIT_DAYS[unit] >= _unit_label_px(unit, font_size):
            return unit
    return 'year'


def _unit_start(day: date, unit: str) -> date:
    """The first day of the unit the date sits in."""
    if unit == 'day':
        return day
    if unit == 'week':
        # Weeks are read from Monday, so a cell starts on one.
        return day - timedelta(days=day.weekday())
    if unit == 'year':
        return date(day.year, 1, 1)
    # Months, quarters and halves are all month-sized: a unit begins on
    # the first month of its own size that contains the date.
    size = _UNIT_MONTHS[unit]
    return date(day.year, (day.month - 1) // size * size + 1, 1)


def _unit_next(day: date, unit: str) -> date:
    """The first day of the unit after the one the date starts."""
    if unit == 'day':
        return day + timedelta(days=1)
    if unit == 'week':
        return day + timedelta(days=7)
    if unit == 'year':
        return date(day.year + 1, 1, 1)
    years, month = divmod(day.month - 1 + _UNIT_MONTHS[unit], 12)
    return date(day.year + years, month + 1, 1)


def _unit_label(day: date, unit: str) -> str:
    """What a cell or band of the unit reads."""
    if unit in ('day', 'week'):
        # The containing month and year are in the band above, which is
        # what lets a cell be a bare day number 22px wide.
        return str(day.day)
    if unit == 'month':
        return day.strftime('%b')
    if unit == 'quarter':
        return f"Q{(day.month - 1) // 3 + 1}"
    if unit == 'half':
        return 'H1' if day.month <= 6 else 'H2'
    return str(day.year)


def _fit_label(candidates, width_px: float, font_size: int) -> str:
    """
    The first candidate that fits the span, else ''.

    A band running off the chart edge, or one squeezed by a coarse mode,
    still shows the longest name it has room for - "SEPTEMBER 2026" down
    to "SEP" - and a span with room for none is left blank rather than
    bleeding into its neighbour.
    """
    for text in candidates:
        if _measure_px(text, font_size) <= width_px - HEADER_CELL_PAD_PX:
            return text
    return ''



#: Horizontal space each day should get before the chart starts scrolling.
MIN_PIXELS_PER_DAY = 6

#: Upper bound on the rendered width, so a multi-year plan cannot produce an
#: image large enough to exhaust memory.
MAX_WIDTH = 6000

#: Upper bound on the total pixels in a rendered chart. Width alone is not
#: enough of a guard: a long plan with hundreds of tasks is tall as well as
#: wide, and the product is what decides how much memory the image and the
#: Tk copy of it take. Repeated redraws of an unbounded image while dragging
#: the pane divider were enough to lock a machine up.
MAX_PIXELS = 24_000_000


def preferred_width(project: Project, available: int = 0) -> int:
    """
    Choose how wide to draw the chart.

    PARAMETERS:
    -----------
    project : Project
        The project being drawn.
    available : int
        Width of the space the chart is displayed in, in pixels.

    RETURNS:
    --------
    int
        The width to render at: at least the available space, and enough for
        every day to get a few pixels so a long plan stays readable.

    DEVELOPMENT NOTES:
    ------------------
    Fitting a multi-month plan into a narrow pane squeezed the bars down to
    slivers. Rendering wider than the viewport and letting the canvas scroll
    keeps the bars legible, which is the point of scrolling sideways at all.
    """
    width = max(int(available), MIN_WIDTH)

    visible_tasks = _get_visible_tasks(project)
    if visible_tasks:
        low, high = calculate_date_range(
            sorted(visible_tasks, key=lambda t: t.start_date)
        )
        days = max((high - low).days, 1)
        needed = MARGIN_LEFT + MARGIN_RIGHT + days * MIN_PIXELS_PER_DAY
        width = max(width, needed)

    return min(width, MAX_WIDTH)


def _fit_chart_dimensions(width: int, rows, task_count: int,
                          top_margin: int, min_width: int):
    """The width, height and row height that fit the pixel budget."""
    row_height = rows.row_height if rows is not None else ROW_HEIGHT
    height = top_margin + task_count * row_height + MARGIN_BOTTOM
    if width * height > MAX_PIXELS and rows is None:
        # Rows are squeezed only when the chart is free to choose them. Given
        # a row height by the list beside it, changing it is what puts the
        # two out of step, so the width gives way instead.
        budget = max(MAX_PIXELS // max(width, 1) - top_margin - MARGIN_BOTTOM,
                     task_count * MIN_ROW_HEIGHT)
        row_height = max(MIN_ROW_HEIGHT, budget // max(task_count, 1))
        height = top_margin + task_count * row_height + MARGIN_BOTTOM

        # Rows have a floor, so a very long task list stays tall no matter
        # what. Give back the remaining pixels by narrowing the chart.
        if width * height > MAX_PIXELS:
            width = max(int(min_width), MAX_PIXELS // max(height, 1))

        logger.info("Compressed chart to %dx%d (rows %dpx) for %d tasks to "
                    "stay within the pixel budget",
                    width, height, row_height, task_count)

    if width * height > MAX_PIXELS:
        width = max(int(min_width), MAX_PIXELS // max(height, 1))
    return width, height, row_height


def _layout_task_row(layout: 'ChartLayout', task, index: int,
                     hidden, resolved, critical, summary_ids, at_risk,
                     label_width: int, x_for, x_center, y_for,
                     bar_height: int) -> None:
    """Lay out every mark one visible row needs."""
    centre = y_for(index)
    # An inactive or placeholder row is left blank - nothing, not even a
    # label, is drawn for it.
    if task.id in hidden:
        return

    slipped = _add_advanced_markers(
        layout, task, centre, bar_height, x_for, x_center)
    if label_width:
        layout.row_labels.append((centre, _shorten(task.name)))

    if task.is_milestone:
        layout.milestones.append({
            'task_id': task.id,
            'x': x_center(task.start_date),
            'y': centre,
            'color': (resolved['critical_path_color'] if task.id in critical
                      else task.color),
            'label': _shorten(task.name, 24),
        })
        return

    end = task.end_date or task.start_date
    start_x = x_for(task.start_date)
    # A task is inclusive of its end date, so the bar covers that whole day.
    end_x = max(x_for(end + timedelta(days=1)), start_x + 2)
    colour = (resolved['critical_path_color'] if task.id in critical
              else task.color)

    # A Phase is drawn to a point whether or not anything hangs off it yet.
    is_phase = task.task_type == 'Phase'
    if is_phase or task.id in summary_ids:
        layout.summaries.append({
            'task_id': task.id,
            'x0': start_x,
            'x1': end_x,
            'y0': centre - bar_height / 2,
            'y1': centre + bar_height / 2,
            'color': colour,
            'label': task.name,
            'shape': SHAPE_PHASE if is_phase else SHAPE_BRACKET,
        })
        return

    layout.bars.append({
        'task_id': task.id,
        'x0': start_x,
        'x1': end_x,
        'y0': centre - bar_height / 2,
        'y1': centre + bar_height / 2,
        'color': colour,
        'progress': max(0, min(100, task.progress)),
        'label': task.name,
        # What the editor's Bar shape box asked for; see _bar_radius (#69).
        'shape': task.shape or 'Default',
        # A finish past its deadline, or a constraint that clashes with the
        # network, gets a red outline; see REQ-UI-041.
        'slipped': slipped or task.id in at_risk,
    })


def _layout_dependency_arrows(layout: 'ChartLayout', tasks, hidden,
                              positions, project: Project, x_for,
                              x_center, y_for) -> None:
    """Lay out the dependency arrows reaching visible rows."""
    for task in tasks:
        if task.id in hidden:
            continue                     # no bar, so no arrow reaching it
        for dep_id in task.dependency_ids:
            _layout_dependency_arrow(
                layout, task, dep_id, hidden, positions, project,
                x_for, x_center, y_for)


def _layout_dependency_arrow(layout: 'ChartLayout', task, dep_id, hidden,
                             positions, project: Project, x_for,
                             x_center, y_for) -> None:
    """Lay out one dependency arrow whose ends are visible."""
    dep = project.get_task_by_id(dep_id)
    if dep is None or dep.id not in positions or dep.id in hidden:
        return
    if dep.is_milestone:
        dep_x = x_center(dep.start_date)
    else:
        dep_x = x_for((dep.end_date or dep.start_date)
                      + timedelta(days=1))
    # A milestone successor is drawn as a diamond centred on its day, so the
    # arrow lands on that centre rather than the day's left edge.
    succ_x = (x_center(task.start_date) if task.is_milestone
              else x_for(task.start_date))
    layout.dependencies.append((
        dep_x, y_for(positions[dep.id]),
        succ_x, y_for(positions[task.id])
    ))


def layout_chart(project: Project, settings: Optional[Dict[str, Any]] = None,
                 width: int = 1400,
                 min_width: int = MIN_WIDTH,
                 rows: Optional['RowPlan'] = None) -> ChartLayout:
    """
    Compute the geometry of the chart.

    PARAMETERS:
    -----------
    project : Project
        The project to lay out.
    settings : Optional[Dict[str, Any]]
        Appearance overrides, matching chart_figure.DEFAULT_SETTINGS.
    width : int
        Target image width in pixels.
    min_width : int
        Floor for that width. The default keeps a chart readable; the
        on-screen view lowers it when the user has deliberately zoomed out,
        which would otherwise stop having any effect at the default floor.
    rows : Optional[RowPlan]
        The rows to draw and how tall to draw them, when the chart is being
        lined up with a task list beside it. Left out - as the PNG, PDF and
        SVG exports leave it out - the chart chooses its own rows and prints
        its own labels, having no grid beside it to borrow either from.

    RETURNS:
    --------
    ChartLayout
        Positions for every bar, milestone, dependency line and label.
    """
    resolved = _merged_settings(settings)
    width = max(int(width), int(min_width))

    # Rows follow the task list rather than the dates. Sorting here meant a
    # row moved by hand in the list did not move in the chart, so the two
    # panes disagreed and a reorder looked like it had done nothing. The task
    # list is already in hierarchy order, which keeps a parent beside its
    # sub-tasks here too.
    # Only include tasks that should be visible in the timeline
    tasks = rows.tasks if rows is not None else _get_visible_tasks(project)
    top_margin = rows.top_margin if rows is not None else MARGIN_TOP
    label_width = rows.label_width if rows is not None else MARGIN_LEFT
    title = f"Gantt Chart: {project.export_title()}"

    if not tasks:
        return ChartLayout(width=width, height=320, settings=resolved,
                           title=title,
                           empty_message="Add tasks to see the Gantt chart")

    # Keep the whole chart within a bounded number of pixels. Rows are
    # squeezed before anything is dropped, so every task stays visible: a
    # plan with hundreds of tasks would otherwise be tens of thousands of
    # pixels tall, and rendering that repeatedly while dragging the pane
    # divider was enough to exhaust memory.
    width, height, row_height = _fit_chart_dimensions(
        width, rows, len(tasks), top_margin, min_width)

    bar_height = max(6, int(row_height * BAR_HEIGHT / ROW_HEIGHT))
    plot_left = label_width or MARGIN_RIGHT
    plot_right = width - MARGIN_RIGHT
    plot_span = max(plot_right - plot_left, 1)

    # A task marked Inactive is set aside: it keeps its row so the chart's
    # lines stay level with the list's, but nothing is drawn on that row and
    # its dates do not stretch the axis. On the on-screen chart the rows come
    # straight from the list and include it; the export path has already
    # dropped it in _get_visible_tasks, so this is what hides it there too.
    # A placeholder - the empty row the insert shortcut makes - is treated
    # the same way: it has nothing drawn on it until a field is filled
    # (issue #115), as is a row carrying no start to draw from at all.
    hidden = {task.id for task in tasks
              if _is_inactive(task)
              or getattr(task, 'is_placeholder', False)
              or task.start_date is None}
    drawn = [task for task in tasks if task.id not in hidden]

    min_date, max_date = calculate_date_range(drawn or tasks)
    min_date = as_date(min_date)
    max_date = as_date(max_date)
    total_days = max((max_date - min_date).days, 1)
    day_width = plot_span / total_days

    def x_for(moment: datetime) -> float:
        """Map a date onto the horizontal axis (left edge of the day cell)."""
        d = as_date(moment)
        offset = (d - min_date).days
        return plot_left + (offset / total_days) * plot_span

    def x_center(moment: datetime) -> float:
        """Map a date onto the centre of its day cell."""
        return x_for(moment) + day_width / 2

    def y_for(index: int) -> float:
        """Centre of the row at the given index."""
        return top_margin + index * row_height + row_height / 2

    layout = ChartLayout(width=width, height=height, settings=resolved,
                         top_margin=top_margin, title=title,
                         min_date=min_date, total_days=total_days)

    positions = {task.id: index for index, task in enumerate(tasks)}
    # Painted in critical_path_color only while the highlight is on - the
    # toolbar toggle answers for the window, exports for themselves.
    critical = ({t.id for t in project.get_critical_path()}
                if resolved.get('show_critical_path') else set())
    # A task with sub-tasks spans the work beneath it rather than being work
    # of its own, so it is drawn as a bracket instead of a solid bar
    summary_ids = project.get_summary_task_ids()

    # Tasks whose constraint or deadline puts them at negative float; their
    # bars get the red outline too. Computed once, read-only.
    at_risk = project.tasks_in_conflict()

    for index, task in enumerate(tasks):
        _layout_task_row(
            layout, task, index, hidden, resolved, critical,
            summary_ids, at_risk, label_width, x_for, x_center, y_for,
            bar_height)

    _layout_dependency_arrows(layout, tasks, hidden, positions, project,
                              x_for, x_center, y_for)

    layout.plot_left = plot_left
    layout.plot_right = plot_right

    # The guide line marking the list's selected rows: the band each
    # picked row occupies, so the renderers can run a line the length of
    # the plot under whatever the row draws (issue #119). A row index
    # beyond the drawn list - a selection that raced a rebuild - is
    # skipped rather than drawn off the chart.
    for index in (rows.selected if rows is not None else ()):
        if 0 <= index < len(tasks):
            top = top_margin + index * row_height
            layout.guide_bands.append((top, top + row_height))

    _build_date_header(layout, project, min_date, max_date, x_for,
                       total_days, plot_span)

    return layout


def _build_date_header(layout: 'ChartLayout', project: Project,
                       min_date: datetime, max_date: datetime,
                       x_for, total_days: int, plot_span: float) -> None:
    """
    Build the calendar strip across the top: a month band and day cells.

    PARAMETERS:
    -----------
    x_for : callable
        Maps a date to its x position, from layout_chart.

    DEVELOPMENT NOTES:
    ------------------
    The axis stays linear in calendar days - every day gets the same width,
    worked or not. Dropping the non-working columns would be denser and is
    what most calendar strips do, but it cannot be done here: a task may
    follow a calendar of its own, so a 24/7 task genuinely works Saturdays
    and would have nowhere to be drawn, and the whole point of a manual
    override is to make one particular Saturday a working day. Non-working
    days are shaded instead, which says the same thing and costs a fill
    rather than a semantic argument.

    Which days are shaded comes from the *project's* calendar, for the same
    reason the float axis does: it is the one frame every task is drawn
    against, and a strip that tried to honour several would have to shade a
    column two ways at once.
    """
    font_size = layout.settings.get('font_size', 12)
    layout.header_mode = _header_mode(total_days, plot_span, font_size)
    mode = layout.header_mode

    calendar = project.plan_calendar()
    today = datetime.now().date()
    min_date = as_date(min_date)
    max_date = as_date(max_date)
    last = max_date

    # ---- the band -------------------------------------------------------
    # The unit containing whatever the cells show: months above days and
    # weeks, years above months, quarters and halves. On the 'year' floor
    # the band carries the years itself - there is no containing unit left
    # and no tier beneath it.
    band_unit = 'month' if mode in ('day', 'week') else 'year'
    walk = _unit_start(min_date, band_unit)
    while walk <= last:
        finish = _unit_next(walk, band_unit)
        width_px = x_for(finish) - x_for(walk)
        if band_unit == 'month':
            candidates = (walk.strftime('%B %Y').upper(),
                          walk.strftime('%b %Y').upper(),
                          walk.strftime('%b').upper())
            label = _fit_label(candidates, width_px, font_size)
        else:
            candidates = (str(walk.year), f"'{walk.year % 100}")
            # The year floor names itself or it names nothing: a month
            # cell under a blank band still says where it is, but up here
            # a blank band is a blank strip. A squeezed label may bleed a
            # pixel into its neighbour; a missing one says nothing at
            # all, and which fonts measure what width is the platform's
            # business - DejaVu runs wider than Helvetica at the same
            # nominal size.
            label = (_fit_label(candidates, width_px, font_size)
                     or f"{walk.year % 100:02d}")
        layout.month_bands.append(
            (x_for(walk), x_for(finish), label))
        if mode == 'year':
            layout.date_ticks.append((x_for(walk), walk.strftime('%Y-%m-%d')))
        walk = finish

    if mode == 'year':
        # The band alone says where in the calendar this is.
        return

    # ---- the cells under it ---------------------------------------------
    walk = _unit_start(min_date, mode)
    while walk <= last:
        finish = _unit_next(walk, mode)
        starts_unit = mode != 'day' or walk.weekday() == 0
        layout.day_cells.append((
            x_for(walk), x_for(finish), _unit_label(walk, mode),
            walk <= today < finish,
            (calendar.is_working_day(walk)
             if mode in ('day', 'week') else True),
            starts_unit,
        ))
        # A rule down the chart at the start of each unit, which is what
        # gives the strip its rhythm now that the weekday letters are gone
        if starts_unit:
            layout.date_ticks.append((x_for(walk), walk.strftime('%Y-%m-%d')))
        walk = finish


# ---------------------------------------------------------------------------
# SVG emitter
# ---------------------------------------------------------------------------

def _svg_date_header(layout: 'ChartLayout', s: Dict[str, Any],
                     font_size: int) -> List[str]:
    """
    The calendar strip and its day shading, as SVG elements.

    The same drawing as _draw_date_header does with Pillow. Two emitters
    rather than one because the two output formats share the *layout* - the
    bands and cells worked out in _build_date_header - and nothing else;
    that is the same split every other part of this chart already uses.
    """
    top = layout.top_margin
    plot_top = top - HEADER_MONTH_HEIGHT - HEADER_CELL_HEIGHT
    band_bottom = plot_top + HEADER_MONTH_HEIGHT
    cell_bottom = band_bottom + HEADER_CELL_HEIGHT
    chart_bottom = layout.height - MARGIN_BOTTOM
    parts: List[str] = []

    for x0, x1, _label, is_today, is_working, _week in layout.day_cells:
        if is_today:
            colour = s['header_today_bg']
        elif not is_working:
            colour = s['header_non_working']
        else:
            continue
        parts.append(
            f'<rect x="{x0:.1f}" y="{cell_bottom}" width="{x1 - x0:.1f}" '
            f'height="{chart_bottom - cell_bottom}" fill="{colour}"/>')

    for x, _label in layout.date_ticks:
        parts.append(
            f'<line x1="{x:.1f}" y1="{cell_bottom}" x2="{x:.1f}" '
            f'y2="{chart_bottom}" stroke="{s["grid_color"]}" '
            f'stroke-width="1"/>')

    for x0, x1, label in layout.month_bands:
        parts.extend((
            f'<rect x="{x0:.1f}" y="{plot_top}" width="{x1 - x0:.1f}" '
            f'height="{HEADER_MONTH_HEIGHT}" fill="{s["header_month_bg"]}"/>',
            f'<line x1="{x0:.1f}" y1="{plot_top}" x2="{x0:.1f}" '
            f'y2="{band_bottom}" stroke="{s["header_week_rule"]}" '
            f'stroke-width="1"/>',
            f'<text x="{(x0 + x1) / 2:.1f}" '
            f'y="{(plot_top + band_bottom) / 2:.1f}" text-anchor="middle" '
            f'dominant-baseline="central" font-family="sans-serif" '
            f'font-size="{font_size - 2}" fill="{s["header_month_text"]}"'
            f'>{escape(label)}</text>'))

    parts.extend(_svg_day_cells(layout, s, font_size,
                                band_bottom, cell_bottom))

    if layout.day_cells or layout.month_bands:
        parts.append(
            f'<line x1="{layout.plot_right:.1f}" y1="{plot_top}" '
            f'x2="{layout.plot_right:.1f}" y2="{cell_bottom}" '
            f'stroke="{s["header_week_rule"]}" stroke-width="1"/>')

    for y in (plot_top, band_bottom, cell_bottom):
        parts.append(
            f'<line x1="{layout.plot_left:.1f}" y1="{y}" '
            f'x2="{layout.plot_right:.1f}" y2="{y}" '
            f'stroke="{s["header_week_rule"]}" stroke-width="1"/>')

    return parts


def _svg_day_cells(layout: 'ChartLayout', s: Dict[str, Any], font_size: int,
                   band_bottom: float, cell_bottom: float) -> List[str]:
    """The day strip's cells, rules and labels as SVG elements."""
    parts: List[str] = []
    for x0, x1, label, is_today, is_working, starts_week in layout.day_cells:
        if is_today:
            fill, ink = s['header_today_bg'], s['header_today_text']
        elif not is_working:
            fill, ink = s['header_non_working'], s['header_day_text']
        else:
            fill, ink = s['header_cell_bg'], s['header_day_text']
        parts.extend((
            f'<rect x="{x0:.1f}" y="{band_bottom}" width="{x1 - x0:.1f}" '
            f'height="{HEADER_CELL_HEIGHT}" fill="{fill}"/>',
            f'<line x1="{x0:.1f}" y1="{band_bottom}" x2="{x0:.1f}" '
            f'y2="{cell_bottom}" '
            f'stroke="{s["header_week_rule"] if starts_week else s["header_rule"]}" '
            f'stroke-width="1"/>',
            f'<text x="{(x0 + x1) / 2:.1f}" '
            f'y="{(band_bottom + cell_bottom) / 2:.1f}" text-anchor="middle" '
            f'dominant-baseline="central" font-family="sans-serif" '
            f'font-size="{font_size - 2}" fill="{ink}">{escape(label)}</text>'))
    return parts


def render_svg(project: Project, settings: Optional[Dict[str, Any]] = None,
               width: int = 1400) -> str:
    """
    Render the chart as an SVG document.

    RETURNS:
    --------
    str
        A complete standalone SVG. True vector output, produced with no
        dependency beyond the standard library.
    """
    layout = layout_chart(project, settings, width)
    s = layout.settings
    font_size = s['font_size']

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{layout.width}" '
        f'height="{layout.height}" viewBox="0 0 {layout.width} {layout.height}">',
        f'<rect width="100%" height="100%" fill="{s["bg_color"]}"/>',
        f'<text x="{layout.width / 2}" y="{TITLE_BASELINE + 6}" '
        f'text-anchor="middle" '
        f'font-family="sans-serif" font-size="18" font-weight="bold" '
        f'fill="{s["text_color"]}">{escape(layout.title)}</text>',
    ]

    if layout.empty_message:
        parts.append(
            f'<text x="{layout.width / 2}" y="{layout.height / 2}" '
            f'text-anchor="middle" font-family="sans-serif" font-size="16" '
            f'fill="#7f8c8d">{escape(layout.empty_message)}</text></svg>'
        )
        return '\n'.join(parts)

    parts.extend(_svg_date_header(layout, s, font_size))

    for y, label in layout.row_labels:
        parts.append(
            f'<text x="{MARGIN_LEFT - 12}" y="{y + font_size / 3:.1f}" '
            f'text-anchor="end" font-family="sans-serif" font-size="{font_size}" '
            f'fill="{s["text_color"]}">{escape(label)}</text>'
        )

    for x0, y0, x1, y1 in layout.dependencies:
        parts.append(
            f'<path d="M {x0:.1f} {y0:.1f} L {x1:.1f} {y1:.1f}" fill="none" '
            f'stroke="{s["dependency_color"]}" stroke-width="1.5" '
            f'stroke-dasharray="4,3" opacity="0.75"/>'
        )

    for bar in layout.bars:
        w = bar['x1'] - bar['x0']
        h = bar['y1'] - bar['y0']
        rx = _bar_radius(bar)
        parts.append(
            f'<rect x="{bar["x0"]:.1f}" y="{bar["y0"]:.1f}" width="{w:.1f}" '
            f'height="{h:.1f}" fill="{bar["color"]}" stroke="#000000" '
            f'stroke-width="1" rx="{rx:.1f}"/>'
        )
        if bar['progress']:
            # The fill keeps the bar's corners, so a pill's part-done read
            # is a shorter pill rather than square teeth on a round end.
            parts.append(
                f'<rect x="{bar["x0"]:.1f}" y="{bar["y0"]:.1f}" '
                f'width="{w * bar["progress"] / 100:.1f}" height="{h:.1f}" '
                f'fill="#000000" opacity="0.25" rx="{rx:.1f}"/>'
            )
        parts.append(
            f'<text x="{bar["x1"] + 6:.1f}" y="{(bar["y0"] + h / 2 + font_size / 3):.1f}" '
            f'font-family="sans-serif" font-size="{font_size - 2}" '
            f'fill="{s["text_color"]}">{escape(_shorten(bar["label"], 40))}</text>'
        )

    for summary in layout.summaries:
        points = _summary_outline(summary)
        coords = ' '.join(f'{px:.1f},{py:.1f}' for px, py in points)
        parts.append(
            f'<polygon points="{coords}" fill="{summary["color"]}" '
            f'stroke="#000000" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{summary["x1"] + 6:.1f}" '
            f'y="{(summary["y0"] + (summary["y1"] - summary["y0"]) / 2 + font_size / 3):.1f}" '
            f'font-family="sans-serif" font-size="{font_size - 2}" '
            f'font-weight="bold" fill="{s["text_color"]}"'
            f'>{escape(_shorten(summary["label"], 40))}</text>'
        )

    for milestone in layout.milestones:
        x, y = milestone['x'], milestone['y']
        r = MILESTONE_RADIUS
        parts.append(
            f'<polygon points="{x:.1f},{y - r:.1f} {x + r:.1f},{y:.1f} '
            f'{x:.1f},{y + r:.1f} {x - r:.1f},{y:.1f}" '
            f'fill="{milestone["color"]}" stroke="#000000" stroke-width="1.5"/>'
        )
        parts.append(
            f'<text x="{x + r + 6:.1f}" y="{y + font_size / 3:.1f}" '
            f'font-family="sans-serif" font-size="{font_size - 2}" '
            f'fill="{s["text_color"]}">{escape(milestone["label"])}</text>'
        )

    parts.append('</svg>')
    return '\n'.join(parts)


# ---------------------------------------------------------------------------
# Raster emitter
# ---------------------------------------------------------------------------

#: Fonts to look for, best coverage first. All are ordinary system fonts;
#: nothing is downloaded and nothing is installed.
FONT_CANDIDATES = (
    # Linux, which is what the .deb targets
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
    '/usr/share/fonts/TTF/DejaVuSans.ttf',
    '/usr/share/fonts/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf',
    # macOS. Helvetica leads Arial deliberately: the two are metric
    # compatible - the same string measures the same to the pixel - and
    # Helvetica rasterises in about half the time. Text is some 95% of the
    # cost of drawing a chart, so which face is picked is a performance
    # decision as much as a typographic one.
    '/System/Library/Fonts/Helvetica.ttc',
    '/System/Library/Fonts/Supplemental/Arial.ttf',
    '/Library/Fonts/Arial.ttf',
    # Windows
    r'C:\Windows\Fonts\arial.ttf',
    r'C:\Windows\Fonts\segoeui.ttf',
)

#: Resolved once; None means nothing suitable was found.
_font_file: Optional[str] = None
_font_file_resolved = False


def find_font_file() -> Optional[str]:
    """
    Locate a system font with accented Latin coverage.

    RETURNS:
    --------
    Optional[str]
        Path to a usable TrueType font, or None to fall back to Pillow's
        built-in face.

    DEVELOPMENT NOTES:
    ------------------
    Pillow's built-in font covers little more than ASCII: every accented
    character renders as the same empty box, which turned Hungarian task
    names such as "SDLC kialakitasa" into a row of tofu. Only files already
    present on the machine are considered - nothing is fetched.
    """
    global _font_file, _font_file_resolved

    if _font_file_resolved:
        return _font_file

    _font_file_resolved = True
    for candidate in FONT_CANDIDATES:
        path = Path(candidate)
        if not path.exists():
            continue
        try:
            # Prove it loads before committing to it
            ImageFont.truetype(str(path), 12)
        except Exception:
            continue
        _font_file = str(path)
        logger.debug("Chart text will use %s", _font_file)
        return _font_file

    logger.warning(
        "No system font with accented Latin coverage was found; exported "
        "charts fall back to Pillow's built-in face and may show accented "
        "characters as empty boxes"
    )
    _font_file = None
    return None


def _font(size: int):
    """
    Get a scalable font at the requested size.

    Prefers a system TrueType face so accented characters render, and falls
    back to Pillow's built-in font when none is available.
    """
    path = find_font_file()
    if path:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            logger.exception("Could not load %s; falling back", path)

    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _safe_scale(layout: 'ChartLayout', scale: float) -> float:
    """
    Reduce the supersampling factor if the image would be too large.

    RETURNS:
    --------
    float
        A scale that keeps the intermediate image within MAX_PIXELS.
    """
    scale = max(1.0, float(scale))
    pixels = layout.width * layout.height * scale * scale
    if pixels <= MAX_PIXELS:
        return scale

    reduced = max(1.0, (MAX_PIXELS / (layout.width * layout.height)) ** 0.5)
    logger.info("Reducing chart supersampling from %.2f to %.2f: %dx%d would "
                "need %.0f megapixels", scale, reduced,
                layout.width, layout.height, pixels / 1e6)
    return reduced


def _draw_date_header(draw, layout: 'ChartLayout', s: Dict[str, Any],
                      sx, scale: float, font) -> None:
    """
    Paint the calendar strip, and the day shading that goes with it.

    PARAMETERS:
    -----------
    sx : callable
        Scales a layout coordinate to the supersampled image.

    DEVELOPMENT NOTES:
    ------------------
    The strip itself is drawn at the top. Non-working days and today are fills
    rather than text, which is what keeps a denser header from costing
    anything - the labels went from one full date every 82px to one number
    every 22px, and the number of *text* draws barely moved.

    In the raster renderer this function is called after the bars, so the
    weekend shading and day rules read on top of the work and a task that ends
    on a Friday no longer looks as if it spills into the Saturday column.
    """
    top = layout.top_margin
    plot_top = top - HEADER_MONTH_HEIGHT - HEADER_CELL_HEIGHT
    band_bottom = plot_top + HEADER_MONTH_HEIGHT
    cell_bottom = band_bottom + HEADER_CELL_HEIGHT
    chart_bottom = layout.height - MARGIN_BOTTOM
    line_width = max(1, int(scale))

    _draw_header_shading(draw, layout, s, sx, cell_bottom, chart_bottom,
                         line_width)
    _draw_header_month_band(draw, layout, s, sx, plot_top, band_bottom,
                            line_width, font)
    _draw_header_day_cells(draw, layout, s, sx, band_bottom, cell_bottom,
                           line_width, font)

    # ---- the rules closing the strip off --------------------------------
    # The cells draw a rule on their left edge only, so the last one needs
    # its right edge drawn or the strip ends in mid-air.
    if layout.day_cells or layout.month_bands:
        draw.line([(sx(layout.plot_right), sx(plot_top)),
                   (sx(layout.plot_right), sx(cell_bottom))],
                  fill=s['header_week_rule'], width=line_width)

    for y in (plot_top, band_bottom, cell_bottom):
        draw.line([(sx(layout.plot_left), sx(y)),
                   (sx(layout.plot_right), sx(y))],
                  fill=s['header_week_rule'], width=line_width)


def _draw_header_shading(draw, layout, s, sx, cell_bottom, chart_bottom,
                         line_width):
    """Paint non-working and today's columns, then the vertical day rules."""
    for x0, x1, _label, is_today, is_working, _week in layout.day_cells:
        if is_today:
            colour = s['header_today_bg']
        elif not is_working:
            colour = s['header_non_working']
        else:
            continue
        draw.rectangle([(sx(x0), sx(cell_bottom)), (sx(x1), sx(chart_bottom))],
                       fill=colour)

    for x, _label in layout.date_ticks:
        draw.line([(sx(x), sx(cell_bottom)), (sx(x), sx(chart_bottom))],
                  fill=s['grid_color'], width=line_width)

    # Lighter vertical lines for every day boundary make it obvious where a
    # one-day bar ends, even when the adjacent column is a working day.
    for x0, _x1, _label, _is_today, _is_working, starts_week in layout.day_cells:
        if starts_week:
            continue  # already drawn with the stronger grid colour above
        draw.line([(sx(x0), sx(cell_bottom)), (sx(x0), sx(chart_bottom))],
                  fill=s['header_rule'], width=line_width)


def _draw_header_month_band(draw, layout, s, sx, plot_top, band_bottom,
                            line_width, font):
    """Paint the month band and its labels."""
    for x0, x1, label in layout.month_bands:
        draw.rectangle([(sx(x0), sx(plot_top)), (sx(x1), sx(band_bottom))],
                       fill=s['header_month_bg'])
        draw.line([(sx(x0), sx(plot_top)), (sx(x0), sx(band_bottom))],
                  fill=s['header_week_rule'], width=line_width)
        # Centred in whatever of the band is on the chart, so a month running
        # off either edge still shows its name rather than losing it
        draw.text((sx((x0 + x1) / 2), sx((plot_top + band_bottom) / 2)), label,
                  font=font, fill=s['header_month_text'], anchor='mm')


def _draw_header_day_cells(draw, layout, s, sx, band_bottom, cell_bottom,
                           line_width, font):
    """Paint the individual day cells and their labels."""
    for x0, x1, label, is_today, is_working, starts_week in layout.day_cells:
        if is_today:
            fill, ink = s['header_today_bg'], s['header_today_text']
        elif not is_working:
            fill, ink = s['header_non_working'], s['header_day_text']
        else:
            fill, ink = s['header_cell_bg'], s['header_day_text']

        draw.rectangle([(sx(x0), sx(band_bottom)), (sx(x1), sx(cell_bottom))],
                       fill=fill)
        draw.line([(sx(x0), sx(band_bottom)), (sx(x0), sx(cell_bottom))],
                  fill=s['header_week_rule'] if starts_week else s['header_rule'],
                  width=line_width)
        draw.text((sx((x0 + x1) / 2), sx((band_bottom + cell_bottom) / 2)),
                  label, font=font, fill=ink, anchor='mm')


def _draw_row_labels(draw, layout, sx, label_font, settings) -> None:
    """Paint the task names down the chart's left gutter."""
    for y, label in layout.row_labels:
        draw.text((sx(MARGIN_LEFT - 12), sx(y)), label, font=label_font,
                  fill=settings['text_color'], anchor='rm')


def _draw_dependency_lines(draw, layout, sx, settings, scale: float) -> None:
    """Paint the dashed arrows between linked rows."""
    for x0, y0, x1, y1 in layout.dependencies:
        _dashed_line(draw, sx(x0), sx(y0), sx(x1), sx(y1),
                     settings['dependency_color'], max(1, int(1.5 * scale)))


def _draw_guide_bands(draw, layout, sx, scale: float, size) -> None:
    """Paint the selection guide under the bars."""
    # The horizontal guide marking the rows picked in the list (issue #119):
    # a faint wash over the row's band with a firmer line along each edge,
    # drawn under the bars so a bar it passes through stays readable.
    for y0, y1 in layout.guide_bands:
        gy0, gy1 = sx(y0), sx(y1)
        draw.rectangle([0, gy0, size[0], gy1], fill=(31, 106, 165, 28))
        edge = max(1, int(scale))
        draw.line([(0, gy0), (size[0], gy0)], fill=(31, 106, 165, 140),
                  width=edge)
        draw.line([(0, gy1), (size[0], gy1)], fill=(31, 106, 165, 140),
                  width=edge)


def _draw_work_items(draw, layout, sx, scale: float,
                     has_baseline: bool) -> List[Tuple[float, float, str]]:
    """Paint bars, summary brackets and milestones, collecting their labels."""
    labels_to_draw: List[Tuple[float, float, str]] = []
    for bar in layout.bars:
        label = _draw_bar(draw, bar, sx, scale, has_baseline)
        labels_to_draw.append(label)
    for summary in layout.summaries:
        labels_to_draw.append(_draw_summary_marker(
            draw, summary, sx, has_baseline))
    for milestone in layout.milestones:
        labels_to_draw.append(_draw_milestone_marker(draw, milestone, sx))
    return labels_to_draw


def _draw_bar(draw, bar, sx, scale: float, has_baseline: bool):
    """Paint one task bar and answer where its label belongs."""
    y0, y1 = _current_bar_span(bar, has_baseline)
    box = [sx(bar['x0']), sx(y0), sx(bar['x1']), sx(y1)]
    slipped = bar.get('slipped')
    outline = DEADLINE_SLIPPED if slipped else '#000000'
    width = max(1, int(scale * (1.5 if slipped else 1)))
    shape = bar.get('shape')
    if shape == 'Rounded':
        radius = (box[3] - box[1]) / 2
    elif shape == 'Rectangle':
        radius = 0.0
    else:
        radius = sx(2)
    if radius:
        draw.rounded_rectangle(
            box, radius=radius, fill=bar['color'],
            outline=outline, width=width)
    else:
        draw.rectangle(box, fill=bar['color'], outline=outline,
                       width=width)
    if bar['progress']:
        _draw_bar_progress(draw, box, bar['progress'], radius)
    return (box[2] + sx(6), (box[1] + box[3]) / 2,
            _shorten(bar['label'], 40))


def _draw_bar_progress(draw, box, progress: float, radius: float) -> None:
    """Shade the completed share of one bar."""
    filled = box[0] + (box[2] - box[0]) * progress / 100
    if radius:
        # Round the left end only: the right edge is where the fill stops
        # mid-bar, and a round cap there would read as the bar's own end.
        draw.rounded_rectangle(
            [box[0], box[1], filled, box[3]],
            radius=min(radius, (filled - box[0]) / 2),
            corners=(True, False, False, True),
            fill=(0, 0, 0, 64))
    else:
        draw.rectangle([box[0], box[1], filled, box[3]],
                       fill=(0, 0, 0, 64))


def _draw_summary_marker(draw, summary, sx, has_baseline: bool):
    """Paint one bracket/phase shape and answer where its label belongs."""
    cur_summary = _current_summary(summary, has_baseline)
    draw.polygon([(sx(px), sx(py)) for px, py in _summary_outline(cur_summary)],
                 fill=summary['color'], outline='#000000')
    return (sx(cur_summary['x1']) + sx(6),
            (sx(cur_summary['y0']) + sx(cur_summary['y1'])) / 2,
            _shorten(summary['label'], 40))


def _draw_milestone_marker(draw, milestone, sx):
    """Paint one milestone diamond and answer where its label belongs."""
    x, y, r = sx(milestone['x']), sx(milestone['y']), sx(MILESTONE_RADIUS)
    draw.polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)],
                 fill=milestone['color'], outline='#000000')
    return x + r + sx(6), y, milestone['label']


def render_image(project: Project, settings: Optional[Dict[str, Any]] = None,
                 width: int = 1400, scale: float = 2.0,
                 min_width: int = MIN_WIDTH,
                 rows: Optional['RowPlan'] = None,
                 baseline: Optional['ProjectBaseline'] = None,
                 baseline_color: Optional[str] = None) -> Image.Image:
    """
    Render the chart into a PIL image.

    PARAMETERS:
    -----------
    scale : float
        Supersampling factor. The chart is drawn large and reduced with a
        high quality filter, which is what keeps text and bar edges smooth
        without needing an anti-aliasing capable drawing backend.
    min_width : int
        Floor for the rendered width; see layout_chart.
    rows : Optional[RowPlan]
        The rows to draw, when the chart is lined up with a task list; see
        layout_chart.

    RETURNS:
    --------
    Image.Image
        The finished RGB image.
    """
    layout = layout_chart(project, settings, width, min_width=min_width,
                          rows=rows)
    s = layout.settings
    scale = _safe_scale(layout, scale)

    size = (int(layout.width * scale), int(layout.height * scale))
    image = Image.new('RGB', size, s['bg_color'])
    draw = ImageDraw.Draw(image, 'RGBA')

    font_size = s['font_size']
    title_font = _font(int(18 * scale))
    label_font = _font(int(font_size * scale))
    small_font = _font(int((font_size - 2) * scale))

    def sx(value: float) -> float:
        """Scale a coordinate."""
        return value * scale

    draw.text((size[0] / 2, sx(TITLE_BASELINE)), layout.title,
              font=title_font, fill=s['text_color'], anchor='mm')

    if layout.empty_message:
        draw.text((size[0] / 2, size[1] / 2), layout.empty_message,
                  font=label_font, fill='#7f8c8d', anchor='mm')
        return image.resize((layout.width, layout.height), Image.LANCZOS)

    _draw_row_labels(draw, layout, sx, label_font, s)
    _draw_dependency_lines(draw, layout, sx, s, scale)

    has_baseline = baseline is not None and bool(baseline.task_snapshots)
    _draw_baseline_overlay(draw, layout, baseline, sx, scale,
                           color=baseline_color)
    _draw_guide_bands(draw, layout, sx, scale, size)
    labels_to_draw = _draw_work_items(
        draw, layout, sx, scale, has_baseline)

    # Draw the calendar strip and its weekend shading after the bars so the day
    # boundaries and non-working columns read on top of the work. Without this,
    # a bar that ends at a Friday boundary can look like it extends into the
    # Saturday column because it covers the weekend shading behind it.
    _draw_date_header(draw, layout, s, sx, scale, small_font)

    # Deadline and constraint markers, on top of the shading so they read.
    _draw_advanced_markers(draw, layout, sx, scale)

    for x, y, label in labels_to_draw:
        draw.text((x, y), label, font=small_font,
                  fill=s['text_color'], anchor='lm')

    # Supersampled down for smooth edges
    return image.resize((layout.width, layout.height), Image.LANCZOS)


def _current_bar_span(bar: Dict[str, Any], has_baseline: bool
                      ) -> Tuple[float, float]:
    """
    Vertical span for the current bar.

    When a baseline is being compared, the row is split so the baseline bar
    sits in the top half and the current bar in the bottom half. Both are
    visible even when the current bar is longer and would otherwise hide the
    baseline behind it.
    """
    if not has_baseline:
        return bar['y0'], bar['y1']
    centre = (bar['y0'] + bar['y1']) / 2
    return centre, bar['y1']


def _current_summary(summary: Dict[str, Any], has_baseline: bool
                     ) -> Dict[str, Any]:
    """Vertical span for the current summary or phase shape."""
    if not has_baseline:
        return summary
    centre = (summary['y0'] + summary['y1']) / 2
    return {**summary, 'y0': centre}


def _baseline_bar_span(bar: Dict[str, Any]) -> Tuple[float, float]:
    """Vertical span for the baseline bar (top half of the row)."""
    centre = (bar['y0'] + bar['y1']) / 2
    return bar['y0'], centre


def _baseline_summary(summary: Dict[str, Any]) -> Dict[str, Any]:
    """Vertical span for the baseline summary or phase shape (top half)."""
    centre = (summary['y0'] + summary['y1']) / 2
    return {**summary, 'y1': centre}


def _draw_baseline_overlay(draw: ImageDraw.ImageDraw, layout: 'ChartLayout',
                           baseline: Optional['ProjectBaseline'],
                           sx: Callable[[float], float], scale: float,
                           color: Optional[str] = None) -> None:
    """Draw a baseline bar in the top half of each current task for comparison."""
    if baseline is None or not baseline.task_snapshots:
        return
    logger.debug("Drawing baseline overlay for %d snapshot(s)",
                 len(baseline.task_snapshots))
    if layout.min_date is None or layout.total_days <= 0:
        return
    plot_span = layout.plot_right - layout.plot_left
    if plot_span <= 0:
        return
    day_width = plot_span / layout.total_days
    baseline_color = color or '#9ca3af'
    outline = '#4b5563'

    def _x(moment: Optional[datetime]) -> float:
        if moment is None:
            return layout.plot_left
        d = as_date(moment)
        offset = (d - as_date(layout.min_date)).days
        return layout.plot_left + offset * day_width

    _draw_baseline_bars(draw, layout, baseline, sx, scale, _x,
                        baseline_color, outline)
    _draw_baseline_summaries(draw, layout, baseline, sx, _x,
                             baseline_color, outline)
    _draw_baseline_milestones(draw, layout, baseline, sx, _x, day_width,
                              baseline_color, outline)


def _baseline_snapshot_span(snap, x_at):
    """The horizontal span one baseline snapshot occupies."""
    end = snap.finish_date or snap.start_date
    x0 = x_at(snap.start_date)
    # Baseline finish is inclusive, so the bar reaches the end of that day
    return x0, max(x_at(end + timedelta(days=1)), x0 + 2)


def _draw_baseline_bars(draw, layout, baseline, sx, scale, x_at,
                        baseline_color, outline):
    """Draw the baseline's task bars."""
    for bar in layout.bars:
        snap = baseline.task_snapshots.get(bar['task_id'])
        if snap is None or snap.start_date is None:
            continue
        x0, x1 = _baseline_snapshot_span(snap, x_at)
        # Baseline sits in the top half of the row so it is visible even when
        # the current bar is longer and starts at the same date.
        y0, y1 = _baseline_bar_span(bar)
        box = [sx(x0), sx(y0), sx(x1), sx(y1)]
        draw.rectangle(box, fill=baseline_color, outline=outline,
                       width=max(1, int(scale)))


def _draw_baseline_summaries(draw, layout, baseline, sx, x_at,
                             baseline_color, outline):
    """Draw the baseline's summary outlines."""
    for summary in layout.summaries:
        snap = baseline.task_snapshots.get(summary['task_id'])
        if snap is None or snap.start_date is None:
            continue
        x0, x1 = _baseline_snapshot_span(snap, x_at)
        draw.polygon(
            [(sx(px), sx(py)) for px, py in _summary_outline(_baseline_summary({
                **summary, 'x0': x0, 'x1': x1}))],
            fill=baseline_color, outline=outline)


def _draw_baseline_milestones(draw, layout, baseline, sx, x_at, day_width,
                              baseline_color, outline):
    """Draw the baseline's milestone diamonds."""
    for milestone in layout.milestones:
        snap = baseline.task_snapshots.get(milestone['task_id'])
        if snap is None or snap.start_date is None:
            continue
        x = x_at(snap.start_date) + day_width / 2
        y = milestone['y']
        r = MILESTONE_RADIUS
        draw.polygon([(sx(x), sx(y - r)), (sx(x + r), sx(y)),
                      (sx(x), sx(y + r)), (sx(x - r), sx(y))],
                     fill=baseline_color, outline=outline)


def _draw_advanced_markers(draw: 'ImageDraw.ImageDraw', layout: 'ChartLayout',
                           sx: Callable[[float], float], scale: float) -> None:
    """
    Draw the deadline and constraint markers over the bars.

    DEVELOPMENT NOTES:
    ------------------
    Everything is a primitive - a triangle for the deadline arrow, two lines
    for a constraint bracket, a rectangle and an arc for the padlock - so no
    glyph or font has to carry the symbol, which is what keeps it identical
    on the old Tk the development interpreter has and the newer one the build
    ships.
    """
    line_w = max(1, int(scale * 1.5))
    for marker in layout.markers:
        x = sx(marker['x'])
        top = sx(marker['y_top'])
        bottom = sx(marker['y_bottom'])
        colour = marker['color']
        kind = marker['kind']

        if kind == 'deadline':
            # A downward triangle sitting on the top edge of the bar.
            size = sx(6)
            draw.polygon([(x - size, top - 2 * size), (x + size, top - 2 * size),
                          (x, top)], fill=colour, outline='#000000')
            if marker.get('dashed'):
                _dashed_line(draw, x, top, x, bottom, colour, line_w,
                             dash=int(sx(3)) or 1, gap=int(sx(3)) or 1)
        elif kind == 'constraint_bracket':
            foot = sx(6) if marker.get('facing') == 'right' else -sx(6)
            draw.line([(x, top), (x, bottom)], fill=colour, width=line_w)
            draw.line([(x, top), (x + foot, top)], fill=colour, width=line_w)
            draw.line([(x, bottom), (x + foot, bottom)], fill=colour,
                      width=line_w)
        elif kind == 'constraint_lock':
            # A small padlock: a body rectangle with an arc shackle above it.
            w = sx(5)
            body_top = (top + bottom) / 2 - sx(1)
            body_bottom = body_top + sx(7)
            draw.rectangle([x - w, body_top, x + w, body_bottom], fill=colour,
                           outline='#000000', width=max(1, int(scale)))
            shackle = sx(4)
            draw.arc([x - shackle, body_top - 2 * shackle, x + shackle,
                      body_top + shackle], start=180, end=360, fill=colour,
                     width=line_w)


def _dashed_line(draw: ImageDraw.ImageDraw, x0: float, y0: float,
                 x1: float, y1: float, colour: str, width: int,
                 dash: int = 8, gap: int = 6) -> None:
    """Draw a dashed straight line, which ImageDraw has no primitive for."""
    length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    if length <= 0:
        return

    step_x = (x1 - x0) / length
    step_y = (y1 - y0) / length
    position = 0.0

    while position < length:
        end = min(position + dash, length)
        draw.line([(x0 + step_x * position, y0 + step_y * position),
                   (x0 + step_x * end, y0 + step_y * end)],
                  fill=colour, width=width)
        position = end + gap
