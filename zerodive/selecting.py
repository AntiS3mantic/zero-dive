"""Selecting and copying as people do it: drag the mouse from the first letter to the last one, look at what is selected, then copy."""
from __future__ import annotations

import contextlib
import re
import time

from .eyes import Control, Scene
from .passage import bare, flat
from .result import Miss, Result
from .script import Action, Target
from .system import MAC, desktop

_KEY = "cmd" if MAC else "ctrl"
CHOICES = {"listitem", "radio", "tab", "checkbox", "menuitem", "treeitem", "cell", "button", "combobox"}      # "select" means a click on these
LINKS = {"link", "button", "menuitem", "tab"}


def shown(text: str, most: int = 160) -> str:
    """Its beginning and its end, so that one can see whether all of it is there."""
    text = flat(text)
    return f'"{text}"' if len(text) <= most else f'"{text[:most // 2]} ... {text[-most // 2:]}" ({len(text)} characters)'


class Selecting:
    """Part of the Runner."""

    def do_select(self, a: Action) -> Result:
        self._ready()
        self._last_click = None
        unit, last, near = (a.words + ("", "", ""))[:3]
        if unit == "all":
            self.hands.press(f"{_KEY}+a")
            return Result("ok", "everything in the field or page with the cursor is selected")
        control = None
        if a.target:
            control, scene = self._reach(a.target)
        else:
            scene = self.eyes.scene()
            named = [] if unit or last else [c for c in self._match_name(scene, Target(name=a.text, near=near)) if c.role in CHOICES]
            if len(named) == 1:
                control = named[0]
        if control and control.role in CHOICES and (not a.target or not a.text):
            return self._click(Action("click", target=a.target or Target(name=a.text, near=near), raw=a.raw))
        if not scene.window:
            return Result("fail", "no window is in front")
        if control and control.value == "(password)":
            return Result("fail", "a password cannot be selected and copied")
        ask = dict(first=a.text, last=last, unit=unit)
        if control:
            ask["key"] = control.key
        elif near:
            beside = [c for c in scene.controls if near.casefold() in c.name.casefold()]
            if beside:
                ask["near"] = min(beside, key=lambda c: len(c.name)).rect
        windows = [control.hwnd or scene.window.hwnd] if control else [scene.window.hwnd] + desktop.popups(scene.window)
        found = self.eyes.passage(windows, **ask)
        if found is None:
            return self._select_roughly(control or self._saying(scene, a.text, unit or last), a.text)
        if not found["text"]:
            raise Miss(f'the text "{a.text[:60]}"{f" up to {last[:60]!r}" if last else ""} is not in this window word for word. '
                       "Give a few words exactly as the list has them, or the #number of the text")
        return self._drag_over(found, scene)

    @staticmethod
    def _saying(scene: Scene, words: str, more: str) -> Control | None:
        same = [c for c in scene.controls if words and flat(c.name).casefold() == flat(words).casefold()] if not more else []
        return same[0] if same else None

    def _selects(self, want: str, seconds: float = 0.6) -> str | None:
        """What is selected, once it is the wanted text or after so long."""
        end = time.perf_counter() + seconds
        while True:
            got = self.eyes.selected()
            if got is None or bare(got) == bare(want) or time.perf_counter() > end:
                return got
            self.hands.sleep(0.04)

    def _drag_over(self, found: dict, scene: Scene) -> Result:
        want = found["text"]
        same = f". These words are here {found['count']} times; this is the first one" if found["count"] > 1 else ""
        if re.search(r"\bsentence\b", self.task, re.I) and re.search(r"[.!?][\"'”’)]*\s+\S", flat(want)):
            same += '. That is more than one sentence. If only one is meant, write select sentence "some words of it"'
        done = lambda: Result("ok", f"selected {shown(want)}{same}. Copy it with press {_KEY}+c", proves=True)
        if bare(found["selected"]) == bare(want):
            return done()
        l, t, r, b = scene.window.rect
        inside = lambda box: bool(box) and l <= box[0] and box[2] <= r + 1 and t <= box[1] and box[3] <= b + 1
        start, end = found["start"], found["end"]
        long = not (inside(start) and inside(end))
        if long:                                 # it does not fit into the window, or is out of sight
            start = self.eyes.passage([], what="scroll", top=True)
            if not inside(start):
                return Result("fail", "this text cannot be brought into view. Scroll to it, then select it again")
            again = self.eyes.passage([], what="where")
            end = again and again["end"]
            long = not inside(end)
        middle = lambda box: round((box[1] + box[3]) / 2)
        got = was = found["selected"]
        if long:
            return self._reach_over(want, start, inside, middle, done)
        links = [c for c in self.eyes.scene().controls if c.role in LINKS and c.rect[0] <= start[0] + 1 < c.rect[2] and c.rect[1] <= middle(start) < c.rect[3]]
        # Just inside the outer letters; then just outside, for programs that round the other way. A mouse that begins on a link carries the link away,
        # and browsers select its words when Alt is held.
        for off, key in ((1, "alt"), (-2, "")) if links and not MAC else ((1, ""), (-2, "")):
            x1, x2 = round(start[0]) + off, round(end[2]) - off
            if got and not links:
                self._drop_selection(scene, x1, middle(start))
            with self.hands.holding(key) if key else contextlib.nullcontext():
                self.hands.drag(x1, middle(start), x2, middle(end))
            got = self._selects(want)
            if got is None or bare(got) == bare(want):
                return done()
        return self._not_all("" if got == was else got, want)

    def _drop_selection(self, scene: Scene, x: int, y: int) -> None:
        """Pressing on selected text would take hold of it and move it. A click there drops the selection, but not on a link."""
        here = [c for c in scene.controls if c.role in LINKS and c.rect[0] <= x < c.rect[2] and c.rect[1] <= y < c.rect[3]]
        if not here:
            self.hands.click(x, y)
            self.hands.sleep(0.55)               # or the next press would make it a double click

    def _reach_over(self, want: str, start, inside, middle, done) -> Result:
        """Longer than the window: select its first letters, scroll to its end, and stretch the selection up to there."""
        x, y = round(start[0]) + 1, middle(start)
        self.hands.drag(x, y, x + max(12, round(2 * (start[2] - start[0]))), y)
        self.hands.sleep(0.1)
        end = self.eyes.passage([], what="scroll", top=False)
        if not inside(end):
            return Result("fail", "the end of this text cannot be brought into view. Select it in smaller parts")
        x, y = round(end[2]) - 1, middle(end)
        if any(c.role in LINKS and c.rect[0] <= x < c.rect[2] and c.rect[1] <= y < c.rect[3] for c in self.eyes.scene().controls):
            return Result("fail", "this text ends in a link, which a click would open. End it one word earlier or later")
        self.hands.shift_click(x, y)
        got = self._selects(want, 1.0)
        return done() if got is None or bare(got) == bare(want) else self._not_all(got, want)

    @staticmethod
    def _not_all(got: str, want: str) -> Result:
        if not got.strip():
            return Result("fail", "this text cannot be selected with the mouse here; nothing is selected. Look for a copy button next to it, or in its right-click menu")
        return Result("fail", f"selected {shown(got)}, but wanted {shown(want)}. Do not copy that; select it by its first and last words")

    def _select_roughly(self, control: Control | None, words: str) -> Result:
        """This program does not tell where its letters are, only where the whole text stands."""
        if not control:
            return Result("fail", "this program does not tell where its letters stand. Drag from the first letter to the last one by their places in the screenshot, "
                                  f"or select the whole text by its #number, then press {_KEY}+c: that tells what was copied")
        l, t, r, b = control.rect
        if control.role == "text" and b - t < 40:
            self.hands.drag(l + 1, (t + b) // 2, r - 1, (t + b) // 2)
        else:
            self.hands.click(*control.center, "left", 3)
        return Result("weak", f"dragged over it, but this program does not tell what is selected. Press {_KEY}+c tells what was copied")

    # --- copying --------------------------------------------------------------------------
    @staticmethod
    def _copies() -> int:
        try:
            return desktop.copies()
        except Exception:
            return 0

    def _what_was_copied(self, before: int, wait: float = 0.0) -> str | None:
        """The new text on the clipboard; "" when it is no text; None when nothing was copied."""
        end = time.perf_counter() + wait
        while self._copies() == before:
            if time.perf_counter() >= end:
                return None
            self.hands.sleep(0.03)
        self.hands.sleep(0.03)
        return desktop.copied()
