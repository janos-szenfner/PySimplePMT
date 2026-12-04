"""
The full user guide: every field, every rule, and how the dates are worked out.

WHY THIS MODULE EXISTS:
======================
Two short references already existed - one behind the task editor's Help
button, one behind the Dependency tab's - and both are deliberately narrow:
they explain the form the reader is looking at and nothing else. Neither
answers "what is a Phase", "why did my task move", "what does float
mean", or "which calendar is this task on", and those are the questions that
send somebody to the source code.

This is the whole of it in one window, opened by the ? on the icon bar or
About > Help, with a search box across the top - because a guide this long is
not read, it is looked things up in.

DEVELOPMENT NOTES:
------------------
The content is a plain data structure - (heading, [paragraph, ...]) - which is
what ReferenceWindow renders and what the search walks. Prose rather than
markup so it stays readable in the source, and written here rather than
fetched so the guide works with no network and nothing to download: the same
rule the rest of the application follows.

The numbers in the worked examples are real. Every date in here was produced
by the scheduler rather than typed from memory, because a guide that disagrees
with the application is worse than no guide - the reader believes it, and the
disagreement is only found much later. There is a test that re-derives them.
"""

from gantt_app.help.reference import ReferenceWindow


#: The guide, as (heading, [paragraph, ...]).
#:
#: Ordered the way somebody meets the application: what the pieces of a plan
#: are, then how to describe one, then how the dates are worked out, then the
#: things built on top of the dates, then getting plans in and out.
GUIDE_SECTIONS = (
    (
        "What this application is",
        [
            "A desktop planner: a task list on the left, a Gantt chart on "
            "the right, and one working-day calendar behind both. Everything "
            "is a plain file on your machine - nothing is uploaded and "
            "nothing needs a network.",

            "The two panes are one plan. Selecting, editing or reordering in "
            "the list moves the chart, and the divider between them can be "
            "dragged to give either side more room.",

            "Use the search box at the top of this window to find anything "
            "here: a field name, a rule, a number, a date. Enter walks "
            "through the hits, Shift+Enter walks back, Escape clears it.",
        ],
    ),
    (
        "The levels of a plan",
        [
            "Work is described at three levels, plus a marker that can sit "
            "at any of them:",

            "Phase - the outermost grouping. A stage of the project, holding "
            "the work under it. It has no length of its own: its dates and "
            "its progress come from what is inside it.",

            "Task - the primary unit of work. This is what holds a duration, "
            "a start, a finish and a percentage complete. A task under "
            "another task is a sub-task; that is the indent talking, not a "
            "type - the hierarchy itself says which rows sit inside which.",

            "Milestone - a moment rather than a stretch of work, and not a "
            "type but a switch on a task. It has a duration of nought days "
            "and its finish is its start; it marks a date. Drawn as a "
            "diamond.",

            "Only the levels that hold work have durations you set. A row "
            "with children showing a duration is reporting what they span, "
            "not a number of its own.",
        ],
    ),
    (
        "Moving work between levels",
        [
            "Indent and outdent change a row's parent, and nothing else. "
            "A row keeps its type wherever it lands: a Task indented under "
            "another Task is still a Task, and can still hold sub-tasks of "
            "its own.",

            "The type is yours to set, and only you set it. It used to "
            "follow the tree - a Task indented under a Task came back a "
            "Subtask, dropping a level and losing the sub-tasks it had been "
            "built to hold. There is no Subtask type at all now: where a row "
            "sits and what it is are two separate statements, and moving it "
            "makes only the first.",

            "Change a type in the Type column - double-click the cell and "
            "pick from the list - or in the task editor. Both accept an "
            "answer for any row, nested or not.",

            "Indenting and outdenting act on every selected row, not only "
            "the one under the pointer.",
        ],
    ),
    (
        "The task editor: identity",
        [
            "Name - what the row is called. Shown in the list and beside its "
            "bar on the chart.",

            "ID - assigned by the application and shown for reference. It is "
            "what dependencies and calendars point at internally.",

            "Type - Phase or Task. See the levels above. Any row can be "
            "retyped, wherever it sits. A milestone is not a type: switch "
            "Is Milestone on, or give the row a duration of nought days.",

            "Status - an Estimated checkbox and an Inactive one, both clear "
            "by default for the ordinary Active row (there is no Active box; "
            "anything not Inactive is active). Ticking both reads as Inactive "
            "everywhere while the Estimated tick is remembered, so clearing "
            "Inactive returns the row to Estimated. "
            "Active shows nothing in the list's "
            "Status column; Estimated shows a bold E and Inactive a bold I - "
            "the letter alone is bold, not the row. An Inactive row is also "
            "struck through in grey, and its bar is dropped from the Gantt "
            "chart while the row itself stays on the list. The View - Charts "
            "- Dashboard summary counts the three as shares of the plan that "
            "come to a hundred. A plan saved by an older version, whose "
            "tasks were Draft, opens with those rows read as Active.",

            "Parent - the row this one sits under. Empty for a top-level "
            "row.",

            "Notes - free notes, on a tab of their own beside General "
            "and Dependency. They travel with the plan and appear in the "
            "exports that have somewhere to put them.",
        ],
    ),
    (
        "The task editor: dates and duration",
        [
            "Start date - when work begins. A start landing on a day nobody "
            "works is moved forward to the next working day; see the "
            "calendar sections below.",

            "End date - the last day worked, inclusive. A one-day task "
            "finishes on the day it starts.",

            "Duration (days) - working effort, not elapsed time. This is the "
            "number that stays the same when a task crosses a weekend.",

            "Is milestone - marks the row as a moment with no length. Its "
            "finish and duration stop applying.",

            "Working calendar - which calendar this task is scheduled "
            "against. See 'A task on its own calendar' below. The dropdown "
            "only appears when the plan has named calendars to choose from.",
        ],
    ),
    (
        "Editing the start, end and duration",
        [
            "All three boxes are yours to type in, in the editor and in the "
            "task grid alike, and changing one settles the other two - there "
            "is no scheduling-options menu to choose first. Which field you "
            "change decides what follows:",

            "Change the Duration and the end moves; the start stays put.",

            "Change the End date and the start moves; the duration is kept.",

            "Change the Start date and a Start No Earlier Than constraint is "
            "set on that date, so auto-scheduling cannot drag the task back "
            "before it; the end is kept and the duration follows. That is the "
            "one way the start is pinned - remove the constraint on the "
            "Advanced tab to hand the start back to the links.",

            "The three settle when you save the editor, or when you leave the "
            "cell in the grid, rather than letter by letter as you type.",
        ],
    ),
    (
        "The Advanced tab: deadline and constraint",
        [
            "A tab between General and Notes, holding two boundaries a "
            "planner may set. Both are saved with the project and drawn on "
            "the Gantt chart.",

            "Deadline - a target finish. Pick a date, or leave it at N/A. It "
            "does not move the task, but if the forecast finish falls later "
            "than the deadline the row is flagged: a red downward arrow, a "
            "dashed red guide line and a red bar outline, a warning sign in "
            "the Status column, and the days early or late in the hover "
            "text. Reset to N/A clears it and removes the marks.",

            "Constraint type - how the task is pinned, the PMP way: N/A "
            "(unconstrained, the default), As Soon As Possible, As Late As "
            "Possible, Start or Finish No Earlier or No Later Than, and Must "
            "Start or Finish On.",

            "A constraint drives the schedule. Must Start/Finish On hard-lock "
            "the boundary to the date and override a predecessor that would "
            "push the task later; Start/Finish No Earlier Than floor it, "
            "moving the task later when the links would place it sooner; As "
            "Late As Possible pushes the task as late as its phase and its "
            "successors allow, so it ends level with the summary it sits in. "
            "A task left at N/A stays driven purely by its dependencies, so a "
            "constraint set on one task never disturbs an unconstrained one.",

            "Constraint date - enabled only for the six constraints that "
            "need one; the others carry no date. On the chart a blue bracket "
            "marks the semi-flexible constraints and As Late As Possible, a "
            "red lock marks Must Start On and Must Finish On.",

            "If the date contradicts the network - a Must Finish On earlier "
            "than a predecessor allows, or a No-Later date the task lands past "
            "(held there by a link, by its parent phase, or by where it "
            "already sits) - saving raises a conflict dialog. Keep Constraint "
            "forces it and marks the affected task at negative float; Remove "
            "Predecessors, when the task has links to drop, clears them and "
            "pulls the task onto the date; Cancel Constraint drops it back to "
            "N/A. Every constraint change is a single Undo step.",
        ],
    ),
    (
        "The Advanced tab: Task Type and Effort-Driven",
        [
            "Below the constraint, the Advanced tab holds the effort "
            "behaviour: how a task's duration, work and resource units move "
            "when one of them is changed. It applies only to a task that has "
            "a resource assigned at more than 0% - a task with no resources "
            "stays purely duration-driven, exactly as before.",

            "Task Type (Effort Behavior) fixes one of the three: Fixed Units "
            "(the default) holds each resource's allocation, so editing "
            "duration recomputes the work and editing work recomputes the "
            "duration; Fixed Work holds the total hours, so editing duration "
            "adjusts the allocation; Fixed Duration holds the length, so "
            "editing work adjusts the allocation and the duration cannot be "
            "typed over.",

            "Effort-Driven decides what happens when a resource is added or "
            "removed. On (the default), the total work is kept: a second "
            "resource halves the duration, and removing one extends it. Off, "
            "the work changes with the resources and the duration holds. "
            "Fixed Work is always effort-driven, so its checkbox is ticked "
            "and locked; a milestone, a summary row or a manually scheduled "
            "task has no effort behaviour and both controls are disabled.",

            "The relationship is Work = Duration x Units, measured in the "
            "project's working hours per day. If a single Save changes two of "
            "the three at once - both duration and work on a Fixed Units "
            "task, say - the editor asks which to keep and recomputes the "
            "other, rather than guessing. Adding a resource that pushes it "
            "over 100% is allowed but noted.",
        ],
    ),
    (
        "Working days and calendar days",
        [
            "These are two different measurements and confusing them is what "
            "makes a schedule wrong over a weekend.",

            "Working days (the duration) - the effort a task holds. Five "
            "days of effort is five days of effort whether or not a Saturday "
            "falls in the middle of it.",

            "Calendar days (the elapsed span) - how far apart the two ends "
            "sit on a wall calendar. This is the span the chart draws.",

            "A finish is walked, not added. Starting at the start date, the "
            "calendar is stepped through a day at a time and one day of "
            "duration is spent only on a working day. So a task reaching a "
            "weekend pauses on the Saturday and resumes on the Monday, "
            "finishing further out in calendar time without holding any more "
            "work.",

            "Worked example: five days of work starting Thursday 3 September "
            "2026 finishes on Wednesday 9 September - seven calendar days "
            "later, because the Saturday and Sunday are not worked.",
        ],
    ),
    (
        "Which days are worked",
        [
            "Settings > Calendar Settings holds all of it, in three tabs. The "
            "rules are read in a strict order, and the first one that "
            "answers wins:",

            "1. A manual date override, if the date has one. Highest "
            "priority - nothing can overturn it.",

            "2. A public holiday in any country or region the plan observes.",

            "3. A listed or recurring holiday carried in from an imported "
            "file.",

            "4. The working week - by default Saturday and Sunday off.",

            "A task cannot start on a day nobody works. One scheduled or "
            "moved onto a Saturday starts on the Monday instead.",
        ],
    ),
    (
        "Calendar Settings: Working Week",
        [
            "Which weekdays are worked at all. Tick the days that ARE "
            "worked - a six-day week, a four-day week, or the standard "
            "Monday to Friday.",

            "Changing it holds every task's effort and moves its finish. "
            "Putting Saturday to work pulls finishes in rather than "
            "lengthening tasks: a four-day task running Friday 11 September "
            "2026 to Wednesday 16 September ends on Tuesday 15 September "
            "once Saturday is worked, still holding four days.",

            "A week with no working day in it is refused. The calendar would "
            "accept one and then treat every day as worked, which is the "
            "opposite of what was asked for.",
        ],
    ),
    (
        "Calendar Settings: National Holidays",
        [
            "Pick any of the ~250 countries the holidays package knows, and "
            "their regions - Bavaria's three extra holidays are observed "
            "rather than Germany's national list alone. A search box finds a "
            "country or region by name or code, and the 27 EU member states "
            "sit behind one button.",

            "The list is grouped by region - Africa & Middle East, America, "
            "Asia Pacific, Europe - and alphabetical within each, so a "
            "country is found by knowing roughly where it is rather than by "
            "scrolling 250 names. A search that empties a region hides its "
            "heading with it. A country that straddles two continents is "
            "listed where somebody would look for it: Turkey, Russia, "
            "Armenia, Azerbaijan, Georgia and Cyprus are all under Europe.",

            "When nothing is selected the line under the search box says so "
            "in bold - it means the plan is working weekends off and no "
            "public holidays at all, which is worth noticing before you "
            "wonder why a date did not move.",

            "The rule is the union: a date that is a public holiday in ANY "
            "selected country or region is a non-working day for the plan. "
            "That is what a project worked across several countries needs - "
            "work does not happen on a day half the team is off.",

            "Easter Monday and the other movable feasts are worked out per "
            "year, so a task spanning one is pushed out rather than losing "
            "the work planned for it. What is saved is the country codes, "
            "not the dates: a plan reopened in a later year gets that year's "
            "holidays.",
        ],
    ),
    (
        "Calendar Settings: Manual Overrides",
        [
            "For the dates no rule can describe: a Saturday being worked to "
            "make a deadline, or a shutdown week in August. An override is a "
            "date, a type - Working Day or Non-Working Day - and an optional "
            "reason for whoever reads the list back later.",

            "An override beats everything else, in both directions. A date "
            "named as worked is worked even if it is a Saturday and "
            "Christmas Day at once; an ordinary Tuesday named as "
            "non-working is not worked.",

            "A date can only be ruled on one way, so adding an override for "
            "a date that already has one replaces it. That is also how one "
            "is edited. Deleting an override puts the date back under the "
            "ordinary rules.",
        ],
    ),
    (
        "A task on its own calendar",
        [
            "A plan does not always run on one week. A migration that can "
            "only touch production at the weekend and a load test that runs "
            "around the clock are scheduled wrong by any single calendar.",

            "So calendars can be named, and a task can follow one instead of "
            "the plan's. Set it from the task editor's Working calendar "
            "dropdown; the task is re-dated the moment you pick one. Three "
            "come with every new plan - Standard Week, Weekend-Only Shift "
            "and 24/7 Continuous Run - and more can be built with New in "
            "Calendar Settings.",

            "Worked example. Three tasks of three days each, all starting "
            "Thursday 10 September 2026: on the plan's own Monday-to-Friday "
            "calendar it runs 10 to 14 September; on a weekend-only "
            "calendar it starts Saturday 12 September, because a Thursday is "
            "not a day it can begin on; on a 24/7 calendar it runs 10 to 12 "
            "September straight through.",

            "A task naming a calendar that has since been deleted quietly "
            "goes back to the plan's own, so removing a calendar never "
            "leaves a task without one.",
        ],
    ),
    (
        "Dependencies: the four link types",
        [
            "A link says one task's dates depend on another's. Set them on "
            "the Dependency tab of the task editor.",

            "Finish - Start (FS) - the successor starts after the "
            "predecessor finishes. The common one, and what most plans mean "
            "by 'depends on'.",

            "Start - Start (SS) - the two start together. For work that runs "
            "alongside something rather than after it.",

            "Finish - Finish (FF) - the two finish together. For work that "
            "has to be done by the time something else is.",

            "Start - Finish (SF) - the successor finishes when the "
            "predecessor starts. Rare; it describes a handover, where one "
            "thing stops as another begins.",
        ],
    ),
    (
        "Dependencies: hardness, lag and lead",
        [
            "Hardness - a Hard link pins the date exactly. A Soft link is a "
            "floor: it stops the successor starting too early but leaves any "
            "gap you have deliberately left alone.",

            "Lag - a wait built into the link, in working days. A "
            "Finish - Start link with a lag of 3 starts the successor three "
            "working days after the predecessor finishes: curing time, a "
            "delivery, an approval.",

            "A negative lag is lead time. It lets the successor begin before "
            "the predecessor is done, so the two overlap by that much - "
            "which is how a schedule is compressed without pretending the "
            "work takes less time.",

            "Lag is counted in the PROJECT's working days, even where either "
            "task follows a calendar of its own. It is a number typed onto a "
            "link and it has to mean one thing: counted on the successor's "
            "week, the same lag of 2 would be two days for an ordinary task "
            "and eight calendar days for one on a weekend-only shift. The "
            "successor's own calendar still decides where it may start once "
            "the wait is over.",

            "A task cannot depend on itself, on its own subtasks, or in a "
            "circle.",

            "A link on a summary row reaches the work inside it. A child that "
            "waits for nothing of its own begins when the summary can - on "
            "the date its predecessor sets - rather than sitting where it "
            "happened to be placed. A child that must follow another carries "
            "its own link, and that chain sequences in order from there.",
        ],
    ),
    (
        "Resource tab: assigning work to people, placeholders and teams",
        [
            "The Resource tab is where a task is assigned to one or more "
            "resources or teams. Open it from the task editor, next to "
            "Notes and Dependency.",

            "Search the dropdown to find a resource or team. The dropdown "
            "lists the name, work schedule and current weekly workload. "
            "Click a row or press Enter to add it to the task. The same "
            "resource or team can only be assigned once to the same task.",

            "Each assignment shows: Entity (resource or team with type "
            "badge), Schedule pattern, Workload (the projected load once "
            "this assignment's effort is added), Effort in hours, OT in "
            "hours, Units percentage, and a Clear button to remove the "
            "assignment.",

            "Effort (hrs) - the total hours this assignment is expected to "
            "take. Changing it updates the projected workload immediately "
            "so you can see the impact before saving.",

            "OT (hrs) - the hours within that effort worked as overtime. "
            "They pay the resource's Ovt. Rate instead of the Std. Rate, "
            "and the assignment's Cost per Use is charged once on top.",

            "Units (%) - the share of the resource's week this task "
            "takes; what Microsoft Project calls Units. 30 is a third of "
            "their time on this task, 100 all of it, and a number over "
            "100 is allowed but flagged on save.",

            "The Workload colour shows Free (green), Optimal (green), "
            "Full capacity (yellow) or Over capacitated (red) after the "
            "assignment's effort is added. Overloaded means the resource "
            "would be asked for more hours than its schedule allows.",

            "Clear removes an assignment. Nothing is saved until the task "
            "editor is closed with Apply or OK; until then you can still "
            "Cancel.",
        ],
    ),
    (
        "Critical path and float",
        [
            "There are two ways to ask. The critical path button on the "
            "icon bar paints every critical row in the task list light red, "
            "and a second press takes the colour off again - the fastest "
            "way to see which of the rows in front of you cannot slip.",

            "View > Critical Path opens the full report: every task, both "
            "ways round, with how much it could slip before the project "
            "finishes later.",

            "Total float - working days of slack. Zero means the task cannot "
            "slip at all, so it is on the critical path. Every zero-float "
            "task is listed, not one chain through them, so parallel work "
            "that is equally critical shows up as such.",

            "Negative float is reported rather than hidden. It means the "
            "links contradict each other - a task required to finish before "
            "something it also has to follow - and that is a plan that "
            "cannot be delivered as drawn, which is worth seeing.",

            "Float is counted in the PROJECT calendar's working days, "
            "including for tasks that follow a calendar of their own, so "
            "every task is measured against the same ruler. Measured against "
            "its own week, a task would sit at a different number for the "
            "same day and slack between two tasks on different calendars "
            "would come out as the difference between their calendars.",
        ],
    ),
    (
        "Progress and roll-up",
        [
            "Progress (%) is set on the rows that hold work. A row with "
            "children does not take a number of its own: it reports what is "
            "under it.",

            "Each level counts what is under it in the way that suits that "
            "level, so a phase of ten tasks is not dragged to 100% by one "
            "finished task, and a task with subtasks reflects how many of "
            "them are done.",

            "A milestone is either reached or not; it has no partial "
            "progress.",
        ],
    ),
    (
        "The chart",
        [
            "Bars are drawn across the calendar span - the elapsed days - so "
            "a task crossing a weekend reaches further than its duration "
            "suggests. That difference is the point of the two "
            "measurements.",

            "A Phase is drawn as a pointed bar bracketing what is inside it. "
            "A Milestone is a diamond. Dependencies are drawn as arrows "
            "between the rows they link.",

            "Show in timeline decides whether a row's bar is drawn - on "
            "the chart, and on the Timeline view, which reads exactly the "
            "rows the switch is on for. A new "
            "task starts off the timeline, so the chart shows only the tasks "
            "you add to it; the row stays in the plan either way. To put "
            "several on at once, select them and choose Add to Timeline from "
            "the right-click menu.",

            "The Gantt Chart display section of the task editor sets how a "
            "bar is drawn: Bar color for its paint, Bar shape for its ends "
            "- Rectangle square, Rounded a pill, Default the chart's own. "
            "Settings > Gantt Settings holds the chart-wide options; the "
            "zoom controls and Fit sit in the status bar at the bottom of "
            "the window.",

            "The chart opens framed on the plan: one day of calendar before "
            "the first bar and enough after the last for its label. Use Fit "
            "to return to that framing after zooming.",

            "The dates run across the top as a calendar strip - a month "
            "band, and a cell per day beneath it carrying the day number. "
            "Too long a plan for that and it falls back to one cell per "
            "week, then to the month band alone. Days nobody works are "
            "shaded down the chart and today's column is tinted.",

            "The chart answers what the list picks: each selected row is "
            "banded across the chart, so a task stays findable however "
            "far the chart is scrolled. The band is on the screen only - "
            "an exported chart has no selection, so none is drawn.",
        ],
    ),
    (
        "The dashboard and the timeline",
        [
            "The Dashboard is a view of its own - a fourth footer tab "
            "beside Task Planning, Resource Planning and Deliverables. "
            "The ribbon's Dashboard button and View > Charts both land "
            "on the same tab, and picking the Task Planning tab brings "
            "the task list and its chart back. The Timeline is the odd "
            "one out: it still sits in the chart's pane on Task "
            "Planning. Both are drawings rather than editors - they "
            "read the plan, and every edit repaints them.",

            "The dashboard is five panels - progress per top-level row, "
            "duration split by task type, duration per item, a summary "
            "box of eight figures, and a Deliverables panel listing the "
            "plan's top-level deliverables as progress bars, each in the "
            "health colour its state wears on the Deliverables grid: "
            "green done, blue on track, grey not started, amber at "
            "risk, red overdue. Its Panels button opens a checklist "
            "that takes any of them off or puts them back, six at most "
            "and two to a row; the choice is remembered between sessions. "
            "Double-click a panel - or the small window icon on its "
            "title - to give it the whole board, and press Escape or "
            "\"All panels\" to bring the grid back.",

            "The timeline draws the rows whose Show in timeline switch "
            "is on, in one of five styles its Style button swaps "
            "between: Lanes groups them under their top-level rows over "
            "a month grid; Roadmap lines them under coloured lane pills "
            "with a dark period header; Callouts hangs each off a "
            "central spine, alternating above and below; Chevrons draws "
            "each as an arrow bar one to a row; Phases heads the chart "
            "with the top-level spans as dark super-periods over month "
            "columns. Milestones draw as diamonds, a bar's fill shows "
            "its progress, and the picked style is remembered between "
            "sessions.",

            "Both boards export as they stand: Actions > Export - and "
            "the Share gallery - write Dashboard PNG/PDF and Timeline "
            "PNG/PDF, the dashboard as the panels on show (or the one "
            "enlarged panel) and the timeline in the picked style, in "
            "the appearance the window is in.",
        ],
    ),
    (
        "Day and Night",
        [
            "The window follows your desktop's light or dark setting and "
            "keeps following it - if the system switches at sunset, so does "
            "the window.",

            "The Day / Night button on the icon bar flips it by hand and "
            "detaches from the desktop. Sync with system appears beside it "
            "only while that manual choice is in force, and puts it back.",

            "The same choice lives under File > Project Info, on the "
            "System UI tab: a Night mode toggle for day or night, and a Sync "
            "with System button to hand the choice back to the desktop. The "
            "choice is remembered between runs.",
        ],
    ),
    (
        "Editing: undo, copy and paste",
        [
            "Undo and Redo cover the editing actions: creating, deleting, "
            "moving, renaming and re-dating rows.",

            "Cut, Copy and Paste move rows about, including into and out of "
            "containers. A row cannot be pasted inside itself. This copy is "
            "the application's own and does not go through the system "
            "clipboard, so copying rows in another program cannot land them "
            "in your plan.",

            "Copy (and Cut) also put a plain, tab-separated table of the "
            "selected rows - name, type, start, end, duration and status - on "
            "the system clipboard, so you can paste the tasks straight into a "
            "spreadsheet or a note. Pasting that back into the plan does "
            "nothing; the plan pastes only what you copied inside it.",

            "Delete is on the keyboard too: Command+Backspace on a Mac, "
            "Ctrl+Backspace everywhere else. It does exactly what the "
            "ribbon's Delete does on whichever view is on top, and it "
            "asks before anything is removed. In a text box "
            "the same keys edit the text, as they should - the shortcut "
            "stands aside while a field has the focus.",

            "Every command answers the view that is showing. With the "
            "Deliverables tab up, Copy, Cut, Paste, Delete, Edit, Indent "
            "and Outdent all act on the selected deliverables; on the "
            "Resource Planning tab there are no rows those commands could "
            "reach, so the buttons grey out and the keys stay quiet. "
            "Commands that only belong to the task list - the chart views, "
            "the column filters, linking - are greyed off it in the same "
            "way. Picking a footer tab hands the keyboard to that view's "
            "list at once, so the arrow keys move its rows without a "
            "click first.",

            "Calendar changes are not on the undo stack. Changing a "
            "calendar setting back moves the plan back, which is how that "
            "change is undone.",
        ],
    ),
    (
        "Leaving the task editor",
        [
            "Enter saves the task and closes the editor. Escape closes it "
            "without saving - nothing is written until a save, so nothing "
            "is lost that had been stored.",

            "Inside the Details box Enter types a newline, because that is "
            "what it means in a box you can type paragraphs into. Command "
            "and Enter together saves from in there on a Mac; Ctrl and "
            "Enter elsewhere.",

            "Save & Close is drawn as the main button and Cancel as the "
            "quiet one beside it, so the row says which of the three Enter "
            "performs.",
        ],
    ),
    (
        "Saying where the work has got to",
        [
            "The five buttons on the icon bar - 0%, 25%, 50%, 75%, 100% - "
            "set the completion of every selected row in one press. Status "
            "reporting is done to a list rather than to a row, so they take "
            "a whole selection at once, and the whole press is one step in "
            "the undo history.",

            "Mark on Track works the percentage out from the dates instead: "
            "work whose finish has gone by is set to 100%, work that has "
            "not started stays at 0%, and work in the middle is set to the "
            "share of its working days that have elapsed. A five-day task "
            "starting on a Friday is a fifth done by Sunday, not two "
            "fifths - the weekend is not worked, so it does not count.",

            "It measures against the status date, which is today when the "
            "plan has not set one. Two buttons say which rows it applies "
            "to: Selected brings the rows in hand up to date, and Project "
            "the whole plan. Project needs nothing selected, which is why "
            "it stays available when the rest of the group is greyed out.",

            "Mark on Track is a statement about the schedule rather than "
            "about the work. It fills in the rows nobody has had to think "
            "about, and the ones that are genuinely ahead or behind are "
            "still typed in. Moving the dates themselves is the other "
            "half of catching up - Update Project on the Project tab "
            "reschedules the work nobody has started, and what is left "
            "of the work running late, to begin on the status date.",

            "Pressing a percentage on a phase marks the work underneath it. "
            "A phase's own completion is rolled up from its children, so a "
            "number written straight onto it would be replaced the next "
            "time the plan is scheduled.",
        ],
    ),
    (
        "Marking rows up",
        [
            "The task list is where the work happens, and a plan of any size "
            "is scanned rather than read. The rows worth finding again - the "
            "payment milestones, the phase gates, the things that are "
            "finished - can be given a colour, a fill and an emphasis of "
            "their own so they are findable at a glance.",

            "Select one or more rows and use the formatting group on the "
            "icon bar: B, I and U for bold, italic and underline; the A for "
            "the text colour; the highlighter for the background fill. The "
            "bar under the A and the highlighter shows the colour each would "
            "apply next.",

            "The same three are on the keyboard, wherever the focus is in "
            "the window - Command+B, I and U on a Mac, Ctrl+B, I and U "
            "everywhere else. Every shortcut in the application follows "
            "that rule, and the hover text names whichever key this machine "
            "actually answers to. Undo is Command+Z (⌘+Z) and Redo is "
            "Command+Shift+Z (⌘+⇧+Z) on a Mac; Ctrl+Z and Ctrl+Shift+Z "
            "everywhere else.",

            "The presets apply a whole look in one press: Financial "
            "Milestone is a yellow fill with bold black text, Work Complete "
            "is green text at normal weight, Phase Gate / Approval is red "
            "bold italic, and Summary Phase is bold on a light slate fill.",

            "The X at the end of the group clears the formatting off the "
            "selected rows in one press, back to how the grid draws "
            "everything else.",

            "With several rows selected, a toggle shows as on only when "
            "every one of them has it, and a colour only when they all "
            "carry the same one - so pressing it means make them all this, "
            "which is what you meant by pressing it.",

            "Nothing is selected means nothing to format, so the whole "
            "group is greyed out until you pick a row.",

            "Formatting is part of the plan: it is saved with the file, it "
            "can be undone, and marking forty rows and pressing undo once "
            "puts all forty back.",
        ],
    ),
    (
        "Reading the outline",
        [
            "A row that has work under it is drawn in bold and carries the "
            "expander that folds its branch away. The work under it is "
            "indented one level per step down the plan.",

            "The No column, the grey strip down the left, numbers the rows: "
            "1 at the top through to the last row, with no gaps, and flush - "
            "the same for a task, a sub-task or a milestone, whatever its "
            "depth. It is grey and not typed in, to show it is a fixed "
            "position rather than a name, so it follows whatever you do to "
            "the plan - insert a row and everything below it moves down a "
            "number, delete one and they close back up, drag a row or indent "
            "it and the numbers follow it.",

            "The Predecessors column names what a task waits for by those "
            "same numbers, so the links renumber with the rows.",

            "Clicking a row twice does one of two things, depending on "
            "how fast. Two quick clicks open the task editor. A click, a "
            "pause, and a second click on the same row open the name for "
            "typing over, in the list - the gesture a file manager renames "
            "with.",

            "The slow one waits about half a second before the box opens, "
            "in case a second quick click is on its way. A double-click "
            "inside that calls it off and opens the editor instead, so the "
            "two never both happen.",

            "Enter saves a typed name, clicking away saves it, and Escape "
            "leaves it alone. A name typed here is the task's name - the "
            "editor shows it, and Undo takes it back - and clearing the box "
            "puts the old name back, because a row has to be called "
            "something.",

            "Neither gesture folds a branch away. The arrow beside a row "
            "does that, as it always did.",

            "Double-click the Type cell to change what a row is. The types "
            "are offered in a list, and picking one stores it - there "
            "is nothing to confirm about choosing from a list of the only "
            "valid answers. It is one step in the undo history, and the "
            "editor shows it. A milestone is marked differently - a nought "
            "typed into its Duration cell.",

            "Double-click the Duration, Start or End cell to type into it in "
            "place (issues #23 and #31). Changing one settles the other two "
            "by the same rules as the editor: a new duration moves the end, a "
            "new end moves the start, and a new start is pinned with a Start "
            "No Earlier Than. Enter stores it, Escape leaves it alone, and a "
            "value that is not a date or a whole number of days is refused. A "
            "row with children takes these from the work beneath it, so its "
            "cells open the editor rather than a typing box.",

            "You can type the links straight into the Dependencies column. "
            "Double-click the cell and write the number of the task this "
            "one waits for: 3. Add the kind of link if it is not the usual "
            "Finish-Start - 3SS, 3FF, 3SF - and a lag if there is one: "
            "3SS+1d waits a day after the other one starts, 3FS-2d overlaps "
            "it by two. A share works too: 3SF+50% means when the other "
            "task is half done. Several links go in one cell, separated by "
            "commas.",

            "Enter stores it and Escape leaves the cell alone. The cell is "
            "written back in the same form afterwards, so what it shows can "
            "always be typed straight back in.",

            "A cell that cannot be read is not stored at all - not even the "
            "part of it that made sense - and it says what it could not "
            "read. It refuses a task that is not in the plan, a task "
            "depending on itself, the same task listed twice, and any link "
            "that would run in a circle.",

            "What you type in the cell and what the task editor's "
            "Dependency tab shows are the same links: the column stores "
            "them on the task rather than keeping a string of its own.",

            "Exported files carry the same numbers. A GanttProject file, "
            "a Microsoft Project file and the spreadsheet all name a task "
            "by what the list calls it, so a file read back beside the plan "
            "names the same rows.",

            "Nothing breaks when the numbers move. A dependency is held "
            "against the task itself rather than against the number beside "
            "it, so a link keeps pointing at the task it always pointed at "
            "and simply shows a different number.",

            "The Outline Level column says the same thing as a number: the "
            "top of the plan is 1, a row under it is 2, and so on. It is "
            "the same number Microsoft Project shows in its own Outline "
            "Level column.",

            "Indent moves a row under the row above it and Outdent brings "
            "it back out, and both move whole selections at once. A row "
            "that is already the first thing under its parent cannot be "
            "indented further - there is nothing above it at its own level "
            "to go under.",

            "Selecting a row and formatting it, indenting it or outdenting "
            "it leaves it selected, so a run of changes needs one click "
            "rather than one click each.",

            "That is true of any row with children, whatever the Type "
            "column says about it - a Task with sub-tasks is a summary of "
            "them. The hierarchy reads the same whether that column is on "
            "screen or scrolled out of sight, which is the point: scanning "
            "a list is exactly the activity that skips columns.",

            "A Phase reads as a bracket even before anything has been put "
            "in it.",

            "A summary row can be told not to be bold, like any other row, "
            "and clearing its formatting brings the bold back - bold is "
            "what a summary is by default, not something applied to it.",
        ],
    ),
    (
        "Filtering the task list",
        [
            "A plan of any size is scanned rather than read, and a filter "
            "is the way to scan it for one thing at a time: the rows that "
            "match are shown and the rest are hidden. Nothing is deleted "
            "or changed - a hidden row is still in the plan and comes "
            "back the moment the filter comes off.",

            "The View tab's Filter button drops the saved filters. "
            "Picking one applies it and ticks it; picking it a second "
            "time, or the Clear button beside it, puts every row back.",

            "Filter by Columns... opens the Filter window on its Basic "
            "tab, which sets a rule per column. A text column takes a "
            "substring to match inside it, a column with a fixed set of "
            "values gives a checklist of the ones the plan actually "
            "uses, and a number or date column gives a From and a To, "
            "either of which may be left open. A column left alone asks "
            "nothing, and Apply shows only the rows where every set "
            "rule passes - each match keeping its ancestors, so the "
            "outline still reads as a plan.",

            "The Advanced tab asks the same question in words, with "
            "SQL's spellings: type in (Task, Milestone) and progress < "
            "50, or name like 'art%' and not status = \"In Progress\". A "
            "field is typed the way it is read - name, start, "
            "taskcalendar, baselinefinish and \"Task Name\" all resolve "
            "- and the tests are = and != or <>, like and not like "
            "with the % and _ wildcards (so like 'art%' starts with, "
            "like '%art' ends with and like '%art%' contains), the "
            "comparisons < <= > >=, in and not in for a bracketed "
            "list, between a and b and not between for a pair of "
            "dates, and is null, is not null, is empty or is not "
            "empty for a field that may hold nothing. and, or and not "
            "combine the tests and brackets group them; dates take "
            "the dashed, dotted or slashed spellings the date boxes "
            "do, and strings quote single or double.",

            "The box is helped as it is typed. A list under it offers "
            "the fields, tests and values that make sense at the "
            "cursor - a click or Enter takes one - and the line beneath "
            "reports whether the query parses and how many rows it "
            "matches before it is ever applied. Recent drops the "
            "queries already tried this sitting.",

            "A filter worth keeping is saved with a name. Save As in "
            "the Filter window keeps whatever the open tab holds - "
            "column rules or a query - and the Highlight menu's New "
            "Highlight Filter... opens the Filter Definition window: a "
            "name, a Show in menu tick, and rows of And/Or, Field "
            "Name, Test and Value(s), the same grid Microsoft Project "
            "builds a filter in. A row's test list and value box "
            "follow the field it names - a date field gets calendar "
            "boxes, a fixed-set field the plan's own values - and is "
            "within shows a second box rather than asking for two "
            "values in one.",

            "Saved filters live in the plan file, so they travel with "
            "it, and the ones marked Show in menu list under both "
            "Filter and Highlight. More Filters... opens the manager: "
            "every standard and saved filter in one list, with Apply "
            "to filter the grid to the selection, Highlight to paint "
            "the matches instead, and New, Edit, Copy and Delete to "
            "manage the set.",
        ],
    ),
    (
        "Sorting the task list",
        [
            "Every column heading sorts the list when it is clicked - "
            "ascending first, descending on a second click, and a "
            "third puts the plan's own order back. The sorted column "
            "wears its direction in the heading, and a sort only ever "
            "arranges siblings: a sub-task is ordered among the rows "
            "that share its parent and is never pulled out from under "
            "its summary, so the outline still reads as the plan. A "
            "row with nothing in the sorted column sits at the bottom "
            "either way round.",

            "View > Sort By... asks the multi-level question, up to "
            "three of them - Sort by Duration descending, Then by "
            "Start Date ascending, Then by Progress ascending, each "
            "level breaking the last's ties. Sort applies them and "
            "numbers the arrows in the headings so the levels read in "
            "order; Reset puts every level back to (none) and the "
            "list back in plan order. A plain heading click replaces "
            "the whole sort with the one column it names - the click "
            "answers a single-column question.",

            "View > AutoFilter turns the dropdowns on every heading "
            "on or off, the way Microsoft Project's Display "
            "AutoFilter does. While it is on a heading opens its "
            "column's dropdown instead of sorting directly: Sort "
            "Ascending and Sort Descending rows at the top, a Clear "
            "Filter where one is set, and the checklist of every "
            "value the cells actually show - ticked values are the "
            "ones that stay. (Select All) ticks or clears the lot, "
            "an empty checklist hides every row, and Apply asks the "
            "question once rather than tick by tick. Columns combine "
            "the way a filter's rules do - a row stays only while "
            "every checklist keeps it - and a matched sub-task keeps "
            "the summary rows above it on screen, as the other "
            "filters keep them. Switching AutoFilter off clears the "
            "checklists with the arrows, so nothing stays hidden by "
            "a control that is gone.",

            "View > Hide Indent Tasks folds the selected rows' "
            "children away, and View > Show Indent Tasks opens every "
            "folded level beneath them again - the same pair Microsoft "
            "Project calls Hide and Show Subtasks, named for what the "
            "plan actually has: indented rows, not a sub-task type. "
            "One press does what clicking each row's fold arrow would, "
            "and a row with nothing under it simply has nothing to "
            "fold - the status bar says so rather than doing nothing "
            "in silence. Both belong to the Task Planning view; on "
            "another view they say where they live.",
        ],
    ),
    (
        "Highlighting the rows a filter matches",
        [
            "A highlight answers the same question the other way round. "
            "A filter hides the rows that do not match; a highlight "
            "leaves every row where it is and paints the ones that do, "
            "in the yellow Microsoft Project's Highlight uses. Where a "
            "filter answers 'show me only these', a highlight answers "
            "'find these in the list I am looking at'.",

            "The View tab's Highlight button drops the standard set - "
            "Incomplete, Unstarted, In Progress and Complete Tasks, "
            "Milestones, Summary Tasks, Tasks With Deadlines, Late "
            "Tasks, and Estimated and Inactive Tasks - followed by any "
            "saved filter marked Show in menu. Only one paints at a "
            "time, because two yellows say no more than one: a new "
            "pick replaces the old, and a second pick of the one "
            "already on - or Clear Highlight - takes the paint off. "
            "The entry painting rows carries a tick.",

            "Late Tasks is the one that reads the whole plan: it "
            "paints the rows a clashing constraint or a deadline now "
            "behind the finish date puts at risk - the same set the "
            "Alert column flags. The plan is settled before the "
            "question is asked, the way the critical path is, so the "
            "finishes it reads are the finished ones.",

            "The paint shares the row with the critical path's red "
            "rather than fighting it - a row both critical and matched "
            "is drawn red - and it survives the redraw every edit "
            "causes while it is on. It is a look, not markup: it is "
            "not saved with the file and it is not an undo step. For a "
            "colour that stays, the formatting group's highlighter "
            "under Marking rows up is the permanent version.",
        ],
    ),
    (
        "Resource Information: people, placeholders and teams",
        [
            "Settings > Resource Information opens the resource pool stored with "
            "the project. Resources are separate from tasks: Named resources "
            "describe known people, Generic resources hold a role until the "
            "person is known, and Teams aggregate the capacity contributed by "
            "their members.",

            "The Resources and Teams tabs are tables. Search and filter the "
            "rows, click one to select it, then use Edit Selected or Delete "
            "Selected. Create New opens an editor. Save & Apply updates the "
            "resource pool in memory; Save Changes writes it into the same "
            "project JSON as the tasks. Close leaves the in-memory changes in "
            "the plan, so the ordinary File > Save also writes them. Every "
            "apply and delete also refreshes the views behind the window "
            "straight away - a resource added here is on the Resource "
            "Planning board before the window closes.",

            "A named resource's editor also takes an Initials field under "
            "the name - the person's short form, for cramped views - which "
            "is hidden when the type is Generic, since a placeholder role "
            "has no initials to shorten.",

            "A named resource's editor carries the cost fields a work "
            "resource has in MS Project: the Std. Rate it is paid per "
            "hour, an Ovt. Rate for hours booked as overtime, a Cost per "
            "Use charged once per assignment however long the task runs, "
            "and an Accrue At choice - Start, End, or the usual Prorated - "
            "for when the cost lands. Capacity doubles as Max Units: a "
            "40-hour week reads as 100%, a half-time week as 50%, and the "
            "summary under the day boxes says so.",

            "The Material tab beside them holds the consumables: things "
            "used up, installed or depleted rather than worked. A material "
            "has no working hours, schedule or calendar - capacity, "
            "overtime and days off do not apply to something that is "
            "counted, not clocked. Its fields are the unit it is measured "
            "in (the Material Label - bags, tons, gallons, linear feet), "
            "the Standard Rate that one of those units costs, an Initials "
            "short form for cramped views, a Group for filtering, an "
            "Accrue At choice - Start, End, or the usual Prorated - that "
            "says when the cost lands on a task's budget, and an optional "
            "Code for the accounts system's own numbering.",

            "Materials are assigned to a task from the same Resource tab "
            "in the task editor that takes people and teams - they are "
            "marked [MATERIAL] in the picker. Instead of effort hours a "
            "material row takes Units: a bare number like 20 is a fixed "
            "quantity the task consumes once, whatever its duration; a "
            "rate like 5/d consumes that many of the material's units per "
            "working day (5/h and 5/w read per working hour and week), so "
            "a longer task consumes - and costs - more. The row shows the "
            "consumed quantity and cost live, and the cost the project "
            "reports for the task is quantity x Standard Rate.",

            "The Cost tab holds fixed expenditures: named expenses like "
            "flights, hotel stays, permit fees or training costs that are "
            "spent rather than worked or consumed. A cost resource carries "
            "no rate, units, schedule or calendar - its amount depends on "
            "where it is spent, so the sheet row is identity only (name, "
            "initials, group, Accrue At, code) and the money is entered on "
            "each assignment instead.",

            "Cost resources are assigned from the Resource tab like "
            "everything else - marked [COST] in the picker - and a cost row "
            "takes two amounts: the planned Cost and, for tracking, the "
            "Actual spent. Unlike other resources the same one can be "
            "assigned twice on a task - Flight $300 for one traveller and "
            "Flight $350 for the next are separate expense lines. Dragging "
            "a cost resource onto a task on the Resource Board asks for the "
            "amount on the spot. A task's cost is the sum of all its "
            "assignments, a summary task's includes its children, and the "
            "dashboard's Summary box shows the plan's Total Committed "
            "Cost.",

            "A Generic resource may be left unnamed. It is named from its "
            "role, such as DevOps Placeholder #1, and can later be replaced "
            "without losing its project identity. Deleting a resource removes "
            "it from every team matrix.",
        ],
    ),
    (
        "Resource schedules, capacity and days off",
        [
            "The General Settings tab defines a resource's role, hourly rate, "
            "schedule and capacity. Standard works Monday to Friday, Full Week "
            "works all seven days, Weekend Only works Saturday and Sunday, "
            "24/7 Continuous carries 24 hours every day, and Custom accepts an "
            "independent number for each weekday.",

            "Capacity can be entered as FTE, daily hours or weekly hours. One "
            "FTE is 40 hours per week. Changing the unit converts the same "
            "capacity rather than changing its meaning. Editing one of the "
            "seven day boxes makes the schedule Custom and recalculates the "
            "weekly total and FTE.",

            "Days Off records any number of dated leave or downtime ranges. "
            "Choose the start and end with the calendar buttons or type them "
            "as YYYY-MM-DD, add an optional reason, and add the range. These "
            "ranges are saved with the resource in the project file.",
        ],
    ),
    (
        "Team membership, split percentages and capacity status",
        [
            "A team can calculate capacity from its members or use a fixed "
            "manual limit. The Team Members & Split Matrix tab adds Named or "
            "Generic resources and states what percentage of each person's "
            "daily capacity contributes to this team. The daily and weekly "
            "team totals recalculate while the percentage is typed.",

            "A split may exceed 100%. That is not shortened or capped: 200% "
            "means twice the member's capacity and is calculated as 200%, not "
            "20%. The row colour reports the resulting capacity state:",

            "0% - Free (neutral).",
            "1-80% - Optimal (green).",
            "81-100% - Full capacity (yellow).",
            "Above 100% - Over capacitated (red).",

            "Set a split to 0% or use Remove to take the member out of the "
            "team. Assigning a resource to an actual task is done from the "
            "task editor's Resource tab, not here; the Assigned Tasks tabs "
            "show which tasks currently reference this resource or team.",

            "The same membership works from the other direction on the "
            "resource editor's Assigned Teams tab. The box lists only the "
            "teams the resource already belongs to - pick a team in the "
            "dropdown, type a split, and press Add to join another (the same "
            "person can split across teams, 50/50 or otherwise). Remove "
            "drops the selected row, and double-clicking a row re-asks its "
            "split - 0% takes the membership off.",
        ],
    ),
    (
        "Project Info",
        [
            "Settings > Project Info holds what the whole plan is built "
            "from. It used to be Project Title and ask only for a title; the "
            "title is still there, with the rest of it.",

            "The Title field is now an optional display name. It is used "
            "on exported charts and PDFs. The window title always shows the "
            "file name, so you can tell which file is open even if the "
            "project has a friendly title. If you leave the title alone, "
            "it follows the file name. If you type your own title, it stays "
            "on exports and charts while the window title keeps showing the "
            "file name. To rename the file, use File > Save As; changing "
            "the title here does not rename the file.",

            "Start date moves the whole plan. It is not a setting that gets "
            "stored - a plan starts whenever its earliest task does - so "
            "typing a date here is an instruction: every task moves by the "
            "same number of days, keeping its length and keeping the gaps "
            "between them. A task whose new start lands on a weekend is "
            "pushed to the next working day.",

            "Schedule from decides which end the dates are worked out from. "
            "Project Start Date is forward, and is what a plan does unless "
            "you say otherwise: work begins as soon as its links allow. "
            "Project Finish Date is backward: the finish is fixed and the "
            "work is fitted in before it, so nothing starts earlier than it "
            "has to.",

            "Finish date is an answer while the plan runs forward - it is "
            "whatever the work adds up to - so the box is shut. Choose to "
            "schedule from the finish date and it becomes the deadline the "
            "plan is packed back from. It will move the plan into the past "
            "if the deadline cannot be met from today, which is the point: "
            "that is worth seeing rather than hiding.",

            "Status date is what Mark on Track reports against. Leave it "
            "empty and it uses today; set it and a plan frozen for a "
            "reporting meeting stays frozen. The date is only a marker - "
            "nothing moves for it on its own. Catching the plan up to it "
            "is Update Project on the Project tab: tasks not yet started "
            "move to begin on or after the status date, and a task "
            "underway whose finish is already behind it keeps its start "
            "while the work still to do resumes on the date. Completed "
            "and inactive tasks are left alone.",

            "Priority is a number from 1 to 1000, 500 by default. Nothing "
            "here acts on it - it is for whoever is levelling resources "
            "across several plans - but it is carried and saved.",

            "Nothing is applied until you press Apply.",
        ],
    ),
    (
        "Resource Planning view",
        [
            "The footer at the bottom of the window has four tabs: Task "
            "Planning, Resource Planning, Deliverables and Dashboard. Task "
            "Planning is the default. Resource Planning opens the three-"
            "panel resource matrix, Deliverables opens the checklist of "
            "what the plan owes, and Dashboard opens the board of panels "
            "that read the plan.",

            "The left panel lists every project task, indented rows "
            "open by default so the whole outline is visible - a "
            "branch you fold stays folded, and only that one. Each row "
            "carries the task's effort, duration, cost, priority and "
            "status in its own columns, so everything a pick needs sits "
            "beside the task itself. Click a task, then a resource or "
            "team, and the Assign Task and De-assign buttons under the "
            "list do the work - there is no separate inspector panel.",

            "The middle panel is the resource pool. It lists every named "
            "person, generic placeholder and team, with a colour band that "
            "shows whether they are free, optimal, fully booked or "
            "overbooked. Long names wrap inside the fixed panel size so the "
            "layout stays compact. The assignee preview sits under the "
            "pool - it shows the hours, percentage and projected load for "
            "whichever resource is selected, and updates as soon as "
            "assignments change.",

            "The pool's type filter answers for the heat map too - "
            "the two panels always name the same set of rows, so who "
            "is available is read in one place. Clicking a resource or "
            "a task repaints the heat map's projected load straight "
            "away. Cost resources hold a row in both, their cells left "
            "blank: they commit money, not hours.",

            "The right panel is the project heatmap. Each row is a "
            "resource or team and each cell is one day. The colour shows "
            "load against capacity across the full project timeline, so "
            "overbooking is visible at a glance.",

            "Assign Task asks one question first - how much of the "
            "resource's or team's week the task takes (the Units figure: "
            "30 for a third of their time, 100 for all of it) - then adds "
            "the assignment and recalculates the load. The colour bands "
            "and the heatmap update immediately. Overbooked resources are "
            "shown in red.",

            "While the Resource Planning tab is on top, the ribbon's View "
            "page gains a Resources group with the Usage Grid toggle. The "
            "toggle swaps the matrix for a resource-as-tree grid - the "
            "same view MS Project calls Resource Usage - and pressing it "
            "again brings the matrix back.",

            "The usage grid lists the pool in sections: teams first, then "
            "generic placeholders, named people, materials and cost "
            "resources. Every entity expands to the tasks assigned to it, "
            "drawn as read-only rows with the task's own number, type and "
            "progress bar. A person who belongs to a team also shows under "
            "it, in italic - the team row is a lens onto its members, not "
            "a folder that moves them out of their own section.",

            "The + New button creates a named resource, generic resource, "
            "team, material or cost resource through the same editors the "
            "Resource Information window uses, and double-clicking a row "
            "opens that editor for the row. Right-click offers Assign "
            "Tasks - a checklist of the plan where ticked means assigned - "
            "and a task row's own menu removes it from the resource. "
            "Everything the grid changes is one Undo step, pool edits "
            "included.",

            "The view follows the active day/night theme. Switching the "
            "theme repaints every panel at once.",
        ],
    ),
    (
        "Deliverables view",
        [
            "The Deliverables tab lists what the plan owes - deliverables "
            "and the sub-deliverables under them - as an indented grid a "
            "spreadsheet user already knows. It is its own list, not the "
            "task list: a deliverable has no schedule dates and never "
            "appears on the chart.",

            "Each row has a mark box in the number gutter. Ticking a row "
            "ticks its whole branch, and a parent with only part of its "
            "branch ticked shows [~]. Bulk actions - the right-click "
            "menu's Set Status, Set Priority, Move, Duplicate, Delete and "
            "Export - act on the marked rows, or on the selected rows "
            "when nothing is marked.",

            "Progress works the way the checkboxes suggest: marking a "
            "sub-deliverable Done makes it 100%, To Do makes it 0%, and "
            "typing a percentage into the Progress cell sets it directly. "
            "A deliverable's own progress is the average of what is under "
            "it - weighted by each row's Weight when the defaults of 1 "
            "will not do - and is recalculated the moment a child changes.",

            "Tasks, subtasks and milestones can be assigned to a "
            "deliverable, and one task can feed several. Three ways to do "
            "it: the task editor has a Deliverables tab that ticks the "
            "deliverables the task belongs to, the deliverable editor has "
            "a Tasks tab that ticks the tasks the row collects - the "
            "same checklist turned around - and the grid's right-click "
            "menu has a Tasks submenu whose Assign Tasks opens the whole "
            "task list as a small grid with mark boxes, its own indent "
            "and a filter, for ticking several rows at once; the ticked "
            "entries below it remove a task with one click. The Tasks "
            "column shows what each row holds. An assigned task's "
            "progress counts toward the deliverable's, one share each "
            "beside the weighted children, so a row with tasks derives "
            "its progress like a parent does and hands it back when the "
            "last assignment is removed.",

            "Indentation is the hierarchy: Tab makes a row a "
            "sub-deliverable of the row above it, Shift-Tab moves it back "
            "out, and dragging a row onto the middle of another makes it "
            "a child there. Dragging to a row's edge drops it beside "
            "that row instead. Right and Left arrow keys expand and "
            "collapse a branch.",

            "Double-click a row to open its editor - the name, status, "
            "progress, weight, responsible, due date, priority, tags and "
            "the description/acceptance criteria on the General tab, and "
            "the task checklist on the Tasks tab beside it, all saved as "
            "a single undoable change. Status, "
            "priority and responsible keep their own quick pickers on "
            "their cells; a double-click on an assigned task opens that "
            "task's own editor. Click a column heading to "
            "sort by it within each group; click again to reverse. The "
            "filter box and the status dropdown narrow the rows, keeping "
            "the parents of whatever matched so context is never lost.",

            "A row's text takes its health colour: grey while nobody has "
            "started it, blue on track, red once its due date has passed "
            "and green when it is done, with the header's Overall chip "
            "answering the same question for the whole list. Right-click "
            "offers the task list's own order - moves, indent and "
            "outdent, new and edit, copy, cut and paste - and Export "
            "writes the marked rows, or the whole list, to CSV or JSON. "
            "The ribbon's Reports button, on the View page while this tab "
            "is on top, opens the RAG summary and the status report. "
            "Everything the grid changes is undoable with the same "
            "Edit > Undo the task list uses.",
        ],
    ),
    (
        "The icon bar",
        [
            "The window opens filling whatever screen you are on, so the "
            "task list and the chart get whatever room the desktop allows.",

            "Five menus run across the top. File is the plan's own file - "
            "new, open, save, save as. Actions is what is done to a plan "
            "rather than to its file: importing and exporting. Settings "
            "holds the panels that describe the whole plan - the project, "
            "calendar, resources, and how the chart is drawn. Edit "
            "creates rows and changes them, and carries undo, redo and the "
            "clipboard. View is about this window: the appearance, the "
            "critical path report, and this guide.",

            "A menu closes when you click away from it, press Escape, or "
            "choose something from it. If one ever seems stuck, clicking "
            "anywhere else in the window will close it.",

            "The commands stand on three tabbed pages - Task, View and "
            "Project - picked along the strip beside File. The tab of the "
            "page showing wears the accent colour in bold white text, the "
            "same treatment the File button has, so the page you are on "
            "cannot be missed.",

            "Every button says what it is if you rest the pointer on it, "
            "which is the fastest way to learn the row.",

            "Option+Command+. on a Mac, Ctrl+Alt+. elsewhere, inserts an "
            "empty row above the one the cursor is on - a blank line "
            "still being sketched, not a dialog to answer first. Its "
            "cells show N/A until they are decided, and the name cell "
            "opens for typing straight away. The first field filled - a "
            "name, a duration, a start, a type, a link or a percentage - "
            "turns the row into a one-day Task from the project start and "
            "defaults the rest, so a row is never half-made. In a list "
            "nobody has clicked in yet the row goes at the end of the "
            "plan.",

            "The right-click menu's Create > Task drops the same empty "
            "row a place below the one pointed at - right-clicking the "
            "empty space below the plan puts it at the end. Create's "
            "Phase and Milestone entries still open their dialogs, which "
            "is what the dates and parent pickers there are for.",

            "The grid also always ends with a block of blank rows - "
            "twenty-five, or enough to fill the window plus one - like "
            "the unused rows of a spreadsheet, so an empty plan is a "
            "page to type into rather than a bare canvas. They are not "
            "part of the plan: no number, nothing saved, nothing on the "
            "chart. Double-click a cell and type, and the row becomes "
            "real - every blank above it comes with it as an undecided "
            "N/A row, so the one you typed keeps its place - and fresh "
            "blanks grow back at the end. Opening a cell and clicking "
            "away commits nothing, so an untouched blank is never "
            "stored.",

            "The search box, the Day / Night control and the ? sit together "
            "against the right-hand end. None of them acts on the plan, and "
            "the actions grow from the left as icons are added, so these "
            "three stay where they are.",

            "Save and Save As come first, then the three that act on "
            "whichever task is selected in the list: edit it, indent it to "
            "sit under the row above, outdent it to sit beside its parent. "
            "Indent and outdent take several selected rows at once.",

            "Then the formatting group, set apart by a divider on each "
            "side because it changes how the plan is drawn rather than what "
            "it says - see Marking rows up above.",

            "The pencil edits the selected task. Renaming the plan itself is "
            "File > Project Info.",

            "Creating work items is on Edit > Create, and opening or "
            "starting a plan is on the File menu.",

            "Then the critical path button, set apart on both sides because "
            "it neither edits a row nor moves one about - it colours the "
            "critical rows in the list, and clears them again when pressed "
            "a second time - and then cut, copy, paste, delete, undo and "
            "redo.",
        ],
    ),
    (
        "Files: saving and opening",
        [
            "File > Save and File > Open use this application's own "
            "JSON format, which carries everything: the tasks, the links, "
            "the calendars, the overrides and the per-task calendar "
            "assignments.",

            "File > Close Project puts the current plan down and leaves a "
            "fresh, blank one open, without closing the application; unsaved "
            "work is offered a save first. Closing the application itself "
            "asks to confirm, and to save unsaved work, before it quits.",

            "Save writes back to the file the plan came from and only asks "
            "where to put it the first time. Save As always asks, and the "
            "plan follows the new file from then on. A new plan has no file "
            "behind it, so Save asks again rather than writing over the one "
            "the last plan came from.",

            "The window title shows the file name so you always know which "
            "file is open. The Title in Project Info is used on exported "
            "charts and PDFs instead. The suggested file name is the project "
            "name, with spaces and unsafe characters written as underscores. "
            "A plan still carrying its placeholder name takes the name of the "
            "first file it is saved to. Once a file name has been chosen - in "
            "Save As, or by the file a plan was opened from - it stays put: "
            "renaming the project in Settings does not rename the file.",

            "A plan saved by an older version opens in a newer one. Anything "
            "the older version did not have is simply absent rather than "
            "wrong - a file written before named calendars existed opens "
            "with none, and every task in it follows the project's own.",
        ],
    ),
    (
        "Files: importing",
        [
            "Actions > Import reads four formats, none of which needs "
            "anything installed.",

            "GAN - GanttProject files. The file's own calendar block is "
            "replayed, so the imported plan keeps the weekend definition and "
            "the holidays that file declared and shows the dates "
            "GanttProject showed.",

            "XLSX - spreadsheets. Reads cached formula results, so a "
            "workbook saved without a calculation pass has empty date "
            "columns; rows carrying a duration and predecessors are "
            "rescheduled from the plan's start date instead.",

            "Mermaid - gantt diagrams. What the diagram syntax cannot hold "
            "travels in a comment line, so a plan exported and reimported "
            "comes back as it went in.",

            "MS Project - MSPDI .xml files, which is what Project writes "
            "from File > Save As > XML, and binary .mpp files, which is "
            "what Project saves by itself. The whole plan comes across "
            "either way: the outline, the dates, the links with their "
            "types and lags, progress, notes, priorities and the working "
            "calendar. Nothing needs installing.",

            "The .mpp reader covers Project 2010 and everything after "
            "(the MPP14 format, which is still what today's Project "
            "writes). A file older than that, a password-protected one, "
            "or a damaged one cannot be read, and choosing one says so "
            "and names the step that still fixes it - open it in "
            "Project, File > Save As, pick XML Format, and import that. "
            "Resources, assignments and baselines are not mapped yet, "
            "the same as on the XML path.",
        ],
    ),
    (
        "Files: exporting",
        [
            "Actions > Export writes GAN, MS Project, Mermaid, HTML, SVG, PNG, "
            "PDF and XLSX.",

            "GAN - a GanttProject file. GanttProject stores a start and a "
            "duration rather than an end date and works the finish out from "
            "the calendar in the file, so the calendar goes with the plan "
            "and the durations are counted against it. The dates it shows "
            "are the dates shown here. The format holds one calendar, so a "
            "task following a named calendar of its own keeps its dates and "
            "loses the number of days it was given.",

            "MS Project - an .xml file in Microsoft's MSPDI interchange "
            "format, which Project opens with File > Open. It is not .mpp: "
            "nothing outside Project writes that format. Each piece of work "
            "carries a Start No Earlier Than constraint on the date the plan "
            "says, so opening the file does not re-solve the schedule - the "
            "links still push a task out when its predecessor slips, but "
            "nothing is pulled earlier than it was planned. Summary rows "
            "carry no constraint, since Project computes those from what is "
            "under them. Per-task calendars survive, which is the one thing "
            "this format holds and the GanttProject one does not.",

            "The XLSX export is a live sheet, not a picture. Duration is a "
            "number you can change, and Start and End are WORKDAY formulas "
            "over it, so re-planning in Excel behaves the way re-planning "
            "here does.",

            "A formula is only written where it reproduces the date this "
            "application already worked out. Where a WORKDAY chain could not "
            "say what the plan says - a Start-Start link, a lag, or a "
            "Saturday the plan works and Excel's fixed Monday-to-Friday week "
            "cannot - the real date is written instead. A sheet that is live "
            "but wrong would be worse than one that is merely static.",

            "PDF and PNG export the chart as drawn.",
        ],
    ),
    (
        "When something moves and you did not move it",
        [
            "Almost always one of four rules, in this order of likelihood:",

            "A start landed on a non-working day and was pushed to the next "
            "working one. Check the working week, the holidays, and any "
            "override on that date.",

            "A dependency moved it. A hard link pins a date exactly; check "
            "the Dependency tab for what it follows and with what lag.",

            "A Start No Earlier Than constraint is holding it. That is a "
            "floor on the Advanced tab and only ever pushes work later.",

            "It follows a calendar of its own. Check the Working calendar "
            "field in the editor - a weekend-only task cannot start on a "
            "Tuesday.",

            "Nothing silently changes a task's duration. Calendar changes "
            "hold the effort and move the finish, which is why a task can "
            "end later without holding any more work.",
        ],
    ),
    (
        "Baselines and variance tracking",
        [
            "A baseline is a snapshot of the plan at a point in time. You can "
            "save up to ten baselines and compare the current plan against "
            "any of them.",

            "Actions > Baseline > Set Baseline... captures the whole plan or "
            "only the selected tasks. Choosing Selected Tasks Only also "
            "allows the roll-up check-box, which writes the captured values "
            "up to parent summary rows. Each save records the date and time "
            "in the slot.",

            "Actions > Baseline > Clear Baseline... removes a baseline entirely "
            "or clears only the selected tasks from it. Cleared data cannot "
            "be recovered.",

            "Settings > Baseline is where the ten slots are named and given a "
            "color. Double-click or edit the display name of any slot; the "
            "Compare with Baseline menu and the exported column headers use "
            "the same names. Duplicate names are not allowed. The color button "
            "next to each slot opens a color picker; the chosen color is used "
            "for the Gantt baseline overlay whenever that baseline is compared. "
            "The Clear Data button on each row resets that slot to unset.",

            "Actions > Baseline > Compare Baseline lists every slot and shows "
            "which ones are empty and which have a saved baseline, together "
            "with the save timestamp and the currently active slot. Selecting "
            "a baseline makes it active, the task list grows baseline and "
            "variance columns and the Gantt chart draws the baseline bar.",

            "With an active baseline, the task list shows: Baseline Start, "
            "Start Variance, Baseline Finish, Finish Variance, Baseline "
            "Duration, Duration Variance, Baseline Work, Work Variance, "
            "Baseline Cost and Cost Variance.",

            "Start, finish and duration variance are in working days. +1d "
            "means one working day later than the baseline, -1d means one "
            "working day earlier, and 0d is exactly on schedule.",

            "The Gantt chart draws the baseline bar behind the current bar "
            "for every captured task. The bar is drawn in the color chosen for "
            "that baseline slot and shows where the task was originally "
            "planned to start and finish.",

            "Baselines are saved with the project. When you save and later "
            "load the project file, the slot names, colors, snapshots and the "
            "active slot are restored.",
        ],
    ),
    (
        "Resource levelling",
        [
            "When a resource is booked past its capacity - the red days in "
            "the Resource Planning heatmap - levelling clears it by delaying "
            "tasks inside their float, the way Microsoft Project does it. "
            "The Leveling group sits on the ribbon's Project tab.",

            "Level... opens a preview window before anything changes: it "
            "runs the leveller on a scratch copy of the plan and lists "
            "every task it would move - was and becomes dates, the delay in "
            "working days - together with the days that would stay "
            "overallocated and the advice for each (usually to reassign). "
            "Apply replays the run on the real plan as a single undoable "
            "change; Cancel throws the preview away. Level All applies "
            "immediately without the window.",

            "A task moves only inside its free float - the slack it can "
            "spend without pushing any successor - so levelling cannot "
            "delay the project's finish and never drags a linked task. "
            "Tasks locked by a Must Start On or Must Finish On constraint "
            "are skipped, and a deadline caps how far a task may slide; "
            "both are named in the preview rather than silently ignored.",

            "Where tasks compete for the same overallocated day, the "
            "lower-priority task moves first. Priorities run on a ten-step "
            "scale - Minimal up to Critical - set per task in the task "
            "editor.",

            "Every levelling run is one undo step: a single Undo returns "
            "all of it, and the status bar reports what moved and what "
            "stayed over.",
        ],
    ),
    (
        "Where the log is",
        [
            "The Log button on the menu row opens what the application has "
            "been doing - imports, exports, calendar changes and anything "
            "that failed.",

            "It is also written to a file per platform: %LOCALAPPDATA% on "
            "Windows, ~/Library/Logs on macOS, and ~/.local/state (or "
            "$XDG_STATE_HOME) elsewhere, each under PySimplePMT.",

            "If something did not work and the reason is not on screen, the "
            "log is where it will be.",
        ],
    ),
    (
        "About and Changelog",
        [
            "The About menu, at the right of the menu row, opens two windows. "
            "About PySimplePMT shows the logo, the version, the author and "
            "the licence; Changelog opens the release history, read and "
            "searched the same way as this guide.",

            "On macOS the same two are reachable where the system puts them: "
            "the bold PySimplePMT menu's About PySimplePMT opens the About "
            "window, and the Help menu's PySimplePMT Help opens this guide.",
        ],
    ),
    (
        "Update your application version",
        [
            "Opening About PySimplePMT checks whether a newer release is "
            "available and says so at the foot of the window. The check runs "
            "in the background, so the window opens straight away; when it "
            "finishes the line reads one of three things.",

            "\"You have the latest version.\" - nothing to do. \"Couldn't "
            "check for updates.\" - the check could not reach GitHub, usually "
            "because the machine is offline; open About again when you are "
            "back online.",

            "\"A new version is available: X.Y.Z\" - two buttons appear. "
            "Download & Install downloads the installer for your platform - "
            "the DMG on macOS, the DEB on Linux, the installer on Windows - "
            "checks it against the checksum the release published for that "
            "exact file, and only then opens it: the DMG mounts, the DEB "
            "opens in your software installer, and you finish the install the "
            "ordinary way. A file that fails the checksum is deleted and "
            "never opened. Open the download page is the fallback, and the "
            "only option when a release has no installer for your platform.",

            "Nothing is installed for you and the running application is not "
            "replaced - the verified installer is opened and you complete the "
            "install, the same way you did the first time. A download is "
            "never opened until its checksum matches, so a corrupted or "
            "tampered file cannot be run. The check itself sends nothing "
            "about you or your plans.",
        ],
    ),
)


class UserGuideWindow(ReferenceWindow):
    """
    The full guide, opened by the ? on the icon bar or About > Help.

    Larger than the two short references and searchable, which is the whole
    difference: they explain the form in front of the reader, and this
    answers a question they have arrived with.
    """

    WINDOW_TITLE = "Help"
    WINDOW_GEOMETRY = "820x720"
    MINIMUM_SIZE = (560, 400)
    SECTIONS = GUIDE_SECTIONS
    SEARCHABLE = True

    #: Its own, so the guide and the two short references can all be open at
    #: once - see ReferenceWindow._open_window.
    _open_window = None


def show_user_guide(master=None):
    """
    Open the guide, or raise the copy already open.

    RETURNS:
    --------
    Optional[UserGuideWindow]
        The window, or None when it could not be built. A guide that fails to
        open should not take the button that opened it down with it.
    """
    return UserGuideWindow.show(master)
