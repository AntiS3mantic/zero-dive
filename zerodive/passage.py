"""Selecting text with the mouse, to the letter.

Programs tell where each of their letters stands (UI Automation's TextPattern). So a word, an ID with hyphens in it, a sentence or
several paragraphs can be dragged over from the first letter to the last one, and afterwards the program tells what is selected.
The first half of this file only works with strings. The second half runs in the reader process (see eyes.py).
"""
from __future__ import annotations

import re
import time

UNITS = ("word", "sentence", "line", "paragraph")
_SPACE = r"[\s\u200b\ufffc]"
_SAME = [r"['’‘`´]", r"[\"“”„«»]", r"[-‐‑‒–—−]"]       # a model writes the plain one of these
_END = re.compile(r"[.!?…]+[\"'”’)\]]*(?=\s)|[。！？]")


def _pattern(words: str) -> re.Pattern | None:
    words = re.sub(r"^\s*(?:\.{3}|…)|(?:\.{3}|…)\s*$", "", words).split()
    if not words:
        return None

    def letter(ch: str) -> str:
        return next((same for same in _SAME if re.fullmatch(same, ch)), re.escape(ch))
    return re.compile(f"{_SPACE}+".join("".join(letter(ch) for ch in w) for w in words), re.I)


def flat(text: str) -> str:
    """For comparing: programs differ in what they put between two lines."""
    return re.sub(f"{_SPACE}+", " ", text).strip()


def bare(text: str) -> str:
    return re.sub(f"{_SPACE}+", "", text)


def _whole(text: str, i: int, j: int, unit: str) -> tuple[int, int]:
    """The word, sentence or line that these letters belong to."""
    if unit == "word":
        while i and not text[i - 1].isspace():
            i -= 1
        while j < len(text) and not text[j].isspace():
            j += 1
        while j > i + 1 and text[j - 1] in ".,;:!?)]}>\"'”’»":
            j -= 1
        while i < j - 1 and text[i] in "([{<\"'“‘«":
            i += 1
        return i, j
    start = max(text.rfind("\n", 0, i), text.rfind("\r", 0, i)) + 1
    ends = [n for n in (text.find("\n", j), text.find("\r", j)) if n >= 0]
    end = min(ends, default=len(text))
    if unit == "sentence":
        for m in _END.finditer(text, start, end):
            if m.end() <= i:
                start = m.end()
            elif m.end() >= j:
                end = m.end()
                break
    return start, end


def spans(text: str, first: str, last: str = "", unit: str = "") -> list[tuple[int, int]]:
    """Every place in the text that is meant, as start and end."""
    begin, stop = _pattern(first), _pattern(last) if last else None
    if not begin or last and not stop:
        return []
    out = []
    for m in begin.finditer(text):
        i, j = m.span()
        if stop:
            to = stop.search(text, i)
            if not to:
                continue
            j = max(j, to.end())
        if unit:
            i, j = _whole(text, i, j, unit)
        while i < j and re.match(_SPACE, text[i]):
            i += 1
        while j > i and re.match(_SPACE, text[j - 1]):
            j -= 1
        if j > i and (i, j) not in out:
            out.append((i, j))
    if stop:                                 # "from A to B": of several A, the nearest one before each B
        out = [(i, j) for n, (i, j) in enumerate(out) if not any(k > i and e == j for k, e in out[n + 1:])]
    return out


# --- in the reader process --------------------------------------------------------------------
class Finder:
    """Answers where a text stands, line by line, and what is selected now."""
    MOST = 400_000

    def __init__(self, uia, U):
        self.uia, self.U = uia, U
        self.pattern = None                  # of the last text that was found

    def _text_pattern(self, el):
        try:
            found = el.GetCurrentPattern(10014)
            return found.QueryInterface(self.U.IUIAutomationTextPattern) if found else None
        except Exception:
            return None

    def _patterns(self, hwnds):
        """Everything in these windows that has text to select, the field with the cursor first."""
        out, seen = [], set()

        def add(el):
            key = tuple(el.GetRuntimeId() or ())
            if key not in seen and (p := self._text_pattern(el)):
                seen.add(key)
                out.append(p)
        has_text = self.uia.CreatePropertyCondition(30040, True)
        for hwnd in hwnds:
            root = self.uia.ElementFromHandle(hwnd)
            add(root)
            found = root.FindAll(4, has_text)
            els = [found.GetElement(n) for n in range(min(found.Length, 300))]
            for el in sorted(els, key=lambda e: not e.CurrentHasKeyboardFocus):
                add(el)
        return out

    def _of(self, hwnds, key):
        """The text of one control: its own, or its part of the page around it."""
        for hwnd in hwnds:
            el = self.uia.ElementFromHandle(hwnd).FindFirst(7, self.uia.CreatePropertyCondition(30000, list(key)))
            if not el:
                continue
            if p := self._text_pattern(el):
                return p, p.DocumentRange
            up, walker = el, self.uia.ControlViewWalker
            for _ in range(60):
                up = walker.GetParentElement(up)
                if not up:
                    break
                if p := self._text_pattern(up):
                    return p, p.RangeFromChild(el)
        return None, None

    def _cut(self, area, text: str, i: int, j: int):
        """The range from letter i to letter j. Searching for its words comes near; Chrome is off by a letter for every paragraph before it.
        So count the letters up to each end, and move it until the count is right."""
        def search(words: str, times: int):
            left, found = area.Clone(), None
            for _ in range(times + 1):
                found = left.FindText(words, False, False)
                if not found:
                    return None
                left.MoveEndpointByRange(0, found, 1)
            return found

        def put(part, end: int, want: int) -> bool:
            """Bring this end of the range (0: start, 1: end) to that letter."""
            for _ in range(8):
                before = area.Clone()
                before.MoveEndpointByRange(1, part, end)
                off = want - len(before.GetText(-1))
                if not off:
                    return True
                if not part.MoveEndpointByUnit(end, 0, off):
                    return False
            return False
        first = re.split(r"[\r\n\ufffc]", text[i:j])[0][:60]
        part = search(first, text.count(first, 0, i)) or area.Clone()
        if not put(part, 0, i):
            return None
        part.MoveEndpointByRange(1, part, 0)
        part.MoveEndpointByUnit(1, 0, j - i)
        return part if put(part, 1, j) or flat(part.GetText(-1)) == flat(text[i:j]) else None

    @staticmethod
    def _lines(found) -> list[tuple]:
        flat_ = list(found.GetBoundingRectangles() or ())
        return [(x, y, x + w, y + h) for x, y, w, h in zip(*[iter(flat_)] * 4) if w >= 1 and h >= 1]

    def _edge(self, found, end: int) -> tuple | None:
        """Where its first (0) or last (1) letter stands. None: out of sight."""
        letter = found.Clone()
        letter.MoveEndpointByRange(1 - end, letter, end)
        letter.MoveEndpointByUnit(1 - end, 0, -1 if end else 1)
        lines = self._lines(letter)
        return lines[-1 if end else 0] if lines else None

    def _selected(self, p) -> str:
        try:
            parts = p.GetSelection()
            return "\n".join(parts.GetElement(n).GetText(self.MOST) for n in range(parts.Length)) if parts else ""
        except Exception:
            return ""

    def __call__(self, hwnds, ask: dict):
        if ask.get("what") == "selected":
            return self._selected(self.pattern) if self.pattern else None
        if ask.get("what") == "scroll":      # bring its start or its end into view, and tell where that is now
            one = self.range.Clone()
            end = 0 if ask["top"] else 1
            one.MoveEndpointByRange(1 - end, one, end)      # only this end of it: all of it does not fit
            one.MoveEndpointByUnit(1 - end, 0, 1 if ask["top"] else -1)
            if not self._lines(one):
                one.ScrollIntoView(ask["top"])
                time.sleep(0.1)
            if not self._lines(one):         # Chrome does not always do it for a single letter, but it does for the paragraph
                try:
                    one.GetEnclosingElement().GetCurrentPattern(10017).QueryInterface(self.U.IUIAutomationScrollItemPattern).ScrollIntoView()
                except Exception:
                    pass
            last = None
            for _ in range(20):              # until the page stands still
                time.sleep(0.08)
                now = self._edge(self.range, end)
                if now and now == last:
                    break
                last = now
            return last
        if ask.get("what") == "where":
            return dict(start=self._edge(self.range, 0), end=self._edge(self.range, 1))
        self.pattern = None
        if ask.get("key"):
            p, area = self._of(hwnds, ask["key"])
            places = [(p, area)] if p else []
        else:
            places = [(p, p.DocumentRange) for p in self._patterns(hwnds)]
        if not places:
            return None
        found = []
        for p, area in places:
            text = area.GetText(self.MOST) or ""
            if ask.get("first"):
                there = spans(text, ask["first"], ask.get("last", ""), ask.get("unit", ""))
            else:
                body = text.strip("\r\n\t \ufffc\u200b")
                there = [(text.index(body), text.index(body) + len(body))] if body else []
            for i, j in there[:30]:
                cut = self._cut(area, text, i, j)
                if not cut:
                    continue
                lines = self._lines(cut)
                if ask.get("unit") == "word" and len(lines) > 1 and lines[0][2] + 4 < lines[1][0]:
                    # Page texts join what only stands side by side: an ID and the button behind it. Its own piece of text knows better.
                    own = cut.Clone()
                    own.MoveEndpointByRange(1, own, 0)
                    own.MoveEndpointByUnit(1, 0, 1)
                    if piece := self._text_pattern(own.GetEnclosingElement()):
                        inner = piece.DocumentRange.GetText(self.MOST) or ""
                        a = inner.lower().find(ask["first"].strip().lower())
                        if a >= 0:
                            a, b = _whole(inner, a, a + len(ask["first"].strip()), "word")
                            text, i, j = inner, a, b
                            cut = self._cut(piece.DocumentRange, text, i, j) or cut
                            lines = self._lines(cut)
                if any(abs(x[0] - y[0]) < 3 and abs(x[1] - y[1]) < 3 for x in lines[:1] for *_, ls in found for y in ls[:1]):
                    continue                 # the same words, told by the part of the page around them
                found.append((p, cut, text[i:j], lines))
            if any(f[3] for f in found) and not ask.get("near"):
                break
        if not found:
            return dict(text="", lines=[], count=0)
        near = ask.get("near")
        far = lambda f: min(((x[0] + x[2] - near[0] - near[2]) ** 2 + (x[1] + x[3] - near[1] - near[3]) ** 2 for x in f[3]), default=1e12) if near else 0
        best = min(found, key=lambda f: (not f[3], far(f)))
        self.pattern, self.range = best[0], best[1]
        return dict(text=best[2], lines=best[3], count=sum(bool(f[3]) for f in found) or len(found), selected=self._selected(best[0]),
                    start=self._edge(best[1], 0), end=self._edge(best[1], 1))
