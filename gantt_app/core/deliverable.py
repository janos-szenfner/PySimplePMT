"""
Deliverables - what the plan produces, tracked apart from the work that
produces it.

WHY THIS MODULE EXISTS:
======================
A deliverable is not a task. It carries no start date, no duration, no
dependency links and no calendar, so it takes no part in scheduling: the
Deliverables tab is a checklist of what is owed, not another way of drawing
the plan. Making it a task type would drag every deliverable onto the Gantt
chart and into the reschedule loop, which is the reason the old Deliverable
task type was retired - see RETIRED_TASK_TYPES in gantt_app.core.models.

What it shares with Task is the shape of the list it lives in: a flat
Project.deliverables collection linked by parent_id, so every hierarchy
operation the task list knows - indent, outdent, re-parent, order - has a
direct equivalent here.

DEVELOPMENT NOTES:
------------------
Progress and status are stored separately and kept in step by the writers
rather than derived from each other. A leaf's status follows its progress
(0 is To Do, 100 is Done, anything between is In Progress) unless somebody
says otherwise, and setting a status writes the matching progress. A
deliverable with children takes its progress from them and its status from
that progress; see roll_up_deliverables on Project.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
import logging
import uuid

# The standard library directly rather than utils.log.get_logger, for the
# same reason models.py does: this is the bottom layer, and utils imports it.
logger = logging.getLogger(__name__)

from gantt_app.core.priority import (
    DEFAULT_PRIORITY, normalize_priority)


#: What a deliverable may be. To Do is the default and the first value, so a
#: dropdown opens on it.
DELIVERABLE_STATUSES = ('To Do', 'In Progress', 'Done')
STATUS_TO_DO, STATUS_IN_PROGRESS, STATUS_DONE = DELIVERABLE_STATUSES


def status_for_progress(progress: int) -> str:
    """
    The status a percentage reads as.

    A leaf with no status chosen shows what its progress says: nothing
    started, underway, or done. The three statuses carry no information the
    percentage does not, so the display derives one from the other rather
    than storing two answers that can disagree.
    """
    progress = max(0, min(100, int(progress or 0)))
    if progress >= 100:
        return 'Done'
    if progress > 0:
        return STATUS_IN_PROGRESS
    return STATUS_TO_DO


def progress_for_status(status: str, current: int = 0) -> int:
    """
    The percentage a status writes onto a leaf.

    Done is 100 and To Do is 0. In Progress keeps whatever partial progress
    the row already holds - a row at 60% marked In Progress is still 60% -
    and starts at 1 for a row that held none, so the answer is never "in
    progress at nothing".
    """
    if status == 'Done':
        return 100
    if status == STATUS_TO_DO:
        return 0
    current = max(0, min(100, int(current or 0)))
    return current if 0 < current < 100 else 1


#: The five health states a deliverable row or a whole list can be in.
#: 'done' is green, 'on_track' blue, 'not_started' gray, 'at_risk' amber
#: and 'overdue' red - the colors the Deliverables board paints them in.
DELIVERABLE_HEALTHS = ('done', 'on_track', 'not_started',
                     'at_risk', 'overdue')


def deliverable_health(deliverable: 'Deliverable',
                       today=None) -> str:
    """
    The health one deliverable row is in.

    Done is green; a row owed before today and not finished is red. Between
    those, anything with progress is on track (blue) and anything without
    is not yet started (gray). Deliverables carry no start date, so "not
    yet due to start" reads as the row nobody has begun - a leaf at 0%
    whose date is still ahead.
    """
    today = today or datetime.now().date()
    if deliverable.progress >= 100 or deliverable.status == 'Done':
        return 'done'
    if (deliverable.due_date
            and deliverable.due_date.date() < today):
        return 'overdue'
    if deliverable.progress > 0 or deliverable.status == STATUS_IN_PROGRESS:
        return 'on_track'
    return 'not_started'


def overall_deliverable_health(deliverables, today=None) -> str:
    """
    The one answer a whole deliverable list is worth.

    WHAT THE RULE IS:
    -----------------
    The worst flag wins, the way the Deliverables view reads it: green
    only when every row is done; blue while nothing is overdue; amber once
    a row is late but the list's final deadline - the furthest due date
    owed - is still ahead; red when the delay has run past that deadline,
    or when the final deadline has passed and rows are still unfinished.
    An empty list counts as not started.
    """
    today = today or datetime.now().date()
    items = [d for d in deliverables or () if d is not None]
    if not items:
        return 'not_started'

    healths = [deliverable_health(d, today) for d in items]
    if all(h == 'done' for h in healths):
        return 'done'

    deadlines = [d.due_date.date() for d in items if d.due_date]
    final_deadline = max(deadlines) if deadlines else None
    deadline_passed = final_deadline is not None and final_deadline < today
    if deadline_passed:
        return 'overdue'
    if 'overdue' in healths:
        return 'at_risk'
    return 'on_track'


def rolled_up_deliverable_progress(children, tasks=()) -> int:
    """
    The completion a deliverable takes from the items under it.

    PARAMETERS:
    -----------
    children : list
        Its direct children. Deeper levels have already settled by the time
        this is asked - the caller walks deepest first, the way
        Project.roll_up_summaries does for tasks.
    tasks : list, optional
        The tasks assigned to it - the work the deliverable wraps. Each
        counts weight 1 beside the children: a task is a fact about the
        deliverable, not a measure of it, so it gets no weight of its own.
        (Duration-weighting was considered and rejected: a milestone's
        zero length would count a finished go-live as nothing.)

    RETURNS:
    --------
    int
        A percentage from 0 to 100. A deliverable with neither is 0.

    WHAT THE RULE IS:
    -----------------
    A weighted average: each child counts for its weight, which defaults to
    1, and each assigned task counts for one share. A plan that never sets
    a weight gets the plain average the formula reduces to - (sum of
    progresses) / (number of inputs) - which is also the answer when every
    weight is 0, since a row that counts for nothing cannot all count for
    nothing.
    """
    percentages = [max(0, min(100, int(child.progress or 0)))
                   for child in children]
    try:
        weights = [max(0.0, float(getattr(child, 'weight', 1.0) or 0.0))
                   for child in children]
    except (TypeError, ValueError):
        logger.warning("A child weight is not a number; counting every "
                       "child equally")
        weights = [1.0] * len(children)

    for task in tasks or ():
        percentages.append(max(0, min(100, int(task.progress or 0))))
        weights.append(1.0)

    if not percentages:
        return 0

    total_weight = sum(weights)
    if total_weight <= 0:
        return int(round(sum(percentages) / len(percentages)))
    return int(round(
        sum(weight * percent
            for weight, percent in zip(weights, percentages)) / total_weight
    ))


@dataclass
class Deliverable:
    """
    One deliverable or sub-deliverable in the Deliverables tab.

    Attributes:
        id: Unique identifier
        name: Display name; may be blank, like a task's
        parent_id: The deliverable it sits under, or None at the top level
        status: One of DELIVERABLE_STATUSES
        progress: Completion percentage (0-100); rolled up while it has
            children
        weight: How much this row counts in its parent's progress
        assignees: Who it belongs to - resource or team names, or free
            text; several can share a row
        due_date: When it is owed, or None
        priority: One of PRIORITY_LEVELS
        tags: Free-text tags, shown comma-joined
        details: Notes - description, acceptance criteria
        task_ids: The tasks, subtasks and milestones assigned to it -
            their progress counts into the roll-up as weight-1 inputs
    """
    id: str
    name: str = ""
    parent_id: Optional[str] = None
    status: str = STATUS_TO_DO
    progress: int = 0
    weight: float = 1.0
    assignees: List[str] = field(default_factory=list)
    due_date: Optional[datetime] = None
    priority: str = DEFAULT_PRIORITY
    tags: List[str] = field(default_factory=list)
    details: str = ""
    task_ids: List[str] = field(default_factory=list)

    def __post_init__(self):
        """Coerce whatever arrived into the values the field means."""
        try:
            self.progress = max(0, min(100, int(self.progress or 0)))
        except (TypeError, ValueError):
            self.progress = 0

        # A status the app does not know - a hand-edited file, an import -
        # reads as what the progress says rather than failing the row.
        if self.status not in DELIVERABLE_STATUSES:
            self.status = status_for_progress(self.progress)

        try:
            self.weight = float(self.weight)
        except (TypeError, ValueError):
            self.weight = 1.0
        if self.weight < 0:
            self.weight = 0.0

        # Retired five-step names land on their rung of the ten-step
        # scale rather than the default; see LEGACY_PRIORITIES.
        self.priority = normalize_priority(self.priority)

        self.tags = [str(tag) for tag in (self.tags or []) if str(tag)]
        self.details = str(self.details or '')
        self.name = str(self.name or '')

        self.assignees = self._normalise_assignees(self.assignees)
        self.task_ids = self._normalise_task_ids(self.task_ids)

    @staticmethod
    def _normalise_assignees(assignees):
        """Read assignees as a list, including the old comma-string shape."""
        # Assignees arrive as a list of names; a lone string - an older
        # file, a caller that still speaks the old shape - reads as one.
        if isinstance(assignees, str):
            return [part.strip() for part in assignees.split(',')
                    if part.strip()]
        return [str(name).strip() for name in (assignees or [])
                if str(name).strip()]

    @staticmethod
    def _normalise_task_ids(task_ids):
        """Task ids, once each, in the order they were assigned."""
        # Task ids are kept once each, in the order they were assigned.
        seen = set()
        kept = []
        for task_id in task_ids or []:
            task_id = str(task_id)
            if task_id and task_id not in seen:
                seen.add(task_id)
                kept.append(task_id)
        return kept

    @property
    def is_done(self) -> bool:
        """Whether this row is finished; anything short of 100 is not."""
        return self.progress >= 100

    @classmethod
    def create(cls, name: str = "", parent_id: Optional[str] = None,
               deliverable_id: Optional[str] = None, **kwargs) -> 'Deliverable':
        """
        A new deliverable.

        PARAMETERS:
        -----------
        deliverable_id : str, optional
            Identifier to use. Pass Project.next_deliverable_id() for
            sequential numbering; omitted, a UUID is generated so callers
            without a project to hand still get a unique ID.
        """
        return cls(id=deliverable_id or str(uuid.uuid4()),
                   name=name, parent_id=parent_id, **kwargs)

    def to_dict(self) -> dict:
        """Convert to a dictionary for serialization."""
        return {
            'id': self.id,
            'name': self.name,
            'parent_id': self.parent_id,
            'status': self.status,
            'progress': self.progress,
            'weight': self.weight,
            'assignees': list(self.assignees),
            'due_date': (self.due_date.isoformat()
                         if self.due_date else None),
            'priority': self.priority,
            'tags': list(self.tags),
            'details': self.details,
            'task_ids': list(self.task_ids),
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Deliverable':
        """
        Build a deliverable from a saved dictionary.

        DEVELOPMENT NOTES:
        ------------------
        The date is parsed here rather than left to the file reader's
        *_date convention: that convention only walks the top level and the
        'tasks' list it knows about, so a 'deliverables' key would reach
        here with the date still a string. The Task.from_dict pattern does
        the same for its own dates.
        """
        due_date = data.get('due_date')
        if isinstance(due_date, str):
            try:
                due_date = datetime.fromisoformat(due_date)
            except (TypeError, ValueError):
                logger.warning("Deliverable %r has an unreadable due date "
                               "%r; dropping it",
                               data.get('name', 'unknown'), due_date)
                due_date = None
        elif not isinstance(due_date, datetime) and due_date is not None:
            logger.warning("Deliverable %r has a due date that is not a "
                           "date %r; dropping it",
                           data.get('name', 'unknown'), due_date)
            due_date = None

        # Files from before assignees became a list carry a single
        # 'assignee' string; read it as the one-element list it meant.
        assignees = data.get('assignees')
        if assignees is None:
            legacy = data.get('assignee')
            assignees = [legacy] if legacy else []

        return cls(
            id=str(data.get('id') or uuid.uuid4()),
            name=str(data.get('name') or ''),
            parent_id=data.get('parent_id') or None,
            status=data.get('status', STATUS_TO_DO),
            progress=data.get('progress', 0),
            weight=data.get('weight', 1.0),
            assignees=list(assignees),
            due_date=due_date,
            priority=data.get('priority', DEFAULT_PRIORITY),
            tags=list(data.get('tags') or []),
            details=str(data.get('details') or ''),
            task_ids=list(data.get('task_ids') or []),
        )
