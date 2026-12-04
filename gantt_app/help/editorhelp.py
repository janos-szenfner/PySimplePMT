"""
The reference window behind the task editor's Help button.

WHY THIS MODULE EXISTS:
======================
The editor asks for a type, two dates, a duration, a calendar, a milestone
flag and a percentage, and what those mean to the plan is not obvious from
the form: how changing one of the three schedule boxes settles the other two,
why a finish lands where it does, which days count as worked, why turning
Milestone on empties a box, what a sub-task does to its parent's dates. The
form has no room to say, and the answers do not change often enough to belong
on it.

It answers all of it: every field on the form, how the start, end and
duration settle against each other, which days the calendar counts as worked
and why a task moved after being saved. The Dependency tab keeps its own
reference, which answers the same kind of question about links.

DEVELOPMENT NOTES:
------------------
Content only. The window itself is ReferenceWindow, shared with the
dependency reference - see gantt_app/help/reference.py.

The sections follow the order of the fields on the General tab, so someone
looking at a box on the form finds it in the same place here.
"""

from gantt_app.help.reference import ReferenceWindow


#: The reference text, as (heading, [paragraph, ...]).
#:
#: Written for this application: the names match the fields on the General
#: tab, and the worked examples use its inclusive end dates.
HELP_SECTIONS = (
    (
        "What this form is",
        [
            "Everything the plan knows about one row. The General tab holds "
            "what it is, when it happens and how it is drawn; the Dependency "
            "tab holds what it waits for, and has a Help button of its own.",

            "Every section below is named after a field on the form, in the "
            "order the fields appear, so a box you are looking at is found in "
            "the same place here. Use the search box at the top: it matches "
            "any word or number, Enter walks the hits and Escape clears it.",
        ],
    ),
    (
        "Type: the levels of a plan",
        [
            "Phase - the outermost grouping, a stage of the project. A "
            "container: it holds no work of its own, and its dates and "
            "progress come from what is inside it.",

            "Task - the primary unit of work. This is the level that holds a "
            "duration, a start, a finish and a percentage complete. A task "
            "under another is a sub-task; that is the indent talking, not a "
            "type.",

            "Milestone - not a type but a switch on a task: a length of "
            "nought days marking a moment. Its finish is its start, and it "
            "draws as a diamond.",

            "Any row can be retyped here, nested or not. The menu used to "
            "be greyed out for a row with a parent, which left a sub-task "
            "no way to say what it was.",

            "A row keeps its type wherever it is moved. Indent and Outdent "
            "change where it sits and nothing else, so a Task indented "
            "under another Task is still a Task and can still hold "
            "sub-tasks. The Type column in the list is the quick way to "
            "change one: double-click the cell and pick from the list.",
        ],
    ),
    (
        "Tasks",
        [
            "A task is a piece of work with a start and an end. It is drawn "
            "on the chart as a horizontal bar across the days it spans, so "
            "the plan can be read at a glance.",

            "Tasks may run one after another or side by side. Nothing stops "
            "two bars overlapping - independent work happening at the same "
            "time is what that looks like. Use the Dependency tab when one "
            "task genuinely has to wait for another, rather than typing dates "
            "that happen to fall in the right order.",
        ],
    ),
    (
        "Sub-tasks and containers",
        [
            "A sub-task is a task belonging to another one. Its parent is "
            "shown on the form and cannot be changed here.",

            "A row with children brackets them rather than holding work of "
            "its own. Its dates come from its children - the earliest start "
            "and the latest finish - and its progress is theirs, so editing "
            "the dates of a row that has children has no lasting effect: the "
            "next reschedule takes them from the children again.",

            "That is also why the Duration box is filled in but not yours to "
            "type in on a row with children. The number shown is what "
            "the children span, reported rather than stored.",
        ],
    ),
    (
        "Milestones",
        [
            "A milestone marks a moment rather than a span of work: design "
            "approved, MVP released, client sign-off. It takes no time, so "
            "its end date is its start date and its duration is nought. "
            "Turning Is Milestone on writes those in; turning it off gives "
            "the row a day again.",

            "The switch and the duration box say the same thing: typing a "
            "nought into Duration switches the flag on, and typing a real "
            "length on a milestone switches it back off - the row is a task "
            "again. That is also the way back from a milestone made by "
            "mistake.",

            "Because a milestone occupies no day, a task that follows one on "
            "the 15th starts on the 15th, not the 16th.",

            "Milestones are drawn as a diamond instead of a bar, which is "
            "what makes them stand out when the plan is shown to somebody "
            "who did not write it.",
        ],
    ),
    (
        "Start date, end date and duration",
        [
            "Dates are written as YYYY-MM-DD - 2026-08-15. The button beside "
            "each box opens a calendar, which fills it in correctly whatever "
            "the local date convention is.",

            "End dates cover the whole of their day. A task running from the "
            "1st to the 5th lasts five days, and the Duration field counts it "
            "that way. A one-day task finishes on the day it starts.",

            "Duration is *working* effort, not elapsed time - see the two "
            "sections below. It is the number that stays the same when a task "
            "crosses a weekend.",

            "The form points out a date it cannot read, or a required one "
            "left empty, as you type. It says so beneath the fields rather "
            "than waiting for Save, so a mistyped date is caught while you "
            "are still looking at it.",
        ],
    ),
    (
        "Editing the start, end and duration",
        [
            "All three boxes are yours to type in, and changing one settles "
            "the other two (there is no scheduling-options menu to set first). "
            "Which one you change decides what follows:",

            "Change the Duration and the end moves; the start stays put.",

            "Change the End date and the start moves; the duration stays the "
            "same.",

            "Change the Start date and a Start No Earlier Than constraint is "
            "set on that date, so auto-scheduling cannot drag it back; the end "
            "stays put and the duration follows. Remove the constraint on the "
            "Advanced tab to let the start be driven by the links again.",

            "The three are settled when you save (or, in the grid, when you "
            "leave the cell), not letter by letter as you type.",
        ],
    ),
    (
        "How the end date is worked out",
        [
            "A finish is walked, not added. Starting at the start date, the "
            "calendar is stepped through one day at a time and one day of "
            "duration is spent only on a day that is worked.",

            "So a task reaching a weekend pauses on the Saturday and resumes "
            "on the Monday. It finishes further out on the wall calendar "
            "without holding any more work.",

            "Worked example: five days of work starting Thursday 3 September "
            "2026 finishes on Wednesday 9 September - seven calendar days "
            "later, because the Saturday and the Sunday are not worked. The "
            "Duration box still says five.",

            "This is why the two measurements are kept apart. Duration is the "
            "effort a task holds and does not change when it crosses a "
            "weekend; the bar on the chart is drawn across the elapsed days "
            "and does.",

            "A task cannot start on a day nobody works. One typed or dragged "
            "onto a Saturday starts on the Monday instead, and the finish is "
            "worked out from there.",
        ],
    ),
    (
        "How the working calendar decides",
        [
            "Which days count as worked is set in Actions > Calendar "
            "Settings, and is read in a strict order. The first rule that "
            "answers wins:",

            "1. A manual override on that exact date. Highest priority - "
            "nothing can overturn it. This is how a single Saturday is made a "
            "working day, or a Wednesday taken off for a shutdown.",

            "2. A public holiday in any country or region the plan observes. "
            "The union applies: a date that is a holiday in any of them is "
            "not worked.",

            "3. A holiday listed in the plan, or one that recurs every year - "
            "usually carried in from an imported file.",

            "4. The working week. Saturday and Sunday off unless the plan "
            "says otherwise.",

            "So a date named as a working day is worked even if it is a "
            "Saturday and a public holiday at once. Somebody typing that date "
            "into the overrides list could see what it was and meant it.",
        ],
    ),
    (
        "Working calendar: a task on its own",
        [
            "The Working calendar box picks which calendar this task is "
            "scheduled against. Project Default is the plan's own, which is "
            "what almost every task follows.",

            "A task may follow a different one - a weekend-only shift for "
            "work that can only touch production on a Saturday, a 24/7 "
            "calendar for something that runs unattended. Picking one "
            "re-dates the task immediately, before you save, so you can see "
            "where it lands.",

            "Worked example: a three-day task starting Thursday 10 September "
            "2026 runs to Monday 14 September on the standard week. On a "
            "weekend-only calendar it cannot begin on a Thursday at all, so "
            "it starts on Saturday 12 September. On a 24/7 calendar it runs "
            "10 to 12 September straight through.",

            "The box only appears when the plan has named calendars to "
            "choose from. New ones are made in Calendar Settings.",
        ],
    ),
    (
        "% Completion",
        [
            "Progress runs from 0 to 100 and shades that much of the task's "
            "bar, so how far along a task is can be read against the line "
            "marking today: a bar less shaded than it should be by now is "
            "behind.",

            "Progress on a row with children is not entered - it is theirs, "
            "counted in the way that suits the level, so a phase of ten tasks "
            "is not dragged to 100% by one finished task.",

            "A milestone is either reached or not; it has no partial "
            "progress.",
        ],
    ),
    (
        "Status",
        [
            "Two checkboxes, Estimated and Inactive. Neither ticked is the "
            "ordinary Active row; there is no Active box, because anything "
            "not Inactive is active. It is the planner's own mark on the row, "
            "separate from how far the work has got.",

            "Estimated can also be Inactive: tick both and the row reads as "
            "Inactive - on the grid, the chart and the dashboard - while the "
            "Estimated tick is remembered, so clearing Inactive brings the "
            "row back to Estimated rather than to Active.",

            "Active is the ordinary case and leaves the list's Status column "
            "blank. Estimated shows a bold E, for a row whose dates or effort "
            "are still a guess. Inactive shows a bold I, for a task set aside "
            "without deleting it. The letter alone is bold, not the whole "
            "row.",

            "An Inactive row is struck through in grey, and its bar is "
            "dropped from the Gantt chart - its row stays on the list, but "
            "nothing is drawn for it on the timeline. Estimated and Active "
            "rows are drawn as usual.",

            "The dashboard's summary counts the three as shares of the plan "
            "that come to a hundred. A plan saved by an older version, whose "
            "tasks carried a Draft status, opens with those rows read as "
            "Active.",
        ],
    ),
    (
        "Priority",
        [
            "A label for the reader, and for sorting and filtering. It "
            "changes no dates: the scheduler places work by the calendar and "
            "the links, not by how important it is.",

            "If a high-priority task has to happen first, say so with a "
            "dependency or a Start No Earlier Than constraint. Priority alone "
            "will not move it.",
        ],
    ),
    (
        "Advanced tab: Deadline",
        [
            "A target finish, on the Advanced tab. It does not move the "
            "schedule - the dates still come from the links and the calendar "
            "- but a forecast finish later than the deadline is flagged: the "
            "Gantt bar gets a red downward arrow with a dashed guide line and "
            "a red outline, and the hover text shows how many days early or "
            "late the finish is.",

            "Reset to N/A clears the deadline and takes the marks away. A "
            "deadline the finish still meets is drawn green and flags "
            "nothing.",
        ],
    ),
    (
        "Advanced tab: Constraint",
        [
            "How the task is pinned, the PMP way: N/A (unconstrained, the "
            "default), As Soon or As Late As Possible, Start or Finish No "
            "Earlier or No Later Than, and Must Start or Finish On. The "
            "Constraint Date is enabled only for the six that need one; the "
            "others carry no date.",

            "A constraint drives the schedule. Must Start On and Must Finish "
            "On hard-lock the start or finish to the date, overriding a "
            "predecessor that would push the task later; Start and Finish No "
            "Earlier Than floor the start or finish, moving the task later "
            "when the links would place it sooner. As Late As Possible pushes "
            "the task as late as it can go without extending its summary or "
            "delaying a task that waits for it, so a row set this way ends "
            "level with the phase it sits in. A task left at N/A - which is "
            "every task until you set one - stays driven purely by its "
            "dependencies, so turning constraints on elsewhere never disturbs "
            "an unconstrained task.",

            "The chart marks them - a blue bracket for the semi-flexible "
            "constraints and As Late As Possible, a red lock for Must Start "
            "and Must Finish On.",

            "If the date contradicts the network - a Must Finish On earlier "
            "than a predecessor can allow, or a No-Later date the task lands "
            "past (held there by a link, by its parent phase, or by where it "
            "already sits) - saving raises a conflict dialog. Keep Constraint "
            "forces the date and marks the task at negative float (a red bar "
            "and a warning sign); Remove Predecessors, offered when the task "
            "has links to drop, clears them and pulls the task onto the date "
            "so it is met; Cancel Constraint drops it back to N/A.",
        ],
    ),
    (
        "Advanced tab: Task Type and Effort-Driven",
        [
            "How the task's duration, work and resource units move when one "
            "is changed. It applies only when the task has a resource at more "
            "than 0%; with no resources the task stays duration-driven as "
            "before.",

            "Task Type: Fixed Units (default) holds each resource's "
            "allocation - editing duration recomputes work and vice versa; "
            "Fixed Work holds the total hours - editing duration adjusts the "
            "allocation; Fixed Duration holds the length - editing work "
            "adjusts the allocation and duration is locked.",

            "Effort-Driven: on, adding or removing a resource keeps the total "
            "work (a second resource halves the duration); off, the work "
            "changes and the duration holds. Fixed Work is always "
            "effort-driven and its box is locked on; milestones, summaries "
            "and manually scheduled tasks disable both controls.",

            "Work = Duration x Units, in the project's hours per day. If one "
            "Save changes two of the three at once, the editor asks which to "
            "keep and recomputes the other rather than guessing.",
        ],
    ),
    (
        "Gantt Chart display",
        [
            "Show in timeline decides whether this row's bar is drawn on the "
            "chart. A new task starts off the timeline, so the chart stays "
            "empty until you put a task on it; tick this to add its bar. "
            "Hidden or not, the row stays in the plan - its dates still count "
            "towards its parent's, and anything depending on it still follows "
            "it.",

            "Bar shape changes how the bar's ends are drawn - Rectangle "
            "for square ends, Rounded for a pill, Default for the chart's "
            "own slight round. Bar color carries no meaning "
            "to the application: nothing is scheduled, grouped or exported "
            "differently because of it. It is there to let a reader tell "
            "work streams apart - one colour per team, per phase, or per "
            "whatever the plan is organised around.",

            "New rows start on a colour chosen by what they are, so tasks, "
            "sub-tasks and milestones are already distinguishable before "
            "anybody picks anything.",
        ],
    ),
    (
        "Details",
        [
            "Free notes about the row. They travel with the plan, are saved "
            "with it, and appear in the exports that have somewhere to put "
            "them.",

            "Nothing in them is parsed. They are for the people reading the "
            "plan, not for the scheduler.",
        ],
    ),
    (
        "Dependencies",
        [
            "The Dependency tab is where one task is made to wait for "
            "another. It carries its own Help button covering the four link "
            "types, hardness, and lag and lead.",

            "In short: a link says which end of this task is held by which "
            "end of another, a Hard link pins the date exactly while a Soft "
            "one is only a floor, and a lag is a wait built into the link - "
            "counted in the project's working days.",

            "A link on a summary (a row with children) reaches the work "
            "inside it: any child that waits for nothing of its own begins "
            "when the summary can, on the date its predecessor sets. A child "
            "that must follow another says so with its own link, and that "
            "chain runs in order from there.",
        ],
    ),
    (
        "Why a box is shaded",
        [
            "A shaded box is one the application is filling in, not one that "
            "is broken. Two things do it:",

            "The end date of a milestone, which has none by definition.",

            "The dates and the duration of a row with children, which are "
            "what its children span rather than numbers of its own.",
        ],
    ),
    (
        "Why the dates moved after saving",
        [
            "Almost always one of four rules, in this order of likelihood:",

            "The start landed on a day nobody works and was moved to the next "
            "working day. Check the working week, the holidays and any "
            "override on that date.",

            "A dependency moved it. A Hard link pins a date exactly; check "
            "the Dependency tab for what this task follows and with what lag.",

            "A Start No Earlier Than constraint is holding it. That is a "
            "floor on the Advanced tab and only ever pushes work later.",

            "It follows a calendar of its own. A weekend-only task cannot "
            "start on a Tuesday, whatever was typed.",

            "What never happens silently is the effort changing. A calendar "
            "change holds the duration and moves the finish, which is why a "
            "task can end later without holding any more work.",
        ],
    ),
    (
        "The timeline",
        [
            "The dates run across the top as a calendar strip: a band "
            "naming the month, and under it a cell per day carrying its "
            "number. Where a plan is too long for every day to have a cell "
            "the strip falls back to one per week, and then to the month "
            "band alone - the zoom controls in the status bar move between "
            "them, and Fit returns to the whole plan.",

            "Days nobody works are shaded down the whole chart, so a weekend "
            "or a holiday can be seen behind the bars rather than counted "
            "out. Which days those are comes from the project's own calendar "
            "- a task following a calendar of its own is still drawn against "
            "the same strip, because there is only one set of columns.",

            "Today's column is tinted, which is what the shading on each bar "
            "is read against.",
        ],
    ),
)


class EditorHelpWindow(ReferenceWindow):
    """
    A scrollable reference on the task editor's fields.

    DEVELOPMENT NOTES:
    ------------------
    Everything but the words is in ReferenceWindow, which the Dependency
    tab's Help button shares. Not modal, so it can be read while the editor
    is open behind it - which is the whole point of a Help button on a form.
    """

    WINDOW_TITLE = "Task Editor - Help"
    WINDOW_GEOMETRY = "780x700"
    SECTIONS = HELP_SECTIONS

    #: Searchable, now that it is long enough to be looked things up in.
    #:
    #: It was not, and the reason was that a screen or two is faster read
    #: than searched. That was true of the seven short sections this used to
    #: be and is not true of the nineteen it now has - a reader wanting to
    #: know what shades a box should not have to scroll for it.
    SEARCHABLE = True

    #: This window's own; the dependency reference keeps a separate one.
    _open_window = None
