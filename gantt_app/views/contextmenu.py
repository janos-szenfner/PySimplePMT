"""
Right-click context menu for the task list.

WHY THIS MODULE EXISTS:
======================
The task list is already a large widget, and the context menu is a
self-contained concern: it decides what a right-click offers, works out
whether each entry applies to the row that was clicked, and calls back into
the list to carry the choice out. Keeping it here lets the menu grow new
entries without the task list growing with it.

DEVELOPMENT NOTES:
------------------
Which button opens a context menu differs by platform. X11 and Windows use
the right button, which Tk reports as Button-3. On macOS the right button -
and a two-finger click on a trackpad - arrives as Button-2, and Control with
the left button is the long-standing convention there as well. Binding
Button-2 everywhere would fire the menu on a middle-click paste under X11,
so the bindings are chosen from the windowing system rather than applied
blindly.
"""

import tkinter as tk

from gantt_app.utils.log import get_logger

logger = get_logger(__name__)


#: The move entries, as (label, Project.move_task target).
MOVE_ACTIONS = (
    ("Move to top", 'top'),
    ("Move up", 'up'),
    ("Move down", 'down'),
    ("Move to bottom", 'bottom'),
)

#: The hierarchy entries, as (label, DragDropTaskList method name).
LEVEL_ACTIONS = (
    ("Indent", 'indent'),
    ("Outdent", 'outdent'),
)

#: What the Create submenu offers, as the task_type each entry builds.
#: There is no Subtask any more (issue #63): a row goes under another by
#: being indented or pasted as a sub-task, not by being created as one.
CREATE_TYPES = ("Phase", "Task", "Milestone")

class TaskContextMenu:
    """
    A right-click menu offering the move actions for a task row.

    PARAMETERS:
    -----------
    tree : ttk.Treeview
        The task list's tree. Its item IDs are task IDs.
    project_getter : callable
        Returns the current Project. A callable rather than the project
        itself, because opening a file replaces the project object while
        this menu goes on living.
    on_move : callable
        Called with (task_id, target) when a move is chosen, where target is
        one of 'top', 'up', 'down' or 'bottom'.
    on_indent : callable, optional
        Called with the task ID when Indent is chosen. Omitted, the entry is
        greyed out.
    on_outdent : callable, optional
        Called with the task ID when Outdent is chosen. Omitted, the entry is
        greyed out.
    on_edit : callable, optional
        Called with the task ID when Edit is chosen. Omitted, the entry is
        greyed out.
    on_delete : callable, optional
        Called with the task ID when Delete is chosen. Omitted, the entry is
        greyed out.
    on_copy : callable, optional
        Called with selected task IDs when Copy is chosen. Omitted, the entry is
        greyed out.
    on_cut : callable, optional
        Called with selected task IDs when Cut is chosen. Omitted, the entry is
        greyed out.
    on_paste : callable, optional
        Called with (target container ID, clicked row ID) when Paste is
        chosen. Omitted, the entry is greyed out.
    can_copy_or_cut : callable, optional
        Returns True if copy/cut operations are possible. Used to enable/disable menu items.
    can_paste : callable, optional
        Returns True if paste operation is possible. Used to enable/disable menu items.

    DEVELOPMENT NOTES:
    ------------------
    The menu is rebuilt on every click rather than built once and reused, so
    entries that cannot apply to the clicked row - moving the top row up, for
    instance - are shown greyed out rather than silently doing nothing.
    """

    def __init__(self, tree, project_getter, on_move,  # NOSONAR - menu wiring is passed as independent callbacks
                 on_indent=None, on_outdent=None,
                 on_edit=None, on_delete=None,
                 on_create=None, on_undo=None, on_redo=None,
                 can_undo=None, can_redo=None,
                 on_copy=None, on_cut=None, on_paste=None,
                 can_copy_or_cut=None, can_paste=None,
                 on_add_to_timeline=None):
        self.tree = tree
        self._project_getter = project_getter
        self._on_move = on_move
        self._on_indent = on_indent
        self._on_outdent = on_outdent
        self._on_edit = on_edit
        self._on_delete = on_delete
        self._on_add_to_timeline = on_add_to_timeline
        self._on_create = on_create
        self._on_undo = on_undo
        self._on_redo = on_redo
        self._can_undo = can_undo
        self._can_redo = can_redo
        self._on_copy = on_copy
        self._on_cut = on_cut
        self._on_paste = on_paste
        self._can_copy_or_cut = can_copy_or_cut
        self._can_paste = can_paste
        self._menu = None
        self._windowing = 'x11'

        self._bind()

    def _bind(self):
        """Bind the platform's context-menu gesture to the tree."""
        try:
            windowing = self.tree.tk.call('tk', 'windowingsystem')
        except tk.TclError:
            windowing = 'x11'

        self._windowing = windowing

        if windowing == 'aqua':
            # macOS: the right button and a two-finger trackpad click both
            # arrive as Button-2; Control with the left button is the older
            # convention and still widely used.
            sequences = ('<Button-2>', '<Control-Button-1>')
        else:
            sequences = ('<Button-3>',)

        for sequence in sequences:
            self.tree.bind(sequence, self.show, add='+')

    def _task_id_at(self, event):
        """The task ID of the row under the pointer, or None."""
        row = self.tree.identify_row(event.y)
        return row or None

    def show(self, event):
        """
        Open the menu, over a row or over the empty space below the rows.

        DEVELOPMENT NOTES:
        ------------------
        The clicked row is selected first, unless it is already one of
        several that are. Right-clicking a row that is not the selected one
        would otherwise act on whatever happened to be selected already,
        which is a reliable way to move the wrong task - while collapsing the
        selection onto the clicked row regardless meant Copy and Cut could
        never see more than one, however many the user had picked out.

        Clicking below the last row opens the menu with no row behind it.
        That used to do nothing at all, which left the empty space - the
        obvious place to right-click to add a task to a plan - inert.
        Everything that needs a task is greyed out there; Create, Undo and
        Redo do not, and Create builds at the end of the plan.
        """
        project = self._project_getter()
        if project is None:
            return None

        task_id = self._task_id_at(event)
        if task_id is not None and project.get_task_by_id(task_id) is None:
            # A row for a task that has since gone
            task_id = None

        if task_id is not None:
            if task_id not in self.tree.selection():
                self.tree.selection_set(task_id)
            self.tree.focus(task_id)
        else:
            self.tree.selection_remove(*self.tree.selection())

        self._close()
        self._menu = self._build(project, task_id)

        # Escape always takes the menu down.
        self._menu.bind('<Escape>', lambda _e: self._unpost(), add='+')

        # Losing focus is what a click elsewhere produces, and unposting on
        # it is what makes the menu dismissable without choosing something.
        #
        # Not on macOS, where the menu is a native one that dismisses itself
        # on an outside click - the same reason its grab is left alone below.
        # Opening a submenu moves focus into that submenu, which the menu
        # that owns it sees as having lost focus, so this took the whole menu
        # down the instant Create was clicked and its submenu never appeared.
        #
        # Elsewhere the binding is still needed, and asks where the focus
        # went before acting on it; see _focus_lost.
        if self._windowing != 'aqua':
            self._menu.bind('<FocusOut>', self._focus_lost, add='+')

        try:
            self._menu.tk_popup(event.x_root, event.y_root)
        finally:
            # Only X11 and Windows need the grab dropped by hand. On macOS
            # the menu is a native one that manages its own grab, and
            # releasing it here took away the grab it uses to notice a click
            # outside itself - so the menu stayed on screen until an entry
            # was chosen, which is exactly what it must not do.
            if self._windowing != 'aqua':
                self._menu.grab_release()

        return 'break'

    def _focus_lost(self, _event=None):
        """
        Take the menu down, unless the focus only moved into a submenu.

        DEVELOPMENT NOTES:
        ------------------
        Opening a submenu moves focus into it, and the menu that owns the
        submenu sees that as its own focus going away - so unposting on the
        event itself closed the whole menu the moment Create was clicked.

        The event says nothing about where the focus went, so the decision
        waits for the idle queue and then asks. By then the submenu has it,
        and focus somewhere inside the menu's own tree is not focus having
        left the menu.
        """
        menu = self._menu
        if menu is None:
            return
        try:
            menu.after_idle(self._unpost_if_focus_left)
        except tk.TclError:
            # No event loop to defer on; the menu is going away anyway
            self._unpost()

    def _unpost_if_focus_left(self):
        """Unpost only when nothing in the menu's own tree has the focus."""
        menu = self._menu
        if menu is None:
            return

        try:
            focused = menu.focus_get()
        except (tk.TclError, KeyError):
            # focus_get raises for a window Tkinter does not know, which a
            # menu posted by the window manager can be
            focused = None

        if focused is not None and self._inside_menu(focused):
            return

        self._unpost()

    def _inside_menu(self, widget) -> bool:
        """
        Whether a widget is the menu or something posted inside it.

        Compared by Tk path rather than by walking parents: a submenu is a
        child of the menu in the widget tree, so its path starts with the
        menu's. The trailing dot matters - without it '.!menu2' would count
        '.!menu20' as one of its own.
        """
        try:
            path = str(widget)
            root = str(self._menu)
        except tk.TclError:
            return False
        return path == root or path.startswith(root + '.')

    def _unpost(self):
        """Take the menu down without running anything."""
        if self._menu is None:
            return
        try:
            self._menu.unpost()
        except tk.TclError:
            pass

    def _build(self, project, task_id):
        """
        Build the menu for one task, or for the empty space below the rows.

        PARAMETERS:
        -----------
        project : Project
            The project the rows belong to.
        task_id : Optional[str]
            The row the menu was opened on, or None for the empty space.

        RETURNS:
        --------
        tk.Menu
            A menu whose entries are disabled where the action would not do
            anything, so the row's position is readable from the menu itself.

        DEVELOPMENT NOTES:
        ------------------
        Edit and Delete come last, separated from the moves. Rearranging is
        harmless and repeatable while deleting is neither, so the destructive
        entry sits at the far end of the menu rather than next to something a
        user clicks repeatedly.

        With no row behind it every entry that needs a task is greyed out.
        Create, Undo and Redo are not: adding a task is the obvious reason to
        right-click empty space, and it builds at the end of the plan.
        """
        menu = tk.Menu(self.tree, tearoff=0)
        has_task = task_id is not None
        move_ids = self._selection_including(task_id)
        level_ids = self._selection_including(task_id)

        self._add_move_entries(menu, project, task_id, move_ids)
        menu.add_separator()
        self._add_level_entries(menu, project, has_task, level_ids)
        menu.add_separator()
        self._add_create_entries(menu, task_id)
        self._add_edit_entries(menu, has_task, task_id)
        self._add_timeline_entry(menu, has_task, task_id)
        menu.add_separator()
        self._add_clipboard_entries(menu, has_task, task_id)
        menu.add_separator()
        self._add_undo_entries(menu)
        return menu

    def _add_move_entries(self, menu, project, task_id, move_ids) -> None:
        """The four ordering commands, enabled by the selection's position."""
        has_task = task_id is not None
        if has_task:
            selected = set(project.topmost_of(move_ids))
            siblings = project.get_siblings(task_id)
            selected_positions = [
                index for index, task in enumerate(siblings)
                if task.id in selected
            ]
            can_move_up = bool(selected_positions) and min(selected_positions) > 0
            can_move_down = (
                bool(selected_positions)
                and max(selected_positions) < len(siblings) - 1
            )
        else:
            can_move_up = can_move_down = False
        allowed = {
            'top': can_move_up,
            'up': can_move_up,
            'down': can_move_down,
            'bottom': can_move_down,
        }
        for label, target in MOVE_ACTIONS:
            menu.add_command(
                label=label,
                state=tk.NORMAL if allowed[target] else tk.DISABLED,
                command=lambda t=target: self._invoke_move(move_ids, t),
            )

    def _add_level_entries(self, menu, project, has_task, level_ids) -> None:
        """Indent and outdent, enabled when any selected row can move."""
        # Indent needs a row above to go under, and outdent needs a parent
        # to come out of. Enabled when *any* chosen row can move: a selection
        # whose first row is the top of its group still indents the rest.
        level_allowed = {
            'indent': has_task and self._on_indent is not None
            and any(project.can_indent(chosen) for chosen in level_ids),
            'outdent': has_task and self._on_outdent is not None
            and any(project.can_outdent(chosen) for chosen in level_ids),
        }
        for label, action in LEVEL_ACTIONS:
            menu.add_command(
                label=label,
                state=tk.NORMAL if level_allowed[action] else tk.DISABLED,
                command=lambda a=action: self._invoke_level(level_ids, a),
            )

    def _add_create_entries(self, menu, task_id) -> None:
        """The Create cascade, safe over a row or the empty space."""
        create = tk.Menu(menu, tearoff=0)
        can_create = self._on_create is not None
        for task_type in CREATE_TYPES:
            create.add_command(
                label=task_type,
                state=tk.NORMAL if can_create else tk.DISABLED,
                command=lambda t=task_type: self._after_menu(
                    self._invoke_create, task_id, t),
            )
        menu.add_cascade(label="Create", menu=create)
        # Held on the menu: a submenu that only the local name refers to is
        # collected once this method returns, and the entry stops working
        menu._create_submenu = create

    def _add_edit_entries(self, menu, has_task, task_id) -> None:
        """Edit and Delete, separated from the moves."""
        menu.add_command(
            label="Edit",
            state=tk.NORMAL if (has_task and self._on_edit) else tk.DISABLED,
            command=lambda: self._after_menu(self._invoke_edit, task_id),
        )
        menu.add_command(
            label="Delete",
            state=tk.NORMAL if (has_task and self._on_delete) else tk.DISABLED,
            command=lambda: self._after_menu(self._invoke_delete, task_id),
        )

    def _add_timeline_entry(self, menu, has_task, task_id) -> None:
        """The command that puts the selected rows onto the timeline."""
        menu.add_command(
            label="Add to Timeline",
            state=tk.NORMAL if (has_task and self._on_add_to_timeline)
            else tk.DISABLED,
            command=lambda: self._invoke_add_to_timeline(task_id),
        )

    def _add_clipboard_entries(self, menu, has_task, task_id) -> None:
        """Copy, Cut and the two paste positions."""
        selected_ids = self.tree.selection()
        can_copy_cut = (self._can_copy_or_cut and self._can_copy_or_cut(selected_ids)) if has_task else False
        menu.add_command(
            label="Copy",
            state=tk.NORMAL if (can_copy_cut and self._on_copy) else tk.DISABLED,
            command=lambda: self._invoke_copy(selected_ids),
        )
        menu.add_command(
            label="Cut",
            state=tk.NORMAL if (can_copy_cut and self._on_cut) else tk.DISABLED,
            command=lambda: self._invoke_cut(selected_ids),
        )

        # A paste takes the place of the clicked row, at its own level.
        # Putting the rows inside it is the separate entry below - see
        # ClipboardService.resolve_target.
        anchor_id = task_id if has_task else None
        can_paste = (self._can_paste and self._can_paste(anchor_id)) if self._can_paste else False
        can_paste_inside = (
            has_task and self._can_accept_paste(task_id)
            and self._can_paste and self._can_paste(task_id, True)
        ) if self._can_paste else False
        menu.add_command(
            label="Paste",
            state=tk.NORMAL if (can_paste and self._on_paste) else tk.DISABLED,
            command=lambda: self._invoke_paste(anchor_id),
        )
        menu.add_command(
            label="Paste as Sub-Task",
            state=tk.NORMAL if (can_paste_inside and self._on_paste)
            else tk.DISABLED,
            command=lambda: self._invoke_paste(task_id, True),
        )

    def _add_undo_entries(self, menu) -> None:
        """Undo and Redo, live over empty space as well as rows."""
        menu.add_command(
            label="Undo",
            state=tk.NORMAL if (self._can_undo and self._can_undo())
            else tk.DISABLED,
            command=self._invoke_undo,
        )
        menu.add_command(
            label="Redo",
            state=tk.NORMAL if (self._can_redo and self._can_redo())
            else tk.DISABLED,
            command=self._invoke_redo,
        )

    def _after_menu(self, action, *args):
        """
        Run a menu action once the menu itself has gone.

        PARAMETERS:
        -----------
        action : Callable
            The handler to run.
        *args
            What to hand it.

        DEVELOPMENT NOTES:
        ------------------
        A menu entry's command runs inside the menu's own event loop, and on
        macOS that loop belongs to the system: tk_popup does not return until
        the native menu has finished tracking. Anything that opens a window
        from in there - the create form, the edit form, the delete prompt -
        builds it underneath a menu that is still up, and it does not come
        forward until the loop unwinds. What the user sees is a first click
        that appears to do nothing and a second one that works.

        Scheduling on the idle queue puts the window after the menu rather
        than inside it. Only the entries that open one are deferred; a move or
        an indent changes the tree and can happen where it stands.

        Callers that have no event loop to schedule on - a torn-down window -
        fall through and run it directly, since not doing the thing at all is
        worse than doing it a moment early.
        """
        try:
            self.tree.after_idle(action, *args)
        except tk.TclError:
            logger.debug("No event loop to defer %s on; running it now",
                         getattr(action, '__name__', action))
            action(*args)

    def _invoke_move(self, task_ids, target):
        """Move every selected row, reporting a failure rather than swallowing it."""
        chosen = ([task_ids] if isinstance(task_ids, str) else list(task_ids))
        logger.info("Context menu: move %d selected task(s) to %s",
                    len(chosen), target)
        try:
            self._on_move(chosen, target)
        except Exception:
            logger.exception("Could not move selected tasks %s to %s",
                             chosen, target)

    def _selection_including(self, task_id):
        """
        The rows an action should act on: the selection, or the clicked row.

        DEVELOPMENT NOTES:
        ------------------
        show() already keeps a multi-row selection when the clicked row is
        part of it, and collapses it onto that row when it is not - so the
        selection is the right answer wherever there is one. The clicked row
        is the fallback for a menu opened without the tree having a selection
        at all, which a right-click on a fresh window produces.
        """
        if task_id is None:
            return []
        selected = [str(item) for item in self.tree.selection()]
        return selected if task_id in selected else [task_id]

    def _invoke_level(self, task_ids, action):
        """Indent or outdent the chosen tasks."""
        handler = (self._on_indent if action == 'indent'
                   else self._on_outdent)
        if not handler:
            return
        logger.info("Context menu: %s task(s) %s", action, task_ids)
        try:
            handler(task_ids)
        except Exception:
            logger.exception("Could not %s task(s) %s", action, task_ids)

    def _invoke_create(self, task_id, task_type):
        """Create a new task of the chosen type at the clicked row."""
        if not self._on_create:
            return
        logger.info("Context menu: create a %s at %s", task_type, task_id)
        try:
            self._on_create(task_type, task_id)
        except Exception:
            logger.exception("Could not create a %s at %s", task_type, task_id)

    def _invoke_undo(self):
        """Undo the last change."""
        if not self._on_undo:
            return
        try:
            self._on_undo()
        except Exception:
            logger.exception("Could not undo")

    def _invoke_redo(self):
        """Redo the last undone change."""
        if not self._on_redo:
            return
        try:
            self._on_redo()
        except Exception:
            logger.exception("Could not redo")

    def _invoke_edit(self, task_id):
        """Open the edit window for the clicked task."""
        if not self._on_edit:
            return
        logger.info("Context menu: edit task %s", task_id)
        try:
            self._on_edit(task_id)
        except Exception:
            logger.exception("Could not edit task %s", task_id)

    def _invoke_delete(self, task_id):
        """Delete every selected row, or the clicked one when none is picked."""
        if not self._on_delete:
            return
        delete_ids = self._selection_including(task_id)
        logger.info("Context menu: delete %d task(s) %s",
                    len(delete_ids), delete_ids)
        try:
            self._on_delete(delete_ids)
        except Exception:
            logger.exception("Could not delete task(s) %s", delete_ids)

    def _invoke_add_to_timeline(self, task_id):
        """Turn Show-in-timeline on for every selected row."""
        if not self._on_add_to_timeline:
            return
        timeline_ids = self._selection_including(task_id)
        logger.info("Context menu: add %d task(s) to the timeline %s",
                    len(timeline_ids), timeline_ids)
        try:
            self._on_add_to_timeline(timeline_ids)
        except Exception:
            logger.exception("Could not add task(s) %s to the timeline",
                             timeline_ids)

    def _invoke_copy(self, selected_ids):
        """Copy selected tasks to clipboard."""
        if not self._on_copy:
            return
        logger.info("Context menu: copy tasks %s", selected_ids)
        try:
            self._on_copy(selected_ids)
        except Exception:
            logger.exception("Could not copy tasks %s", selected_ids)

    def _invoke_cut(self, selected_ids):
        """Cut selected tasks to clipboard."""
        if not self._on_cut:
            return
        logger.info("Context menu: cut tasks %s", selected_ids)
        try:
            self._on_cut(selected_ids)
        except Exception:
            logger.exception("Could not cut tasks %s", selected_ids)

    def _invoke_paste(self, focused_id, inside=False):
        """
        Paste from the clipboard at the row the menu was opened over.

        PARAMETERS:
        -----------
        focused_id : Optional[str]
            The row the menu was opened over, or None for empty space.
        inside : bool
            True for "Paste as Sub-Task", which puts the rows underneath
            that row instead of in its place.
        """
        if not self._on_paste:
            return
        logger.info("Context menu: paste at %s, %s", focused_id,
                    "inside it" if inside else "beside it")
        try:
            self._on_paste(focused_id, inside)
        except Exception:
            logger.exception("Could not paste at %s", focused_id)

    def _can_accept_paste(self, task_id: str) -> bool:
        """
        Check if a task can accept pasted items (i.e., it's a container type).
        
        PARAMETERS:
        -----------
        task_id : str
            The task ID to check
            
        RETURNS:
        --------
        bool
            True if the task can have children (and thus accept paste)
        """
        project = self._project_getter()
        if not project or not task_id:
            return False
        task = project.get_task_by_id(task_id)
        if not task:
            return False
        return task.can_have_children

    def _close(self):
        """Tear down the previous menu, if one is still around."""
        if self._menu is None:
            return
        try:
            self._menu.destroy()
        except tk.TclError:
            pass
        self._menu = None
