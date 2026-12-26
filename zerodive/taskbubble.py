"""The ongoing-task bubble: a translucent glass card at the bottom of the screen.

It is painted on its own click-through ink canvas, so it never takes a click or the keyboard and is left out of
ZeroDive's own screen reads. While a task runs it shows the request, its live status, how long it has been running,
how many more requests wait, and the model's subtask list (todo) with finished items ticked off.
"""
from __future__ import annotations

import time

from . import ink
from .system import desktop

MAX_TODOS = 4


def clock(seconds: float) -> str:
    """Elapsed time as m:ss."""
    total = max(0, int(seconds))
    return f"{total // 60}:{total % 60:02d}"


def _status(app) -> str:
    panel = getattr(app, "panel", None)
    if getattr(app, "waiting", "") == "confirm":
        return "Waiting for your permission"
    if getattr(app, "waiting", "") == "ask":
        return "Waiting for your answer"
    if getattr(panel, "shown", False):
        return "Paused for the settings"
    if getattr(app, "typing", 0.0):
        return "Paused while you type"
    if getattr(app, "paused", False):
        return "Paused, the mouse is yours"
    if getattr(app, "timer", ""):
        return str(app.timer)
    if getattr(app, "general", ""):
        return str(app.general)
    if getattr(app, "pondering", False):
        return "Thinking\u2026"
    return "Working\u2026"


def _queued(app) -> int:
    """How many more requests are waiting in the line behind the running one."""
    jobs = getattr(app, "jobs", None)
    if jobs is None:
        return 0
    try:
        return sum(1 for job in list(jobs.queue) if isinstance(job, tuple) and len(job) > 2)
    except Exception:  # noqa: BLE001 - a status read must never break the bubble
        return 0


def snapshot(app, now: float | None = None) -> dict | None:
    """What the bubble should show right now, or None when no task is ongoing."""
    if not (getattr(app, "busy", False) or getattr(app, "general", "") or getattr(app, "waiting", "")):
        return None
    now = time.perf_counter() if now is None else now
    agent = getattr(app, "agent", None)
    todo = [(str(words), bool(done)) for words, done in (getattr(agent, "todo", None) or [])]
    task = " ".join(str(getattr(app, "doing", "") or "").split())
    since = getattr(app, "task_since", None)
    elapsed = max(0, int(now - since)) if isinstance(since, (int, float)) else 0
    return {"task": task or "Working on your request\u2026", "status": _status(app), "todos": todo[:MAX_TODOS],
            "more": max(0, len(todo) - MAX_TODOS), "queued": _queued(app), "elapsed": elapsed}


class TaskBubble:
    """The glass bubble itself, painted with GDI+ (ink.Canvas) and repositioned as the bar's monitor changes."""

    UNITS = 320          # width of the bubble, in Tk units
    MAX_HEIGHT = 176     # room for header, one task line and MAX_TODOS subtasks
    MARGIN = 16          # transparent room around the bubble for its shadow
    BOTTOM = 26          # distance from the bottom edge of the monitor
    RADIUS = 18

    def __init__(self, app):
        self.app = app
        self.unit = app.unit
        self.px = lambda n: round(n * app.unit)
        self.canvas = None
        self.visible = False
        self.rect: tuple[int, int, int, int] | None = None
        self._key = None

    def _make(self) -> None:
        wide, high, m = self.px(self.UNITS), self.px(self.MAX_HEIGHT), self.px(self.MARGIN)
        self.canvas = ink.Canvas(0, 0, wide + 2 * m, high + 2 * m)

    def hide(self) -> None:
        if self.visible and self.canvas is not None:
            self.canvas.visible(False)
        self.visible, self.rect, self._key = False, None, None

    def close(self) -> None:
        self.hide()
        self.canvas = None

    def update(self, snap: dict | None) -> None:
        if snap is None:
            self.hide()
            return
        key = (snap["task"], snap["status"], tuple(snap["todos"]), snap["more"], snap["queued"], snap["elapsed"])
        if self.visible and key == self._key:
            return
        self._key = key
        try:
            self._paint(snap)
        except Exception:  # noqa: BLE001 - the bubble is a convenience and must never break the bar
            self.hide()

    def _fit(self, text: str, size: int, wide: float) -> str:
        """One line of text, cut with an ellipsis when it is wider than `wide`."""
        text = " ".join(str(text or "").split())
        if not text:
            return ""
        c = self.canvas
        if c.measure(text, size, 100000)[0] <= wide:
            return text
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if c.measure(text[:mid].rstrip() + "\u2026", size, 100000)[0] <= wide:
                lo = mid
            else:
                hi = mid - 1
        return (text[:lo].rstrip() or text[:1]) + "\u2026"

    def _paint(self, snap: dict) -> None:
        if self.canvas is None:
            self._make()
        c, px = self.canvas, self.px
        w, hmax, m = px(self.UNITS), px(self.MAX_HEIGHT), px(self.MARGIN)
        mon = desktop.monitor_rect(self.app.x + self.app.wide // 2, self.app.y + self.app.high // 2)
        left = (mon[0] + mon[2] - w) // 2
        bottom = mon[3] - px(self.BOTTOM)
        c.move(left - m, bottom - m - hmax)              # the window never moves; the bubble inside it does
        radius = px(self.RADIUS)
        x0, inner = left + px(17), w - 2 * px(17)
        size_head, size_title, size_todo = px(10.5), px(14.5), px(12)
        _, head_h = c.measure("ONGOING TASK", size_head, 100000)
        _, title_h = c.measure("Ag", size_title, 100000)
        _, todo_h = c.measure("Ag", size_todo, 100000)
        gap, gap2, row_gap = px(5), px(8), px(4)
        todos = snap["todos"]
        n = len(todos)
        high = px(12) + head_h + gap + title_h + ((gap2 + n * todo_h + max(0, n - 1) * row_gap) if n else 0) + px(12)
        top = bottom - high

        c.clear()
        for i in range(7):                               # soft shadow below the glass
            k = px(i * 1.5)
            c.fill((left - k, top - k + px(4), left + w + k, bottom + k + px(4)), 0x000000, 7, radius + k)
        c.fill((left - px(1), top - px(1), left + w + px(1), bottom + px(1)), 0xFFFFFF, 66, radius + px(1))   # glass rim
        c.fill((left, top, left + w, bottom), 0x24242A, 172, radius)                                           # translucent body
        c.fill((left + px(7), top + px(2), left + w - px(7), top + px(9)), 0xFFFFFF, 18, px(4))                # top sheen

        y = top + px(12)
        mid = y + head_h / 2
        c.fill((x0, mid - px(3.2), x0 + px(6.4), mid + px(3.2)), 0x92C7F9, 255, px(3.2))       # blue status dot
        label = "ONGOING TASK"
        c.words(label, x0 + px(11), y, size_head, 100000, 0x9FD0FB, 0.95)
        label_w = c.measure(label, size_head, 100000)[0]
        tail = f"  \u00b7  {clock(snap['elapsed'])}"
        tail_w = c.measure(tail, size_head, 100000)[0]
        status = snap["status"]
        if snap["more"]:
            status += f" \u00b7 +{snap['more']} more"
        if snap["queued"]:
            status += f" \u00b7 {snap['queued']} waiting"
        status = self._fit(status, size_head, max(10, inner - label_w - px(21) - tail_w))
        right = status + tail
        rw = c.measure(right, size_head, 100000)[0]
        c.words(right, left + w - px(17) - rw, y, size_head, rw + px(4), 0xE2E2E2, 0.95)

        y += head_h + gap
        title = self._fit(snap["task"], size_title, inner)
        c.words(title, x0, y, size_title, inner + px(4), 0xFFFFFF, 0.97)
        y += title_h + gap2

        box = px(9.5)
        for words, done in todos:
            mid = y + todo_h / 2
            if done:
                c.fill((x0, mid - box / 2, x0 + box, mid + box / 2), 0x7AD890, 255, px(2.4))
                c.line([(x0 + px(2.1), mid + px(0.2)), (x0 + px(3.9), mid + px(2.0)), (x0 + px(7.4), mid - px(2.3))],
                       0x1C2B22, max(1.4, px(1.25)), 255)
            else:
                c.fill((x0, mid - box / 2, x0 + box, mid + box / 2), 0xFFFFFF, 52, px(2.4))
            text = self._fit(words, size_todo, inner - box - px(9))
            c.words(text, x0 + box + px(9), y, size_todo, inner - box - px(5), 0xB9E7C4 if done else 0xFFFFFF,
                    0.78 if done else 0.94)
            y += todo_h + row_gap

        c.show()
        if not self.visible:
            c.visible(True)
            self.visible = True
        self.rect = (left, top, left + w, bottom)
