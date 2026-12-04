"""
The form behind creating and editing a task.

WHY THIS MODULE EXISTS:
======================
Creating a task and editing one show the same form, and TaskFormDialog is it.
The two dialogs that use it are in taskdialogs.py; what they are opened over
is in task_list.py. All three used to be one two-thousand-line module, in
which the form, the two dialogs and the tree they are opened from had nothing
to do with one another beyond sharing a file.

DEVELOPMENT NOTES:
------------------
The checking of the fields as they are filled in is in formcheck.py, mixed in
here as FormChecks.
"""

import copy
import tkinter as tk
from tkinter import ttk
# See gantt_app/views/dialogs.py: native on macOS and Windows, drawn
# to match the application on X11
from gantt_app.views import dialogs as messagebox
from datetime import datetime
from typing import Optional, Callable

import customtkinter as ctk

from gantt_app.views import theme
from gantt_app.core.calendarregistry import describe_week
from gantt_app.core.models import (
    Task, Project, TASK_TYPES, CONTAINER_TYPES,
)
from gantt_app.core.priority import PRIORITY_MENU_ORDER
from gantt_app.utils.undoredo import ProjectStateTracker
from gantt_app.views.modal import grab_when_visible
from gantt_app.views.colorpicker import ColorEntry
from gantt_app.views.datepicker import DateEntry
from gantt_app.views.formcheck import FormChecks
from gantt_app.views.scrollframe import ScrollFrame
from gantt_app.views.dependency_editor import DependencyEditor
from gantt_app.views.assigntask import TaskResourceTab
from gantt_app.views.deliverables_tab import TaskDeliverablesTab
from gantt_app.utils.shortcuts import bind_all as bind_shortcut
from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


#: How long to keep asking for the focus, and how often; see
#: TaskFormDialog._focus_when_visible. The same shape as the grab's retry in
#: gantt_app.views.modal, and for the same reason - a window that has not been
#: mapped yet can be given neither.
FOCUS_ATTEMPTS = 25
FOCUS_RETRY_MS = 40


class TaskFormDialog(FormChecks, ctk.CTkToplevel):
    """
    The task form shared by creating and editing.

    WHY THIS CLASS EXISTS:
    ======================
    Creating a task and editing one show the same form: a name, a type, a
    parent, two dates, a milestone flag, progress, a colour and a Dependency
    tab. That form was written out twice, in two four-hundred-line classes
    whose toggle_milestone, update_progress_label and center_window were
    byte-identical and whose _create_form differed only in what it seeded the
    fields from.

    Every change had to be made twice as a result, and the one time it was
    not, the create dialog kept a reference to a variable the edit dialog had
    already dropped and crashed on every Add Task until it was noticed.

    PARAMETERS:
    -----------
    master : widget
        Window to open over.
    project : Project
        The plan being edited; used for parent lookups and the Dependency tab.
    title : str
        Window title.
    on_save : Optional[Callable]
        Called with the task once it has been written.
    project_tracker : Optional[ProjectStateTracker]
        Undo support, when there is any.

    DEVELOPMENT NOTES:
    ------------------
    Subclasses set their seed attributes and then call _create_form() and
    center_window() themselves, rather than the base calling them. A Tk widget
    is only half-built until its own __init__ has run, so a base class that
    built the form would be reading attributes the subclass had not set yet.

    Rows are placed by a running counter rather than by hand-counted indices.
    The create dialog worked its out with

        row_offset = 3 if parent or type == "Sub-Task" or not milestone else 2

    which had to be re-derived by anyone adding a field.
    """

    #: The size the window opens at. Its width is MINIMUM_SIZE's: a WINDOW_GEOMETRY
    #: narrower than the minimum is silently widened to it by the window
    #: manager, which left center_window placing the window from a width it
    #: was never given and every dialog opening off centre.
    WINDOW_GEOMETRY = "980x660"
    MINIMUM_SIZE = (860, 520)
    DATE_FORMAT = '%Y-%m-%d'


    #: Width of the buttons along the bottom.
    #:
    #: Given explicitly because CTkButton defaults to 140 and only the two
    #: with the longest labels had been set: Close came out wider than
    #: Save & Close, so the row's widths ran backwards against the length of
    #: what was written on them.
    #:
    #: Four at ACTION_WIDTH plus one at DELETE_WIDTH, with their padding and
    #: the frame's, come to 670 - inside MINIMUM_SIZE, so nothing is clipped when
    #: the dialog is squeezed as far as it goes.
    ACTION_WIDTH = 120
    DELETE_WIDTH = 100

    #: How a field looks when it is the user's to fill in, and when the form
    #: is working it out for them.
    #:
    #: A disabled CustomTkinter box is only very slightly paler than a live
    #: one, so the end date - greyed out because the scheduling mode is
    #: deriving it - looked exactly like the start date you are meant to
    #: type in. A shaded background and a grey caption is how every other
    #: form says a field is not yours to fill.
    #: (light, dark) pairs, from gantt_app.views.theme. Written as single strings
    #: these were used in both appearances, so the form that read perfectly
    #: in light turned into near-black labels on a near-black panel in dark.
    FIELD_BG = theme.FIELD_BG
    FIELD_BG_DISABLED = theme.FIELD_BG_DISABLED
    FIELD_TEXT = theme.FIELD_TEXT
    FIELD_TEXT_DISABLED = theme.FIELD_TEXT_DISABLED

    #: The field grid is six columns: three pairs of label and field.
    #:
    #: Short fields that belong together share a row - a start beside a
    #: finish, a percentage beside a status beside a priority. One column of
    #: a dozen rows made the form taller than most screens and left two
    #: thirds of every row empty.
    #:
    #: Two of the three pairs are the common case, and they take the first
    #: two so the fields stay beside each other; the outer pair is there for
    #: the one row that holds three. See _cell.
    FIELD_COLUMNS = 6

    #: Where a field sits on its row.
    #:
    #: LEFT opens a row, THIRD may take the middle of it and RIGHT closes
    #: it; FULL runs across all six columns. A field that is not built - a
    #: milestone has no end date - leaves the rest of the row empty rather
    #: than pulling the next field up into a row it does not belong on.
    #:
    #: HALF takes a whole row and puts the widget in the left field column
    #: alone, anchored west at MENU_WIDTH rather than stretched. For a
    #: dropdown: a menu stretched across the form is a control several times
    #: wider than the longest thing it can say, and it grew with the window,
    #: so the mismatch got worse the more room there was. Unlike LEFT it
    #: does not open the row for a RIGHT to fill - nothing belongs beside
    #: these - so the half beside it stays empty.
    LEFT, RIGHT, FULL, HALF, THIRD = 'left', 'right', 'full', 'half', 'third'

    #: How wide a HALF dropdown is drawn, whatever the window does.
    #:
    #: Enough for the longest thing any of the three says - "Start date is
    #: calculated", "Project Default (Mon-Fri)" - and no more. One width for
    #: all three rather than each sized to its own longest option: they sit
    #: in three different sections and a ragged right edge down the form
    #: reads worse than a little slack after "Rounded".
    #:
    #: A named calendar can of course be called something longer than this.
    #: The menu keeps its width and the label is what gives, which is the
    #: trade this makes deliberately.
    MENU_WIDTH = 260

    #: Colour a new row starts on, by what is being created.
    DEFAULT_COLORS = {
        'Phase': "#2ecc71",        # Green
        'Task': "#1f6aa5",         # Blue, the button accent
        'Milestone': "#f39c12",    # Orange
    }

    def __init__(self, master, project: Project, title: str,
                 on_save: Callable[[Task], None] = None,
                 project_tracker: ProjectStateTracker = None):
        super().__init__(master)

        self.project = project
        self.on_save = on_save
        self.project_tracker = project_tracker

        self.title(title)
        self.geometry(self.WINDOW_GEOMETRY)
        # The Dependency tab needs this much to keep its Add button on screen
        self.minsize(*self.MINIMUM_SIZE)
        self.transient(master)
        # Deferred: grabbing before the window is mapped fails on X11
        grab_when_visible(self)
        self.protocol("WM_DELETE_WINDOW", self.cancel)

        self._row = 0
        #: A row that has been started and is not full yet; see _cell
        self._open_row = None
        #: Whether the open row's middle pair has been taken, which decides
        #: where the field that closes the row goes; see _cell
        self._row_has_third = False
        self._prepare_checks()

        #: The caption beside each field, so greying a field out greys what
        #: it is called; see _field and _set_field_enabled
        self._field_labels = {}

        # Guards _recalculate_schedule against the box it writes to setting
        # it off again; see "Working the calculated field out" below
        self._recalculating = False


    # ------------------------------------------------------------------
    # What the fields start on
    # ------------------------------------------------------------------

    def form_template(self) -> Task:
        """
        The task whose values the fields open on.

        RETURNS:
        --------
        Task
            For an edit that is the task itself; for a creation it is a
            stand-in carrying the defaults.

        DEVELOPMENT NOTES:
        ------------------
        One object rather than a field-by-field set of hooks. Every field but
        the name comes off it, and so does the Dependency tab - the create
        dialog was already building a stand-in task for that tab, so this is
        the same object doing both jobs instead of two that had to agree.
        """
        raise NotImplementedError

    def seed_name(self) -> str:
        """
        Text for the name box.

        Not taken from the template: the stand-in the create dialog is
        seeded with carries a placeholder name, while a new task starts with
        the box empty - and may be saved that way. See issue #3.
        """
        return ""

    def seed_type_locked(self) -> bool:
        """Whether the type menu is fixed."""
        return False

    def _chosen_task_type(self) -> str:
        """
        The type the form is currently set to.

        DEVELOPMENT NOTES:
        ------------------
        The menu rather than the task behind it, so choosing Phase greys the
        boxes a Phase does not own straight away. Read off the template, these
        answered for the type the task was *saved* as: a task switched to Phase
        kept live date boxes until it had been saved and reopened.

        Falls back to the template while the form is still being built, and for
        the create dialog's milestone form, which has no type menu at all.
        """
        variable = getattr(self, 'task_type_var', None)
        chosen = variable.get() if variable is not None else ''
        return chosen or self.form_template().task_type

    def _should_show_dates(self) -> bool:
        """Whether date fields should be shown and editable."""
        return self._chosen_task_type() not in CONTAINER_TYPES

    def _should_show_duration(self) -> bool:
        """Whether duration field should be shown and editable."""
        # A milestone's is 0, and typing one is how the flag comes off
        # (issue #73) - so it stays editable on a milestone.
        return self._chosen_task_type() not in CONTAINER_TYPES

    def _should_show_progress(self) -> bool:
        """Whether progress field should be shown and editable."""
        template = self.form_template()
        if not template.can_edit_progress:
            return False
        # A row holding children takes its figure from them whatever its
        # type - a task group is not a Phase, but the roll-up would still
        # overwrite a number typed here (issue #65). The grid's own cell
        # editor asks the same question; see DragDropTaskList.
        return not self.project.get_subtasks(template.id)

    def seed_has_end(self) -> bool:
        """Whether an end date box is shown at all."""
        return True

    def seed_parent(self) -> Optional[Task]:
        """The parent named on the form, if any."""
        parent_id = self.template.parent_task_id
        return self.project.get_task_by_id(parent_id) if parent_id else None

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def _next_row(self) -> int:
        """The next free row in the field grid."""
        row = self._row
        self._row += 1
        return row

    def _heading(self, parent, text: str, rule: bool = False):
        """
        A section title on a row of its own, optionally under a rule.

        PARAMETERS:
        -----------
        rule : bool
            Draw a separator above the title. The title goes below the line,
            not beside it: a heading sharing a row with the first field of
            its section reads as that field's label.

        RETURNS:
        --------
        CTkLabel
            The title, for a caller that wants to reach it again.
        """
        if rule:
            ttk.Separator(parent, orient=tk.HORIZONTAL).grid(
                row=self._next_row(), column=0,
                columnspan=self.FIELD_COLUMNS, sticky=tk.EW, pady=(7, 0))

        title = ctk.CTkLabel(parent, text=text, anchor=tk.W,
                             font=ctk.CTkFont(size=13, weight='bold'))
        title.grid(row=self._next_row(), column=0,
                   columnspan=self.FIELD_COLUMNS, sticky=tk.W,
                   pady=(6 if rule else 2, 1))
        return title

    def _cell(self, where: str):
        """
        The row and label column the next field goes in.

        RETURNS:
        --------
        tuple[int, int, int]
            The row, the column its label takes, and how many columns its
            widget spans.

        DEVELOPMENT NOTES:
        ------------------
        A LEFT opens a row, a THIRD may take the middle of it, and a RIGHT
        closes it. Only the RIGHT and the THIRD join a row already open;
        everything else starts a new one, which is what keeps a field that
        was not built - a milestone has no end date - from pulling the next
        one up into a row it does not belong on.

        Where the RIGHT lands depends on whether a THIRD took the middle,
        which is what _row_has_third is for. A pair sits at the first two
        column pairs and leaves the outer one empty, so the two fields stay
        beside each other rather than being pushed to opposite edges with a
        hole between them; a trio uses all three.
        """
        if where in (self.THIRD, self.RIGHT) and self._open_row is not None:
            row = self._open_row
            if where == self.THIRD:
                self._row_has_third = True
                return row, 2, 1
            self._open_row = None
            column = 4 if self._row_has_third else 2
            self._row_has_third = False
            return row, column, 1

        row = self._next_row()
        if where == self.LEFT:
            self._open_row = row
            self._row_has_third = False
            return row, 0, 1

        self._open_row = None
        self._row_has_third = False
        if where in (self.RIGHT, self.THIRD):
            return row, 2, 1
        if where == self.HALF:
            return row, 0, 1
        return row, 0, self.FIELD_COLUMNS - 1

    def _field(self, parent, label: str, widget=None,
               sticky=tk.EW, label_sticky=tk.W, where=None) -> int:
        """
        Put a labelled widget on the grid and return the row it took.

        PARAMETERS:
        -----------
        where : str
            LEFT, THIRD, RIGHT, FULL or HALF; see those constants. FULL by
            default, which is what a field with nothing to sit beside wants.

        The label is remembered against its widget, so that greying a field
        out can grey what it is called as well - see _set_field_enabled.
        """
        where = where or self.FULL
        row, column, span = self._cell(where)

        if where == self.HALF:
            # Held to its own width rather than filling the column, so the
            # window growing does not stretch it; see MENU_WIDTH
            sticky = tk.W
            try:
                widget.configure(width=self.MENU_WIDTH)
            except (AttributeError, tk.TclError, ValueError):
                logger.debug("Could not set the width of %s", label)

        caption = ctk.CTkLabel(parent, text=label)
        caption.grid(row=row, column=column, sticky=label_sticky, pady=2,
                     padx=(15, 0) if column else 0)
        if widget is not None:
            widget.grid(row=row, column=column + 1, columnspan=span,
                        sticky=sticky, pady=2)
            self._field_labels[widget] = caption
            # Painted as it goes in, so every box on the form is coloured by
            # the same rule rather than only the ones something greys out
            self._paint_field(widget)
        return row

    def _set_field_enabled(self, widget, enabled: bool):
        """
        Let a field be filled in, or stop it, and paint it to say which.

        PARAMETERS:
        -----------
        widget : widget
            The box, menu or tick box on the row.
        enabled : bool
            False greys the row and stops it taking input.

        DEVELOPMENT NOTES:
        ------------------
        A DateEntry passes state on to the box and the calendar button it is
        made of; see datepicker.DateEntry.configure.
        """
        if widget is None:
            return

        try:
            widget.configure(state=tk.NORMAL if enabled else tk.DISABLED)
        except (tk.TclError, ValueError):
            logger.debug("Could not set the state of %s", widget)

        self._paint_field(widget, enabled)

    def _paint_field(self, widget, enabled: Optional[bool] = None):
        """
        Colour a field to say whether it is the user's to fill in.

        PARAMETERS:
        -----------
        widget : widget
            The box, menu or tick box on the row.
        enabled : Optional[bool]
            Left out, it is read off the widget - so painting a field never
            changes whether it can be typed in, only how it looks.

        DEVELOPMENT NOTES:
        ------------------
        Every field is painted, not only the ones something disables. A
        disabled CustomTkinter box is barely paler than a live one, so the
        end date being derived for you looked exactly like the start date
        you are meant to type; and painting only the greyed ones left the
        rest on the toolkit's own theme colours, so two live boxes on the
        same form could be different shades of white.

        The caption goes with the box. That is what the eye reads first, and
        a grey label over a shaded box is how every other form says a field
        is not yours to fill in.
        """
        if widget is None:
            return

        if enabled is None:
            enabled = self._field_is_live(widget)

        entry = self._entry_of(widget)
        if isinstance(entry, (ctk.CTkEntry, ctk.CTkTextbox)):
            try:
                entry.configure(
                    fg_color=(self.FIELD_BG if enabled
                              else self.FIELD_BG_DISABLED),
                    text_color=(self.FIELD_TEXT if enabled
                                else self.FIELD_TEXT_DISABLED),
                )
            except (tk.TclError, ValueError):
                logger.debug("Could not shade %s", widget)

        caption = self._field_labels.get(widget)
        if caption is not None:
            caption.configure(text_color=(self.FIELD_TEXT if enabled
                                          else self.FIELD_TEXT_DISABLED))

    def _field_is_live(self, widget) -> bool:
        """
        Whether a field can be typed in as it stands.

        Read off the widget rather than worked out again, so that painting a
        field cannot quietly re-enable one that was built disabled - the
        type menu on a sub-task being the one that would have noticed.
        """
        try:
            return str(self._entry_of(widget).cget('state')) != tk.DISABLED
        except (tk.TclError, ValueError, AttributeError):
            return True

    def _create_form(self):
        """
        Build the whole dialog: both tabs and the button row.

        DEVELOPMENT NOTES:
        ------------------
        The button row is packed last and stays the final child of the
        window, which is how it is found again.
        """
        self.template = self.form_template()

        self.tabs = ctk.CTkTabview(self, command=self._on_tab_changed)
        self.tabs.add("General")
        self.tabs.add("Advanced")
        self.tabs.add("Notes")
        self.tabs.add("Dependency")
        self.tabs.add("Resource")
        self.tabs.add("Deliverables")

        # The notes have a tab to themselves.
        #
        # They were the last row of the field grid once, so a box meant for
        # paragraphs sat under everything else at the height of one, and
        # then a column beside the fields - which gave it the height it
        # wanted but took half the width of the form from the fields to do
        # it, on every edit, whether or not the task had any notes at all.
        # A tab costs the fields nothing and gives the notes the whole
        # window when they are what you came for.
        general = self.tabs.tab("General")

        scroller = ScrollFrame(general)
        main_frame = scroller.content
        # The two field columns a pair uses share what is left after the
        # labels, and share it evenly, so a start date and a finish date
        # beside it are the same size as each other.
        #
        # The third pair, which only the Progress row reaches, is left
        # without weight on purpose: it holds a dropdown drawn at its own
        # width, and giving it a share would open a gap in the middle of
        # every row that has only two fields on it.
        main_frame.columnconfigure(1, weight=1, uniform='field')
        main_frame.columnconfigure(3, weight=1, uniform='field')

        self._build_general(main_frame)
        scroller.pack(fill=tk.BOTH, expand=True, padx=5, pady=(5, 0))
        self._build_advanced_tab(self.tabs.tab("Advanced"))
        self._build_details(self.tabs.tab("Notes"))
        self._build_problem_line(general)
        self._build_dependency_tab()
        self._build_resource_tab(self.tabs.tab("Resource"))
        self.resource_tab.set_values(self.template)
        self._build_deliverables_tab(self.tabs.tab("Deliverables"))
        self._build_buttons()

        # Packed once the form inside it is finished; see below
        self.tabs.pack(fill=tk.BOTH, expand=True, padx=15, pady=(10, 4))

        self._watch_fields()
        self._watch_type()
        self._check_fields()
        self._focus_when_visible()

    def _focus_when_visible(self, attempt: int = 0):
        """
        Put the cursor in the Name box once the window is up.

        PARAMETERS:
        -----------
        attempt : int
            Retry counter; callers leave this at its default.

        DEVELOPMENT NOTES:
        ------------------
        The form opened with nothing focused at all - focus_get() answered
        None - so the first thing typed went nowhere and the Name field read
        as one that could not be edited. That it worked at all depended on
        the reader clicking into a box first, and on the window manager
        having given the window keyboard focus by then, which is what made
        it look intermittent.

        Deferred and retried for the same reason the grab is; see
        gantt_app.views.modal. Focus asked for before the window manager has
        mapped the window is given away again as it maps, so asking early is
        the same as not asking. The name is where a form is filled in from,
        and where a reader who opened it to correct a typo is already
        looking.

        Never raises: a form nobody can type into yet is a great deal better
        than one that failed to open.
        """
        entry = getattr(self, 'name_entry', None)
        if entry is None:
            return

        try:
            if not self.winfo_exists() or not entry.winfo_exists():
                return
            if self.winfo_viewable():
                entry.focus_set()
                return
        except tk.TclError:
            return

        if attempt >= FOCUS_ATTEMPTS:
            logger.debug("The form never became viewable; nothing focused")
            return

        try:
            self.after(FOCUS_RETRY_MS, self._focus_when_visible, attempt + 1)
        except tk.TclError:
            pass

    def _build_general(self, frame):
        """
        Lay out the General tab with fields grouped by function.
        
        DEVELOPMENT NOTES:
        ------------------
        Four titled sections, in the order somebody reads them: what the row
        is, when it happens, which week it is scheduled against, and how it
        is drawn. The notes are not here - they have a tab of their own.

        Every section but the first is ruled off. Basic Information opens
        the tab, where the top of the panel already does the dividing.

        The scheduling menu comes first in its section, above the start
        date, because it says which of the three boxes under it the form
        fills in. Read after them it explained a shaded box the user had
        already tried to type in.
        """
        self._heading(frame, "Basic Information")
        self.name_entry = ctk.CTkEntry(frame)
        self._field(frame, "Name:", self.name_entry)
        self.name_entry.insert(0, self.seed_name())
        # Under the title, free text: a short tag shown beside the name on
        # the task grid (issue #52)
        self.label_entry = ctk.CTkEntry(frame)
        self._field(frame, "Label:", self.label_entry)
        self.label_entry.insert(0, self.template.label or '')
        self._build_type(frame)
        self._build_identity(frame)
        self._build_parent(frame)
        self._build_progress(frame)
        self._build_status(frame)
        self._build_priority(frame)

        self._heading(frame, "Schedule", rule=True)
        self._build_dates(frame)
        self._build_duration(frame)
        self._build_milestone(frame)

        # Now that all three of them exist. _update_field_states stands
        # aside while the form is still being built, so the earlier calls
        # no longer reach anything.
        self._update_field_states()

        # Titles itself, since it is not built at all in a plan that has no
        # named calendars - and a heading over nothing is worse than no
        # heading
        self._build_working_calendar(frame)

        self._heading(frame, "Gantt Chart Display", rule=True)
        self._build_show_in_timeline(frame)
        self._build_shape(frame)
        self._build_color(frame)

    def _build_identity(self, frame):
        """Show the task ID. Only an existing task has one."""

    def _build_type(self, frame):
        """The Task Type menu with all available types."""
        self.task_type_var = ctk.StringVar(value=self.template.task_type)
        self.task_type_menu = ctk.CTkOptionMenu(
            frame, variable=self.task_type_var, values=list(TASK_TYPES),
            state=tk.DISABLED if self.seed_type_locked() else tk.NORMAL,
        )
        self._field(frame, "Type:", self.task_type_menu, where=self.LEFT)

    def _watch_type(self):
        """
        Re-apply which boxes are live when the type changes.

        DEVELOPMENT NOTES:
        ------------------
        Attached once the form is built rather than in _build_type, which the
        create dialog replaces with one of its own - the trace would have gone
        with it, and only the edit dialog would have kept up.

        A row with children takes its dates and its length from the work
        inside it, so those boxes stop being the user's the moment the type is
        chosen rather than the next time the form happens to update.
        """
        variable = getattr(self, 'task_type_var', None)
        if variable is None:
            return                      # a milestone has no type menu
        variable.trace_add("write", lambda *_args: self._update_field_states())

    def _build_parent(self, frame):
        """Name the parent, or offer a choice of one."""
        parent = self.seed_parent()
        if parent is not None:
            self.parent_label = ctk.CTkLabel(frame, text=parent.name)
            self._field(frame, "Parent Task:", self.parent_label,
                        sticky=tk.W)

    def _build_dates(self, frame):
        """The start and end boxes, each with a calendar behind it."""
        # Check if dates should be editable for this task type
        dates_editable = self._should_show_dates()
        
        self.start_date_entry = DateEntry(frame,
                                          date=self.template.start_date)
        self._field(frame, "Start Date:", self.start_date_entry,
                    where=self.LEFT)
        
        # A container takes its dates from the work inside it
        if not dates_editable:
            self._set_field_enabled(self.start_date_entry, False)

        if not self.seed_has_end():
            self.end_date_entry = None
            return

        self.end_date_entry = DateEntry(frame, date=self.template.end_date)
        self._field(frame, "End Date:", self.end_date_entry,
                    where=self.RIGHT)

        # A container is bracketed by whatever is under it. A milestone's
        # end is its start, but the box stays live - typing a later date
        # is how the flag comes off (issue #73).
        if not dates_editable:
            self._set_field_enabled(self.end_date_entry, False)

    def _build_milestone(self, frame):
        """
        The milestone switch, on when a milestone is being created.

        DEVELOPMENT NOTES:
        ------------------
        A switch rather than a tick box. This is not a form the reader
        fills in and submits: flicking it empties the end date and greys it
        out there and then, which is a setting being turned on rather than
        a box being ticked, and a switch is what says so.

        The switch is told what to show rather than left to work it out
        from the variable it was handed. CustomTkinter decides the opening
        state by comparing the variable against its onvalue, which is the
        number 1 against a BooleanVar holding True - a comparison that
        holds in CPython but is the library's business, not ours, and
        differs between its versions. Choosing Create Milestone and finding
        the switch off is the sort of thing that follows.

        Kept as milestone_check: every other part of the form and the tests
        reach it by that name, and CTkSwitch answers select, deselect and
        get exactly as the tick box did.
        """
        self.is_milestone_var = ctk.BooleanVar(
            value=self.template.is_milestone)
        self.milestone_check = ctk.CTkSwitch(
            frame, text="", variable=self.is_milestone_var,
            command=self.toggle_milestone,
        )
        if self.template.is_milestone:
            self.milestone_check.select()
        else:
            self.milestone_check.deselect()
        self._field(frame, "Is Milestone:", self.milestone_check,
                    sticky=tk.W, where=self.RIGHT)

    def _build_color(self, frame):
        """The color picker with Choose and Default buttons."""
        self.color_entry = ColorEntry(frame, color=self.template.color)
        self._field(frame, "Bar color:", self.color_entry,
                    sticky=tk.W, label_sticky=tk.NW)

    def _update_field_states(self):
        """
        Grey out only the boxes the task type genuinely forbids.

        DEVELOPMENT NOTES:
        ------------------
        Start, end and duration are all the user's to type now that the
        scheduling-options mode is gone (issue #31): changing any one settles
        the other two on Save, by the rules in Project.reconcile_schedule.
        What stays greyed is what the type forbids - a row with children takes
        its dates and its length from the work beneath it. A milestone's
        boxes stay live: the end is its start and the duration is 0, but
        typing into either is how the flag comes off (issue #73).

        Each field is worked out as one answer and set once, rather than being
        enabled and then disabled again - which flickered, and left the shading
        of a field depending on which rule spoke last.
        """
        if getattr(self, 'duration_entry', None) is None:
            return                      # the form is still being built

        dates_editable = self._should_show_dates()

        for widget in (self.start_date_entry, self.end_date_entry,
                       self.duration_entry):
            if widget is None:
                continue

            enabled = True
            if widget in (self.start_date_entry, self.end_date_entry):
                enabled = dates_editable
            if widget is self.duration_entry:
                enabled = self._should_show_duration()

            self._set_field_enabled(widget, enabled)

        # And the percentage beside them: a leaf retyped to Phase rolls
        # its figure up from below, so the box has to grey with the rest.
        progress = getattr(self, 'progress_entry', None)
        if progress is not None:
            self._set_field_enabled(progress, self._should_show_progress())

    # ------------------------------------------------------------------
    # The schedule fields
    # ------------------------------------------------------------------
    #
    # DEVELOPMENT NOTES:
    # ------------------
    # Start, end and duration are three plain boxes with no mode over them
    # (issue #31). The form does not derive one from the others as they are
    # typed; it stores what is entered and reconciles the three on Save, by
    # the rules in Project.reconcile_schedule - a new duration moves the end,
    # a new end moves the start, and a new start is pinned with a Start No
    # Earlier Than. Durations are inclusive working days, as everywhere else.

    def _build_working_calendar(self, frame):
        """
        The calendar this task follows, which may not be the plan's.

        DEVELOPMENT NOTES:
        ------------------
        The menu holds readable names; the ids are kept beside it in
        _calendar_ids, because two calendars may be called the same thing
        while their ids cannot be - see CalendarRegistry.make_id - and a
        lookup by label would pick whichever was added first.

        Nothing is built when the plan has no named calendars. A dropdown
        whose only entry is "Project Default" is a control that cannot be
        used, and it would sit in the middle of the scheduling group of every
        form in a plan that never opened the calendar registry.
        """
        options = self.project.calendars.options()
        if len(options) <= 1:
            self.calendar_var = None
            return

        #: Label to calendar id, for reading the menu back.
        self._calendar_ids = {}
        labels = []
        for calendar_id, name in options:
            calendar = self.project.calendars.resolve(calendar_id,
                                                      self.project.plan_calendar())
            label = f"{name} ({describe_week(calendar)})"
            self._calendar_ids[label] = calendar_id
            labels.append(label)

        current = self.template.calendar_id
        active = labels[0]
        for label, calendar_id in self._calendar_ids.items():
            if calendar_id == current and calendar_id is not None:
                active = label
                break

        self.calendar_var = ctk.StringVar(value=active)
        self.calendar_menu = ctk.CTkOptionMenu(frame, variable=self.calendar_var,
                                               values=labels)
        # A schedule choice rather than a section of its own: it joins the
        # dates and duration under Schedule, which is where a reader goes
        # looking for it (issue #75).
        self._field(frame, "Working calendar:", self.calendar_menu,
                    where=self.HALF)

        # The dates follow the moment the calendar changes, without waiting
        # for Save: picking a weekend-only calendar for a task starting on a
        # Thursday should show it moving to the Saturday there and then.
        self.calendar_var.trace_add("write", self._on_calendar_changed)

    def _on_calendar_changed(self, *_args):
        """
        Move the task onto the new calendar, and show where it lands.

        DEVELOPMENT NOTES:
        ------------------
        The start is rolled forward onto a working day: picking a weekend-only
        calendar for a task starting on a Thursday should show it moving to the
        Saturday there and then. The reconciliation on Save works the end and
        the length out from wherever the start ends up.
        """
        if self._recalculating:
            return
        if getattr(self, 'start_date_entry', None) is None:
            return                      # the form is still being built

        start = self._read_date(self.start_date_entry)
        if start is not None:
            moved = self.working_calendar.get_next_working_day(start)
            if moved != start:
                self._recalculating = True
                try:
                    self._write_date(self.start_date_entry, moved)
                finally:
                    self._recalculating = False

        # The Advanced tab's resource-calendar override only answers while a
        # named calendar is chosen, so it follows this dropdown.
        tab = getattr(self, 'advanced_tab', None)
        if tab is not None:
            tab.set_ignores_calendars_enabled(
                self.chosen_calendar_id() is not None)

        # The length is kept and the end re-walked from wherever the start
        # ended up, so a task pushed onto a Monday still holds its days.
        self._apply_live_rule('duration')

    def chosen_calendar_id(self) -> Optional[str]:
        """
        The calendar id the form is set to, or None for the plan's own.

        None as well when the plan has no named calendars, so a caller can
        write it onto a task without asking whether the control was built.
        """
        variable = getattr(self, 'calendar_var', None)
        if variable is None:
            return None
        return self._calendar_ids.get(variable.get())

    @property
    def working_calendar(self):
        """
        The calendar the form's date arithmetic goes through.

        The one the task follows: the plan's own unless the working-calendar
        menu names another, so the dates the form writes are the dates the
        scheduler would have worked out for itself. A plan imported from a
        file that declared its holidays gets them here too.
        """
        return self.project.calendars.resolve(self.chosen_calendar_id(),
                                              self.project.plan_calendar())

    def _recalculate_schedule(self, *_args):
        """
        Re-run the live field checks after a schedule box changes.

        Kept as the check-only endpoint for callers that are not settling one
        field against the others - the create reader, and the form's own
        validity pass.
        """
        if self._recalculating:
            return
        if getattr(self, 'duration_entry', None) is None:
            return                      # the form is still being built
        self._check_fields()

    def _apply_live_rule(self, field: str):
        """
        Settle the other two schedule boxes as one of the three is typed.

        PARAMETERS:
        -----------
        field : str
            Which box changed - 'start_date', 'end_date' or 'duration'.

        DEVELOPMENT NOTES:
        ------------------
        The editing rules of issue #31, shown live as they will be saved: a
        new duration moves the end (start held), a new end moves the start
        (duration held), and a new start leaves the length to follow (end
        held) - the Start No Earlier Than that a start edit also sets is
        applied on Save, not on every keystroke. Silent about half-typed dates,
        which is what typing one looks like; _read_schedule / reconcile have
        the last word when Save is pressed. The re-entry guard stops the box
        this writes from setting the rule off again.
        """
        if self._recalculating:
            return
        if getattr(self, 'duration_entry', None) is None:
            return                      # the form is still being built

        milestone = self.is_milestone_var.get()
        if field == 'duration':
            milestone = self._sync_milestone_from_duration(milestone)

        self._recalculating = True
        try:
            if milestone:
                self._settle_milestone_schedule(field)
            else:
                self._settle_task_schedule(field)
        except (tk.TclError, ValueError, OverflowError):
            logger.debug("Nothing to settle the schedule from yet")
        finally:
            self._recalculating = False

        self._check_fields()

    def _sync_milestone_from_duration(self, milestone: bool) -> bool:
        """Keep the milestone switch in step with a typed length."""
        try:
            length = self._typed_duration()
        except ValueError:
            return milestone
        if length is None:
            return milestone
        if length > 0 and milestone:
            self.is_milestone_var.set(False)
            self.milestone_check.deselect()
            self._update_field_states()
            return False
        if length == 0 and not milestone:
            self.is_milestone_var.set(True)
            self.milestone_check.select()
            self._update_field_states()
            return True
        return milestone

    def _settle_milestone_schedule(self, field: str) -> None:
        """A moment ends where it starts; the end box just shows it."""
        if field != 'start_date':
            return
        start = self._read_date(self.start_date_entry)
        if start is not None:
            self._write_date(self.end_date_entry, start)

    def _settle_task_schedule(self, field: str) -> None:
        """Apply the live duration/start/end rule for ordinary work."""
        calendar = self.working_calendar
        if field == 'duration':
            self._settle_end_from_duration(calendar)
        elif field == 'end_date':
            self._settle_start_from_end(calendar)
        elif field == 'start_date':
            self._settle_duration_from_span(calendar)

    def _settle_end_from_duration(self, calendar) -> None:
        """Move the end when a new duration is typed."""
        start = self._read_date(self.start_date_entry)
        length = self._typed_duration()
        if start is not None and length:
            self._write_date(self.end_date_entry,
                             calendar.add_working_days(start, length))

    def _settle_start_from_end(self, calendar) -> None:
        """Move the start when a new end is typed."""
        end = self._read_date(self.end_date_entry)
        length = self._typed_duration()
        if end is not None and length:
            self._write_date(
                self.start_date_entry,
                calendar.subtract_working_days(end, length))

    def _settle_duration_from_span(self, calendar) -> None:
        """Count the span when a new start is typed."""
        start = self._read_date(self.start_date_entry)
        end = self._read_date(self.end_date_entry)
        if start is not None and end is not None:
            length = calendar.working_days_between(start, end)
            if length >= 1:
                self.duration_var.set(str(length))

    def _typed_duration(self) -> Optional[int]:
        """
        The number in the duration box, or None when it is not the user's.

        RAISES:
        -------
        ValueError
            When there is something in the box that is not a whole number of
            days, or is not a length a task could have.

        DEVELOPMENT NOTES:
        ------------------
        A greyed-out box is not read. A row with children takes its
        length from the work inside them, and Task.duration_days answers 0
        for both - so the form read a length of nought days out of a box its
        own rules had disabled, and refused to create either of them for
        being shorter than a day.
        """
        if str(self.duration_entry.cget('state')) == tk.DISABLED:
            return None

        text = self.duration_entry.get().strip()
        if not text:
            return None
        try:
            days = int(text)
        except ValueError:
            raise ValueError(
                "Write the duration as a whole number of days."
            ) from None
        if days < 0:
            raise ValueError("A task cannot last less than nought days.")
        return days

    def _typed_progress(self) -> int:
        """
        The percentage in the progress box, or 0 when it is empty.

        RAISES:
        -------
        ValueError
            When it is not a percentage.

        DEVELOPMENT NOTES:
        ------------------
        int() is not left to raise on its own here. Its complaint - "invalid
        literal for int() with base 10: 'half'" - was going into the dialog
        the user sees, which tells them what Python was doing rather than
        what they should type.
        """
        text = self.progress_entry.get().strip()
        if not text:
            return 0
        try:
            progress = int(text)
        except ValueError:
            raise ValueError(
                "Write the progress as a whole number from 0 to 100."
            ) from None
        if not 0 <= progress <= 100:
            raise ValueError("Progress runs from 0 to 100.")
        return progress

    def _read_schedule(self):
        """
        The start, end and length a newly created task should hold.

        RETURNS:
        --------
        tuple
            (start, end, duration). The end is taken from its box, or worked
            out from the start and the duration when only those were given -
            a create has no earlier value to reconcile against, so it just
            settles what was entered (issue #31).

        RAISES:
        -------
        ValueError
            When a box the user fills in cannot be read, or the three do not
            describe a task that lasts at least a day.

        DEVELOPMENT NOTES:
        ------------------
        The length that comes back is working days, which is what the task
        stores. A span falling entirely on a weekend holds no work at all, and
        is refused rather than saved as a task of nought days - a start date on
        a Saturday is what puts a task there, and the form says so instead of
        quietly moving it.
        """
        self._recalculate_schedule()

        start = self._typed_date(self.start_date_entry, "start date")
        if start is None:
            raise ValueError("Enter a start date.")

        if self.is_milestone_var.get():
            return start, start, 0

        end = self._typed_date(self.end_date_entry, "end date")
        length = self._typed_duration()

        if length == 0:
            # Nought days is a moment, not a length (issue #73)
            return start, start, 0
        if end is None and length is not None:
            end = self.working_calendar.add_working_days(start, length)
        if end is None:
            return start, None, None
        if end < start:
            raise ValueError("The end date falls before the start date.")

        worked = self.working_calendar.working_days_between(start, end)
        if worked < 1:
            raise ValueError(
                "The task falls entirely on non-working days. Start it on a "
                "working day, or give it a longer span."
            )

        return start, end, worked

    def _typed_schedule(self):
        """
        The start, end and duration exactly as typed, for reconciling an edit.

        RETURNS:
        --------
        tuple
            (start, end, duration) read straight from the boxes - end and
            duration are None where the box is empty or the type has none. The
            three are not derived from one another here: which one the user
            changed is what Project.reconcile_schedule reads them for, so each
            has to come back as it was left (issue #31).

        RAISES:
        -------
        ValueError
            When the start, or a filled date box, cannot be read.
        """
        start = self._typed_date(self.start_date_entry, "start date")
        if start is None:
            raise ValueError("Enter a start date.")
        if self.is_milestone_var.get():
            return start, start, 0
        end = self._typed_date(self.end_date_entry, "end date")
        duration = self._typed_duration()
        return start, end, duration

    def _field_edited(self, key):
        """
        Note the change and settle the schedule against the edited date.

        A change this made itself is not one to answer: _apply_live_rule
        writes the box it derives, and treating its own writes as the user's
        would have the form chasing a box it is halfway through filling in.
        """
        if self._recalculating:
            return
        super()._field_edited(key)
        self._apply_live_rule(key)

    def _build_duration(self, frame):
        """
        The duration entry field.

        DEVELOPMENT NOTES:
        ------------------
        Watched through a variable, like the checked fields in formcheck, so
        the live validity checks run as the duration is typed. The value is
        set before the trace is attached, so seeding the box does not fire a
        check before the rest of the form exists.
        """
        # Check if duration should be editable for this task type
        duration_editable = self._should_show_duration()

        duration = self.template.duration
        if duration is None:
            # Calculate from dates if not manually set
            duration = self.template.duration_days
        if self.template.effective_milestone:
            # A moment has a length of nought, whatever its two dates span
            duration = 0
        elif not duration and self.template.end_date is not None:
            # duration_days answers 0 for a row with children, whose
            # length is the work inside them. Nothing is inside one yet when
            # it is being created, and showing a length of nought days for a
            # task with two dates on the same form reads as a mistake
            duration = self.working_calendar.working_days_between(
                self.template.start_date, self.template.end_date)

        self.duration_var = ctk.StringVar(
            value="" if duration is None else str(duration)
        )
        self.duration_entry = ctk.CTkEntry(frame,
                                           textvariable=self.duration_var)
        self.duration_var.trace_add('write', self._duration_edited)
        self._field(frame, "Duration:", self.duration_entry,
                    where=self.LEFT)

        # A milestone has no length, and a container's is its children's
        if not duration_editable:
            self._set_field_enabled(self.duration_entry, False)

    def _duration_edited(self, *_args):
        """
        Move the end date to follow the new duration (issue #31 rule 1).

        Guarded like formcheck's watcher: a variable's trace can fire while
        the dialog is being torn down, when the boxes it would read are gone.
        """
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return

        self._apply_live_rule('duration')

    def _build_priority(self, frame):
        """The priority dropdown."""
        self.priority_var = ctk.StringVar(value=self.template.priority)
        self.priority_menu = ctk.CTkOptionMenu(
            frame, variable=self.priority_var,
            values=PRIORITY_MENU_ORDER
        )
        self._field(frame, "Priority:", self.priority_menu,
                    where=self.RIGHT)

    def _build_status(self, frame):
        """
        The status, as an Estimated and an Inactive checkbox (issue #36).

        DEVELOPMENT NOTES:
        ------------------
        Two checkboxes in place of the old three-way dropdown. Anything not
        Inactive is active, so there is no Active box; Estimated is remembered
        even while Inactive, so a task set both ways returns to Estimated when
        Inactive is cleared. The single status field is still what the grid,
        the chart and the KPIs read - see status_value, which derives it: both
        ticked reads as Inactive.

        The middle of the three fields on that row; see _cell for what THIRD
        means. getattr guards a template read back from a file with no status.
        """
        status = getattr(self.template, 'status', None) or 'Active'
        estimated_seed = (status == 'Estimated') or (
            status == 'Inactive' and getattr(self.template, 'estimated', False))
        inactive_seed = (status == 'Inactive')

        self.estimated_var = ctk.BooleanVar(value=estimated_seed)
        self.inactive_var = ctk.BooleanVar(value=inactive_seed)

        holder = ctk.CTkFrame(frame, fg_color='transparent')
        self.estimated_check = ctk.CTkCheckBox(
            holder, text="Estimated", variable=self.estimated_var)
        self.estimated_check.pack(side=tk.LEFT)
        self.inactive_check = ctk.CTkCheckBox(
            holder, text="Inactive", variable=self.inactive_var)
        self.inactive_check.pack(side=tk.LEFT, padx=(12, 0))
        self._field(frame, "Status:", holder, where=self.THIRD)

    def status_value(self) -> str:
        """
        The single status the two checkboxes stand for.

        Inactive wins when both are ticked, so a task that is Estimated and
        Inactive reads as Inactive to the grid, the chart and the KPIs; then
        Estimated alone; then Active when neither is ticked.
        """
        if self.inactive_var.get():
            return 'Inactive'
        if self.estimated_var.get():
            return 'Estimated'
        return 'Active'

    def estimated_flag(self) -> bool:
        """Whether the Estimated checkbox is ticked, kept even while Inactive."""
        return bool(self.estimated_var.get())

    def _build_show_in_timeline(self, frame):
        """The show in timeline checkbox, opening the display row."""
        self.show_in_timeline_var = ctk.BooleanVar(
            value=self.template.show_in_timeline)
        self.show_in_timeline_check = ctk.CTkCheckBox(
            frame, text="", variable=self.show_in_timeline_var
        )
        self._field(frame, "Show in timeline:", self.show_in_timeline_check,
                    sticky=tk.W, where=self.LEFT)

    def _build_shape(self, frame):
        """The shape dropdown, closing the row the timeline tick opened."""
        self.shape_var = ctk.StringVar(value=self.template.shape)
        self.shape_menu = ctk.CTkOptionMenu(
            frame, variable=self.shape_var,
            values=["Default", "Rectangle", "Rounded"], width=self.MENU_WIDTH
        )
        self._field(frame, "Bar shape:", self.shape_menu,
                    sticky=tk.W, where=self.RIGHT)

    def _build_progress(self, frame):
        """
        How far along this is: a percentage on every row that carries its
        own, and nothing to fill in on one that takes it from the work
        underneath.

        DEVELOPMENT NOTES:
        ------------------
        A sub-task was a tick here - done or not - because the task above it
        counted how many of its sub-tasks were ticked, and a 60% that then
        counted as not done would have been a number the form accepted and
        the plan ignored.

        The task above averages its sub-tasks' percentages now, so a 60%
        counts for 60%, and there is no longer anything for a tick to
        protect. A sub-task that is half done can say so.
        """
        self.progress_entry = ctk.CTkEntry(frame)
        self.progress_entry.insert(0, str(self.template.progress))
        self._field(frame, "Progress (%):", self.progress_entry,
                    where=self.LEFT)

        # Rolled up from the children of anything that has them
        if not self._should_show_progress():
            self._set_field_enabled(self.progress_entry, False)

    def _build_details(self, parent):
        """
        The notes box, filling its tab.

        PARAMETERS:
        -----------
        parent : widget
            The Notes tab.
        """
        pane = ctk.CTkFrame(parent, fg_color='transparent')
        pane.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        pane.grid_rowconfigure(0, weight=1)
        pane.grid_columnconfigure(0, weight=1)

        self.details_text = ctk.CTkTextbox(pane, wrap='word')
        self.details_text.grid(row=0, column=0, sticky=tk.NSEW)
        # Painted like every other box on the form. It is not placed by
        # _field, having a column to itself rather than a row.
        self._paint_field(self.details_text)
        if self.template.details:
            self.details_text.insert("1.0", self.template.details)

    def _build_dependency_tab(self):
        """
        Prepare the Dependency tab without filling it in.

        DEVELOPMENT NOTES:
        ------------------
        The editor is built the first time the tab is looked at, not when the
        dialog opens. It costs about ten of the twenty-six milliseconds an
        edit dialog took, and most edits are a name or a date and never go
        near it - paying for it on the way in made every edit slower for the
        sake of the ones that do.
        """
        self._dependency_editor = None

    def _build_advanced_tab(self, tab):
        """Build the Advanced tab: deadline and scheduling constraint."""
        from gantt_app.views.advanced_tab import AdvancedTab

        # A summary (a row with children) rolls its length and work up from
        # what is under it, so its Task Type / Effort-Driven are shown but
        # disabled. A brand-new task has no children yet, so this is False.
        is_summary = False
        try:
            is_summary = bool(self.project.get_subtasks(self.template.id))
        except Exception:
            logger.debug("Could not ask whether %r has children; the "
                         "Advanced tab shows editable",
                         getattr(self.template, 'id', 'unknown'))

        scroller = ScrollFrame(tab)
        self.advanced_tab = AdvancedTab(scroller.content, self.template,
                                        is_summary=is_summary)
        self.advanced_tab.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        scroller.pack(fill=tk.BOTH, expand=True, padx=5, pady=(5, 0))

    def _build_resource_tab(self, tab):
        """Build the Resource assignment tab."""
        self.resource_tab = TaskResourceTab(tab, self.project, self.template)
        self.resource_tab.pack(fill=tk.BOTH, expand=True)

    def _build_deliverables_tab(self, tab):
        """Build the Deliverables tab: which deliverables this task feeds."""
        # The edit dialog's subject is self.task; the create dialog has none
        # yet, and its '__new__' template id is a member of nothing, which is
        # the same answer the tab wants.
        subject = getattr(self, 'task', None)
        task_id = subject.id if subject is not None else self.template.id
        self.deliverables_tab = TaskDeliverablesTab(tab, self.project,
                                                  task_id)
        self.deliverables_tab.pack(fill=tk.BOTH, expand=True)

    def _on_tab_changed(self):
        """Fill the Dependency tab in the first time it is opened."""
        try:
            if self.tabs.get() == "Dependency":
                self._ensure_dependency_editor()
        except (tk.TclError, AttributeError):
            pass

    def _ensure_dependency_editor(self):
        """Build the dependency editor if it is not there yet."""
        if self._dependency_editor is None:
            self._dependency_editor = DependencyEditor(
                self.tabs.tab("Dependency"), self.project, self.template,
                on_changed=self._on_dependencies_changed,
            )
            self._dependency_editor.pack(fill=tk.BOTH, expand=True,
                                         padx=5, pady=5)
        return self._dependency_editor

    @property
    def dependency_editor(self):
        """
        The Dependency tab's editor, built on first use.

        Reaching for it is what a caller does when it needs the links, so
        asking is enough to bring it into being.
        """
        return self._ensure_dependency_editor()

    def _build_buttons(self):
        """
        The button row.

        DEVELOPMENT NOTES:
        ------------------
        Packed right to left, so it reads Close, Save & Close, Save & New.
        Anything a subclass adds goes on the left, away from these: the edit
        dialog's Delete is the one action here that the button beside it
        cannot take back.
        """
        frame = ctk.CTkFrame(self)
        frame.pack(fill=tk.X, padx=20, pady=6)

        #: The action buttons by label, so their styling can be checked and
        #: so a subclass can reach one without hunting through the frame
        self.action_buttons = {}

        self._build_leading_buttons(frame)

        # Save & Close is the primary action and looks like it; Cancel is
        # the way out and is drawn quietly, as a secondary button. Save & New
        # sits between them at the ordinary weight - it is a save, but not
        # the one Enter performs.
        secondary = {
            'fg_color': 'transparent',
            'border_width': 1,
            'border_color': theme.SEPARATOR,
            'text_color': theme.TEXT,
            'hover_color': theme.MENU_HOVER,
        }

        for label, command, style in (
                ("Save & New", self.save_and_new, {}),
                ("Save & Close", self.save, {}),
                ("Cancel", self.cancel, secondary)):
            button = ctk.CTkButton(frame, text=label, width=self.ACTION_WIDTH,
                                   command=command, **style)
            button.pack(side=tk.RIGHT, padx=5)
            self.action_buttons[label] = button

        self._bind_exit_shortcuts()

    def _bind_exit_shortcuts(self):
        """
        Enter saves and closes, Escape cancels.

        DEVELOPMENT NOTES:
        ------------------
        Bound on the window rather than on each field, so they answer
        wherever the focus is - which is the point of a shortcut for someone
        working down a list of tasks.

        Enter has to leave the notes box alone. A newline is what Enter means
        inside a multi-line box, so the handler asks what has focus and does
        nothing when the answer is a text area. It can afford to: Tk runs the
        widget's own class binding before this one, so by the time this is
        reached the newline has already been typed. The modifier form saves
        from in there, which is the convention everywhere else.
        """
        self.bind('<Return>', self._return_pressed, add='+')
        self.bind('<KP_Enter>', self._return_pressed, add='+')
        self.bind('<Escape>', lambda _event: self.cancel(), add='+')

        # Cmd+Enter on a Mac, Ctrl+Enter elsewhere; see gantt_app.utils.shortcuts
        bind_shortcut(self, 'Return', lambda _event: self.save())
        bind_shortcut(self, 'KP_Enter', lambda _event: self.save())

    def _return_pressed(self, _event=None):
        """
        Save and close, unless the newline was meant for a text box.

        RETURNS:
        --------
        Optional[str]
            'break' when it saved, so nothing further acts on the key.
        """
        if self._focus_is_multiline():
            return None
        self.save()
        return 'break'

    def _focus_is_multiline(self) -> bool:
        """
        Whether what has focus is a box a newline belongs in.

        DEVELOPMENT NOTES:
        ------------------
        A CTkTextbox is a frame holding a tkinter.Text, and which of the two
        Tk names as the focus depends on the CustomTkinter version - so
        neither check is enough on its own. The walk up the parents catches
        both, and catches a scrolled text box wrapped in another frame if one
        ever appears.

        Depth-limited as a guard. Nothing here nests more than a couple of
        levels, but a widget tree that somehow cycled would otherwise spin
        inside a key press.
        """
        try:
            focused = self.focus_get()
        except (tk.TclError, KeyError):
            return False

        for _ in range(4):
            if focused is None or focused is self:
                return False
            if isinstance(focused, (tk.Text, ctk.CTkTextbox)):
                return True
            focused = getattr(focused, 'master', None)
        return False

    def _build_leading_buttons(self, frame):
        """Buttons on the left of the row. Help button by default."""
        ctk.CTkButton(frame, text="Help", width=self.ACTION_WIDTH,
                      command=self._show_editor_help).pack(side=tk.LEFT, padx=5)

    # ------------------------------------------------------------------
    # Behaviour
    # ------------------------------------------------------------------

    def _show_editor_help(self):
        """
        Open the reference on the editor's fields.

        Imported here rather than at the top of the module so the window's
        text is only read in by someone who asks for it: the editor opens
        without it, and most edits never press Help.
        """
        from gantt_app.help.editorhelp import EditorHelpWindow

        EditorHelpWindow.show(self)

    def toggle_milestone(self):
        """
        Switch the end date off for a milestone, and back on for a task.

        DEVELOPMENT NOTES:
        ------------------
        The flag and the length say the same thing (issue #73): switching
        on writes a nought into the duration box and mirrors the start into
        the end, and a nought typed into the box would switch the flag on
        the same way. Switching back off gives the row a day again - a
        zero-length task is a milestone, so leaving the nought would put
        the flag straight back on at the next save.

        Un-ticking counts as having been in the end date box: the user has
        just asked for a task that needs one, so an empty box is worth
        pointing at right away rather than waiting for them to click into it.

        Which boxes are live is left to _update_field_states rather than being
        decided here. Enabling the end date directly handed it back even when
        the scheduling mode was deriving it, so the box was typable and then
        overwritten. Working the schedule out afterwards is what fills the end
        date in the moment a milestone becomes a task again, rather than
        leaving the box empty until something else is typed.
        """
        if not self.end_date_entry:
            return
        milestone = self.is_milestone_var.get()
        if milestone:
            start = self._read_date(self.start_date_entry)
            if start is not None:
                self._write_date(self.end_date_entry, start)
            self.duration_var.set('0')
        else:
            self._touched.add('end_date')
            if self.duration_var.get().strip() == '0':
                self.duration_var.set('1')

        self._update_field_states()
        self._recalculate_schedule()



    def _read_date(self, entry) -> Optional[datetime]:
        """Parse a date box, or None when it is empty or will not parse."""
        if entry is None:
            return None
        try:
            text = entry.get().strip()
        except tk.TclError:
            return None
        if not text:
            return None
        try:
            return datetime.strptime(text, self.DATE_FORMAT)
        except ValueError:
            return None

    def _write_date(self, entry, value: datetime):
        """Put a date in a box, through a disabled one if need be."""
        if entry is None:
            return
        entry.set_date(value)

    def _typed_date(self, entry, label: str) -> Optional[datetime]:
        """
        Parse a date box, refusing text that is there but will not parse.

        RETURNS:
        --------
        Optional[datetime]
            The date, or None when the box is empty.

        RAISES:
        -------
        ValueError
            When there is something in the box that is not a date.

        DEVELOPMENT NOTES:
        ------------------
        _read_date answers None for an empty box and for '15/08/2026' alike,
        which is right where a missing date is allowed and wrong where the
        answer is written back: an end date typed the American way round
        parsed as None and silently cleared the date the task already had.
        """
        if entry is None:
            return None
        text = entry.get().strip()
        if not text:
            return None
        try:
            return datetime.strptime(text, self.DATE_FORMAT)
        except ValueError:
            raise ValueError(
                f"Write the {label} as YYYY-MM-DD, as in 2026-08-15."
            ) from None

    # ------------------------------------------------------------------
    # Checking the form as it is filled in
    # ------------------------------------------------------------------
    #

    def _on_dependencies_changed(self):
        """
        Move the dates to satisfy the chosen links.

        DEVELOPMENT NOTES:
        ------------------
        This is what makes choosing a predecessor fill the start date in. A
        Hard link pins it; a Rubber link only moves it when the current date
        would start too early. The task keeps its length, so the end moves
        with the start.

        Both dialogs used to do this with their own copy, differing only in
        where the length came from - one read the task, the other the boxes.
        Reading the boxes works for both, and is what the user is looking at.
        """
        # getattr, not attribute access: this fires while the dialog is
        # still being built, before _build_dependency_tab has run
        editor = getattr(self, '_dependency_editor', None)
        if editor is None or not hasattr(self, 'start_date_entry'):
            # Called while the dialog is still being built
            return

        current = self._read_date(self.start_date_entry)
        if current is None:
            return

        required = editor.required_start_date(current)
        if required is None or required == current:
            return

        end = self._read_date(self.end_date_entry)
        duration = (end - current) if end is not None else None

        self._write_date(self.start_date_entry, required)

        if duration is not None and not self.is_milestone_var.get():
            self._write_date(self.end_date_entry, required + duration)

        logger.debug("Start date moved to %s by a dependency",
                     required.strftime(self.DATE_FORMAT))

    def save(self):
        """Write the form and close."""
        if self._apply():
            self.destroy()

    def save_and_new(self):
        """
        Write the form, then set up for another task.

        DEVELOPMENT NOTES:
        ------------------
        Nothing happens if the save failed, so a rejected date leaves the
        form up with its reason rather than being cleared or replaced.
        """
        if self._apply():
            self._start_another()

    def _start_another(self):
        """What Save & New does once the save succeeded."""
        raise NotImplementedError

    def _apply(self) -> bool:
        """
        Write the form onto a task.

        RETURNS:
        --------
        bool
            True when it was saved, False when the form would not parse -
            which leaves the dialog open showing why.
        """
        raise NotImplementedError

    def _report_invalid(self, error):
        """
        Say why the form was rejected, without closing it.

        DEVELOPMENT NOTES:
        ------------------
        The reasons are written where they are raised, in the words the form
        itself uses beside the field, so there is no table here translating
        one wording into another - a table that went stale the moment either
        side of it was reworded, and matched on the text of exceptions the
        standard library raises rather than on anything this code decides.

        Marking the fields first leaves the offending box outlined behind the
        message, so dismissing it does not lose which one was meant.
        """
        self._first_problem()
        messagebox.showerror("Invalid Entry", str(error), parent=self)

    def _constraint_permitted(self, task) -> bool:
        """
        Decide whether a task's constraint may be saved, prompting on a clash.

        RETURNS:
        --------
        bool
            True to go on saving, False to abort and leave the editor open.

        DEVELOPMENT NOTES:
        ------------------
        The CPM check (REQ-UI-041 §3): a constraint that contradicts the
        network - a Must Finish On earlier than a predecessor allows, a
        No-Later date the task cannot meet - interrupts the save with the
        conflict dialog. Keep forces it (and the negative float is then
        flagged on the chart and in the list); Remove Predecessors drops this
        task's links so it can meet the date, and keeps the constraint (issue
        #28); Cancel drops the constraint back to N/A and aborts the save so
        nothing is committed behind the reader's back. Remove is only offered
        when the task actually has predecessor links to drop.
        """
        if getattr(task, 'constraint_type', 'NA') == 'NA':
            return True
        conflict = self.project.constraint_conflict(task)
        if conflict is None:
            return True

        from gantt_app.views.advanced_tab import ConstraintConflictDialog
        choice = ConstraintConflictDialog.ask(self, conflict)
        if choice == 'keep':
            logger.info("Constraint conflict on %r kept by the user",
                        task.name)
            return True
        if choice == 'remove':
            self._remove_predecessors(task)
            logger.info("Constraint conflict on %r resolved by removing its "
                        "predecessor links", task.name)
            return True
        self.advanced_tab.revert_to_na()
        logger.info("Constraint conflict on %r cancelled; reverted to N/A",
                    task.name)
        return False

    def _remove_predecessors(self, task) -> None:
        """
        Drop the edited task's predecessor links, so a No-Later date is met.

        DEVELOPMENT NOTES:
        ------------------
        The links are cleared everywhere the save might read them from: the
        task the check ran against (the new task on a create), the Dependency
        tab's editor when it has been opened, and the live task when it has
        not - see the save path, which takes the editor's links only when the
        tab exists and keeps the task's own otherwise.

        A No-Later-Than does not drive the forward pass, so removing the links
        alone would leave the task where it sat, still breaking its date. It
        is pulled to the date it was given (Project.dates_meeting_constraint).
        The General tab's start was read before this ran, so the pulled dates
        are stashed for the save path to apply over it; see _apply.
        """
        task.dependencies = []
        editor = getattr(self, '_dependency_editor', None)
        if editor is not None:
            editor.links = []
            try:
                editor.refresh()
            except Exception:
                logger.debug("Could not refresh the Dependency tab after "
                             "clearing its links")
        live = getattr(self, 'task', None)
        if live is not None:
            live.dependencies = []

        new_start, new_end = self.project.dates_meeting_constraint(task)
        if new_start is not None:
            task.start_date, task.end_date = new_start, new_end
            self._forced_dates = (new_start, new_end)
            try:
                if getattr(self, 'start_date_entry', None) is not None:
                    self.start_date_entry.set_date(new_start)
                if new_end is not None and getattr(
                        self, 'end_date_entry', None) is not None:
                    self.end_date_entry.set_date(new_end)
            except Exception:
                logger.debug("Could not update the date entries after "
                             "removing predecessors")

    def _reconcile_effort(self, old_task, duration, assignments,
                          effort_type, effort_driven):
        """
        Apply the Task Type / Effort-Driven maths to a just-edited task.

        PARAMETERS:
        -----------
        old_task : Task
            The task as it was before this edit, for spotting what changed.
        duration : int or None
            The duration the form now holds, in days.
        assignments : list[dict]
            The resource assignments the form now holds.
        effort_type, effort_driven :
            The Advanced tab's Task Type and Effort-Driven.

        RETURNS:
        --------
        tuple(int, list[dict]) or None
            The reconciled ``(duration, assignments)`` to save, or None when
            the planner cancelled the conflict prompt and the save should
            abort. When the task is not effort-managed (no assignment with
            real units, or a milestone/summary/manual task) the inputs come
            back unchanged, so those tasks are byte-for-byte as before.

        DEVELOPMENT NOTES:
        ------------------
        Runs before the live task is mutated, on a probe, so a cancel leaves
        nothing half-written - the same shape as the constraint check above.
        The both-adjustable-changed conflict is the only case that prompts;
        every single-edit case recomputes silently. See gantt_app.core.effort.
        """
        from gantt_app.core import effort as eff

        hpd = getattr(self.project, 'hours_per_day', eff.DEFAULT_HOURS_PER_DAY)
        probe = copy.copy(old_task)
        probe.duration = duration
        probe.effort_type = effort_type
        probe.effort_driven = effort_driven
        probe.resource_assignments = [dict(a) for a in assignments]

        old_state = eff.state_from_task(old_task, hpd)
        new_state = eff.state_from_task(probe, hpd)

        # The gate: only a resourced (units > 0), auto-scheduled leaf is
        # managed. Anything else is returned exactly as the form gave it.
        if not eff.logic_applies(new_state) or new_state.total_units <= 0:
            return duration, assignments

        result, conflict = eff.reconcile(old_state, new_state)
        if conflict is not None:
            from gantt_app.views.advanced_tab import EffortConflictDialog
            choice = EffortConflictDialog.ask(self, conflict)
            if choice is None:
                logger.info("Effort conflict on %r cancelled; save aborted",
                            old_task.name)
                return None
            result, conflict = eff.reconcile(old_state, new_state,
                                             preserve=choice)

        eff.write_state_to_task(new_state, probe, hpd)
        # Stashed for the Save path to show once the edit has committed; the
        # high-assignment note (a resource over 100% on the task) is allowed
        # but flagged, Task_Type_FRS §5.2.
        self._effort_warnings = list(result.warnings) if result else []
        if result is not None:
            for warning in result.warnings:
                logger.info("Effort recalculation on %r: %s",
                            old_task.name, warning)
        logger.debug("Effort reconciled on %r: duration=%s work-units=%.3g",
                     old_task.name, probe.duration, new_state.total_units)
        return probe.duration, probe.resource_assignments

    def _show_effort_warnings(self):
        """
        Tell the planner about any high-assignment note from the save.

        A resource pushed over 100% on the task is allowed but flagged
        (Task_Type_FRS §5.2). Shown once, after the edit has committed, and
        only when there is something to say.
        """
        warnings = getattr(self, '_effort_warnings', None)
        if not warnings:
            return
        self._effort_warnings = []
        try:
            messagebox.showwarning(
                "High assignment", "\n".join(warnings), parent=self)
        except Exception:
            logger.debug("Could not show the effort warning")

    def cancel(self):
        """Close without saving."""
        self.destroy()

    def center_window(self):
        """
        Centre the window on the screen.

        DEVELOPMENT NOTES:
        ------------------
        The size is taken from WINDOW_GEOMETRY, which was just set, rather than
        measured. Measuring meant update_idletasks, and forcing a full layout
        pass of a form that has only this instant been built was about ten of
        the thirty-five milliseconds an edit dialog took to open - the single
        largest thing in it, spent learning a number already known.
        """
        try:
            width, height = (int(part) for part in self.WINDOW_GEOMETRY.split('x'))
        except ValueError:
            return

        x = (self.winfo_screenwidth() - width) // 2
        y = (self.winfo_screenheight() - height) // 2
        self.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
