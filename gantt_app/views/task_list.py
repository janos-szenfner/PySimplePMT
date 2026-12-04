"""
Task list view for the Gantt Project Management Tool.

Rows are reordered by dragging them, or through the right-click menu in
contextmenu.py. The dialog a row is opened into is in taskdialogs.py.

DEVELOPMENT NOTES:
------------------
Drag-and-drop used to be routed through tkinterdnd2, behind a guard that
tested for tkinterdnd2.TkinterDnD.Treeview and .Scrollbar. That library
provides neither - it exposes Tk, DnDWrapper and the DND_* constants - so the
guard was always false, every tkinterdnd2 branch was unreachable, and the
plain-Tk fallback it fell back to had an empty <B1-Motion> handler. Nothing
responded to a drag on any platform.

tkinterdnd2 is not needed for this in any case: it exists to exchange drops
with other applications, whereas moving a row inside one Treeview is a matter
of the pointer position, which plain Tk reports perfectly well.
"""

import sys
import tkinter as tk
from datetime import datetime
from functools import partial
from tkinter import ttk
# See gantt_app/views/dialogs.py: native on macOS and Windows, drawn
# to match the application on X11
from gantt_app.views import dialogs as messagebox
from typing import Callable, Optional, List

import customtkinter as ctk

from gantt_app.views import theme
from gantt_app.core.models import (
    TASK_TYPES, GRID_DATA_COLUMNS, GRID_PINNED_COLUMN,
    child_type_for, order_grid_columns, Task, Project)
from gantt_app.core.calendarregistry import PROJECT_DEFAULT_LABEL
from gantt_app.core.dependencysyntax import format_links
from gantt_app.core.taskstyle import resolve as resolve_style
from gantt_app.utils.undoredo import ProjectStateTracker
from gantt_app.views.contextmenu import TaskContextMenu
from gantt_app.views.taskdialogs import CreateTaskDialog
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


GANTT_TREEVIEW_STYLE = 'Gantt.Treeview'
BASELINE_START_COLUMN = 'Baseline Start'
START_VARIANCE_COLUMN = 'Start Variance'
BASELINE_FINISH_COLUMN = 'Baseline Finish'
FINISH_VARIANCE_COLUMN = 'Finish Variance'
BASELINE_DURATION_COLUMN = 'Baseline Duration'
DURATION_VARIANCE_COLUMN = 'Duration Variance'
BASELINE_WORK_COLUMN = 'Baseline Work'
WORK_VARIANCE_COLUMN = 'Work Variance'
BASELINE_COST_COLUMN = 'Baseline Cost'
COST_VARIANCE_COLUMN = 'Cost Variance'
TASK_CALENDAR_COLUMN = 'Task Calendar'
TASK_NAME_COLUMN = 'Task Name'
TREEVIEW_OPEN_SEQUENCE = '<<TreeviewOpen>>'
TREEVIEW_CLOSE_SEQUENCE = '<<TreeviewClose>>'
ID_GUTTER_TREEVIEW_STYLE = 'IdGutter.Treeview'


#: What paste_tasks is given by a caller with no row in mind, meaning "use
#: whichever row the cursor is on".
#:
#: None cannot say that, because None already means something else and had to
#: keep meaning it: no row at all, which is the end of the plan. That is the
#: right-click menu opened over the empty space below the last row - the same
#: gesture that creates a task there. Overloading None onto both left the menu
#: pasting beside whatever happened to be selected halfway up the plan when
#: the user had pointed at the bottom of it.
FROM_CURSOR = object()


class DragDropTaskList(ctk.CTkFrame):
    """
    Task list whose rows can be reordered by dragging or from a right-click
    menu.

    DEVELOPMENT NOTES:
    ------------------
    Dragging moves a row within its own set of siblings; the same moves are
    offered by the context menu in contextmenu.py. Dependencies are set on
    the Dependency tab of the task dialog, which can express the link type
    and hardness that a drag cannot.
    """

    #: The grid palette, as (light, dark) pairs from gantt_app.views.theme.
    #:
    #: Resolved to single colours in _apply_grid_style, because ttk takes one
    #: colour per thing and knows nothing about appearance modes - which is
    #: why the whole task list stayed white on a dark desktop. They have to
    #: be resolved again when the theme changes; see apply_theme.
    GRID_LINE = theme.GRID_LINE
    GRID_ROW_BASE = theme.GRID_ROW_BG
    GRID_ROW_ALT = theme.GRID_ROW_ALT
    GRID_HEADING_BG = theme.GRID_HEADING_BG
    GRID_TEXT = theme.GRID_TEXT
    GRID_SELECT_BG = theme.GRID_SELECT_BG
    GRID_ROW_HEIGHT = 26

    #: The line marking where a dragged task would land.
    DROP_LINE_COLOR = '#1f6aa5'
    DROP_LINE_THICKNESS = 2

    #: How far the pointer must travel before a press counts as a drag,
    #: so a click that wobbles by a pixel still selects rather than moves.
    DRAG_THRESHOLD_PX = 5

    #: Pointer shown while dragging a row.
    DRAG_CURSOR = 'hand2'

    #: Text colour of a row that has been cut and not yet pasted.
    CUT_ROW_TEXT = theme.GRID_CUT_TEXT

    #: Text colour of a row whose task is marked Inactive - a light grey that
    #: goes with the line struck through it; see _row_tag.
    INACTIVE_ROW_TEXT = theme.GRID_INACTIVE_TEXT

    #: Fill of a row on the critical path, while the icon has it turned on.
    #: The same light red the critical path window uses for those rows, so
    #: the report and the list agree about what a critical row looks like.
    CRITICAL_ROW_BG = theme.GRID_CRITICAL_BG

    #: Fill of a row one of the View tab's highlight filters matches. The
    #: yellow MS Project's Highlight paints with - a different colour from
    #: the critical red, so a row can be told apart when both apply; the
    #: critical fill wins the argument, see _row_tag.
    HIGHLIGHT_ROW_BG = theme.GRID_HIGHLIGHT_BG

    #: The iid prefix of the uncommitted blank rows the grid always ends
    #: with (issue #111). A blank row is decoration until it is typed into:
    #: it has no task behind it, no number, and nothing it holds is saved.
    #: The prefix cannot collide with a task ID, which is a padded number.
    BLANK_IID_PREFIX = 'blank:'

    #: The least the blank tail holds - the "block of twenty-five empty
    #: rows" the issue asked for. A taller grid gets as many as fill it
    #: plus one; see _blank_tail_count.
    BLANK_TAIL_ROWS = 25

    def _apply_grid_style(self):
        """
        Re-colour the task table's global ttk style for the current theme.

        DEVELOPMENT NOTES:
        ------------------
        ``ttk.Style().theme_use('clam')`` is no longer called here; it is
        process-global and is done once at startup by
        :func:`gantt_app.views.theme.initialise_ttk_styles`. This method only
        re-resolves the named 'Gantt.Treeview' colours when the application
        appearance changes.
        """
        theme.style_treeview(GANTT_TREEVIEW_STYLE, row_height=self.GRID_ROW_HEIGHT)
        ttk.Style(self.tree).configure(GANTT_TREEVIEW_STYLE, indent=24)
        self.tree.configure(style=GANTT_TREEVIEW_STYLE)
        logger.debug("Applied 24px hierarchy indentation to the task tree")
        # The fixed "No" gutter re-greys for the new appearance too.
        if getattr(self, 'id_tree', None) is not None:
            self._apply_gutter_style()

    def _is_search_context(self, task) -> bool:
        """
        Whether a row is on screen only to say where a match sits.

        An ancestor kept for context is not itself a hit, and reads as one
        unless it is drawn differently.
        """
        matches = getattr(self, '_search_matches', None)
        if not matches:
            return False
        return task.id not in matches

    def is_summary_row(self, task) -> bool:
        """
        Whether a row brackets other rows.

        RETURNS:
        --------
        bool
            True for a Phase, and for any task that has
            work nested under it.

        DEVELOPMENT NOTES:
        ------------------
        Having children is what decides it, not the Type column - a Task
        with sub-tasks under it is a summary of them whatever its type says,
        and the hierarchy has to read the same whether that column is on
        screen or not. The container types are included as well so a Phase
        with nothing in it yet still reads as the bracket it is.
        """
        if task.is_container:
            return True
        return any(other.parent_task_id == task.id
                   for other in self.project.tasks)

    #: The Status column's letters, drawn bold. A Treeview styles a whole
    #: row through one font, so the boldness cannot be put on the cell alone;
    #: these are the Mathematical Sans-Serif Bold letters, which are bold in
    #: any font that carries them, so the E and the I stand out without the
    #: rest of the row following. A Tk too old to draw glyphs above the basic
    #: plane falls back to the plain letters; see _status_label.
    STATUS_LETTERS_BOLD = {'Estimated': '\U0001d5d8', 'Inactive': '\U0001d5dc'}
    STATUS_LETTERS_PLAIN = {'Estimated': 'E', 'Inactive': 'I'}

    def _bold_glyph_ok(self) -> bool:
        """
        Whether this Tk can draw the bold Status letters.

        RETURNS:
        --------
        bool
            True when the interpreter is Tk 8.6 or newer, which is what it
            takes to render a character above the basic multilingual plane;
            Tk 8.5 draws such a character as an empty box, so the plain
            letter is used there instead. Asked once and kept.

        DEVELOPMENT NOTES:
        ------------------
        The packaged application runs on the Tk its Python bundles - 8.6 for
        the 3.11 the builds use - so it gets the bold letters; only an old
        system Python used for development falls back.
        """
        if self._bold_glyph_supported is None:
            try:
                level = str(self.tree.tk.call('info', 'patchlevel'))
                major, minor = (int(part) for part in level.split('.')[:2])
                self._bold_glyph_supported = (major, minor) >= (8, 6)
            except Exception:
                self._bold_glyph_supported = False
        return self._bold_glyph_supported

    def _status_label(self, status: str) -> str:
        """
        The letter the Status column shows for a task's status.

        PARAMETERS:
        -----------
        status : str
            The task's status - Active, Estimated or Inactive.

        RETURNS:
        --------
        str
            Empty for Active, so the column stays quiet for the ordinary
            case; a bold E for Estimated and a bold I for Inactive, or their
            plain forms where the Tk cannot draw the bold glyph.
        """
        letters = (self.STATUS_LETTERS_BOLD if self._bold_glyph_ok()
                   else self.STATUS_LETTERS_PLAIN)
        return letters.get(status, '')

    def _base_font(self):
        """
        The family and size the grid draws in, read from the desktop's own.

        RETURNS:
        --------
        Tuple[str, int]
            TkDefaultFont's family and size, asked of this widget's own Tk
            interpreter and kept.

        DEVELOPMENT NOTES:
        ------------------
        Read rather than named here, so the rows follow whatever the desktop
        uses - naming a family produced a task list in a different typeface
        from the rest of the window on every platform but the one it was
        written on.

        Asked through self.tree rather than through tkinter.font.nametofont,
        which resolves against the default root. A test suite builds and
        destroys a root per test, so nametofont can end up asking an
        interpreter that has already been torn down.
        """
        if self._base_font_spec is None:
            actual = self.tree.tk.call('font', 'actual', 'TkDefaultFont')
            values = dict(zip(actual[::2], actual[1::2]))
            family = str(values.get('-family', 'TkDefaultFont'))
            try:
                size = int(values.get('-size', 10))
            except (TypeError, ValueError):
                size = 10
            self._base_font_spec = (family, size or 10)
        return self._base_font_spec

    def _row_font(self, bold: bool, italic: bool, underline: bool,
                  overstrike: bool = False):
        """
        The grid's own font, with the emphasis a row asked for.

        PARAMETERS:
        -----------
        bold, italic, underline : bool
            The emphasis the row's own style carries.
        overstrike : bool
            A line drawn through the whole row, used to show a task marked
            Inactive - see _row_tag. Tk's own name for a strike-through.

        RETURNS:
        --------
        Tuple[str, int, str]
            A Tk font specification - family, size, and the modifiers.

        DEVELOPMENT NOTES:
        ------------------
        A specification rather than a tkinter.font.Font, and that is not a
        detail. A Font is an object in the Tk interpreter with a lifetime:
        one built here outlives the root that made it, and deleting it later
        reaches into an interpreter that may already be gone. A tuple is
        just a description - Tk reads it when the tag is configured and
        nothing owns anything afterwards.
        """
        family, size = self._base_font()
        modifiers = ' '.join(name for name, wanted in (
            ('bold', bold), ('italic', italic), ('underline', underline),
            ('overstrike', overstrike),
        ) if wanted)
        return (family, size, modifiers) if modifiers else (family, size)

    def _row_tag(self, task, band: str) -> str:
        """
        One tag carrying everything about how a row is painted.

        PARAMETERS:
        -----------
        task : Task
            The row being drawn.
        band : str
            'oddrow' or 'evenrow', which decides the background where the
            row carries no fill of its own.

        RETURNS:
        --------
        str
            The name of a tag configured with the row's ink, fill and font.

        DEVELOPMENT NOTES:
        ------------------
        One tag rather than several, and every visual option set on it,
        because a Treeview row carrying two tags that both set a background
        leaves which one wins up to Tk. Resolving the whole appearance here
        makes the precedence something this file states and a test can check,
        rather than something the platform decides.

        The order is: what the row is doing now beats what it was given.
        A row waiting to be pasted, or on screen only to say where a match
        sits, is greyed whatever ink it carries - those say "this row is not
        what you are looking at", which outranks decoration.

        Tags are shared by every row that resolves the same way, so a plan
        where forty rows are marked as financial milestones configures one
        tag rather than forty.
        """
        resolved = resolve_style(task.style, self.is_summary_row(task))

        # What the status says the row is doing now. Inactive strikes the
        # whole line through and greys it, the way the screenshot marks a
        # dropped task. The bold the marked statuses wear belongs to the E
        # and the I in the Status column, not to the row - a Treeview styles
        # a whole row through one font, so the letter carries its own weight
        # as a bold glyph instead; see _status_label.
        inactive = task.status == 'Inactive'

        if task.id in self._critical_task_ids:
            # Beats the row's own fill for the same reason the greying beats
            # its ink: it says what the row is doing now, and the reader
            # turned it on to see exactly that. It also beats the highlight
            # yellow: a row both critical and matched stays red, because
            # "cannot slip" is the stronger thing to say about it.
            background = theme.now(self.CRITICAL_ROW_BG)
        elif task.id in self._highlighted_task_ids:
            background = theme.now(self.HIGHLIGHT_ROW_BG)
        else:
            background = resolved.fill_color or theme.now(
                self.GRID_ROW_ALT if band == 'oddrow' else self.GRID_ROW_BASE)

        if task.id in self._cut_task_ids() or self._is_search_context(task):
            foreground = theme.now(self.CUT_ROW_TEXT)
        elif inactive:
            # Dormant, so greyed whatever ink the style carries - the same
            # "this row is not the work in front of you" the cut greying says
            foreground = theme.now(self.INACTIVE_ROW_TEXT)
        else:
            foreground = resolved.text_color or theme.now(self.GRID_TEXT)

        name = (f"row_{background}_{foreground}"
                f"_{int(resolved.bold)}{int(resolved.italic)}"
                f"{int(resolved.underline)}{int(inactive)}").replace('#', '')

        if name not in self._row_tags:
            self.tree.tag_configure(
                name, background=background, foreground=foreground,
                font=self._row_font(resolved.bold, resolved.italic,
                                    resolved.underline, overstrike=inactive))
            self._row_tags.add(name)

        return name

    def _apply_row_tag_colours(self):
        """
        Forget the row tags built for the appearance that has just changed.

        DEVELOPMENT NOTES:
        ------------------
        The banding, the greying and the formatting a row was given all
        arrive together on one tag per row - see _row_tag - so there is no
        longer a fixed set of tags here to re-colour. What there is to do is
        drop the ones already built, since every one of them names colours
        that have just stopped being right; they are rebuilt as the rows are
        drawn.

        This used to configure 'oddrow', 'evenrow', 'cut' and
        'search_context' directly, and left out, the banding stayed white on
        a dark grid and every other row glowed. Those tags are still put on
        the rows, as markers of what a row is, but they carry no colours:
        two tags both setting a background leaves Tk to decide which wins,
        which is the thing _row_tag exists to avoid.
        """
        self._row_tags.clear()

    def apply_theme(self):
        """
        Re-colour the grid for the appearance now in force.

        DEVELOPMENT NOTES:
        ------------------
        ttk resolves a style's colours when it is configured and keeps them,
        so a Treeview does not follow a theme change on its own - it has to
        be told, which is what this is for. The row tags are re-applied with
        it, because the banding and the cut-row shading are tag colours and
        those are held per row rather than on the style.

        The rows are then painted again, and that is the half that was
        missing: a row tag is named after the colours it carries, so the new
        appearance does not reconfigure the old tags - it needs new ones,
        under new names. Forgetting the old names only arranges for the new
        ones to be built the next time a row is drawn, and a theme change
        draws no rows. Every row on screen went on wearing the tag it was
        given, which is still configured in the widget and still holds the
        colours of the appearance the reader has just left - so the grid
        stayed white on a dark desktop while the heading and the empty space
        below the rows, which are the style rather than the tags, went dark
        around it.

        _paint_rows rather than update_task_list: the rows themselves have
        not changed, only their colours, and rebuilding them would throw
        away the selection and the folding for a repaint.
        """
        try:
            if not self.tree.winfo_exists():
                return
        except tk.TclError:
            return

        self._apply_grid_style()
        self._apply_row_tag_colours()
        self._paint_rows()


    def __init__(self, master, project: Project, 
                 on_task_select: Callable[[Task], None] = None,
                 on_task_edit: Callable[[Task], None] = None,
                 on_project_changed: Callable[[], None] = None,
                 project_tracker: ProjectStateTracker = None,
                 clipboard_manager=None,
                 on_status: Callable[[str], None] = None):
        # bg_color is handed over rather than detected: the master is a
        # ttk.PanedWindow, which CustomTkinter cannot read a colour from and
        # falls back to black for - the same reason the chart pane carries
        # its own; see GanttChart.
        super().__init__(master, bg_color=theme.pair(theme.SASH_BG))
        
        self.master = master
        self.project = project
        self.on_task_select = on_task_select
        self.on_task_edit = on_task_edit
        self.on_project_changed = on_project_changed
        self.project_tracker = project_tracker
        self.clipboard_manager = clipboard_manager
        #: Where to put a line of text for the reader - the status bar, when
        #: the application supplies one. A refused paste is the reason this
        #: exists: from the keyboard it did nothing and said nothing, which
        #: reads as the shortcut being broken rather than as an answer
        self.on_status = on_status
        #: The message waiting on the idle queue, so it can be called off.
        #: See _say, and _cancel_pending_say for why it has to be.
        self._pending_say = None
        
        # Track dragged task
        self.dragged_task_id = None
        self.drag_item = None

        # Where the press started, whether it has become a drag, the row the
        # drop would land at, and which of its edges the line sits on
        self._drag_origin = None
        self._dragging = False
        self._drop_target = None
        self._drop_above = True
        self._drop_as_parent = False
        self._drop_parent_item = None
        self._drop_parent_tags = ()
        self._drop_line_widget = None

        # The heading-press half of the same gesture: a press on a column
        # title is a possible column move, tracked apart from a row drag.
        # _heading_drop is the (name, after) edge the line last stood on.
        self._pressed_heading = None
        self._dragging_heading = False
        self._heading_drop = None
        self._heading_line_widget = None

        #: Called when the rows on show change or scroll; see on_rows_changed
        self._row_watchers = []

        #: The row tags configured so far. Shared by every row that
        #: resolves the same way, so a plan with forty rows marked the same
        #: way configures one tag. Cleared when the appearance changes; see
        #: _apply_row_tag_colours.
        self._row_tags = set()
        #: The grid's family and size, asked of Tk once; see _base_font.
        self._base_font_spec = None
        #: Whether this Tk can draw the bold Status letters; see
        #: _bold_glyph_ok. Asked once and kept.
        self._bold_glyph_supported = None

        #: Rows painted as critical while the icon has the highlight on.
        #: Empty means the highlight is off; see show_critical_path_rows.
        self._critical_task_ids = set()

        #: Rows painted yellow by the highlight filter the View tab last
        #: picked. Held as ids, like the critical set, so the paint
        #: survives the rebuild every edit causes; see show_highlighted_rows.
        self._highlighted_task_ids = set()

        #: Rows the column filters leave on screen, and the subset of them
        #: that matched in their own right (the rest are ancestors kept for
        #: context). None rather than an empty set while nothing is
        #: filtered - see apply_grid_filters.
        self._filter_visible = None
        self._filter_matches = set()

        #: The sort the grid is showing, as (column, 'asc' | 'desc') keys
        #: in priority order - a heading click sets a single one, View >
        #: Sort By up to three (issues #45 and #46). View state only: the
        #: plan's own order is untouched and an empty list shows it.
        self._sort_keys = []

        #: View > AutoFilter: whether the column headings offer their
        #: dropdowns (issue #81), the cell texts each filtered column
        #: keeps, and the row ids those ticks leave on screen - None
        #: while no checklist is ruling anything out.
        self._autofilter_on = False
        self._autofilter_allowed = {}
        self._autofilter_visible = None
        #: The dropdown a heading opened, so the next press can replace it.
        self._autofilter_popup = None

        #: The baseline slot being compared, if any. Set here rather than
        #: first written by set_active_baseline, because column visibility
        #: asks before that call ever runs.
        self._baseline_manager = None
        self._baseline_slot = None

        #: The box open over a cell, and the row it belongs to. Set here so
        #: everything that asks can ask plainly; see _open_cell_editor.
        self._cell_editor = None
        self._cell_editor_task = None

        #: The uncommitted blank rows at the end of the grid, as iids in
        #: display order (issue #111), and the same again as a set for the
        #: "is this a blank row" test. Rebuilt by _fill_blank_tail on every
        #: update; a row leaves the list by being typed into, which makes
        #: it a real task - see _materialize_blank.
        self._blank_rows = []
        self._blank_set = set()
        #: Set while a resize's tail re-count is on the idle queue, so a
        #: run of Configure events does not queue one each.
        self._blank_tail_pending = False

        #: A rename waiting to see whether a second click is coming, and the
        #: row it would rename. See on_release and RENAME_DELAY_MS.
        self._rename_pending = None
        self._rename_row = None
        #: Whether the row pressed was already the one selected. A click on a
        #: row that was already picked out is the second of a slow pair.
        self._pressed_selected = False
        #: The row the last plain click started a range selection from. Shift+Up
        #: and Shift+Down extend the selection from this anchor to the new focus.
        self._selection_anchor = None

        # Create UI
        self._create_ui()
        
        # Update task list
        self.update_task_list()
    
    def _create_ui(self):
        """Create the user interface."""
        # Title
        title_label = ctk.CTkLabel(self, text="Task List", font=ctk.CTkFont(weight="bold"))
        title_label.pack(fill=tk.X, padx=10, pady=5)
        
        # Treeview frame
        tree_frame = ctk.CTkFrame(self)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # 'tree headings' rather than 'headings': column #0 is what carries
        # the expander, so hiding it left a task with sub-tasks looking
        # exactly like one without, and gave nothing to click to fold a
        # branch away. The names used to be prefixed with '|--' to stand in
        # for the indentation this column draws properly.
        self.tree = ttk.Treeview(tree_frame, columns=(
            'Alert', 'Label', 'Type', 'Status', 'Duration', 'Start', 'End',
            'Progress', 'Dependencies', 'Milestone', 'Outline',
            BASELINE_START_COLUMN, START_VARIANCE_COLUMN, BASELINE_FINISH_COLUMN,
            FINISH_VARIANCE_COLUMN, BASELINE_DURATION_COLUMN, DURATION_VARIANCE_COLUMN,
            BASELINE_WORK_COLUMN, WORK_VARIANCE_COLUMN, BASELINE_COST_COLUMN, COST_VARIANCE_COLUMN,
            'Resources', TASK_CALENDAR_COLUMN,
        ), show='tree headings')

        # Configure columns.
        #
        # The name lives in the tree column rather than in one of its own,
        # which is what makes the outline readable. Column #0 is the only
        # one that draws the indentation and the expander, so a name in any
        # other column sits flush left however deep the task is - the plan
        # was nested and looked flat, with the whole hierarchy expressed in
        # 34 pixels of empty space nobody could see.
        self.tree.heading('#0', text=TASK_NAME_COLUMN, anchor=tk.W)
        self.tree.heading('Alert', text='Alert', anchor=tk.CENTER)
        self.tree.heading('Label', text='Label', anchor=tk.W)
        self.tree.heading('Type', text='Type', anchor=tk.W)
        self.tree.heading('Status', text='Status', anchor=tk.W)
        self.tree.heading('Duration', text='Duration (Days)', anchor=tk.W)
        self.tree.heading('Start', text='Start Date', anchor=tk.W)
        self.tree.heading('End', text='End Date', anchor=tk.W)
        self.tree.heading('Progress', text='Progress', anchor=tk.W)
        self.tree.heading('Dependencies', text='Dependencies', anchor=tk.W)
        self.tree.heading('Milestone', text='Milestone', anchor=tk.W)
        self.tree.heading('Outline', text='Outline Level', anchor=tk.W)
        self.tree.heading(BASELINE_START_COLUMN, text=BASELINE_START_COLUMN, anchor=tk.W)
        self.tree.heading(START_VARIANCE_COLUMN, text='Start Var', anchor=tk.W)
        self.tree.heading(BASELINE_FINISH_COLUMN, text=BASELINE_FINISH_COLUMN, anchor=tk.W)
        self.tree.heading(FINISH_VARIANCE_COLUMN, text='Finish Var', anchor=tk.W)
        self.tree.heading(BASELINE_DURATION_COLUMN, text='Base Duration', anchor=tk.W)
        self.tree.heading(DURATION_VARIANCE_COLUMN, text='Dur Var', anchor=tk.W)
        self.tree.heading(BASELINE_WORK_COLUMN, text='Base Work', anchor=tk.W)
        self.tree.heading(WORK_VARIANCE_COLUMN, text='Work Var', anchor=tk.W)
        self.tree.heading(BASELINE_COST_COLUMN, text='Base Cost', anchor=tk.W)
        self.tree.heading(COST_VARIANCE_COLUMN, text='Cost Var', anchor=tk.W)
        self.tree.heading('Resources', text='Resource', anchor=tk.W)
        self.tree.heading(TASK_CALENDAR_COLUMN, text=TASK_CALENDAR_COLUMN, anchor=tk.W)

        #: The base text of each heading, kept so a sort or the autofilter
        #: can recompose it - the arrow a sorted column wears and the ▾
        #: AutoFilter adds are suffixes on this text, not the text itself.
        #: The tree column is reached as 'Task Name' for sorting and
        #: filtering, its name everywhere else in the grid.
        self._heading_labels = {'#0': TASK_NAME_COLUMN}
        for _column in self.tree['columns']:
            self._heading_labels[_column] = self.tree.heading(
                _column, 'text')
        for _column_id in ('#0',) + tuple(self.tree['columns']):
            self.tree.heading(
                _column_id,
                command=partial(self._heading_pressed, _column_id))

        # Column widths. #0 holds only the expander, so it stays narrow.
        #
        # Nothing stretches. Name used to, which is what made it impossible
        # to widen: a stretchable column absorbs whatever width is left over,
        # so ttk re-stretched it the moment the drag ended and it sprang back.
        # The same rule squeezed it to a sliver whenever the pane was narrower
        # than the other columns needed, because a stretchable column is also
        # the one ttk takes space away from.
        #
        # With fixed widths the columns are exactly what they are set to, a
        # drag sticks, and the horizontal scrollbar reaches anything that no
        # longer fits. minwidth keeps a column from being dragged shut.
        # Wide, because it now holds the names as well as the indentation
        self.tree.column('#0', width=300, minwidth=120, stretch=False)
        # The alert flag needs a glyph's width, no more - it is the narrow
        # Indicators column Microsoft Project puts beside the name.
        self.tree.column('Alert', width=44, minwidth=30, stretch=False,
                         anchor=tk.CENTER)
        self.tree.column('Label', width=140, minwidth=60, stretch=False)
        self.tree.column('Type', width=90, minwidth=60, stretch=False)
        self.tree.column('Status', width=64, minwidth=48, stretch=False)
        self.tree.column('Duration', width=110, minwidth=60, stretch=False)
        self.tree.column('Start', width=100, minwidth=80, stretch=False)
        self.tree.column('End', width=100, minwidth=80, stretch=False)
        self.tree.column('Progress', width=80, minwidth=60, stretch=False)
        self.tree.column('Dependencies', width=150, minwidth=80, stretch=False)
        self.tree.column('Milestone', width=80, minwidth=60, stretch=False)
        self.tree.column('Outline', width=95, minwidth=60, stretch=False)
        self.tree.column(BASELINE_START_COLUMN, width=100, minwidth=80, stretch=False)
        self.tree.column(START_VARIANCE_COLUMN, width=80, minwidth=60, stretch=False)
        self.tree.column(BASELINE_FINISH_COLUMN, width=100, minwidth=80, stretch=False)
        self.tree.column(FINISH_VARIANCE_COLUMN, width=80, minwidth=60, stretch=False)
        self.tree.column(BASELINE_DURATION_COLUMN, width=95, minwidth=60, stretch=False)
        self.tree.column(DURATION_VARIANCE_COLUMN, width=80, minwidth=60, stretch=False)
        self.tree.column(BASELINE_WORK_COLUMN, width=85, minwidth=60, stretch=False)
        self.tree.column(WORK_VARIANCE_COLUMN, width=80, minwidth=60, stretch=False)
        self.tree.column(BASELINE_COST_COLUMN, width=85, minwidth=60, stretch=False)
        self.tree.column(COST_VARIANCE_COLUMN, width=80, minwidth=60, stretch=False)
        self.tree.column('Resources', width=110, minwidth=80, stretch=False)
        self.tree.column(TASK_CALENDAR_COLUMN, width=110, minwidth=80, stretch=False)
        
        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        theme.style_scrollbar(vsb)
        theme.style_scrollbar(hsb)

        self.tree.configure(yscrollcommand=self._rows_scrolled,
                            xscrollcommand=hsb.set)
        self._vertical_scrollbar = vsb

        # The fixed "No" gutter: a read-only Treeview pinned to the left of
        # the list, showing the flat position number for every visible row.
        # It carries none of the outline - no expander, no indentation - so
        # the numbers stay flush whatever a row's type or depth, and it is
        # rebuilt to mirror the main tree's visible rows and scrolls with it.
        # A ttk.Treeview cannot place a plain column left of its own outline
        # column, so the row number lives in a widget of its own.
        self.id_tree = ttk.Treeview(
            tree_frame, columns=(), show='tree headings',
            selectmode='none', takefocus=0)
        self.id_tree.heading('#0', text='No', anchor=tk.W)
        self.id_tree.column('#0', width=52, minwidth=44, stretch=False,
                            anchor=tk.W)
        self._apply_gutter_style()
        for _seq in ('<MouseWheel>', '<Button-4>', '<Button-5>'):
            self.id_tree.bind(_seq, self._gutter_wheel)

        # Grid layout: the gutter, then the tree, then the vertical scrollbar.
        self.id_tree.grid(row=0, column=0, sticky=tk.NS)
        self.tree.grid(row=0, column=1, sticky=tk.NSEW)
        vsb.grid(row=0, column=2, sticky=tk.NS)
        hsb.grid(row=1, column=1, sticky=tk.EW)

        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(1, weight=1)

        # Columns the plan says not to show - Label among them until
        # somebody asks otherwise - and the baseline columns while no
        # baseline is being compared
        self._apply_column_visibility()

        # Store reference to tree_frame for DnD
        self.tree_frame = tree_frame

        self.tree.configure(style=GANTT_TREEVIEW_STYLE)

        self._apply_row_tag_colours()
        
        # Folding a branch away changes which rows are on show, which the
        # chart beside the list draws from - and which numbers the gutter
        # shows. The gutter is refreshed after idle so the tree's open state
        # has settled before its visible rows are read.
        self.tree.bind(TREEVIEW_OPEN_SEQUENCE, self._tell_row_watchers, add='+')
        self.tree.bind(TREEVIEW_CLOSE_SEQUENCE, self._tell_row_watchers, add='+')
        self.tree.bind(TREEVIEW_OPEN_SEQUENCE,
                       lambda _e: self.after_idle(self._refresh_id_gutter),
                       add='+')
        self.tree.bind(TREEVIEW_CLOSE_SEQUENCE,
                       lambda _e: self.after_idle(self._refresh_id_gutter),
                       add='+')
        self.tree.bind(TREEVIEW_OPEN_SEQUENCE,
                       lambda _e: self._log_fold(True), add='+')
        self.tree.bind(TREEVIEW_CLOSE_SEQUENCE,
                       lambda _e: self._log_fold(False), add='+')

        # Bind events
        self.tree.bind('<Double-1>', self.on_double_click)
        self.tree.bind('<ButtonPress-1>', self.on_press)
        self.tree.bind('<ButtonRelease-1>', self.on_release)
        self.tree.bind('<B1-Motion>', self.on_drag)
        self.tree.bind('<<TreeviewSelect>>', self.on_select)
        self.tree.bind('<Shift-Up>', self._on_shift_up)
        self.tree.bind('<Shift-Down>', self._on_shift_down)
        # A taller grid wants a longer blank tail; see _grid_resized
        self.tree.bind('<Configure>', self._grid_resized, add='+')
        self._bind_hierarchy_hotkeys()
        self._bind_scroll_keys()

        # Right-click menu, which offers the same moves as dragging
        self.context_menu = TaskContextMenu(
            self.tree,
            project_getter=lambda: self.project,
            on_move=self.move_task,
            on_indent=self.indent_task,
            on_outdent=self.outdent_task,
            on_edit=self.edit_task,
            on_delete=self.delete_tasks,
            on_add_to_timeline=self.add_to_timeline,
            on_create=self.create_task,
            on_undo=self.undo,
            on_redo=self.redo,
            can_undo=self.can_undo,
            can_redo=self.can_redo,
            on_copy=self.copy_tasks,
            on_cut=self.cut_tasks,
            on_paste=self.paste_tasks,
            can_copy_or_cut=self.can_copy_or_cut,
            can_paste=self.can_paste,
        )

    #: How long a rename waits before it opens, in milliseconds.
    #:
    #: Long enough for a second click to arrive and cancel it, so a quick
    #: double-click opens the editor rather than the name box. macOS calls a
    #: pair within about half a second a double-click, so this sits past it.
    RENAME_DELAY_MS = 600

    def on_double_click(self, event):
        """
        Open the row's editor, or the cell that has one of its own.

        DEVELOPMENT NOTES:
        ------------------
        Two clicks in quick succession open the editor window - the whole
        row at once, which is what a double-click means in a task list and
        what it means nearly everywhere else. Two clicks with a pause
        between them type over the name in place, which is the same gesture
        a file manager renames with; see on_release.

        A double-click used to open the name box, so there was no gesture
        that reached the editor at all and no way to rename in place without
        the dialog appearing instead half the time.

        Two columns keep their own cell editor. Typing "3FS+2d" over a
        Dependencies cell is not something the form does better, and the
        Type cell offers its four answers in a dropdown, which is faster
        than the form for the one field most often changed after a row is
        made. The form is one click away on any other column.

        Any rename this click has already set going is called off first: the
        first of these two clicks landed on a row that was probably already
        selected, which is exactly what starts one.

        'break' stops ttk's own double-click handler running afterwards,
        which would toggle the row underneath whatever has just been opened
        over it.
        """
        self._cancel_rename()

        item = self.tree.identify_row(event.y)
        if not item:
            return None

        cell = self._column_name(event.x)
        if cell == 'Dependencies':
            self.edit_dependencies_cell(item)
        elif cell == 'Type':
            self.edit_type_cell(item)
        elif cell == 'Label':
            self.edit_label_cell(item)
        elif cell == 'Progress' and self._progress_cell_editable(item):
            self.edit_progress_cell(item)
        elif cell in ('Duration', 'Start', 'End') \
                and self._schedule_cell_editable(item, cell):
            self.edit_schedule_cell(item, cell)
        else:
            self.edit_task(item)

        return 'break'

    def _schedule_cell_editable(self, task_id: str, cell: str) -> bool:
        """
        Whether a Duration, Start or End cell can be typed into in place.

        A row with children takes those from the work beneath it, so its cells
        are not the user's to type; the double-click opens the editor instead.
        Any row with children counts, not only a Phase - a Task that has
        grown children rolls its dates up too (see issue #25). A
        milestone's are editable too: its end is its start, and typing a
        length on a moment is how the flag comes off (issue #73).
        """
        task = self.project.get_task_by_id(task_id)
        if task is None:
            # A blank tail row is a leaf-to-be: every cell takes typing
            # (issue #111)
            return task_id in self._blank_set
        if task.is_container:
            return False
        if task_id in self.project.get_summary_task_ids():
            return False
        return True

    def _progress_cell_editable(self, task_id: str) -> bool:
        """
        Whether a Progress cell can be typed into in place.

        A row with children takes its completion from the work beneath it -
        the roll-up would overwrite anything typed before the next refresh
        - so its cell opens the editor instead, as a container's schedule
        cells already do (issue #61).
        """
        task = self.project.get_task_by_id(task_id)
        if task is None:
            return task_id in self._blank_set
        if task.is_container:
            return False
        return task_id not in self.project.get_summary_task_ids()

    def _cancel_rename(self):
        """Call off a rename that has not opened yet."""
        pending, self._rename_pending = self._rename_pending, None
        self._rename_row = None
        if pending is None:
            return
        try:
            self.after_cancel(pending)
        except (tk.TclError, ValueError):
            pass

    def _rename_if_still_wanted(self, item):
        """
        Open the name box, if nothing has happened since to say otherwise.

        DEVELOPMENT NOTES:
        ------------------
        Asked again here rather than trusted from when it was scheduled. The
        wait is long enough for the row to have gone, the selection to have
        moved, or a dialog to have opened over the list.
        """
        self._rename_pending = None
        self._rename_row = None

        try:
            if not self.tree.exists(item):
                return
            if self.tree.selection() != (item,):
                return
        except tk.TclError:
            return

        self.edit_name_cell(item)

    def _column_name(self, x: int):
        """
        Which column an x position falls in, by name rather than by number.

        RETURNS:
        --------
        Optional[str]
            The column's name, '#0' for the tree column, or None when the
            position is not over a column at all.

        DEVELOPMENT NOTES:
        ------------------
        identify_column answers '#4', counting the data columns from one and
        calling the tree column '#0'. A number is the wrong thing to compare
        against: adding a column shifts every one after it, and the code
        that cared would go on working and mean something else.
        """
        try:
            reference = self.tree.identify_column(x)
        except tk.TclError:
            return None

        if reference == '#0':
            return '#0'
        try:
            index = int(reference.lstrip('#')) - 1
        except ValueError:
            return None

        # identify_column counts the columns on show, not the full set:
        # with Label hidden, '#1' is the first *displayed* column, and a
        # rearranged layout shifts every position after the moved one.
        columns = self._shown_columns()
        return columns[index] if 0 <= index < len(columns) else None

    def _shown_columns(self):
        """The data columns currently on show, in their display order."""
        shown = self.tree.cget('displaycolumns')
        if shown in ('#all', '', ()):
            shown = self.tree.cget('columns')
        return [shown] if isinstance(shown, str) else list(shown)

    def _open_cell_editor(self, task_id: str, column: str, current: str,
                          commit):
        """
        Put a typing box over one cell of one row.

        PARAMETERS:
        -----------
        task_id : str
            The row being edited.
        column : str
            Which cell to cover - a column name, or '#0' for the name.
        current : str
            What the cell holds now, selected so typing replaces it.
        commit : callable
            Called with no arguments by Enter and by the focus leaving. It
            reads the box itself; see _editor_text.

        DEVELOPMENT NOTES:
        ------------------
        An entry placed over the cell rather than a dialog opened beside it.
        The point of editing in the grid is that a column can be worked down
        without leaving it, and a window in the way defeats that as
        thoroughly as the dialog it replaces.

        The entry is a plain tkinter one. A CTkEntry is a frame holding an
        entry and draws its own border and corners, which at the height of a
        grid row leaves the text clipped and the cell it is covering showing
        round the edges.
        """
        if not self.tree.exists(task_id):
            return
        self._close_cell_editor()

        box = self._cell_box(task_id, column)
        if box is None:
            return

        x, y, width, height = box
        editor = tk.Entry(self.tree, borderwidth=1, relief='solid',
                          highlightthickness=0)
        editor.insert(0, current)
        editor.select_range(0, tk.END)
        editor.place(x=x, y=y, width=width, height=height)
        editor.focus_set()

        self._cell_editor = editor
        self._cell_editor_task = task_id

        editor.bind('<Return>', lambda _event: commit())
        editor.bind('<KP_Enter>', lambda _event: commit())
        editor.bind('<Escape>', lambda _event: self._close_cell_editor())
        editor.bind('<FocusOut>', lambda _event: commit())

    def _cell_box(self, task_id: str, column: str):
        """
        Where one cell is on screen, bringing the row into view if it is not.

        RETURNS:
        --------
        Optional[tuple]
            x, y, width and height, or None when the cell cannot be placed -
            which happens while the widget is being torn down.
        """
        for attempt in (0, 1):
            try:
                box = self.tree.bbox(task_id, column)
                if box:
                    return box
                if attempt == 0:
                    # Scrolled out of sight; bring it back and ask again
                    self.tree.see(task_id)
                    self.tree.update_idletasks()
            except tk.TclError:
                # A row that has gone, or a widget being torn down. Both
                # happen: this runs from a double-click and from a focus
                # change, and neither waits for the plan to hold still.
                return None
        return None

    def _editor_text(self):
        """
        What is in the open editor, and which row it belongs to.

        RETURNS:
        --------
        tuple
            The text and the task ID, or (None, None) when there is no
            editor open or the row has gone from under it.

        DEVELOPMENT NOTES:
        ------------------
        The editor is taken away here, before the caller stores anything.
        Storing redraws the list, which destroys the row the entry is
        sitting on - and an entry left over a row that no longer exists is a
        box floating over the wrong task.
        """
        editor = getattr(self, '_cell_editor', None)
        task_id = getattr(self, '_cell_editor_task', None)
        if editor is None or task_id is None:
            return None, None

        try:
            text = editor.get()
        except tk.TclError:
            text = None
        self._close_cell_editor()

        if text is None:
            return None, None

        if task_id in self._blank_set:
            # An untouched blank stays uncommitted - opening a cell and
            # clicking away changes nothing. Text in the box is the first
            # piece of information, which is what makes the row - and every
            # blank above it - part of the plan (issue #111).
            if not text.strip():
                return None, None
            task_id = self._materialize_blank(task_id)
            if task_id is None:
                return None, None
        elif self.project.get_task_by_id(task_id) is None:
            return None, None
        return text, task_id

    def edit_name_cell(self, task_id: str):
        """
        Type over a task's name in the grid.

        DEVELOPMENT NOTES:
        ------------------
        The box covers the whole of the tree column, the expander included.
        The alternative is working out where the text starts from the row's
        depth and the theme's indent, which is a number the theme is free to
        change - and a box that starts a few pixels off the text it is
        replacing looks broken in a way that covering the arrow does not.
        The arrow comes back the moment the edit ends.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None and task_id not in self._blank_set:
            return
        self._open_cell_editor(task_id, '#0',
                               (task.name or '') if task else '',
                               self._commit_name)

    def _commit_name(self):
        """
        Store what was typed over a task's name.

        DEVELOPMENT NOTES:
        ------------------
        An empty name is stored rather than reverted. A row need not be
        called anything - the create dialog makes blank ones too - so
        clearing a name in the grid clears it, which is what the empty box
        asked for. See issue #3. Nothing is stored when the name has not
        actually changed, so clicking away from an already-blank row does
        not put a rename on the undo history.
        """
        text, task_id = self._editor_text()
        if task_id is None:
            return

        name = text.strip()
        task = self.project.get_task_by_id(task_id)
        if task is not None and task.name == name:
            return

        self.set_task_name(task_id, name)

    def set_task_name(self, task_id: str, name: str):
        """
        Rename a task as one undoable step, and redraw.

        PARAMETERS:
        -----------
        task_id : str
            The task being renamed.
        name : str
            What to call it.

        DEVELOPMENT NOTES:
        ------------------
        Through the tracker, so a rename typed into the grid is in the undo
        history like one typed into the editor - and so the editor, which
        reads the task, shows what the grid stored.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None or task.name == name:
            return

        # A name is the empty row's first decision as much as a schedule
        # is: it becomes a day-long Task (issue #115). An empty name typed
        # back leaves the row waiting.
        fields = {'name': name}
        if name and getattr(task, 'is_placeholder', False):
            fields.update(self._placeholder_defaults(task))

        if self.project_tracker:
            self.project_tracker.update_task(task_id, **fields)
        else:
            for key, value in fields.items():
                setattr(task, key, value)

        logger.info("Renamed task %s to %r", task_id, name)
        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

    # ------------------------------------------------------------------
    # The Label column
    # ------------------------------------------------------------------

    def edit_label_cell(self, task_id: str):
        """
        Type over a task's label in the grid.

        Free text like the name box - see issue #52. Unlike the schedule
        cells it is open on every row: a label says something about the row
        rather than scheduling it, so a summary may carry one too.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None and task_id not in self._blank_set:
            return
        self._open_cell_editor(task_id, 'Label',
                               (task.label or '') if task else '',
                               self._commit_label)

    def _commit_label(self):
        """Store what was typed over a task's label."""
        text, task_id = self._editor_text()
        if task_id is None:
            return

        label = text.strip()
        task = self.project.get_task_by_id(task_id)
        if task is not None and task.label == label:
            return

        self.set_task_label(task_id, label)

    def set_task_label(self, task_id: str, label: str):
        """
        Set a task's label as one undoable step, and redraw.

        PARAMETERS:
        -----------
        task_id : str
            The task being labelled.
        label : str
            The free text it now carries; empty clears it.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None or task.label == label:
            return

        if self.project_tracker:
            self.project_tracker.update_task(task_id, label=label)
        else:
            task.label = label

        logger.info("Labelled task %s %r", task_id, label)
        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

    # ------------------------------------------------------------------
    # The Type column
    # ------------------------------------------------------------------

    def edit_type_cell(self, task_id: str):
        """
        Choose a task's type from a dropdown over the Type cell.

        DEVELOPMENT NOTES:
        ------------------
        A list rather than a typing box, because the answer is one of four
        and typing one is a chance to misspell it. Choosing stores it: there
        is nothing to confirm about picking from a list of the only valid
        answers, and a second gesture to commit a one-click choice is a
        gesture that gets forgotten.

        Changing a type used to mean opening the editor - and for a nested
        row, not even that: the editor's menu was greyed out for anything
        with a parent. This is the fast way, and it is undoable like every
        other edit.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None and task_id not in self._blank_set:
            return
        self._open_cell_chooser(
            task_id, 'Type', task.task_type if task else '',
            list(TASK_TYPES),
            lambda chosen: self.set_task_type(task_id, chosen))

    def set_task_type(self, task_id: str, task_type: str):
        """
        Retype a task as one undoable step, and redraw.

        PARAMETERS:
        -----------
        task_id : str
            The task being retyped. A blank tail row is accepted too -
            picking a type is information, which is what makes the row
            real (issue #111).
        task_type : str
            One of TASK_TYPES.

        DEVELOPMENT NOTES:
        ------------------
        Through the tracker, so it is one step in the undo history and the
        editor reads what the column stored.
        """
        if task_id in self._blank_set:
            # The chooser commits without going through _editor_text, so
            # the row is materialized here instead
            task_id = self._materialize_blank(task_id)
            if task_id is None:
                return
        task = self.project.get_task_by_id(task_id)
        if task is None or task_type not in TASK_TYPES:
            return
        if task.task_type == task_type:
            return

        # Choosing a type is also the empty row's first decision: the
        # picked type stands and the rest of the line fills in behind it -
        # a day long, running from the start it quietly carried (#115).
        fields = {'task_type': task_type}
        if getattr(task, 'is_placeholder', False):
            fields = {**self._placeholder_defaults(task),
                      'task_type': task_type}

        if self.project_tracker:
            self.project_tracker.update_task(task_id, **fields)
        else:
            for key, value in fields.items():
                setattr(task, key, value)

        logger.info("Task %s is now a %s", task_id, task_type)
        self.project.reschedule()
        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

    def _open_cell_chooser(self, task_id: str, column: str, current: str,
                           choices, commit):
        """
        Put a dropdown over one cell, and store what is picked from it.

        PARAMETERS:
        -----------
        task_id : str
            The row being edited.
        column : str
            Which cell to cover.
        current : str
            What the cell holds now, shown as the selection.
        choices : list
            Everything the cell may be set to.
        commit : callable
            Called with the chosen value.

        DEVELOPMENT NOTES:
        ------------------
        A read-only ttk.Combobox: a plain one is an entry with a list
        attached, and typing into a cell whose only valid answers are in the
        list is a way to store an invalid one.

        It opens its own list straight away. The double-click that got here
        has already been spent asking for the choice, and a dropdown that
        then has to be clicked a third time to show what it offers reads as
        not having opened.
        """
        if not self.tree.exists(task_id):
            return
        self._close_cell_editor()

        box = self._cell_box(task_id, column)
        if box is None:
            return

        x, y, width, height = box
        chooser = ttk.Combobox(self.tree, values=list(choices),
                               state='readonly')
        chooser.set(current)
        chooser.place(x=x, y=y, width=width, height=height)
        chooser.focus_set()

        self._cell_editor = chooser
        self._cell_editor_task = task_id

        def chosen(_event=None):
            """Store the pick and take the dropdown away."""
            value = chooser.get()
            self._close_cell_editor()
            commit(value)

        chooser.bind('<<ComboboxSelected>>', chosen)
        chooser.bind('<Return>', chosen)
        chooser.bind('<KP_Enter>', chosen)
        chooser.bind('<Escape>', lambda _event: self._close_cell_editor())
        # Close - keeping the original value - when focus leaves the chooser
        # for good. Not a plain commit-on-FocusOut: opening the list moves
        # focus into the list's own popup window, and committing there would
        # store the value and shut the dropdown the instant it opened. So the
        # handler ignores focus that is still inside the chooser or its list,
        # and only closes when it has genuinely gone elsewhere - a click on
        # another row or off the field - at which point the pick was never
        # made and the type is left as it was. See _chooser_focus_left.
        chooser.bind('<FocusOut>',
                     lambda _event: self._chooser_focus_left(chooser))
        self.after_idle(lambda: self._drop_the_list(chooser))

    def _chooser_focus_left(self, chooser):
        """
        Close the type chooser when focus has left it without a choice.

        DEVELOPMENT NOTES:
        ------------------
        Checked after the event settles, because at the moment FocusOut fires
        the focus may be in transit - to the dropdown list as it opens, or
        back to the chooser as a pick lands. The decision is made on where the
        focus actually came to rest: still on the chooser or inside its own
        popup list means leave it alone; anywhere else means the field was
        abandoned, so it is taken away and the original value stands.
        """
        def settle():
            if not chooser.winfo_exists():
                return
            try:
                focused = chooser.tk.call('focus', '-displayof', chooser)
                popdown = chooser.tk.call(
                    'ttk::combobox::PopdownWindow', chooser)
            except tk.TclError:
                return
            if not self._focus_within_chooser(
                    str(chooser), str(popdown), str(focused)):
                self._close_cell_editor()

        try:
            chooser.after_idle(settle)
        except tk.TclError:
            pass

    @staticmethod
    def _focus_within_chooser(chooser_path, popdown_path, focused_path):
        """
        Whether the focus at rest still belongs to the chooser or its list.

        PARAMETERS:
        -----------
        chooser_path : str
            The combobox's own widget path.
        popdown_path : str
            The path of the combobox's dropdown-list popup window.
        focused_path : str
            The widget path the focus has come to rest on, or '' for none.

        RETURNS:
        --------
        bool
            True while the focus is on the chooser itself or inside its
            popup list - the dropdown being open, or a pick landing back on
            the field. False when it has gone elsewhere, including to the
            tree the chooser sits over, whose path is a *prefix* of the
            chooser's rather than the other way round - so a click on another
            row reads as leaving, which is the whole point.
        """
        if not focused_path:
            return False
        if focused_path == chooser_path:
            return True
        if focused_path.startswith(chooser_path + '.'):
            return True
        if popdown_path and focused_path.startswith(popdown_path):
            return True
        return False

    def _drop_the_list(self, chooser):
        """Open a combobox's list, if it is still there to open."""
        try:
            if chooser.winfo_exists():
                chooser.event_generate('<Button-1>')
        except tk.TclError:
            pass

    def edit_dependencies_cell(self, task_id: str):
        """
        Type into the Dependencies cell of one row.

        DEVELOPMENT NOTES:
        ------------------
        The grammar the cell takes is gantt_app.core.dependencysyntax's; what is
        shown is what can be typed straight back in.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None and task_id not in self._blank_set:
            return
        current = format_links(task.dependencies,
                               self.project.display_ids()) if task else ''
        self._open_cell_editor(task_id, 'Dependencies', current,
                               self._commit_dependencies)

    def _close_cell_editor(self):
        """Take the entry away, if one is open."""
        editor = getattr(self, '_cell_editor', None)
        self._cell_editor = None
        self._cell_editor_task = None
        if editor is None:
            return
        try:
            editor.destroy()
        except tk.TclError:
            pass

    def _commit_dependencies(self):
        """
        Read the cell, store what it said, and say what it could not.

        DEVELOPMENT NOTES:
        ------------------
        The entry is taken away first. Storing the links redraws the list,
        which destroys the row the entry is sitting on - and an entry left
        over a row that no longer exists is a box floating over the wrong
        task.

        A cell that could not be read entirely is not stored at all. Storing
        the half of it that parsed would silently drop the rest, and the
        reader would have to compare what they typed against what came back
        to notice.
        """
        text, task_id = self._editor_text()
        if task_id is None:
            return

        links, errors = self.project.parse_dependencies(task_id, text)

        if errors:
            messagebox.showerror("Dependencies", "\n\n".join(errors))
            return

        self.set_dependencies(task_id, links)

    def set_dependencies(self, task_id: str, links):
        """
        Put a task's links where the cell said, as one undoable step.

        PARAMETERS:
        -----------
        task_id : str
            The task being linked.
        links : List[Dependency]
            What it should now wait for. An empty list clears the cell.

        DEVELOPMENT NOTES:
        ------------------
        Through the tracker, so typing a cell is one entry in the undo
        history like every other change to a task.

        The plan is rescheduled afterwards rather than the dates being left
        as they were: a link that has just been stated is one the dates are
        supposed to obey, and a column that accepted a link and moved
        nothing would look like it had not worked. Not forward-only, on
        purpose: the automatic pass only pushes later, which left a typed
        Start-Start or Start-Finish link silently unapplied whenever the
        date it asked for was earlier than where the task sat (issue #47).
        A deliberate edit is allowed to pull the task back - the same
        licence a date edit already has through the undo history.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None:
            return

        if list(task.dependencies) == list(links):
            return

        # A link is a decision too: the empty row it hangs on becomes the
        # day-long Task the rest of its cells were waiting for (issue #115)
        fields = {'dependencies': links}
        if links and getattr(task, 'is_placeholder', False):
            fields.update(self._placeholder_defaults(task))

        if self.project_tracker:
            self.project_tracker.update_task(task_id, **fields)
        else:
            for key, value in fields.items():
                setattr(task, key, value)

        self.project.apply_schedule(forward_only=False)
        logger.info("Set %d dependency(ies) on task %s", len(links), task_id)

        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

    # ------------------------------------------------------------------
    # The Duration, Start and End columns (issues #23 and #31)
    # ------------------------------------------------------------------

    def edit_schedule_cell(self, task_id: str, cell: str):
        """
        Type into a task's Duration, Start or End cell in the grid.

        DEVELOPMENT NOTES:
        ------------------
        All three are editable, and changing one settles the other two by the
        rules in Project.reconcile_schedule (issue #31): a new duration moves
        the end, a new end moves the start, and a new start is pinned with a
        Start No Earlier Than so auto-scheduling cannot drag it back.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None and task_id not in self._blank_set:
            return
        if task is None or getattr(task, 'is_placeholder', False):
            # An empty row's cells hold nothing to be corrected, so the box
            # opens empty too (issues #111, #115)
            current = ''
        elif cell == 'Duration':
            current = str(self.project.working_duration(task))
        elif cell == 'Start':
            current = task.start_date.strftime('%Y-%m-%d')
        else:  # End
            current = (task.end_date or task.start_date).strftime('%Y-%m-%d')
        self._open_cell_editor(task_id, cell, current,
                               lambda: self._commit_schedule_cell(cell))

    def _commit_schedule_cell(self, cell: str):
        """
        Read a schedule cell, reconcile the three fields, and store them.

        DEVELOPMENT NOTES:
        ------------------
        A cell that cannot be read as a date or a whole-day length is reported
        and nothing is stored, the same way the Dependencies cell refuses a
        line it cannot parse. The editor is taken away first (in _editor_text),
        because storing redraws the list out from under it.
        """
        text, task_id = self._editor_text()
        if task_id is None:
            return
        task = self.project.get_task_by_id(task_id)
        if task is None:
            return

        text = text.strip()
        if not text:
            # An empty box is the user saying "never mind the typing" - the
            # same silent no-op the Progress cell learned (issue #117)
            return
        start, end = task.start_date, task.end_date
        duration = self.project.working_duration(task)
        try:
            if cell == 'Duration':
                duration = int(text)
                if duration < 0:
                    raise ValueError
            elif cell == 'Start':
                start = datetime.strptime(text, '%Y-%m-%d')
            else:  # End
                end = datetime.strptime(text, '%Y-%m-%d')
        except ValueError:
            what = "a whole number of days" if cell == 'Duration' \
                else "a date as YYYY-MM-DD"
            messagebox.showerror(cell, f"Enter {what}.")
            return

        if getattr(task, 'is_placeholder', False) and cell == 'Start':
            # A start on an empty row is a day-long Task running from the
            # day typed (issue #115) - pinned with the same Start No
            # Earlier Than any typed start earns, rather than stretched
            # back to the end the row only pretended not to have.
            calendar = self.project.calendar_for(task)
            start = calendar.get_next_working_day(start)
            self.set_schedule(task_id, start,
                              calendar.add_working_days(start, 1), 1, start)
            return

        new_start, new_end, new_duration, snet = \
            self.project.reconcile_schedule(task, start, end, duration)
        self.set_schedule(task_id, new_start, new_end, new_duration, snet)

    def _placeholder_defaults(self, task) -> dict:
        """
        What an empty row grows into once any field is filled (issue #115).

        RETURNS:
        --------
        dict
            The fields a placeholder was waiting for: the Task type, a
            day long, running from the start the row quietly carried -
            taken to the next working day when the calendar says that
            day is not one.

        DEVELOPMENT NOTES:
        ------------------
        One set of answers for every way in - a name, a length, a date, a
        type, a link, a percentage - so the row cannot come out half
        Task and half placeholder depending on which cell was filled
        first. The caller's own field is laid over the top afterwards,
        so typing "3" into Duration still lands a three-day row.
        """
        start = task.start_date or self.project.start_date or datetime.now()
        calendar = self.project.calendar_for(task)
        start = calendar.get_next_working_day(start)
        return {
            'task_type': 'Task',
            'duration': 1,
            'start_date': start,
            'end_date': calendar.add_working_days(start, 1),
            'is_milestone': False,
        }

    def set_schedule(self, task_id: str, start, end, duration, snet_date):
        """
        Store a reconciled schedule as one undoable step, and redraw.

        DEVELOPMENT NOTES:
        ------------------
        Through the tracker, so a grid edit is one entry in the undo history
        like the editor's. A start edit carries its Start No Earlier Than with
        it (issue #31); the other two leave the constraint alone. The plan is
        rescheduled afterwards so the change settles into the links, exactly as
        the Dependencies cell does.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None:
            return

        fields = self._schedule_update_fields(
            task, start, end, duration, snet_date)
        if self._schedule_unchanged(task, start, end, duration,
                                    fields, snet_date):
            return

        if self.project_tracker:
            self.project_tracker.update_task(task_id, **fields)
        else:
            for key, value in fields.items():
                setattr(task, key, value)

        self.project.apply_schedule()
        logger.info("Set schedule on task %s: start=%s end=%s duration=%s%s",
                    task_id, start.date() if start else None,
                    end.date() if end else None, duration,
                    " (SNET)" if snet_date is not None else "")

        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

    def _schedule_update_fields(self, task, start, end, duration,
                                snet_date) -> dict:
        """The task fields one reconciled schedule writes."""
        fields = {'start_date': start, 'end_date': end, 'duration': duration,
                  'is_milestone': (duration == 0)}
        if snet_date is not None:
            fields['constraint_type'] = 'SNET'
            fields['constraint_date'] = snet_date

        if getattr(task, 'is_placeholder', False):
            # A filled schedule is the empty row's first decision: the row
            # is a Task from here on (issue #115). A length that settled
            # back to the hidden end - a one-day row reconciled to
            # end == start - is re-laid a working day out, so the stored
            # finish agrees with the length it was just given.
            fields['task_type'] = 'Task'
            if duration and int(duration) >= 1 and end is not None \
                    and end <= start:
                calendar = self.project.calendar_for(task)
                fields['end_date'] = calendar.add_working_days(
                    start, int(duration))
        return fields

    @staticmethod
    def _schedule_unchanged(task, start, end, duration, fields,
                            snet_date) -> bool:
        """Whether writing the reconciled schedule would change the task."""
        return (task.start_date == start and task.end_date == end
                and task.duration == duration
                and task.is_milestone == fields['is_milestone']
                and task.task_type == fields.get('task_type', task.task_type)
                and (snet_date is None
                     or (task.constraint_type == 'SNET'
                         and task.constraint_date == snet_date)))

    # ------------------------------------------------------------------
    # The Progress column (issue #61)
    # ------------------------------------------------------------------

    def edit_progress_cell(self, task_id: str):
        """
        Type into a task's Progress cell in the grid.

        DEVELOPMENT NOTES:
        ------------------
        Only a leaf row gets here - see _progress_cell_editable - so the
        number belongs to the task itself rather than being rolled up from
        its children.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None and task_id not in self._blank_set:
            return
        self._open_cell_editor(task_id, 'Progress',
                               str(task.progress) if task else '',
                               self._commit_progress)

    def _commit_progress(self):
        """
        Read the cell, store the percentage it said.

        DEVELOPMENT NOTES:
        ------------------
        Anything that is not a whole percentage is reported and nothing is
        stored, the same refusal the schedule and Dependencies cells make.
        A figure outside 0-100 is clamped to the nearest end, which is what
        the progress group's buttons do with theirs.
        """
        text, task_id = self._editor_text()
        if task_id is None:
            return
        task = self.project.get_task_by_id(task_id)
        if task is None:
            return

        # An empty box - or the "N/A" a derived cell shows - means "leave
        # it as it was", not a complaint. Clicking a preset button pulls
        # the focus away and commits what is in the box; an empty box is
        # the user saying "never mind the typing", and the preset still
        # applies after this returns (issue #117).
        cleaned = text.strip().rstrip('%').strip()
        if not cleaned or cleaned.upper() == 'N/A':
            return

        try:
            percent = int(cleaned)
        except ValueError:
            messagebox.showerror(
                "Progress", "Enter a percentage from 0 to 100.")
            return

        self.set_progress(task_id, max(0, min(100, percent)))

    def set_progress(self, task_id: str, percent: int):
        """
        Write one row's completion as one undoable step, and redraw.

        PARAMETERS:
        -----------
        task_id : str
            The task being marked.
        percent : int
            0 to 100.

        DEVELOPMENT NOTES:
        ------------------
        Through the tracker, so a grid edit is one entry in the undo history
        like the editor's. The plan is rescheduled afterwards rather than
        the parents being left stale: a leaf's progress is what their
        roll-up is made of, and the summary rows above it have to show the
        new figure now, not the next time anything reschedules.
        """
        task = self.project.get_task_by_id(task_id)
        percent = max(0, min(100, int(percent)))
        if task is None or task.progress == percent:
            return

        # Marking work done is a decision too: the empty row becomes the
        # day-long Task its cells were waiting for (issue #115)
        fields = {'progress': percent}
        if getattr(task, 'is_placeholder', False):
            fields.update(self._placeholder_defaults(task))

        if self.project_tracker:
            self.project_tracker.update_task(task_id, **fields)
        else:
            for key, value in fields.items():
                setattr(task, key, value)

        self.project.apply_schedule()
        logger.info("Set task %s to %d%%", task_id, percent)

        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

    def edit_task(self, task_id: str):
        """
        Open the edit window for a task.

        PARAMETERS:
        -----------
        task_id : str
            The task to edit.

        DEVELOPMENT NOTES:
        ------------------
        Shared by the double-click and the context menu's Edit entry. The
        dialog is opened inside a try/except so a failure while building it
        is reported rather than leaving an empty window on screen with
        nothing in the log.
        """
        task = self.project.get_task_by_id(task_id)
        if task is None:
            if task_id in self._blank_set:
                # A row with nothing on it yet has nothing for the form to
                # describe - double-clicking it starts the row the way the
                # insert shortcut does, with a typing box on the name
                # (issue #111)
                self.edit_name_cell(task_id)
            return
        if not self.on_task_edit:
            return

        logger.info("Editing task %s %r", task.id, task.name)
        try:
            self.on_task_edit(task)
        except Exception:
            logger.exception("Could not open the edit dialog for task %s", task.id)
            messagebox.showerror(
                "Edit Task Failed",
                "The task could not be opened for editing.\n\n"
                "See the Log window for details."
            )

    def delete_task(self, task_id: str):
        """Delete a single task; see :meth:`delete_tasks`."""
        self.delete_tasks([task_id])

    def delete_tasks(self, task_ids):
        """
        Delete one or more selected tasks, after confirming, as one step.

        PARAMETERS:
        -----------
        task_ids : str or list[str]
            The task(s) to delete. A single id is accepted for the callers
            that still delete one row.

        DEVELOPMENT NOTES:
        ------------------
        Issue #17: deleting a multi-row selection removed only the clicked
        row. Every row picked out now goes, and the whole delete is one entry
        in the undo history rather than one per row, so a single Undo brings
        them all back.

        The selection is reduced to its top-most rows: a task takes its
        sub-tasks with it, so a selection holding both a parent and its child
        must not try to delete the child a second time once the parent has
        taken it. The confirmation says how many rows go in all - the count
        of sub-tasks is the part a reader cannot see from the rows.
        """
        if isinstance(task_ids, str):
            task_ids = [task_ids]
        ids = [tid for tid in task_ids
               if self.project.get_task_by_id(tid) is not None]
        if not ids:
            return
        ids = list(self.project.topmost_of(ids))

        total = sum(1 + len(self.project.get_subtasks(tid)) for tid in ids)
        prompt = self._delete_confirmation_prompt(ids, total)

        if not messagebox.askyesno(
            "Delete Task", prompt, icon=messagebox.WARNING,
        ):
            logger.info("Delete of %s cancelled", ids)
            return

        logger.info("Deleting %d selected task(s): %s", len(ids), ids)

        def apply() -> bool:
            removed = False
            for tid in ids:
                # A parent deleted earlier may already have taken this row.
                if self.project.get_task_by_id(tid) is None:
                    continue
                if self.project.remove_task(tid):
                    removed = True
            return removed

        if self.project_tracker:
            self.project_tracker.run_as_command(apply, "Delete Tasks")
        else:
            apply()

        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

    def _delete_confirmation_prompt(self, ids, total: int) -> str:
        """The confirmation message for the rows about to be removed."""
        if len(ids) == 1:
            first = self.project.get_task_by_id(ids[0])
            if total == 1:
                return f"Delete '{first.name}'?\n\nThis can be undone."
            return (f"Delete '{first.name}' and its {total - 1} "
                    f"sub-task(s)?\n\nThis can be undone.")
        return (f"Delete {len(ids)} selected task(s)? "
                f"{total} row(s) in all, sub-tasks included."
                f"\n\nThis can be undone.")

    def add_to_timeline(self, task_ids):
        """
        Put every selected row on the Gantt timeline (issue #34).

        PARAMETERS:
        -----------
        task_ids : str or list[str]
            The rows whose Show-in-timeline flag to turn on.

        DEVELOPMENT NOTES:
        ------------------
        The companion to a new task starting off the timeline (issue #33):
        the right-click menu's Add to Timeline turns the flag on for the
        whole selection at once, as one undoable step, so a planner can pick
        out the rows they want drawn and add them together. Rows already on
        the timeline are left alone, and if none changed nothing is recorded.
        """
        if isinstance(task_ids, str):
            task_ids = [task_ids]
        ids = [tid for tid in task_ids
               if self.project.get_task_by_id(tid) is not None]
        if not ids:
            return

        def apply() -> bool:
            changed = False
            for tid in ids:
                task = self.project.get_task_by_id(tid)
                if task is not None and not task.show_in_timeline:
                    task.show_in_timeline = True
                    changed = True
            return changed

        if self.project_tracker:
            self.project_tracker.run_as_command(apply, "Add to Timeline")
        else:
            apply()

        logger.info("Added %d task(s) to the timeline: %s", len(ids), ids)
        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()
        self._say(f"Added {self._count(ids)} to the timeline.")

    def on_rows_changed(self, callback):
        """
        Be told when the rows on show change, or scroll.

        PARAMETERS:
        -----------
        callback : callable
            Called with no arguments. The Gantt chart beside the list uses
            this to draw the same rows the list is drawing - folding a
            branch away takes its bars with it - and to scroll with it.
        """
        self._row_watchers.append(callback)

    def _rows_scrolled(self, first, last):
        """
        Move the scrollbar, and tell anything following the rows.

        This is the tree's yscrollcommand, so it runs whenever what is on
        show changes - a scroll, a branch folded away, a row added.
        """
        self._vertical_scrollbar.set(first, last)
        gutter = getattr(self, 'id_tree', None)
        if gutter is not None:
            try:
                gutter.yview_moveto(first)
            except tk.TclError:
                pass
        self._tell_row_watchers()

    def _apply_gutter_style(self):
        """
        Colour the fixed "No" gutter grey, and re-colour it on a theme change.

        Grey, like a disabled field, to say it is a fixed key the reader does
        not type in; the selection colour is greyed too, so clicking it never
        looks like an edit.
        """
        theme.style_treeview(ID_GUTTER_TREEVIEW_STYLE,
                             row_height=self.GRID_ROW_HEIGHT)
        style = ttk.Style()
        grey = theme.now(theme.FIELD_BG_DISABLED)
        muted = theme.now(theme.MUTED_TEXT)
        style.configure(ID_GUTTER_TREEVIEW_STYLE, background=grey,
                        fieldbackground=grey, foreground=muted, indent=0)
        style.map(ID_GUTTER_TREEVIEW_STYLE,
                  background=[('selected', grey)],
                  foreground=[('selected', muted)])
        if getattr(self, 'id_tree', None) is not None:
            self.id_tree.configure(style=ID_GUTTER_TREEVIEW_STYLE)

    def _gutter_wheel(self, event):
        """Route a wheel roll over the gutter to the list it sits beside."""
        if getattr(event, 'num', 0) == 4:
            self.tree.yview_scroll(-1, 'units')
        elif getattr(event, 'num', 0) == 5:
            self.tree.yview_scroll(1, 'units')
        else:
            self.tree.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        return 'break'

    def _refresh_id_gutter(self):
        """
        Redraw the "No" gutter so it mirrors the list's visible rows.

        One flat, unindented row per row the list is showing, top to bottom,
        each carrying that row's position number. Rebuilt whenever the visible
        set changes - a repopulate, a branch folded away - and re-aligned to
        wherever the list is scrolled.
        """
        gutter = getattr(self, 'id_tree', None)
        if gutter is None or not gutter.winfo_exists():
            return
        try:
            gutter.delete(*gutter.get_children(''))
        except tk.TclError:
            return

        numbers = getattr(self, '_display_ids', None) \
            or self.project.display_ids()
        width = self.project.ID_WIDTH
        # One gutter row for every row the list is showing, the blank tail
        # included: the gutter sits row-for-row beside the list, so a
        # shorter answer would scroll out of step. Blanks get an empty
        # cell - they have no number (issue #111).
        for item_id in self._visible_row_items():
            number = numbers.get(item_id)
            label = '' if number is None else str(number).zfill(width)
            gutter.insert('', tk.END, text=label)

        try:
            gutter.yview_moveto(self.tree.yview()[0])
        except (tk.TclError, IndexError):
            pass

    def _tell_row_watchers(self, _event=None):
        """Let the chart know the rows have moved or changed."""
        for callback in self._row_watchers:
            try:
                callback()
            except Exception:
                logger.exception("A row watcher failed")

    def _log_fold(self, opened: bool):
        """Note a branch being opened or folded away in the list."""
        try:
            item = self.tree.focus()
            label = self.tree.item(item, 'text') if item else ''
        except tk.TclError:
            item, label = '', ''
        logger.debug("Task list: %s %s %r",
                     "expanded" if opened else "folded", item, label)

    def rows_scrolled_to(self) -> float:
        """
        How far down the rows the list has scrolled, from 0 to 1.

        The chart beside it scrolls to match, so the two panes show the same
        rows rather than only starting at the same one.
        """
        try:
            return float(self.tree.yview()[0])
        except (tk.TclError, ValueError, IndexError):
            return 0.0

    def scrolled_row(self) -> float:
        """
        The row sitting at the top of the grid, counting part-rows.

        The tree's scroll fraction is measured over every row it draws,
        blank tail included, so the fraction is turned back into a row
        against that same count. Read against visible task rows alone it
        comes back low - the empty tail the tree still scrolls over is not
        in it - and the shortfall grows the further down the plan the
        reader goes, which is the chart beside the list falling behind.
        """
        return self.rows_scrolled_to() * len(self._visible_row_items())

    def visible_rows(self) -> List[str]:
        """
        The task IDs the grid is showing, top to bottom.

        RETURNS:
        --------
        List[str]
            In the order they are drawn, with the contents of folded-away
            branches left out - what the reader can actually see.

        DEVELOPMENT NOTES:
        ------------------
        This is what the Gantt chart draws its rows from, so that a bar sits
        on the line of the task it belongs to. Asking the tree rather than
        the project is the point: the project knows nothing about which
        branches are folded away, and a chart drawn from it put bars beside
        rows that were not on screen.

        The blank tail rows are left out (issue #111): they carry no task,
        so they are not rows of the plan even though the reader can see
        them. _visible_row_items is the one that answers every drawn row,
        blanks included - the gutter numbers and the banding want those.
        """
        return [item_id for item_id in self._visible_row_items()
                if item_id not in self._blank_set]

    def _visible_row_items(self) -> List[str]:
        """
        Every row the grid is showing, top to bottom, blanks included.

        RETURNS:
        --------
        List[str]
            In the order they are drawn, with the contents of folded-away
            branches left out. Unlike visible_rows this is a row count,
            not a task count - the uncommitted tail rows count as drawn
            rows (issue #111).
        """
        rows: List[str] = []

        def walk(item: str):
            """Add a row, then its children when it is open."""
            for child in self.tree.get_children(item):
                rows.append(child)
                if self.tree.item(child, 'open'):
                    walk(child)

        try:
            walk('')
        except tk.TclError:
            return []
        return rows

    def _cut_task_ids(self) -> set:
        """
        The rows waiting to be pasted somewhere, so they can be greyed.

        Empty when there is no clipboard, which is how the task list is
        built in the tests and wherever it is used without one.
        """
        if self.clipboard_manager is None:
            return set()
        try:
            return set(self.clipboard_manager.cut_item_ids)
        except AttributeError:
            return set()

    def get_selected_task_ids(self) -> List[str]:
        """
        The tasks the user has picked out, in the order they are shown.

        RETURNS:
        --------
        List[str]
            Task IDs, empty when nothing is selected.

        DEVELOPMENT NOTES:
        ------------------
        The toolbar and the menu bar reach for this by name, behind a
        hasattr, to decide what Copy, Cut and Paste act on. Nothing answered
        to it, so the test was false every time and every one of those
        actions quietly did nothing at all.

        Rows carry their task's ID as their tree item ID, so the selection is
        the answer; a row for a task that has since gone is left out rather
        than handed on to be looked up and not found.
        """
        try:
            selection = self.tree.selection()
        except tk.TclError:
            return []
        return [task_id for task_id in selection
                if self.project.get_task_by_id(task_id) is not None]

    def focus_view(self):
        """
        Give the grid the keyboard, for when its view comes to the top.

        DEVELOPMENT NOTES:
        ------------------
        Called when the footer's tab bar switches to this view (issue
        #116): the arrow keys work the moment the view is showing instead
        of needing a row clicked first. A grid with no keyboard cursor
        gets the first row's, so the first Up or Down has somewhere to
        move from - the cursor is set without selecting anything, so the
        selection the user left behind stays as it was.
        """
        try:
            if not self.tree.focus():
                rows = self._rows_in_display_order()
                if rows:
                    self.tree.focus(rows[0])
            # focus_force, not focus_set: the press that switched the view
            # left the keyboard on the footer tab bar, and a plain set only
            # asks for the focus once the window is next active - which on
            # some window managers never arrives if the button still holds
            # it. The view on top owns the keyboard outright (issue #116).
            self.tree.focus_force()
        except tk.TclError:
            logger.debug("Could not focus the task grid")

    def copy_tasks(self, selected_ids: List[str]):
        """
        Copy selected tasks to clipboard.
        
        PARAMETERS:
        -----------
        selected_ids : List[str]
            List of task IDs to copy
        """
        if self.clipboard_manager:
            self.clipboard_manager.copy(selected_ids)
            self.update_task_list()
            self._say(f"Copied {self._count(selected_ids)}.")

    def cut_tasks(self, selected_ids: List[str]):
        """
        Cut selected tasks to clipboard.
        
        PARAMETERS:
        -----------
        selected_ids : List[str]
            List of task IDs to cut
        """
        if self.clipboard_manager:
            self.clipboard_manager.cut(selected_ids)
            self.update_task_list()
            self._say(f"Cut {self._count(selected_ids)}. "
                      f"Select where they go and paste.")

    def focused_task_id(self) -> Optional[str]:
        """
        The row the cursor is on, or None when the list has no cursor.

        RETURNS:
        --------
        Optional[str]
            The focused row's task ID, falling back to the first selected
            row, and None when nothing is selected at all.

        DEVELOPMENT NOTES:
        ------------------
        Focus and selection are not the same thing in a Treeview: clicking
        sets both, but extending a selection with shift moves the focus to
        the end of the range while the first row stays selected. A paste
        goes where the cursor is, so focus is asked first.
        """
        try:
            focused = self.tree.focus()
        except tk.TclError:
            return None

        if focused and self.project.get_task_by_id(focused) is not None:
            return focused

        selected = self.get_selected_task_ids()
        return selected[0] if selected else None

    def paste_tasks(self, focused_id=FROM_CURSOR, inside: bool = False):
        """
        Paste from the clipboard at the row the cursor is on.

        PARAMETERS:
        -----------
        focused_id : str, None or FROM_CURSOR
            The row to paste at. None is no row at all - the end of the
            plan, which is what the right-click menu passes when it was
            opened over the empty space below the last row. FROM_CURSOR, the
            default, asks the list which row has the cursor, which is what
            the toolbar and the keyboard do.
        inside : bool
            True for "Paste as Sub-Task", which puts the rows underneath the
            focused row. False - every other route - puts them beside it, in
            its place, pushing it down.

        DEVELOPMENT NOTES:
        ------------------
        Every route into a paste ends up here: the keyboard, the toolbar,
        the menu bar and the right-click menu. They differ only in which row
        they name, and none of them decides any more where the rows land -
        see ClipboardService.resolve_target.

        The whole paste is one entry in the undo history. It has to be: it
        adds rows, positions them, rewrites their links and renumbers the
        plan, and a user who presses undo means all of that. Before this it
        was recorded as nothing at all, and undo reached past the paste to
        whatever the user had done before it - deleting a row they had made
        earlier and leaving the pasted one in place.
        """
        if not self.clipboard_manager:
            return

        if focused_id is FROM_CURSOR:
            focused_id = self.focused_task_id()
            if focused_id is None:
                # Nothing selected and no row pointed at: which row was
                # meant is not something to guess at
                self._say("Select the row to paste at first.")
                return

        pasted = []

        def apply() -> bool:
            """The paste itself, run inside the undo command."""
            pasted.extend(
                self.clipboard_manager.paste_at(focused_id, inside))
            return bool(pasted)

        if self.project_tracker:
            self.project_tracker.run_as_command(apply, "Paste Tasks")
        else:
            apply()

        if not pasted:
            self._say(self._why_not_pasted(focused_id, inside))
            return

        self._say(f"Pasted {self._count(pasted)}.")

        self.update_task_list()

        # What has just arrived is what the user is about to move, rename or
        # drag somewhere else, so it is what is left selected
        if pasted:
            try:
                self.tree.selection_set(*pasted)
                self.tree.focus(pasted[0])
                self.tree.see(pasted[0])
            except tk.TclError:
                logger.debug("Pasted rows %s are not on show to select",
                             pasted)

        if self.on_project_changed:
            self.on_project_changed()

    def can_copy_or_cut(self, selected_ids: List[str]) -> bool:
        """
        Whether Copy and Cut should be offered for these rows.

        PARAMETERS:
        -----------
        selected_ids : List[str]
            The rows the menu was opened over.

        RETURNS:
        --------
        bool
            True when there is something to put on the clipboard.

        DEVELOPMENT NOTES:
        ------------------
        The only one of these left. The same question was answered in three
        places - here, on ClipboardService and on ClipboardManager - and the
        two on the clipboard side were reachable from nothing but their own
        tests. Neither of them consulted the clipboard to answer it either,
        because the clipboard is not what decides: copying needs a
        selection, and the selection is this list's to report.
        """
        return len(selected_ids) > 0

    @staticmethod
    def _count(rows) -> str:
        """How many rows, said in a way that reads in a sentence."""
        total = len(rows)
        return f"{total} row" if total == 1 else f"{total} rows"

    def _say(self, message: str) -> None:
        """
        Put a line of text where the reader will see it.

        DEVELOPMENT NOTES:
        ------------------
        After the pending events rather than straight away. Selecting rows
        makes Tk queue a <<TreeviewSelect>>, and the window answers that one
        by writing what the selected task is into the same status bar - so a
        message written first was overwritten a moment later by the very
        selection the action had just made. Everything that reports on an
        action here ends by selecting its rows, so all of them were losing
        the message they had just written.
        """
        if not message:
            return
        logger.info("%s", message)
        if not self.on_status:
            return

        # Only the last one matters: they are written to the same one line,
        # so an earlier one would be overwritten before it could be read
        self._cancel_pending_say()

        try:
            self._pending_say = self.after_idle(self._now_say, message)
        except tk.TclError:
            # No event loop to wait for - say it now
            self.on_status(message)

    def _now_say(self, message: str) -> None:
        """Write the message, once the queued events have been through."""
        self._pending_say = None
        self.on_status(message)

    def _cancel_pending_say(self) -> None:
        """
        Call off a message that has not been written yet.

        DEVELOPMENT NOTES:
        ------------------
        Tk deletes a widget's callback commands when the widget is
        destroyed, but leaves anything already on the after queue pointing
        at them. Closing the window with a message still waiting therefore
        printed

            invalid command name "4386744064_now_say"
                while executing
            "4386744064_now_say" ("after" script)

        to the terminal on the way out - harmless, since Tk reports it and
        carries on, but it is an error message for something nobody did
        wrong, and it lands in whatever log the user is watching.
        """
        pending, self._pending_say = self._pending_say, None
        if pending is None:
            return
        try:
            self.after_cancel(pending)
        except (tk.TclError, ValueError):
            pass

    #: Every data column the grid can show, in factory order. The name is
    #: not in it - it lives in the tree column (#0), which the expander
    #: needs, so it is never a candidate for hiding or moving. Defined on
    #: the model: the layout is part of the file, so the factory order is.
    DATA_COLUMNS = GRID_DATA_COLUMNS

    #: The column pinned to the front while it is on show - the alert
    #: flag. It is hideable but not movable, and it can never be a drop
    #: edge either: nothing may stand before it.
    PINNED_COLUMN = GRID_PINNED_COLUMN

    #: The columns that only mean anything while a baseline is being
    #: compared; they leave with it whatever the visibility setting says.
    BASELINE_COLUMNS = (
        BASELINE_START_COLUMN, START_VARIANCE_COLUMN, BASELINE_FINISH_COLUMN,
        FINISH_VARIANCE_COLUMN, BASELINE_DURATION_COLUMN, DURATION_VARIANCE_COLUMN,
        BASELINE_WORK_COLUMN, WORK_VARIANCE_COLUMN, BASELINE_COST_COLUMN,
        COST_VARIANCE_COLUMN,
    )

    def _apply_column_visibility(self):
        """
        Show the columns that are both eligible and not hidden.

        Baseline columns exist only while a baseline is being compared;
        on top of that, whatever the plan's hidden_grid_columns names
        stays out of view. The settings tab edits the latter and calls
        apply_column_visibility to repaint.
        """
        if not self.tree.winfo_exists():
            return
        hidden = set(getattr(self.project, 'hidden_grid_columns', ()) or ())
        self.tree['displaycolumns'] = tuple(
            column for column in self.column_order()
            if column not in hidden
            and (self._baseline_slot is not None
                 or column not in self.BASELINE_COLUMNS))

    def column_order(self):
        """
        The data columns in the order the plan lays them out.

        The saved order is trusted only as far as it names real columns;
        anything missing joins at the end, so a plan saved by an older or
        newer build still shows every column it knows.

        While a baseline is compared its columns trail the viewable ones
        rather than standing where the stored order keeps them: ten
        columns materialising in the middle of an arrangement splits it
        in two and pushes whatever stood right of them off the screen.
        As a block at the end the grid gains an appendix instead, and the
        compare going off puts back exactly the layout that was there.
        """
        saved = getattr(self.project, 'grid_column_order', ()) or ()
        order = [c for c in saved if c in self.DATA_COLUMNS]
        order += [c for c in self.DATA_COLUMNS if c not in order]
        hidden = getattr(self.project, 'hidden_grid_columns', ()) or ()
        ordered = order_grid_columns(order, hidden)
        if self._baseline_slot is not None:
            hidden_set = set(hidden)
            baseline = [c for c in ordered
                        if c in self.BASELINE_COLUMNS
                        and c not in hidden_set]
            ordered = (
                [c for c in ordered
                 if c not in hidden_set and c not in self.BASELINE_COLUMNS]
                + baseline
                + [c for c in ordered if c in hidden_set])
        return ordered

    def move_column(self, name, target, after=False):
        """
        Put a column before (or after) another and remember the layout.

        What a heading drag does on release. The order lives on the plan,
        so it is written back whole - hidden columns keep their places in
        it even though they are not in view to be dropped on.
        """
        if (name == target or name == self.PINNED_COLUMN
                or name not in self.DATA_COLUMNS):
            return
        order = [c for c in self.column_order() if c != name]
        try:
            index = order.index(target) + (1 if after else 0)
        except ValueError:
            index = len(order)
        order.insert(index, name)
        hidden = getattr(self.project, 'hidden_grid_columns', ()) or ()
        self.project.grid_column_order = order_grid_columns(order, hidden)
        self._apply_column_visibility()
        self._plan_changed()
        logger.info("Moved column %r %s %r", name,
                    'after' if after else 'before', target)

    def reset_column_order(self):
        """Put the columns back in factory order and repaint the grid."""
        hidden = getattr(self.project, 'hidden_grid_columns', ()) or ()
        self.project.grid_column_order = order_grid_columns(
            list(self.DATA_COLUMNS), hidden)
        self._apply_column_visibility()
        self._plan_changed()
        logger.info("Reset task-grid column order")

    def _plan_changed(self):
        """Tell the window the layout changed, so the file is not lost."""
        mark_dirty = getattr(self.winfo_toplevel(), 'mark_dirty', None)
        if mark_dirty is not None:
            mark_dirty()

    def apply_column_visibility(self):
        """Re-read the plan's hidden columns and repaint the grid."""
        self._apply_column_visibility()
        self.update_task_list()

    def set_active_baseline(self, baseline_manager=None, slot_number=None):
        """Store the active baseline for the task list and refresh."""
        self._baseline_manager = baseline_manager
        self._baseline_slot = slot_number
        logger.info("Task list active baseline set to slot %s", slot_number)
        self._apply_column_visibility()
        self.update_task_list()

    def _resource_label(self, task) -> str:
        """
        The resources assigned to a task, comma-joined by name.

        A missing assignment or a resource that no longer exists falls
        back to its id so the cell still says what the row is tied to.
        """
        assignments = getattr(task, 'resource_assignments', None) or []
        if not assignments:
            return ''
        repo = self.project.resource_repository
        labels = []
        for a in assignments:
            resource_id = getattr(a, 'resource_id', None)
            if resource_id is None and isinstance(a, dict):
                resource_id = a.get('resource_id')
            if not resource_id:
                continue
            resource = (
                repo.resources.get(resource_id)
                or repo.teams.get(resource_id)
                or repo.costs.get(resource_id)
            )
            labels.append(getattr(resource, 'name', '') or str(resource_id))
        return ', '.join(labels)

    def _task_calendar_label(self, task) -> str:
        """
        The calendar the row is scheduled against, by name.

        A task that names nothing - or names a calendar that has since been
        removed - follows the plan's own, which is what resolve() answers;
        the column says so the way the task editor's dropdown does.
        """
        named = self.project.calendars.get(getattr(task, 'calendar_id', None))
        return named.name if named is not None else PROJECT_DEFAULT_LABEL

    def _task_variance_strings(self, task) -> tuple:
        """Return the baseline variance values for a task row."""
        if not getattr(self, '_task_variances', None):
            return ("",) * 10
        variance = self._task_variances.get(task.id)
        if variance is None:
            return ("",) * 10
        def fmt_date(value):
            return value.strftime("%Y-%m-%d") if value else ""
        start = variance.start_variance_days
        start_str = f"{start:+d}d" if start is not None else ""
        finish = variance.finish_variance_days
        finish_str = f"{finish:+d}d" if finish is not None else ""
        duration = variance.duration_variance_days
        duration_str = f"{duration:+d}d" if duration is not None else ""
        work = variance.work_variance_hours
        work_str = f"{work:+.1f}h" if work is not None else ""
        cost = variance.cost_variance
        cost_str = f"{cost:+.2f}" if cost is not None else ""
        return (
            fmt_date(variance.baseline_start),
            start_str,
            fmt_date(variance.baseline_finish),
            finish_str,
            f"{variance.baseline_duration}d" if variance.baseline_duration is not None else "",
            duration_str,
            f"{variance.baseline_work:.1f}h" if variance.baseline_work is not None else "",
            work_str,
            f"{variance.baseline_cost:.2f}" if variance.baseline_cost is not None else "",
            cost_str,
        )

    def destroy(self):
        """Take anything still waiting off the queue before going away."""
        self._cancel_pending_say()
        self._cancel_rename()
        super().destroy()

    def _why_not_pasted(self, focused_id: Optional[str],
                        inside: bool) -> str:
        """
        Why a paste did nothing, in a line the reader can act on.

        PARAMETERS:
        -----------
        focused_id : Optional[str]
            The row the paste was aimed at.
        inside : bool
            True for "Paste as Sub-Task".

        RETURNS:
        --------
        str
            What to tell the reader.

        DEVELOPMENT NOTES:
        ------------------
        Every one of these used to be silence. The clipboard logged its
        reason and returned an empty list, the shortcut did nothing visible,
        and the reader was left to work out whether they had copied
        anything, aimed at the wrong row, or found a bug.
        """
        if not self.clipboard_manager or self.clipboard_manager.is_empty():
            return "Nothing to paste: copy or cut some rows first."

        if focused_id is None:
            return "Those rows cannot go at the end of the plan."

        target = self.project.get_task_by_id(focused_id)
        if target is None:
            return "Select the row to paste at first."

        if inside:
            return (f"Those rows cannot go inside '{target.name}'.")

        return (f"Those rows cannot go beside '{target.name}'.")

    def can_paste(self, focused_id=FROM_CURSOR, inside: bool = False) -> bool:
        """
        Whether a paste would be accepted where it is aimed.

        PARAMETERS:
        -----------
        focused_id : str, None or FROM_CURSOR
            The row to paste at, as paste_tasks takes it: None is the end of
            the plan, FROM_CURSOR is wherever the cursor is.
        inside : bool
            True for "Paste as Sub-Task".

        RETURNS:
        --------
        bool
            True when the menu entry should be live.
        """
        if not self.clipboard_manager:
            return False
        if focused_id is FROM_CURSOR:
            focused_id = self.focused_task_id()
            if focused_id is None:
                return False
        return self.clipboard_manager.can_paste_at(focused_id, inside)


    def on_select(self, event):
        """
        Handle task selection.

        DEVELOPMENT NOTES:
        ------------------
        The row's iid is the task ID. This used to read it out of the item's
        'text' instead, which only worked while column #0 was hidden and
        being used to stash the ID.
        """
        item = self.tree.selection()[0] if self.tree.selection() else None
        if item:
            task = self.project.get_task_by_id(item)
            if task and self.on_task_select:
                self.on_task_select(task)
    
    def _bind_hierarchy_hotkeys(self):
        """Bind native hierarchy shortcuts for the current platform."""
        bindings = {
            '<Tab>': self._hotkey_indent,
            '<Shift-Tab>': self._hotkey_outdent,
            '<ISO_Left_Tab>': self._hotkey_outdent,
        }
        if sys.platform == 'darwin':
            bindings.update({
                '<Command-bracketright>': self._hotkey_indent,
                '<Command-bracketleft>': self._hotkey_outdent,
                '<Option-Shift-Right>': self._hotkey_indent,
                '<Option-Shift-Left>': self._hotkey_outdent,
            })
        else:
            bindings.update({
                '<Control-bracketright>': self._hotkey_indent,
                '<Control-bracketleft>': self._hotkey_outdent,
                '<Alt-Shift-Right>': self._hotkey_indent,
                '<Alt-Shift-Left>': self._hotkey_outdent,
            })

        bound = []
        for sequence, callback in bindings.items():
            try:
                self.tree.bind(sequence, callback)
                bound.append(sequence)
            except tk.TclError:
                logger.debug("Hierarchy shortcut %s is unsupported by this Tk",
                             sequence)
        self._hierarchy_bindings = tuple(bindings)
        self._active_hierarchy_bindings = tuple(bound)
        logger.info("Configured %d hierarchy shortcut(s) for %s; %d active",
                    len(bindings), sys.platform, len(bound))

    def _bind_scroll_keys(self):
        """Left and Right scroll horizontally instead of folding rows."""
        self.tree.bind('<Left>',
                       lambda _event: self._scroll_horizontal(-1))
        self.tree.bind('<Right>',
                       lambda _event: self._scroll_horizontal(1))

    def _scroll_horizontal(self, direction):
        self.tree.xview_scroll(direction, 'units')
        return "break"

    def _hotkey_indent(self, _event=None):
        """Indent the selected rows from a keyboard shortcut."""
        selected = list(self.tree.selection())
        logger.info("Indent shortcut invoked for %d row(s)", len(selected))
        if selected:
            self.indent_task(selected)
        return 'break'

    def _hotkey_outdent(self, _event=None):
        """Outdent the selected rows from a keyboard shortcut."""
        selected = list(self.tree.selection())
        logger.info("Outdent shortcut invoked for %d row(s)", len(selected))
        if selected:
            self.outdent_task(selected)
        return 'break'

    def _on_shift_up(self, _event=None):
        """Extend the selection one row up from the anchor."""
        self._extend_selection(-1)
        return 'break'

    def _on_shift_down(self, _event=None):
        """Extend the selection one row down from the anchor."""
        self._extend_selection(1)
        return 'break'

    def _extend_selection(self, direction: int) -> None:
        """Select every visible row from the anchor to the new focus."""
        items = self._rows_in_display_order()
        if not items:
            return

        focus = self.tree.focus()
        if focus not in items:
            focus = None

        anchor = self._selection_anchor
        if anchor not in items:
            selection = self.tree.selection()
            anchor = focus or (selection[0] if selection else items[0])
            self._selection_anchor = anchor

        try:
            anchor_index = items.index(anchor)
        except ValueError:
            anchor_index = 0

        try:
            focus_index = items.index(focus) if focus else anchor_index
        except ValueError:
            focus_index = anchor_index

        new_index = max(0, min(len(items) - 1, focus_index + direction))
        new_item = items[new_index]

        start, end = sorted((anchor_index, new_index))
        # Blank tail rows are walked but not selected - a range only ever
        # holds rows the commands can act on (issue #111)
        selected = [item for item in items[start:end + 1]
                    if item not in self._blank_set]
        if selected:
            self.tree.selection_set(*selected)
        self.tree.focus(new_item)
        self.tree.see(new_item)

    def on_press(self, event):
        """
        Begin a possible drag.

        DEVELOPMENT NOTES:
        ------------------
        Only the row is recorded here. Whether this becomes a drag is decided
        in on_drag once the pointer has actually travelled, so an ordinary
        click to select, and the double-click that opens the edit dialog, are
        not mistaken for very small drags.
        """
        # A press on a column title is a possible column move, never the
        # start of a row gesture. 'separator' is the resize grip between
        # titles, '#0' is the name - it cannot move - and neither can the
        # Alert column pinned beside it.
        self._pressed_heading = None
        if self.tree.identify_region(event.x, event.y) == 'heading':
            name = self._column_name(event.x)
            if name and name != '#0' and name != self.PINNED_COLUMN:
                self._pressed_heading = name
                self._drag_origin = (event.x, event.y)
            self._cancel_rename()
            self._pressed_selected = False
            return

        item = self.tree.identify_row(event.y)
        if not item:
            # Empty space below the last row
            self._cancel_rename()
            self._pressed_selected = False
            return

        # Asked before the click changes it: a press on a row that was
        # already the one selected is the second of a slow pair, which is
        # what renames. Asked after, every first click would look like one.
        try:
            self._pressed_selected = self.tree.selection() == (item,)
        except tk.TclError:
            self._pressed_selected = False

        self._cancel_rename()
        self.dragged_task_id = item
        self.drag_item = item
        self._drag_origin = (event.x, event.y)
        self._dragging = False

        # A plain left click sets the anchor for a later Shift+Up/Down range
        # selection. Shift- and Control-clicks leave the anchor where it was
        # so the standard range/multi-selection gestures behave as expected.
        state = getattr(event, 'state', 0)
        if not (state & (0x1 | 0x4)):
            self._selection_anchor = item

    def on_drag(self, event):
        """
        Track a drag in progress and mark the row it would drop onto.

        DEVELOPMENT NOTES:
        ------------------
        This was a no-op whose comment said tkinterdnd2 was needed for real
        drag-and-drop. It is not: tkinterdnd2 exists to exchange drops with
        other applications, while moving a row inside a single Treeview only
        needs the pointer position. The tkinterdnd2 path was unreachable in
        any case - the guard deciding whether the library was usable tested
        for TkinterDnD.Treeview and TkinterDnD.Scrollbar, neither of which
        that library defines - so between the two nothing responded to a drag
        at all.

        Rows that are not valid drops are deliberately left unmarked, so the
        line only appears where releasing would actually do something.
        """
        if self._pressed_heading is not None:
            self._drag_heading(event)
            return

        if self.dragged_task_id is None or self._drag_origin is None:
            return

        if not self._dragging:
            if abs(event.y - self._drag_origin[1]) < self.DRAG_THRESHOLD_PX:
                return
            self._dragging = True
            try:
                self.tree.configure(cursor=self.DRAG_CURSOR)
            except tk.TclError:
                pass

        self._mark_drop_target(self.tree.identify_row(event.y), event.y)

    def _mark_drop_target(self, item, pointer_y=None):
        """
        Show where the dragged row would land.

        PARAMETERS:
        -----------
        item : str
            The row under the pointer, or '' for none.
        pointer_y : int, optional
            Pointer position, used to decide which edge of the row the line
            sits on.

        DEVELOPMENT NOTES:
        ------------------
        A drop lands *at* the target's position, so the line is drawn on the
        edge the row will be inserted against: above the target when the
        pointer is in its top half, below it otherwise. Shading the whole row
        instead, as this first did, said which row was involved but not where
        the dragged one would end up.
        """
        self._clear_parent_drop_target()
        self._drop_as_parent = False

        if item and pointer_y is not None and self._is_valid_parent_drop(item):
            box = self.tree.bbox(item)
            if box:
                _x, y, _width, height = box
                self._drop_as_parent = y + height / 3 <= pointer_y <= y + 2 * height / 3

        valid = (self._is_valid_parent_drop(item) if self._drop_as_parent
                 else self._is_valid_drop(item))
        if item and not valid:
            item = None

        self._drop_target = item or None

        if self._drop_target is None:
            self._hide_drop_line()
            return

        if self._drop_as_parent:
            self._hide_drop_line()
            self._show_parent_drop_target(self._drop_target)
            self._say("Drop Target: Parent")
        else:
            self._show_drop_line(self._drop_target, pointer_y)

    def _drop_line(self):
        """The line widget, created on first use."""
        if self._drop_line_widget is None:
            self._drop_line_widget = tk.Frame(
                self.tree, height=self.DROP_LINE_THICKNESS,
                background=self.DROP_LINE_COLOR,
                borderwidth=0, highlightthickness=0,
            )
        return self._drop_line_widget

    def _show_drop_line(self, item, pointer_y=None):
        """
        Put the indicator on the edge of a row the drop would insert against.

        DEVELOPMENT NOTES:
        ------------------
        place() rather than a canvas overlay: a Treeview will host a placed
        child directly, which keeps the line inside the scrolling viewport
        without a second widget to keep in step.
        """
        try:
            box = self.tree.bbox(item)
        except tk.TclError:
            box = None

        if not box:
            # The row is scrolled out of view
            self._hide_drop_line()
            return

        x, y, width, height = box
        above = pointer_y is None or pointer_y < y + height / 2
        edge = y if above else y + height
        self._drop_above = above

        line = self._drop_line()
        line.place(x=x, y=max(0, edge - self.DROP_LINE_THICKNESS // 2),
                   width=width, height=self.DROP_LINE_THICKNESS)
        line.lift()

    def _hide_drop_line(self):
        """Take the indicator off screen."""
        if self._drop_line_widget is not None:
            self._drop_line_widget.place_forget()

    def _show_parent_drop_target(self, item):
        """Highlight a row as the parent that will receive the dragged branch."""
        try:
            tags = tuple(self.tree.item(item, 'tags'))
            self._drop_parent_item = item
            self._drop_parent_tags = tags
            self.tree.tag_configure('drop_parent', background=self.DROP_LINE_COLOR)
            self.tree.item(item, tags=tags + ('drop_parent',))
            logger.debug("Highlighted task %r as parent drop target", item)
        except tk.TclError:
            self._drop_parent_item = None
            self._drop_parent_tags = ()

    def _clear_parent_drop_target(self):
        """Restore the normal appearance of a parent drop target."""
        if self._drop_parent_item is not None:
            logger.debug("Clearing parent drop target %r", self._drop_parent_item)
            try:
                self.tree.item(self._drop_parent_item,
                               tags=self._drop_parent_tags)
            except tk.TclError:
                pass
        self._drop_parent_item = None
        self._drop_parent_tags = ()

    def _is_valid_parent_drop(self, item):
        """Whether the dragged branch may be re-parented under this row."""
        if not item or item == self.dragged_task_id:
            logger.debug("Rejected parent drop target %r for %r",
                         item, self.dragged_task_id)
            return False
        valid = self.project.can_reparent_task(self.dragged_task_id, item)
        logger.debug("Parent drop target %r for %r is valid=%s",
                     item, self.dragged_task_id, valid)
        return valid

    def _is_valid_drop(self, item):
        """
        Whether the dragged task can be dropped onto this row.

        DEVELOPMENT NOTES:
        ------------------
        A move stays inside one set of siblings, so a sub-task cannot be
        dropped onto a root task and quietly change parent. Refusing here,
        where the highlight is decided, means an invalid drop looks inert
        while the pointer is still over it.
        """
        if not item or item == self.dragged_task_id:
            return False
        source = self.project.get_task_by_id(self.dragged_task_id)
        target = self.project.get_task_by_id(item)
        if source is None or target is None:
            logger.debug("Rejected line drop with missing source or target")
            return False
        valid = not self.project.is_descendant(item, self.dragged_task_id)
        logger.debug("Line drop target %r for %r is valid=%s",
                     item, self.dragged_task_id, valid)
        return valid

    def _end_drag(self):
        """Clear every trace of a drag, whether it completed or not."""
        self._hide_drop_line()
        self._clear_parent_drop_target()
        self._drop_target = None
        self._drop_above = True
        self._drop_as_parent = False
        self.dragged_task_id = None
        self.drag_item = None
        self._drag_origin = None
        self._dragging = False
        try:
            self.tree.configure(cursor='')
        except tk.TclError:
            pass

    def on_release(self, event):
        """
        Finish a drag by moving the dragged task to the drop position.

        DEVELOPMENT NOTES:
        ------------------
        A release that never became a drag is where a rename starts, if the
        row it landed on was already the one selected - the second of two
        clicks with a pause between them, which is how a file manager is
        renamed and now how a task is. It waits RENAME_DELAY_MS first, so a
        second click arriving quickly cancels it and opens the editor window
        instead; see on_double_click.
        """
        if self._pressed_heading is not None:
            self._release_heading(event)
            return

        if self.dragged_task_id is None:
            return

        if not self._dragging:
            item = self.dragged_task_id
            rename = (self._pressed_selected
                      and self._column_name(event.x) == '#0'
                      and self._cell_editor is None)
            self._end_drag()
            if rename:
                self._rename_row = item
                try:
                    self._rename_pending = self.after(
                        self.RENAME_DELAY_MS, self._rename_if_still_wanted,
                        item)
                except tk.TclError:
                    self._rename_pending = None
            return

        source_id = self.dragged_task_id
        target_id = self._drop_target
        drop_as_parent = self._drop_as_parent
        drop_above = self._drop_above
        self._end_drag()

        if target_id and drop_as_parent:
            self.reparent_task(source_id, target_id)
        elif target_id:
            self.move_task_to_line(source_id, target_id, drop_above)

    def _drag_heading(self, event):
        """
        Follow a column-title drag with a line where the drop would land.

        DEVELOPMENT NOTES:
        ------------------
        The same threshold rule as a row drag: until the pointer has
        travelled, the press is just a click on the title. Past it, the
        vertical line marks the edge the column will move to - the heading
        row's own indicator, drawn with the same place() trick as the
        row-drop line so it rides inside the scrolling viewport.
        """
        if not self._dragging_heading:
            if abs(event.x - self._drag_origin[0]) < self.DRAG_THRESHOLD_PX:
                return
            self._dragging_heading = True
            try:
                self.tree.configure(cursor=self.DRAG_CURSOR)
            except tk.TclError:
                pass

        self._scroll_for_heading_drag(event.x)
        self._heading_drop = self._heading_drop_at(event.x)
        self._show_heading_drop_line()

    def _scroll_for_heading_drag(self, x):
        """Keep the grid chasing a drag pressed against either edge."""
        width = self.tree.winfo_width()
        if x < 24:
            self.tree.xview_scroll(-1, 'units')
        elif x > width - 24:
            self.tree.xview_scroll(1, 'units')

    def _heading_edges(self):
        """
        (name, x0, x1) for each displayed column, in widget coordinates.

        Asked of a visible row's cells when there is one - bbox answers
        already scrolled, which the summed column widths would have to be
        corrected by xview to match. With no rows at all there is nothing
        scrolled yet, so the widths answer on their own.
        """
        # Edges are computed over every shown column - the pinned one
        # included, or everything after it would be off by its width - and
        # it is filtered out of the answer: nothing may stand before it,
        # so a pointer over it lands on the edge of what follows.
        shown = self._shown_columns()
        if not shown:
            return []
        row = self.tree.identify_row(30) or next(
            iter(self.tree.get_children('')), None)
        if row:
            edges = []
            for name in shown:
                box = self.tree.bbox(row, name)
                if box:
                    edges.append((name, box[0], box[0] + box[2]))
            if len(edges) == len(shown):
                return [e for e in edges if e[0] != self.PINNED_COLUMN]

        try:
            offset = self.tree.xview()[0]
        except tk.TclError:
            offset = 0.0
        widths = [int(self.tree.column('#0')['width'])] + [
            int(self.tree.column(c)['width']) for c in shown]
        x = widths[0] - offset * sum(widths)
        edges = []
        for name, width in zip(shown, widths[1:]):
            edges.append((name, x, x + width))
            x += width
        return [e for e in edges if e[0] != self.PINNED_COLUMN]

    def _heading_drop_at(self, x):
        """
        The edge under the pointer, as (column name, after).

        Over a heading's right half the drop lands after it, over the
        left half before it; past the last heading it lands at the end.
        The tree column is not a target - nothing may stand before the
        name, which carries the outline's expander.
        """
        edges = self._heading_edges()
        for name, x0, x1 in edges:
            if x <= x1:
                return (name, x > (x0 + x1) / 2)
        return (edges[-1][0], True) if edges else None

    def _heading_drop_line(self):
        """The vertical insertion line, created on first use."""
        if self._heading_line_widget is None:
            self._heading_line_widget = tk.Frame(
                self.tree, width=self.DROP_LINE_THICKNESS,
                background=self.DROP_LINE_COLOR,
                borderwidth=0, highlightthickness=0,
            )
        return self._heading_line_widget

    def _show_heading_drop_line(self):
        """Put the line on the edge the dragged column would land against."""
        drop = self._heading_drop
        if drop is None or drop[0] == self._pressed_heading:
            # A drop back onto itself moves nothing; the line says nothing
            self._hide_heading_drop_line()
            return
        edges = {name: (x0, x1) for name, x0, x1 in self._heading_edges()}
        x0, x1 = edges.get(drop[0], (None, None))
        if x0 is None:
            self._hide_heading_drop_line()
            return
        edge = x1 if drop[1] else x0
        line = self._heading_drop_line()
        line.place(x=max(0, edge - self.DROP_LINE_THICKNESS // 2), y=0,
                   width=self.DROP_LINE_THICKNESS,
                   height=self.tree.winfo_height())
        line.lift()

    def _hide_heading_drop_line(self):
        """Take the insertion line off screen."""
        if self._heading_line_widget is not None:
            self._heading_line_widget.place_forget()

    def _release_heading(self, event):
        """Drop the dragged column where the insertion line last stood."""
        name = self._pressed_heading
        dragging = self._dragging_heading
        drop = self._heading_drop
        self._end_heading_drag()
        if dragging and drop is not None:
            self.move_column(name, drop[0], after=drop[1])

    def _end_heading_drag(self):
        """Clear every trace of a column drag, whether it moved or not."""
        self._pressed_heading = None
        self._dragging_heading = False
        self._heading_drop = None
        self._hide_heading_drop_line()
        try:
            self.tree.configure(cursor='')
        except tk.TclError:
            pass

    def move_task(self, task_ids, where: str):
        """
        Move selected task branches within their siblings and refresh.

        PARAMETERS:
        -----------
        task_ids : str or Sequence[str]
            One task or every selected task to move together.
        where : str
            'top', 'up', 'down' or 'bottom'.

        DEVELOPMENT NOTES:
        ------------------
        This is what the context menu calls. Ordering belongs to the project
        rather than to the widget, so the reordering itself lives on Project
        and this deals only with undo, redrawing and keeping the moved row
        selected.
        """
        chosen = self._as_ids(task_ids)
        self._apply_reorder(lambda: self.project.move_tasks(chosen, where),
                            chosen)

    def move_task_before(self, task_id: str, target_id: str):
        """Move a task to the position its sibling target_id occupies."""
        self._apply_reorder(
            lambda: self.project.move_task_before(task_id, target_id), task_id
        )

    def move_task_to_line(self, task_id: str, target_id: str,
                          above: bool):
        """Move a task to the exact visible insertion line chosen by a drag."""
        edge = 'above' if above else 'below'
        logger.info("Applying drag placement: task=%r target=%r edge=%s",
                    task_id, target_id, edge)
        return self._apply_restructure(
            lambda: self.project.move_task_to_line(task_id, target_id, above),
            [task_id], "Drag Task",
        )

    def reparent_task(self, task_id: str, parent_id: str):
        """Move a task branch under a parent selected by drag-and-drop."""
        logger.info("Drag re-parent requested: task=%r parent=%r",
                    task_id, parent_id)
        self._apply_restructure(
            lambda: self.project.reparent_task(task_id, parent_id),
            [task_id], "Re-parent Task",
        )

    def _manager(self):
        """The undo/redo manager, or None when there is no tracker."""
        tracker = self.project_tracker
        return getattr(tracker, 'manager', None) if tracker else None

    def can_undo(self) -> bool:
        """Whether there is anything to undo."""
        manager = self._manager()
        return bool(manager and manager.can_undo())

    def can_redo(self) -> bool:
        """Whether there is anything to redo."""
        manager = self._manager()
        return bool(manager and manager.can_redo())

    def undo(self):
        """Undo the last change and refresh."""
        manager = self._manager()
        if manager and manager.can_undo() and manager.undo():
            logger.info("Undo from the context menu")
            self._after_history_change()

    def redo(self):
        """Redo the last undone change and refresh."""
        manager = self._manager()
        if manager and manager.can_redo() and manager.redo():
            logger.info("Redo from the context menu")
            self._after_history_change()

    def _after_history_change(self):
        """
        Refresh once an undo or redo has been applied.

        DEVELOPMENT NOTES:
        ------------------
        on_project_changed reaches the chart and the toolbar's Undo and Redo
        entries, so the two routes to the history - this menu and the
        toolbar's Edit menu - leave the window in the same state.
        """
        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

    def create_task(self, task_type: str, anchor_id: str, above: bool = False):
        """
        Create a row beside the one the menu was opened on.

        A Task is the blank line the shortcut and the Edit menu insert -
        filled in the grid, no dialog (issue #128). A Phase or Milestone
        still opens the create dialog, the one gesture where the form is
        doing more than naming a row.

        PARAMETERS:
        -----------
        task_type : str
            'Phase' or 'Task' - or 'Milestone' as a creation mode that
            opens the form with the milestone switch on; the created row
            is a flagged Task, not a type of its own (issue #73).
        anchor_id : Optional[str]
            The row the context menu was opened on, or None when it was
            opened over the empty space below the rows.
        above : bool
            True places a new sibling above the anchor, pushing the anchor
            down - the insert rule the keyboard shortcut and the ribbon's
            New Task follow, as the reference tool does. False is the
            right-click rule: the new row drops in directly below the row
            the menu was opened on.

        DEVELOPMENT NOTES:
        ------------------
        The new row is created beside the clicked one rather than at the
        end of the plan: the gesture pointed at a particular row, so that
        is where it belongs. Making it a child of that row is the separate
        Indent gesture - sitting under a row is what makes a row a
        sub-task now, not a type anybody picks (issue #63).

        With no row behind the gesture the new task goes at the end of the
        plan at the top level, which is what right-clicking the empty space
        below the last row asks for.
        """
        if anchor_id in self._blank_set:
            # A blank tail row is the empty space below the plan wearing
            # a row's clothes - creating beside it means the end of the
            # plan, the same as right-clicking below the rows (#111)
            anchor_id = None

        if anchor_id is None:
            anchor = None
        else:
            anchor = self.project.get_task_by_id(anchor_id)
            if anchor is None:
                # A row naming a task that has since gone. Not the same as
                # no row at all, so it creates nothing rather than quietly
                # adding one at the end of the plan
                logger.warning("Cannot create at unknown task %s", anchor_id)
                return

        parent_id = anchor.parent_task_id if anchor else None

        if task_type == "Task":
            # The empty row the shortcut and the Edit menu make, not the
            # dialog (issue #128): the right-click rule drops it a place
            # below the row pointed at rather than above the cursor.
            self._insert_placeholder(anchor_id, parent_id, above=above)
            return

        parent = self.project.get_task_by_id(parent_id) if parent_id else None

        logger.info("Creating a %s at %s", task_type, anchor_id)

        # Not waited on; see GanttApp.edit_task for what waiting on a dialog
        # opened from the right-click menu did on macOS
        CreateTaskDialog(
            self.winfo_toplevel(), self.project,
            task_type=task_type,
            parent_task=parent,
            on_save=lambda task: self._save_created(
                task, anchor_id, parent_id, above),
            project_tracker=self.project_tracker,
        )

    def create_task_at_cursor(self):
        """
        Make a task where the cursor is, and open its editor.

        DEVELOPMENT NOTES:
        ------------------
        What the keyboard shortcut does; see Toolbar._bind_style_hotkeys.
        Creating a row was a menu or a right-click away, which for the
        commonest thing anybody does to a plan is two gestures too many -
        and the right-click needs a row to open on, so the first row of a
        plan could only be made from the menu.

        It is inserted above the focused row, taking its place as the
        reference tool's insert does and a paste already does here; the row
        it lands on moves down. With no cursor - a list nobody has clicked
        in yet - it goes at the end of the plan at the top level, which is
        where a row made without pointing at anything belongs.

        What is inserted is a placeholder - a totally empty row, no name,
        no type, nothing but the blank cells of a line still being
        sketched (issue #115). The create dialog would have forced a type
        on it before the planner had decided anything, and a half-filled
        form is heavier than the gesture that opened it. The first field
        typed - a name, a length, a date or a type - decides what the row
        grows into; see _placeholder_defaults.

        It still carries a start date underneath, hidden behind the N/A
        its cells show, so nothing that reads dates - the scheduler, the
        chart, an export - has to learn to do without one. The plan's
        own start is the natural hiding place.
        """
        anchor_id = self.focused_task_id()
        if anchor_id in self._blank_set:
            # The focus resting on a blank tail row is the same as no
            # cursor at all - the new row goes at the end of the plan,
            # not above a line that is not one (issue #111)
            anchor_id = None
        anchor = self.project.get_task_by_id(anchor_id) if anchor_id else None
        if anchor_id is not None and anchor is None:
            logger.warning("Cannot create at unknown task %s", anchor_id)
            return
        parent_id = anchor.parent_task_id if anchor else None
        self._insert_placeholder(anchor_id, parent_id, above=True)

    def _insert_placeholder(self, anchor_id, parent_id, above=True):
        """
        Put a totally empty row beside the anchor and open its name cell.

        PARAMETERS:
        -----------
        anchor_id : Optional[str]
            The row the new line is placed against - a real task id, or
            None to append at the plan's end.
        parent_id : Optional[str]
            The level the row is born on - the anchor's parent, so a row
            created beside a sub-task stays a sub-task.
        above : bool
            The insert rule: above the anchor for the shortcut and the
            Edit menu, a place below it for the right-click menu.

        DEVELOPMENT NOTES:
        ------------------
        The one way an empty row arrives (issue #115): no name, no type,
        the plan's start carried hidden underneath so nothing that reads
        dates meets a missing one, and the name cell opened over the row
        for typing. Called by create_task_at_cursor and by the context
        menu's Create > Task (issue #128).
        """
        start = self.project.start_date or datetime.now()
        task = Task(
            id=self.project.next_task_id(),
            name='',
            task_type='',
            start_date=start,
            end_date=None,
            duration=None,
            parent_task_id=parent_id,
        )
        logger.info("Inserting an empty row at %s", anchor_id)
        self._save_created(task, anchor_id, parent_id, above=above)

        # The name is the field a new row is usually given first, so its
        # cell is opened over the row that just arrived.
        try:
            self.after_idle(lambda: self.edit_name_cell(task.id))
        except tk.TclError:
            pass

    def _save_created(self, task: Task, anchor_id: str, parent_id,
                      above: bool = False):
        """
        Add a newly created task and put it where the menu was opened.

        DEVELOPMENT NOTES:
        ------------------
        The level is set here rather than left to the dialog, which only
        knows the type it was asked for. The type follows the level the row
        lands at - a sibling of a task inside a phase stays a Task, and
        every work row is a Task now wherever it sits (issue #63).

        add_task appends, so a sibling is then moved to where it belongs:
        in front of the row it was created from for the insert rule, or one
        place under it when the right-click menu asked for below. A child
        needs no move: rebuilding from the hierarchy already places it
        under its parent.
        """
        def apply() -> bool:
            """Place the new row, then renew the numbering it changed."""
            task.parent_task_id = parent_id
            # A phase stays what it was; anything else takes the type the
            # level it lands at calls for. An empty row keeps its empty
            # type - what it becomes is decided by the first field filled,
            # not by where the row happened to land (issue #115).
            if parent_id and task.task_type and task.task_type != "Phase":
                parent = self.project.get_task_by_id(parent_id)
                task.task_type = child_type_for(parent, task)

            self.project.add_task(task)
            anchor = self.project.get_task_by_id(anchor_id)

            if anchor is not None and task.parent_task_id == anchor.parent_task_id:
                # A sibling takes the anchor's place; the right-click rule
                # drops it one place lower, directly below
                self.project.move_task_before(task.id, anchor_id)
                if not above:
                    self.project.move_task(task.id, 'down')

            return True

        if self.project_tracker:
            self.project_tracker.run_as_command(apply, "Create Task")
        else:
            apply()

        self.update_task_list()
        try:
            self.tree.selection_set(task.id)
            self.tree.see(task.id)
        except tk.TclError:
            pass

        if self.on_project_changed:
            self.on_project_changed()

    def _report_dropped_links(self, dropped):
        """
        Tell the user about links a move made impossible.

        DEVELOPMENT NOTES:
        ------------------
        Indenting a task under its own predecessor is the ordinary way a
        phase gets built, and the link has to go: a task cannot wait for
        something it is part of. Dropping it quietly would leave the plan
        different from what the user thinks it is, so it is named. The
        dialog only appears when something actually went, which is rare.
        """
        if not dropped:
            return

        described = []
        for successor_id, predecessor_id in dropped:
            successor = self.project.get_task_by_id(successor_id)
            predecessor = self.project.get_task_by_id(predecessor_id)
            described.append(
                f"  {successor.name if successor else successor_id}"
                f"  ->  {predecessor.name if predecessor else predecessor_id}"
            )

        logger.info("Dropped %d link(s) made impossible by the move: %s",
                    len(dropped), dropped)
        messagebox.showinfo(
            "Dependency Removed",
            "A task cannot wait for something it is now part of, so "
            f"{'this link was' if len(dropped) == 1 else 'these links were'} "
            "removed:\n\n" + "\n".join(described)
            + "\n\nUndo puts everything back.",
            parent=self.winfo_toplevel(),
        )

    def indent_task(self, task_ids):
        """
        Make the chosen tasks sub-tasks of the row above them.

        PARAMETERS:
        -----------
        task_ids : str or Sequence[str]
            One row, or every row the menu was opened over. A bare string is
            still accepted: plenty of callers pass one row.
        """
        chosen = self._as_ids(task_ids)
        label = "Indent Tasks" if len(chosen) > 1 else "Indent Task"
        self._apply_restructure(lambda: self.project.indent_tasks(chosen),
                                chosen, label)

    def outdent_task(self, task_ids):
        """Move the chosen tasks out to sit beside their parent."""
        chosen = self._as_ids(task_ids)
        label = "Outdent Tasks" if len(chosen) > 1 else "Outdent Task"
        self._apply_restructure(lambda: self.project.outdent_tasks(chosen),
                                chosen, label)

    def hide_indent_tasks(self, task_ids=None) -> int:
        """
        Fold the chosen rows' indented children away - View > Hide Indent
        Tasks (issue #113).

        PARAMETERS:
        -----------
        task_ids : Sequence[str], optional
            The rows to fold. The selection answers when none are given,
            which is how the menu item reads it.

        RETURNS:
        --------
        int
            How many rows were folded - zero when the selection holds only
            leaves, so the caller can say why nothing moved.

        DEVELOPMENT NOTES:
        ------------------
        The open flag is set by hand rather than the fold arrows being
        clicked, so the <<TreeviewClose>> event does not fire - the row
        watchers and the gutter are told directly, the same as they are
        after a repopulate.
        """
        ids = (self.get_selected_task_ids() if task_ids is None
               else self._as_ids(task_ids))
        folded = 0
        for task_id in ids:
            try:
                if self.tree.exists(task_id) \
                        and self.tree.get_children(task_id) \
                        and self.tree.item(task_id, 'open'):
                    self.tree.item(task_id, open=False)
                    folded += 1
            except tk.TclError:
                continue
        if folded:
            self._tell_row_watchers()
            self.after_idle(self._refresh_id_gutter)
            logger.info("Hid the indented rows under %d task(s)", folded)
        return folded

    def show_indent_tasks(self, task_ids=None) -> int:
        """
        Open the chosen rows and every folded branch beneath them - View >
        Show Indent Tasks (issue #113).

        PARAMETERS:
        -----------
        task_ids : Sequence[str], optional
            The rows to open. The selection answers when none are given,
            which is how the menu item reads it.

        RETURNS:
        --------
        int
            How many branches were opened. The chosen rows count too, so a
            folded parent answers one even with no folds beneath it.

        DEVELOPMENT NOTES:
        ------------------
        Every level under a chosen row is opened, not just the first: a
        row shown with its grandchildren still folded away reads as only
        half-shown. The watchers and the gutter are told by hand, since
        item(open=) fires no <<TreeviewOpen>> event.
        """
        ids = (self.get_selected_task_ids() if task_ids is None
               else self._as_ids(task_ids))
        opened = 0

        def open_branch(item: str):
            """Open a row and every branch beneath it, counting as it goes."""
            nonlocal opened
            children = self.tree.get_children(item)
            if children and not self.tree.item(item, 'open'):
                opened += 1
            self.tree.item(item, open=True)
            for child in children:
                open_branch(child)

        try:
            for task_id in ids:
                if self.tree.exists(task_id):
                    open_branch(task_id)
        except tk.TclError:
            pass
        if opened:
            self._tell_row_watchers()
            self.after_idle(self._refresh_id_gutter)
            logger.info("Showed the indented rows under %d branch(es)",
                        opened)
        return opened

    def link_tasks(self, task_ids):
        """
        Chain the chosen rows Finish-to-Start, down the list.

        PARAMETERS:
        -----------
        task_ids : str or Sequence[str]
            The rows to link. One row is nothing to chain.

        DEVELOPMENT NOTES:
        ------------------
        The plan is rescheduled afterwards rather than the dates being left
        as they were: a link that has just been stated is one the dates are
        supposed to obey, and a button that accepted a link and moved
        nothing would look like it had not worked. See set_dependencies,
        which does the same for a link typed into the column.

        One entry in the undo history however many pairs were joined: the
        user pressed Link once.
        """
        chosen = self._as_ids(task_ids)
        if len(chosen) < 2:
            logger.info("Link requested with fewer than two rows selected")
            self._say("Select two or more rows to link, "
                      "in the order they run.")
            return

        linked = []

        def apply() -> bool:
            """The links, and the dates they move, inside the undo command."""
            linked.extend(self.project.link_tasks(chosen))
            if not linked:
                return False
            # Inside, not after: the dates the link moves are part of what
            # the link did, and undo has to put those back too
            self.project.apply_schedule()
            return True

        if self.project_tracker:
            self.project_tracker.run_as_command(apply, "Link Tasks")
        else:
            apply()

        if not linked:
            logger.info("Link requested on %s; already linked", chosen)
            self._say("Those rows are already linked.")
            return

        logger.info("Linked %d row(s) Finish-to-Start: %s",
                    len(chosen), chosen)
        self._say(f"Linked {self._count(chosen)} Finish-to-Start.")
        self._after_links_changed(chosen)

    def unlink_tasks(self, task_ids):
        """
        Break the links between the chosen rows.

        PARAMETERS:
        -----------
        task_ids : str or Sequence[str]
            The rows to unlink. A single row loses every link it is part
            of; see Project.unlink_tasks.
        """
        chosen = self._as_ids(task_ids)
        if not chosen:
            logger.info("Unlink requested with no rows selected")
            self._say("Select the rows to unlink first.")
            return

        removed = []

        def apply() -> bool:
            """The removals, and the dates they move, inside the command."""
            removed.extend(self.project.unlink_tasks(chosen))
            if not removed:
                return False
            self.project.apply_schedule()
            return True

        if self.project_tracker:
            self.project_tracker.run_as_command(apply, "Unlink Tasks")
        else:
            apply()

        if not removed:
            logger.info("Unlink requested on %s; no links to remove", chosen)
            self._say("There were no links between those rows.")
            return

        logger.info("Unlinked %s: %d link(s) removed", chosen, len(removed))
        self._say(f"Removed {len(removed)} link"
                  f"{'' if len(removed) == 1 else 's'}.")
        self._after_links_changed(chosen)

    def _after_links_changed(self, chosen):
        """Redraw, keep the rows selected, and tell the rest of the window."""
        self.update_task_list()
        try:
            live = [task_id for task_id in chosen
                    if self.project.get_task_by_id(task_id) is not None]
            if live:
                self.tree.selection_set(*live)
                self.tree.focus(live[0])
                self.tree.see(live[0])
        except tk.TclError:
            pass

        if self.on_project_changed:
            self.on_project_changed()

    @staticmethod
    def _as_ids(task_ids) -> List[str]:
        """One row or several, always as a list."""
        if task_ids is None:
            return []
        if isinstance(task_ids, str):
            return [task_ids]
        return [str(task_id) for task_id in task_ids]

    def _apply_restructure(self, change, task_ids, label: str):
        """
        Run a change to the hierarchy, record it for undo and redraw.

        PARAMETERS:
        -----------
        change : callable
            Performs the change, returning True when anything moved.
        task_ids : str or Sequence[str]
            The tasks being moved, so they can be reselected afterwards.
        label : str
            What to call the change in the undo history. One entry however
            many rows moved: the user pressed Indent once, so Undo has to put
            all of it back once.

        DEVELOPMENT NOTES:
        ------------------
        The undo entry records the hierarchy as well as the order. Indenting
        rewrites parent_task_id and task_type on the tasks themselves, which
        the reorder entry cannot express - both of its orderings hold the
        same objects, so restoring one puts the list back and leaves every
        parent where the indent left it.

        The row is reopened after the redraw: a task indented under a
        collapsed parent would otherwise vanish from view, looking for all
        the world as if it had been deleted.
        """
        before = self.project.structure_snapshot()

        if not change():
            logger.info("%s made no hierarchy change", label)
            return False

        after = self.project.structure_snapshot()

        if self.project_tracker:
            self.project_tracker.restructure_tasks(before, after, label)

        logger.info("%s: %d row(s)", label, len(self._as_ids(task_ids)))

        self.update_task_list()

        self._report_dropped_links(self.project.dropped_links(before, after))

        # Every row that moved stays selected, so the group can be indented
        # again without picking it out a second time
        chosen = [task_id for task_id in self._as_ids(task_ids)
                  if self.project.get_task_by_id(task_id) is not None]
        try:
            for task_id in chosen:
                parent = self.tree.parent(task_id)
                while parent:
                    self.tree.item(parent, open=True)
                    parent = self.tree.parent(parent)
            if chosen:
                self.tree.selection_set(*chosen)
                self.tree.focus(chosen[0])
                self.tree.see(chosen[0])
        except tk.TclError:
            pass

        if self.on_project_changed:
            self.on_project_changed()
        return True

    def _apply_reorder(self, reorder, task_ids):
        """
        Run a reordering, record it for undo and redraw.

        PARAMETERS:
        -----------
        reorder : callable
            Performs the move, returning True when anything changed.
        task_ids : str or Sequence[str]
            The tasks being moved, so they can be reselected afterwards.

        DEVELOPMENT NOTES:
        ------------------
        Order is a property of Project.tasks as a whole rather than of any
        single task, so the undo entry records the list. update_task, which
        every other edit goes through, rewrites one task and cannot express
        a move.
        """
        before = list(self.project.tasks)

        if not reorder():
            return

        if self.project_tracker:
            self.project_tracker.reorder_tasks(before, list(self.project.tasks))

        chosen = [task_id for task_id in self._as_ids(task_ids)
                  if self.project.get_task_by_id(task_id) is not None]
        logger.info("Moved %d selected task(s): %s", len(chosen), chosen)

        self.update_task_list()

        try:
            if chosen:
                self.tree.selection_set(*chosen)
                self.tree.focus(chosen[0])
                self.tree.see(chosen[0])
        except tk.TclError:
            pass

        if self.on_project_changed:
            self.on_project_changed()


    def apply_search(self, needle: str):
        """
        Show only the rows carrying a piece of text, and their ancestors.

        PARAMETERS:
        -----------
        needle : str
            What was typed. Empty puts every row back.

        RETURNS:
        --------
        Tuple[int, int]
            How many rows matched in their own right, and how many work
            items the plan holds - what the box beside the search reports.

        DEVELOPMENT NOTES:
        ------------------
        The tree is rebuilt with the filter in force rather than rows being
        detached and put back. Rebuilding reuses the one populate path that
        is already right about indentation, banding and ordering; detaching
        would need a second implementation of where a row goes, and the two
        would drift.

        The chart follows without being told: it draws from visible_rows,
        which reads the tree. Nothing here touches the project, so the
        schedule, the roll-up and the critical path are all measured on the
        whole plan whatever is on screen.
        """
        from gantt_app.views.searchbox import matching_task_ids, visible_task_ids

        self._search_visible = visible_task_ids(self.project, needle)
        self._search_matches = matching_task_ids(self.project, needle)
        self.update_task_list()
        return len(self._search_matches), len(self.project.tasks)

    def _hidden_by_search(self, task) -> bool:
        """Whether the current search leaves a row off the list."""
        visible = getattr(self, '_search_visible', None)
        if visible is None:
            return False
        return task.id not in visible

    def apply_grid_filters(self, filters: dict = None, variances: dict = None,
                           definition: dict = None):
        """
        Show only the rows every set column filter passes.

        PARAMETERS:
        -----------
        filters : dict, optional
            Column name to spec - see gantt_app.views.gridfilter for the
            shapes. Empty, or specs that all ask nothing, puts every row
            back.
        variances : dict, optional
            The baseline compare's answers, for the baseline columns.
        definition : dict, optional
            A named saved filter - the shape custom_filters carries. Given
            instead of filters: the More Filters dialog's Apply calls with
            one.

        RETURNS:
        --------
        Tuple[int, int]
            How many rows matched in their own right, and how many work
            items the plan holds.

        DEVELOPMENT NOTES:
        ------------------
        The same shape as apply_search: the tree is rebuilt with the set in
        force rather than rows being detached, so indentation, banding and
        ordering come from the one populate path. A match keeps its
        ancestors - see gridfilter.filtered_task_ids - and the chart follows
        the tree on its own.
        """
        from gantt_app.views.gridfilter import (
            definition_matching_ids, definition_visible_ids,
            filtered_task_ids, matching_task_ids)

        if definition is not None:
            self._filter_visible = definition_visible_ids(
                self.project, definition, variances)
            self._filter_matches = definition_matching_ids(
                self.project, definition, variances)
        else:
            self._filter_visible = filtered_task_ids(
                self.project, filters or {}, variances)
            self._filter_matches = matching_task_ids(
                self.project, filters or {}, variances)
        self.update_task_list()
        return len(self._filter_matches), len(self.project.tasks)

    def apply_matching_ids(self, matches):
        """
        Filter the grid to a match set computed elsewhere.

        The standard filters answer "which tasks" with a selector over the
        plan rather than a column spec or a definition; this is the door
        they come in through - the manager's Apply on one of them, where
        the ancestors get walked the same way.
        """
        from gantt_app.views.gridfilter import _with_ancestors

        self._filter_matches = set(matches)
        self._filter_visible = _with_ancestors(self.project,
                                               self._filter_matches)
        self.update_task_list()
        return len(self._filter_matches), len(self.project.tasks)

    def clear_grid_filters(self):
        """Put every row back, whether a filter was set or not."""
        had_filter = (self._filter_visible is not None
                      or self._autofilter_allowed)
        self._filter_visible = None
        self._filter_matches = set()
        self._autofilter_allowed = {}
        self._autofilter_visible = None
        self.update_task_list()
        if had_filter:
            logger.info("Grid filters cleared; every row is shown")

    def grid_filters_active(self) -> bool:
        """Whether any column filter is ruling rows out."""
        return getattr(self, '_filter_visible', None) is not None \
            or getattr(self, '_autofilter_visible', None) is not None

    def _hidden_by_filter(self, task) -> bool:
        """
        Whether the column filters or the autofilter leave a row off.

        Both answer the same question - which ids stay - so a row hidden
        by either is hidden, exactly as MS Project ANDs its AutoFilter
        picks with a column filter.
        """
        visible = getattr(self, '_filter_visible', None)
        if visible is not None and task.id not in visible:
            return True
        auto = getattr(self, '_autofilter_visible', None)
        if auto is not None and task.id not in auto:
            return True
        return False

    # ------------------------------------------------------------------
    # Sorting (issues #45 and #46)
    # ------------------------------------------------------------------

    def _sort_column_name(self, column_id: str) -> str:
        """The name a heading answers to; the tree column is Task Name."""
        return TASK_NAME_COLUMN if column_id == '#0' else column_id

    def _sortable_columns(self) -> list:
        """Every column a sort may name, Task Name first, in grid order."""
        return [TASK_NAME_COLUMN] + [
            self._sort_column_name(c) for c in self.tree['columns']]

    def _heading_pressed(self, column_id):
        """
        What a click on a column heading asks for.

        With AutoFilter on the heading opens its dropdown - the sort rows
        and the value checklist for that one column (issue #81). With it
        off the click is the sort itself: ascending, then descending,
        then back to plan order (issue #46).
        """
        column = self._sort_column_name(column_id)
        if self._autofilter_on:
            self._open_autofilter(column)
        else:
            self.sort_by_column(column)

    def sort_by_column(self, column: str, direction: str = None):
        """
        Sort the list on one column - a heading click or a dropdown pick.

        direction None runs the click cycle (ascending, descending, off);
        a direction picks it outright, the way the autofilter's Sort rows
        do. Either way the sort becomes this column alone - a plain click
        answers a single-column question, so it replaces a multi-level
        sort rather than quietly amending one.
        """
        from gantt_app.views import gridsort

        if direction is None:
            self._sort_keys = gridsort.next_column_sort(
                self._sort_keys, column)
        else:
            self._sort_keys = [(column, direction)]
        self._refresh_headings()
        self.update_task_list()
        logger.info("Sorted by %s", self._sort_keys or "plan order")

    def set_sort_keys(self, keys):
        """
        The Sort By dialog's answer: up to three levels, or none at all.

        An empty list puts the plan's own order back; columns the grid
        does not carry are dropped rather than failed on, so a stale
        field can never hide the rows.
        """
        from gantt_app.views import gridsort

        known = set(self._sortable_columns())
        self._sort_keys = [
            (column, direction) for column, direction in (keys or ())
            if column in known
            and direction in (gridsort.ASC, gridsort.DESC)
        ][:gridsort.MAX_SORT_KEYS]
        self._refresh_headings()
        self.update_task_list()
        logger.info("Sorted by %s", self._sort_keys or "plan order")

    def clear_sort(self):
        """Back to plan order; the dialog's Reset and a load land here."""
        if not self._sort_keys:
            return
        self._sort_keys = []
        self._refresh_headings()
        self.update_task_list()
        logger.info("Sort cleared; rows are in plan order")

    def _refresh_headings(self):
        """
        Rewrite every heading's text for the state the grid is in.

        The base label is recomposed rather than edited: a sorted column
        wears its arrow - numbered when more than one level is in force -
        and AutoFilter adds its dropdown mark to them all, so a second
        sort or a switch flipped off leaves no stale glyph behind.
        """
        from gantt_app.views import gridsort

        labels = getattr(self, '_heading_labels', None)
        if not labels:
            return
        for column_id, base in labels.items():
            parts = [base]
            arrow = gridsort.sort_indicator(
                self._sort_column_name(column_id), self._sort_keys)
            if arrow:
                parts.append(arrow)
            if self._autofilter_on:
                parts.append('▾')
            try:
                self.tree.heading(column_id, text=' '.join(parts))
            except tk.TclError:
                pass

    # ------------------------------------------------------------------
    # AutoFilter (issue #81)
    # ------------------------------------------------------------------

    def set_autofilter(self, on: bool):
        """
        View > AutoFilter: offer or hide the heading dropdowns.

        Switching the arrows off clears the checklists they carried -
        rows hidden by a control that no longer exists would have no way
        back into view, so the filter goes with the chrome. Switching it
        on changes only the headings until a checklist is applied.
        """
        self._autofilter_on = bool(on)
        if not self._autofilter_on:
            popup, self._autofilter_popup = self._autofilter_popup, None
            if popup is not None:
                try:
                    popup.destroy()
                except tk.TclError:
                    pass
            self._autofilter_allowed = {}
            self._autofilter_visible = None
        self._refresh_headings()
        self.update_task_list()
        logger.info("AutoFilter %s", "on" if self._autofilter_on else "off")

    def _open_autofilter(self, column: str):
        """Open the dropdown for one column, beside the heading press."""
        from gantt_app.views.gridfilter import (
            AutoFilterPopup, autofilter_values)

        popup, self._autofilter_popup = self._autofilter_popup, None
        if popup is not None:
            try:
                popup.destroy()
            except tk.TclError:
                pass

        context = {
            'variances': getattr(self, '_task_variances', None) or {},
            'numbers': getattr(self, '_display_ids', None)
                or self.project.display_ids(),
            'conflicts': None,
        }
        direction = next(
            (d for c, d in self._sort_keys if c == column), None)
        logger.debug("AutoFilter opened for %s (direction=%s)",
                     column, direction)
        popup = AutoFilterPopup(
            self.tree, column,
            values=autofilter_values(self.project, column, context),
            allowed=self._autofilter_allowed.get(column),
            direction=direction,
            on_sort=lambda d: self.sort_by_column(column, d),
            on_apply=lambda ticks: self._apply_autofilter(column, ticks),
            on_close=self._autofilter_closed)
        self._autofilter_popup = popup
        # Under the pointer: ttk reports no heading box, and the press
        # that opened this is where the pointer still is.
        x, y = self.winfo_pointerxy()
        popup.geometry(f'+{x - 24}+{y + 8}')

    def _autofilter_closed(self):
        """The dropdown went away by its own route; drop the reference."""
        self._autofilter_popup = None

    def _apply_autofilter(self, column: str, ticked):
        """
        The checklist's answer: the cell texts this column keeps.

        None - Clear Filter, or everything ticked - takes the column out
        of the map rather than storing a set that admits everything.
        """
        from gantt_app.views.gridfilter import autofilter_visible_ids

        if ticked is None:
            self._autofilter_allowed.pop(column, None)
        else:
            self._autofilter_allowed[column] = set(ticked)
        self._autofilter_visible = autofilter_visible_ids(
            self.project, self._autofilter_allowed)
        self.update_task_list()
        logger.info("AutoFilter on %s keeps %d value(s)", column,
                    len(ticked) if ticked is not None else -1)

    def update_task_list(self):
        """
        Update the task list display with all task information.

        DEVELOPMENT NOTES:
        ------------------
        Displays tasks in a hierarchical structure where subtasks are indented
        under their parent tasks.

        Every row is destroyed and rebuilt, so what the reader had done to
        the list has to be carried across it - which row was selected, which
        branches were folded away, and where the list was scrolled to.
        Without that, every action that changed anything at all threw the
        selection away: pressing Bold cleared it, and the formatting bar,
        which is only live while something is selected, greyed itself out.
        The row had to be clicked again between every single change.
        
        Folding had the same fault from the other side. Every rebuilt row is
        inserted open, so a branch folded away sprang back open on the next
        change anywhere in the plan.
        """
        state = self._capture_view_state()

        # Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)

        self._task_variances = {}
        if getattr(self, '_baseline_manager', None) is not None and \
                self._baseline_slot is not None:
            self._task_variances = self._baseline_manager.compare(
                self.project, self._baseline_slot)
            logger.info("Computed variances for %d baseline task(s)",
                        len(self._task_variances))

        # The autofilter re-asks its checklists on every rebuild, so a
        # cell edited since the ticks were set cannot leave a row wrongly
        # shown or hidden.
        if self._autofilter_allowed:
            from gantt_app.views.gridfilter import autofilter_visible_ids
            self._autofilter_visible = autofilter_visible_ids(
                self.project, self._autofilter_allowed)
        else:
            self._autofilter_visible = None

        self._populate_tree_hierarchical()
        self._fill_blank_tail()
        self._paint_rows()
        self._restore_view_state(state)

        # The rows are all new, so anything drawing from them - the Gantt
        # chart beside the list - is told once they are all in place. The
        # tree's own scroll callback fires part way through the rebuild,
        # when the answer to what is on show is still half of it.
        self._tell_row_watchers()

        # The "No" gutter mirrors the settled rows, folds and scroll included.
        self._refresh_id_gutter()

    def _capture_view_state(self) -> dict:
        """
        What the reader has done to the list, before it is torn down.

        RETURNS:
        --------
        dict
            The selected rows, the focused one, which branches are folded,
            and where the list is scrolled to. Empty when the tree cannot be
            read, which happens while the widget is being destroyed.
        """
        try:
            return {
                'selection': tuple(self.tree.selection()),
                'focus': self.tree.focus(),
                'closed': {item for item in self._rows_in_display_order()
                           if not self.tree.item(item, 'open')},
                'scroll': self.tree.yview()[0],
            }
        except tk.TclError:
            return {}

    def _restore_view_state(self, state: dict) -> None:
        """
        Put the reader's selection, folds and scroll position back.

        DEVELOPMENT NOTES:
        ------------------
        Rows that are gone are skipped rather than restored: a selection
        that included a deleted task would otherwise raise, and the caller
        of this is every refresh in the application.

        The folds go back before the selection, so a selected row inside a
        branch that is folded again is still selected - it is simply not on
        screen, which is what folding means. The scroll position is restored
        last for the same reason: reselecting can scroll the list, and where
        the reader had it is the answer that should win.
        """
        if not state:
            return

        try:
            for item in state.get('closed', ()):
                if self.tree.exists(item):
                    self.tree.item(item, open=False)

            alive = [item for item in state.get('selection', ())
                     if self.tree.exists(item)]
            if alive:
                self.tree.selection_set(*alive)

            focused = state.get('focus')
            if focused and self.tree.exists(focused):
                self.tree.focus(focused)

            scroll = state.get('scroll')
            if scroll is not None:
                self.tree.yview_moveto(scroll)
        except tk.TclError:
            logger.debug("Could not restore the task list view state")
    
    def _populate_tree_hierarchical(self):
        """
        Populate the treeview with tasks in a hierarchical structure.
        
        DEVELOPMENT NOTES:
        ------------------
        This method first adds all root tasks, then adds subtasks under their
        parent tasks. It uses the treeview's parent-child relationships to
        create the visual hierarchy.

        Rows follow the order of Project.tasks. They used to be sorted by
        start date on every refresh, which left no way to arrange a plan by
        hand: a moved row sprang straight back to its date-order position, so
        reordering could not be seen even when it had worked. It also meant
        the visible order disagreed with the sequential IDs, which are handed
        out by list position.

        Sorting is left to the Gantt chart, which is where a reader looks for
        the plan in date order.
        """
        # The number beside each row, worked out once for the whole plan
        # rather than per row: display_ids walks the hierarchy, and asking it
        # per row would walk it once per row. See Project.display_ids.
        self._display_ids = self.project.display_ids()

        # The tasks whose constraint or deadline puts them at negative float,
        # worked out once for the whole plan; their Status cell gets a warning
        # sign. See Project.tasks_in_conflict.
        try:
            self._at_risk_ids = self.project.tasks_in_conflict()
        except Exception:
            logger.exception("Could not work out which tasks are at risk")
            self._at_risk_ids = set()

        # Map task IDs to tree items for parent-child relationships
        tree_items = {}

        # Children grouped by the row they hang under, each group in plan
        # order. One pass replaces the sweep-until-settled loop this used
        # to run, which walked every unplaced task once per level of
        # nesting - deep imported hierarchies made that quadratic.
        children: dict = {}
        for task in self.project.tasks:
            if task.parent_task_id is None:
                continue
            if self._hidden_by_search(task) or self._hidden_by_filter(task):
                continue
            children.setdefault(task.parent_task_id, []).append(task)

        roots = [task for task in self.project.get_root_tasks()
                 if not self._hidden_by_search(task)
                 and not self._hidden_by_filter(task)]

        # An active sort arranges each level of the outline on its own -
        # roots among roots, a task's children among themselves - so a
        # row is reordered only among its siblings and the hierarchy
        # itself never moves (issues #45, #46). With no sort the groups
        # stay in the plan's own order.
        if self._sort_keys:
            from gantt_app.views import gridsort
            sort_context = {
                'variances': getattr(self, '_task_variances', None) or {},
                'numbers': self._display_ids,
                'conflicts': None,
            }
            try:
                roots = gridsort.sort_tasks(roots, self._sort_keys,
                                            self.project, sort_context)
                for siblings in children.values():
                    siblings[:] = gridsort.sort_tasks(
                        siblings, self._sort_keys, self.project,
                        sort_context)
            except Exception:
                logger.exception("Sorting by %s failed; rows stay in "
                                 "plan order", self._sort_keys)

        # Roots first, then each subtree depth-first through an explicit
        # stack, so a row lands under its parent the moment the parent is
        # in the tree - any depth of nesting in one walk.
        placed = set()
        stack = [(task, '') for task in reversed(roots)]
        while stack:
            task, parent_item = stack.pop()
            tree_items[task.id] = self._add_task_to_tree(
                task, parent_item=parent_item)
            placed.add(task.id)
            for child in reversed(children.get(task.id, [])):
                stack.append((child, tree_items[task.id]))

        # Orphaned subtasks (parent missing, filtered out or a cycle) -
        # show at root. A search reaches here too: a match whose parent is
        # filtered out has nowhere to hang, and the alternative to showing
        # it at the top is not showing the match at all.
        orphans = [task for task in self.project.tasks
                   if task.parent_task_id and task.id not in placed
                   and not self._hidden_by_search(task)
                   and not self._hidden_by_filter(task)]
        if self._sort_keys and orphans:
            # They draw as roots, so they order among them.
            orphans = gridsort.sort_tasks(orphans, self._sort_keys,
                                          self.project, sort_context)
        for task in orphans:
            tree_items[task.id] = self._add_task_to_tree(task)
    
    def _add_task_to_tree(self, task: Task, parent_item: str = ''):
        """
        Add a single task to the treeview.
        
        PARAMETERS:
        -----------
        task : Task
            The task to add
        parent_item : str
            The parent tree item ID (for subtasks)
        
        RETURNS:
        --------
        str
            The tree item ID created
        """
        # Predecessors in the grammar the cell itself takes back - '001',
        # '003SS+1d' - so what is shown is what can be typed. By the numbers
        # shown beside them rather than by name: the number is what the
        # reader is looking at in the ID column, and it follows a reorder
        # without anything being rewritten. See dependencysyntax.format_links.
        numbers = getattr(self, '_display_ids', None) or self.project.display_ids()
        deps_str = format_links(task.dependencies, numbers) or 'None'

        # A placeholder row - the blank line the insert shortcut makes -
        # shows nothing. Its type, length and dates have not been chosen,
        # so the cells wear the N/A the plan's other empty cells wear, and
        # nothing it does not have is written in (issue #115). The date it
        # quietly carries is only a hiding place: the first field filled
        # decides what the row becomes.
        placeholder = getattr(task, 'is_placeholder', False)

        # Format dates
        if placeholder or task.start_date is None:
            start_str = 'N/A'
        else:
            start_str = task.start_date.strftime('%Y-%m-%d')
        end_str = 'N/A' if placeholder or task.end_date is None \
            else task.end_date.strftime('%Y-%m-%d')

        # Format milestone indicator
        if placeholder:
            milestone_str = ''
        elif task.is_milestone:
            milestone_str = 'Yes'
        else:
            milestone_str = 'No'
        
        # Format duration
        #
        # A row with children answers 0 from duration_days: it holds no
        # work of its own, only the work beneath it. Printing that 0 beside a
        # row whose two dates are a fortnight apart said the phase took
        # no time, which is the one thing it does not mean. The working days
        # it spans is what the row is showing dates for, so that is the
        # number in the column.
        #
        # It is a span, not a total. Children that overlap - two sub-tasks
        # linked Start-Start run together - span less than their efforts add
        # up to, and that is the point of a summary bracketing them.
        if task.is_container:
            duration = self.project.working_duration(task)
        else:
            duration = task.duration_days
        duration_str = 'N/A' if placeholder or duration is None \
            else str(duration)

        # Format task type
        type_str = 'N/A' if placeholder else task.task_type
        
        # Format status - Active is the ordinary case and shows nothing, so
        # the column stays quiet until a row is something other than active.
        # Estimated and Inactive get their initial, drawn bold; see
        # _status_label for why the boldness lives in the glyph rather than
        # the row's font. The strike-through Inactive also wears is set on
        # the row's tag by _row_tag.
        status_str = self._status_label(task.status)
        # A task at negative float - a constraint that clashes with the
        # network, or a finish past its deadline - wears a warning sign in
        # the Alert column; see Project.tasks_in_conflict.
        alert_str = '⚠' if task.id in getattr(self, '_at_risk_ids', set()) \
            else ''
        deps_str = '' if placeholder else deps_str
        progress_str = '' if placeholder else f"{task.progress}%"

        # The name goes in column #0, which is the one that draws the
        # indentation and the expander beside it
        item_id = self.tree.insert(parent_item, tk.END,
                                 iid=task.id,
                                 text=task.name,
                                 open=True,
                                 values=(
                                     # The position number is no longer here;
                                     # it is drawn in the fixed "No" gutter to
                                     # the left, mirroring this row - see
                                     # _refresh_id_gutter.
                                     alert_str,
                                     task.label or '',
                                     type_str,
                                     status_str,
                                     duration_str,
                                     start_str,
                                     end_str,
                                     progress_str,
                                     deps_str,
                                     milestone_str,
                                     str(self.project.outline_level(task.id)),
                                 ) + self._task_variance_strings(task)
                                 + (self._resource_label(task),
                                    self._task_calendar_label(task)))
        
        # What the row is. How it is painted is decided afterwards, once
        # every row is in place and the order they are drawn in is known -
        # see _paint_rows.
        tags = []
        if task.id in self._cut_task_ids():
            tags.append('cut')
        if self._is_search_context(task):
            # On screen to say where a match sits, not because it is one
            tags.append('search_context')
        self.tree.item(item_id, tags=tuple(tags))

        return item_id

    # ------------------------------------------------------------------
    # The blank tail (issue #111)
    # ------------------------------------------------------------------

    def _blank_tail_count(self) -> int:
        """
        How many blank rows the tail holds now.

        RETURNS:
        --------
        int
            The issue's twenty-five, or enough to fill the grid plus one
            when the grid is taller than that - a spreadsheet's unused
            rows always reach the bottom of the window.
        """
        try:
            height = self.tree.winfo_height()
        except tk.TclError:
            height = 0
        if height < self.GRID_ROW_HEIGHT:
            # Not drawn yet; take the fixed count rather than no tail at all
            return self.BLANK_TAIL_ROWS
        return max(self.BLANK_TAIL_ROWS,
                   height // self.GRID_ROW_HEIGHT + 1)

    def _fill_blank_tail(self):
        """
        Draw the uncommitted blank rows the grid always ends with.

        DEVELOPMENT NOTES:
        ------------------
        Every cell is empty text - no task, no number, nothing the file
        would store. The rows are real treeview items so they take the
        selection, the focus and the cell editors like any other row;
        _editor_text materializes the row the moment something is typed
        into it. Being items rather than paint, they scroll and band
        with the rest of the grid for free.

        They are positional - 'blank:0' is the first blank whichever way
        the rebuild went - so a focus or selection captured on a tail row
        restores onto the tail again rather than being dropped.
        """
        self._blank_rows = []
        self._blank_set = set()
        columns = len(self.tree.cget('columns'))
        wanted = self._blank_tail_count()
        index = 0
        while len(self._blank_rows) < wanted:
            iid = f'{self.BLANK_IID_PREFIX}{index}'
            index += 1
            if self.tree.exists(iid):
                # A task really carries this iid (an imported file could
                # name one anything); step past it rather than fail
                continue
            try:
                self.tree.insert('', tk.END, iid=iid, text='',
                                 values=('',) * columns)
            except tk.TclError:
                return
            self._blank_rows.append(iid)
            self._blank_set.add(iid)

    def _grid_resized(self, _event=None):
        """
        Re-count the blank tail once the grid's height settles.

        DEVELOPMENT NOTES:
        ------------------
        Configure fires for width too, and again for every step of a
        resize drag - so the sync waits on the idle queue and only runs
        once however many events piled up. Width changes answer the same
        count, so the settled run is a no-op for them.
        """
        if self._blank_tail_pending:
            return
        self._blank_tail_pending = True

        def settle():
            """One re-count for the whole run of Configure events."""
            self._blank_tail_pending = False
            try:
                if not self.tree.winfo_exists():
                    return
            except tk.TclError:
                return
            self._sync_blank_tail()

        try:
            self.after_idle(settle)
        except tk.TclError:
            self._blank_tail_pending = False

    def _sync_blank_tail(self):
        """
        Grow or trim the drawn tail to what the grid's height now wants.

        Only the tail is touched - the task rows above are left alone, so
        this is cheap enough to run behind every resize. The gutter and
        the chart beside the list are told afterwards, because the row
        count they mirror just changed.
        """
        wanted = self._blank_tail_count()
        if wanted == len(self._blank_rows):
            return

        changed = False
        while len(self._blank_rows) > wanted:
            iid = self._blank_rows.pop()
            self._blank_set.discard(iid)
            try:
                self.tree.delete(iid)
            except tk.TclError:
                return
            changed = True

        columns = len(self.tree.cget('columns'))
        index = len(self._blank_rows)
        while len(self._blank_rows) < wanted:
            iid = f'{self.BLANK_IID_PREFIX}{index}'
            index += 1
            if self.tree.exists(iid):
                continue
            try:
                self.tree.insert('', tk.END, iid=iid, text='',
                                 values=('',) * columns)
            except tk.TclError:
                break
            self._blank_rows.append(iid)
            self._blank_set.add(iid)
            changed = True

        if changed:
            self._refresh_id_gutter()
            self._tell_row_watchers()

    def _materialize_blank(self, item_id) -> Optional[str]:
        """
        Turn a blank tail row into a real row of the plan.

        PARAMETERS:
        -----------
        item_id : str
            The blank row's iid - one of _blank_rows.

        RETURNS:
        --------
        Optional[str]
            The new task's id - the row that was typed into - or None when
            item_id is not a blank row.

        DEVELOPMENT NOTES:
        ------------------
        The tail rows are drawn but hold nothing. Writing into one is the
        decision that makes it real: it becomes a placeholder row of the
        issue #115 sort - an id and a hidden start date, everything else
        still to be chosen - and every blank drawn above it comes with it,
        because a typed-into row sliding up the list to meet the plan
        would read as the row jumping.

        The whole group lands as one undoable step, so Undo takes the rows
        back out of the plan together. The field that was typed is the
        caller's to store on the row afterwards - a second step, which
        undo unwinds first, leaving the empty row it was typed on.
        """
        try:
            index = self._blank_rows.index(item_id)
        except ValueError:
            return None

        count = index + 1
        start = self.project.start_date or datetime.now()
        created = []

        def apply() -> bool:
            """One real empty row for each blank up to the one typed."""
            for _ in range(count):
                task = Task(
                    id=self.project.next_task_id(),
                    name='',
                    task_type='',
                    start_date=start,
                    end_date=None,
                    duration=None,
                )
                self.project.add_task(task)
                created.append(task.id)
            return bool(created)

        if self.project_tracker:
            self.project_tracker.run_as_command(apply, "Add Rows")
        else:
            apply()
        if not created:
            return None

        logger.info("Blank row %s became task %s (%d row(s) added to the "
                    "plan)", item_id, created[-1], len(created))
        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()

        # The typed-into row keeps the reader's place: it is selected and
        # focused where the blank stood, not left off the bottom of a
        # scrolled view.
        target = created[-1]
        try:
            self.tree.selection_set(target)
            self.tree.focus(target)
            self.tree.see(target)
        except tk.TclError:
            pass
        return target

    def _paint_rows(self):
        """
        Give every row its banding and its formatting, in the order shown.

        DEVELOPMENT NOTES:
        ------------------
        A second pass, and it has to be. The banding alternates over the
        rows as they are drawn, and the rows are not inserted in that order:
        the roots go in first and their children follow in later passes, so
        a plan of a phase, its one task and a second root had the phase and
        the nested task both counted even - two touching rows in the same
        shade, with the banding restarting underneath them.

        Walking the tree afterwards asks the widget what the order actually
        is, which is the only thing that knows.
        """
        for index, item in enumerate(self._rows_in_display_order()):
            task = self.project.get_task_by_id(item)
            band = 'oddrow' if index % 2 else 'evenrow'
            if task is None:
                # A blank tail row still wears the banding, so the striping
                # carries unbroken to the bottom of the grid (issue #111)
                if item in self._blank_set:
                    self.tree.item(item, tags=(band,))
                continue
            markers = [tag for tag in self.tree.item(item, 'tags')
                       if not tag.startswith('row_')]
            self.tree.item(item, tags=tuple(
                markers + [band, self._row_tag(task, band)]))

    # ------------------------------------------------------------------
    # The critical path, painted onto the list
    # ------------------------------------------------------------------

    def show_critical_path_rows(self, task_ids) -> int:
        """
        Paint the given rows as critical, and clear any painted before.

        PARAMETERS:
        -----------
        task_ids : Iterable[str]
            The tasks with no float. An empty one turns the highlight off,
            which is what clear_critical_path_rows does.

        RETURNS:
        --------
        int
            How many rows are painted now.

        DEVELOPMENT NOTES:
        ------------------
        Held as ids rather than as rows, so the highlight survives the list
        being rebuilt - which every edit does. The rows are looked up again
        each time they are painted; see _row_tag.

        The tags built for the old answer name colours that have stopped
        being right, so they go the same way a theme change sends them.
        """
        self._critical_task_ids = set(task_ids)
        self._apply_row_tag_colours()
        self._paint_rows()
        return len(self._critical_task_ids)

    def clear_critical_path_rows(self):
        """Take the highlight off, leaving every row as it was drawn."""
        self.show_critical_path_rows(())

    def critical_path_rows_shown(self) -> bool:
        """Whether the highlight is on."""
        return bool(self._critical_task_ids)

    def show_highlighted_rows(self, task_ids) -> int:
        """
        Paint the rows a highlight filter matched, and clear any before.

        PARAMETERS:
        -----------
        task_ids : Iterable[str]
            The tasks the filter answered. An empty one turns the paint
            off, which is what clear_highlight does.

        RETURNS:
        --------
        int
            How many rows are painted now.

        DEVELOPMENT NOTES:
        ------------------
        The same machinery as show_critical_path_rows, wearing the yellow
        of MS Project's Highlight rather than the critical red. Held as ids
        so the paint survives the rebuild every edit causes. A row both
        critical and matched is drawn red - the critical fill wins, see
        _row_tag - so the two can be on at once without one hiding the other.
        """
        self._highlighted_task_ids = set(task_ids)
        self._apply_row_tag_colours()
        self._paint_rows()
        return len(self._highlighted_task_ids)

    def clear_highlight(self):
        """Take the highlight off, leaving every row as it was drawn."""
        self.show_highlighted_rows(())

    def highlighted_rows_shown(self) -> bool:
        """Whether a highlight filter is painting rows."""
        return bool(self._highlighted_task_ids)

    def _rows_in_display_order(self):
        """Every row in the tree, parents before their children."""
        def walk(parent):
            """One level, then everything under it."""
            for item in self.tree.get_children(parent):
                yield item
                yield from walk(item)

        return list(walk(''))
    
    def add_task(self, task: Task):
        """Add a task to the project and update the list."""
        self.project.add_task(task)
        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()
    
    def remove_task(self, task_id: str):
        """Remove a task from the project and update the list with undo support."""
        if self.project_tracker:
            if self.project_tracker.remove_task(task_id):
                self.update_task_list()
                if self.on_project_changed:
                    self.on_project_changed()
        else:
            # Fallback to direct removal
            self.project.remove_task(task_id)
            self.update_task_list()
            if self.on_project_changed:
                self.on_project_changed()
    
    def update_task(self, task: Task):
        """Update a task and refresh the list."""
        self.update_task_list()
        if self.on_project_changed:
            self.on_project_changed()
    
    def select_task(self, task_id: str):
        """
        Select a task in the list.

        DEVELOPMENT NOTES:
        ------------------
        The row's iid is the task ID, so this is a direct lookup. Scanning
        get_children() compared against the item's 'text' and only looked at
        the top level, so selecting a sub-task silently did nothing.
        """
        if not self.tree.exists(task_id):
            return
        self.tree.selection_set(task_id)
        self.tree.see(task_id)
