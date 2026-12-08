"""Personal tools: date/time, long-term memory, task planner and flashcards."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from ..jalali import gregorian_to_jalali, jalali_string, jalali_to_gregorian, parse_date
from ..storage import storage
from . import ToolContext, ToolOutput, tool


# ------------------------------------------------------------------ time
@tool(
    "get_datetime",
    "Get the current local date and time, weekday, and the Persian (Jalali) calendar date.",
    group="time",
    icon="clock",
    label="Checking the time",
)
def get_datetime(ctx: ToolContext) -> str:
    now = datetime.now().astimezone()
    return (
        f"Now: {now:%A, %d %B %Y, %H:%M} (UTC{now:%z}, ISO {now:%Y-%m-%d})\n"
        f"Jalali: {jalali_string(now.date())} — {jalali_string(now.date(), persian=True)}"
    )


@tool(
    "convert_date",
    "Convert a date between the Gregorian and Persian (Jalali/Shamsi) calendars and tell how many days away it is. "
    "Gregorian input: 2026-12-25. Jalali input: 1405/10/04.",
    group="time",
    params={"date": {"type": "string", "description": "Date as YYYY-MM-DD (Gregorian) or YYYY/MM/DD (Jalali, year 13xx/14xx)"}},
    required=["date"],
    icon="calendar",
    label="Converting date",
)
def convert_date(ctx: ToolContext, date: str) -> str:  # noqa: A002 - name matches the tool schema
    parsed = parse_date(date)
    if parsed is None:
        return "Could not parse the date. Use YYYY-MM-DD (Gregorian) or YYYY/MM/DD (Jalali)."
    delta = (parsed - datetime.now().date()).days
    when = "today" if delta == 0 else (f"in {delta} days" if delta > 0 else f"{-delta} days ago")
    return f"Gregorian: {parsed:%A %Y-%m-%d}\nJalali: {jalali_string(parsed)} — {jalali_string(parsed, persian=True)}\nThat is {when}."


# ---------------------------------------------------------------- memory
@tool(
    "remember",
    "Save a lasting fact about the user (preferences, goals, courses, exam dates, people, projects) to long-term "
    "memory so you know it in future conversations. Only store useful, durable facts; write them in English.",
    group="memory",
    params={
        "fact": {"type": "string", "description": "One self-contained fact, e.g. 'User is a 5th-term CS student'"},
        "category": {"type": "string", "description": "profile | preference | study | project | other"},
    },
    required=["fact"],
    icon="brain",
    label="Saving to memory",
)
def remember(ctx: ToolContext, fact: str, category: str = "other") -> ToolOutput:
    saved = storage.add_memory(fact, category)
    return ToolOutput(f"Saved memory #{saved['id']}: {saved['content']}", display={"kind": "memory"})


@tool(
    "forget",
    "Delete a memory that is wrong or no longer true, by its id (ids are listed in the system prompt).",
    group="memory",
    params={"memory_id": {"type": "integer", "description": "Memory id"}},
    required=["memory_id"],
    icon="brain",
    label="Forgetting",
)
def forget(ctx: ToolContext, memory_id: int) -> str:
    return f"Memory #{memory_id} deleted." if storage.delete_memory(int(memory_id)) else f"No memory with id {memory_id}."


# --------------------------------------------------------------- planner
def _normalize_due(due: str | None) -> str | None:
    if not due:
        return None
    text = due.strip().lower()
    today = datetime.now().date()
    relative = {"today": 0, "tonight": 0, "tomorrow": 1, "امروز": 0, "فردا": 1, "پس فردا": 2}
    if text in relative:
        return (today + timedelta(days=relative[text])).isoformat()
    parsed = parse_date(text)
    if parsed:
        time_match = re.search(r"(\d{1,2}):(\d{2})", text)
        return parsed.isoformat() + (f" {int(time_match.group(1)):02d}:{time_match.group(2)}" if time_match else "")
    return due.strip()


def _describe_task(task: dict) -> str:
    due = ""
    if task.get("due"):
        parsed = parse_date(task["due"])
        if parsed:
            days = (parsed - datetime.now().date()).days
            when = "today" if days == 0 else ("tomorrow" if days == 1 else (f"in {days} days" if days > 0 else f"OVERDUE by {-days} days"))
            due = f" — due {task['due']} / {jalali_string(parsed).split(' (')[0]} ({when})"
        else:
            due = f" — due {task['due']}"
    status = "✔" if task.get("done") else "○"
    notes = f" — {task['notes']}" if task.get("notes") else ""
    return f"{status} #{task['id']} {task['title']}{due}{notes}"


@tool(
    "add_task",
    "Add a task, exam, deadline or reminder to the user's planner. Accepts Gregorian (2026-12-20) or Jalali "
    "(1405/09/29) dates, or 'today'/'tomorrow'.",
    group="planner",
    params={
        "title": {"type": "string", "description": "Short task title, e.g. 'OS midterm exam'"},
        "due": {"type": "string", "description": "Optional due date (and time), e.g. '2026-12-20 10:00' or '1405/09/29'"},
        "notes": {"type": "string", "description": "Optional details"},
    },
    required=["title"],
    icon="check",
    label="Adding task",
)
def add_task(ctx: ToolContext, title: str, due: str = "", notes: str = "") -> ToolOutput:
    task = storage.add_task(title, _normalize_due(due), notes)
    return ToolOutput("Added: " + _describe_task(task), display={"kind": "tasks"})


@tool(
    "list_tasks",
    "List the user's tasks, exams and deadlines with how many days are left.",
    group="planner",
    params={"include_done": {"type": "boolean", "description": "Also show completed tasks (default false)"}},
    icon="list",
    label="Checking planner",
)
def list_tasks(ctx: ToolContext, include_done: bool = False) -> str:
    tasks = storage.list_tasks(include_done)
    if not tasks:
        return "No tasks in the planner."
    return "\n".join(_describe_task(task) for task in tasks)


@tool(
    "complete_task",
    "Mark a task as done by its id.",
    group="planner",
    params={"task_id": {"type": "integer", "description": "Task id"}},
    required=["task_id"],
    icon="check",
    label="Completing task",
)
def complete_task(ctx: ToolContext, task_id: int) -> ToolOutput:
    task = storage.update_task(int(task_id), done=True)
    if not task:
        return ToolOutput(f"No task with id {task_id}.")
    return ToolOutput("Completed: " + _describe_task(task), display={"kind": "tasks"})


# ------------------------------------------------------------ flashcards
@tool(
    "create_flashcards",
    "Create spaced-repetition flashcards the user can review in the Flashcards panel. Great for English vocabulary, "
    "idioms from TV shows, definitions and exam concepts. Each card: front (word/question), back (meaning/answer, "
    "may include a Persian translation) and an optional example sentence.",
    group="flashcards",
    params={
        "deck": {"type": "string", "description": "Deck name, e.g. 'English – Friends S01' or 'Software Engineering'"},
        "cards": {
            "type": "array",
            "description": "List of cards",
            "items": {
                "type": "object",
                "properties": {
                    "front": {"type": "string"},
                    "back": {"type": "string"},
                    "example": {"type": "string"},
                },
                "required": ["front", "back"],
            },
        },
    },
    required=["deck", "cards"],
    icon="cards",
    label="Creating flashcards",
)
def create_flashcards(ctx: ToolContext, deck: str, cards: list) -> ToolOutput:
    added, skipped = 0, 0
    for card in cards[:100]:
        if not isinstance(card, dict) or not card.get("front") or not card.get("back"):
            skipped += 1
            continue
        if storage.add_card(deck, str(card["front"]), str(card["back"]), str(card.get("example") or "")):
            added += 1
        else:
            skipped += 1
    if added == 0 and skipped:
        return ToolOutput(
            f"Nothing new: all {skipped} card(s) already exist in deck '{deck}' (or were incomplete). The deck is done — "
            "do NOT call create_flashcards again; just tell the user.",
            display={"kind": "flashcards", "deck": deck},
        )
    message = f"Added {added} card(s) to deck '{deck}'."
    if skipped:
        message += f" Skipped {skipped} (duplicates or incomplete)."
    return ToolOutput(message + " The user can review them in the Flashcards panel.", display={"kind": "flashcards", "deck": deck})


@tool(
    "list_flashcard_decks",
    "List flashcard decks with how many cards are due for review.",
    group="flashcards",
    icon="cards",
    label="Checking flashcards",
)
def list_flashcard_decks(ctx: ToolContext) -> str:
    decks = storage.decks()
    if not decks:
        return "No flashcard decks yet."
    return "\n".join(f"- {d['deck']}: {d['total']} cards, {d['due']} due now, {d['new']} new" for d in decks)


def upcoming_summary(days: int = 14) -> str:
    """Compact planner summary injected into the system prompt."""
    today = datetime.now().date()
    lines = []
    for task in storage.list_tasks():
        parsed = parse_date(task["due"]) if task.get("due") else None
        if parsed and (parsed - today).days <= days:
            lines.append(_describe_task(task))
        elif not parsed and len(lines) < 5:
            lines.append(_describe_task(task))
    return "\n".join(lines[:12])


__all__ = ["upcoming_summary", "gregorian_to_jalali", "jalali_to_gregorian", "date"]
