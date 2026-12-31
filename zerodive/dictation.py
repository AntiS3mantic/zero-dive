"""Typing what the user says while they say it: "keep typing as I speak ..." until "stop typing".

No model is asked. The words of the live transcription go to the text cursor at once, all but the last one, which may be half a word
until the next answer has it too. When the exact words of a sentence are there, or the live ones change, the text from the first
difference on is taken back and typed again.
"""
from __future__ import annotations

import re
import threading
import time

from .hands import Hands, Interrupted
from .result import Miss
from .runner import NOT_TEXT
from .system import SYSTEM, desktop
from .voice import means_stop, plain

_LEAD = (r"\W*(?:(?:so|ok|okay|alright|now|please|hey|zero ?dive|and|then|just|yes|yeah|no|i mean|(?:can|could|will|would) you|you (?:can|should)|"
         r"i (?:want|wanted|would like|need)(?: you)? to|i(?:'d| would) like(?: you)? to|let'?s)\b\W*)*")
_GO = r"(?:start|keep|continue|begin|go on|keep on)"
_TYPE = r"(?:typ(?:e|ing)|writ(?:e|ing)(?: down)?|dictat(?:e|ing))"
_SPEAK = r"(?:speak(?:ing)?|talk(?:ing)?|say(?:ing)?|dictat(?:e|ing))"
_BEGINS = re.compile(rf"{_LEAD}(?:{_GO}(?: to)? )?{_TYPE}(?: down)?(?: (?:it|this|along|everything|exactly|live))*"
                     rf"(?: (?:as|while|what|whatever|everything|the words)(?: that)?) i(?:'m| am)?(?: (?:keep|will|go on|continue)(?: on)?(?: to)?)? {_SPEAK}\b"
                     r"(?! (?:in|into|on|to|at|about|with|and)\b)"                          # "type what I say into the chat" is for the model
                     rf"|{_LEAD}(?:start|begin|take)(?: a)? dictation\b", re.I)
_BARE = re.compile(rf"{_LEAD}{_GO}(?: to)? {_TYPE}(?: (?:now|again|please|ok|okay))*\W*", re.I)      # "keep typing", and nothing else
_MIGHT = re.compile(rf"{_LEAD}(?:{_GO}(?: to)?(?: {_TYPE}\b.*)?|{_TYPE}(?: down)?(?: (?:it|this|along|everything|exactly))*(?: (?:as|while|what|whatever)(?: i\b.*)?)?)\W*", re.I)
_FILLER = re.compile(r"(?:\W*\b(?:ok|okay|right|alright|please|from now on)\b(?=\W|$))*[\s,.;:?!\u2026-]*", re.I)
_END_WORDS = (r"(?:(?:ok|okay|now|and now|please|alright|zero ?dive|you can)\b\W*)*(?:stop|end|finish|quit)(?: the| this)? (?:typing|dictation|dictating|writing)"
              r"(?: (?:now|please|it|this|that|for now|zero ?dive))*\W*$")
_ENDS = re.compile(rf"(?:^|(?<=[.!?,;:\u2026])\s*){_END_WORDS}", re.I)
_MAY_END = re.compile(r"(?:^|\s)(?:(?:ok|okay|now|please)\W+)*(?:stop|end|finish|quit)(?:\W+(?:the |this )?\w*)?\W*$", re.I)


def begins(text: str, whole: bool = False) -> str | None:
    """What is to be typed already, when this asks for typing along. None when it does not. `whole`: there is no more to come."""
    if m := _BEGINS.match(text):
        rest = text[m.end():]
        return rest[_FILLER.match(rest).end():]
    return "" if whole and _BARE.fullmatch(text) else None


def might_begin(text: str) -> bool:
    """The words so far can still become such a request, so nothing else may be done with them yet."""
    return bool(_MIGHT.fullmatch(text))


def common(a, b) -> int:
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n


class Said:
    """One sentence of the dictation."""

    def __init__(self, sentence, first: bool):
        self.sentence, self.first = sentence, first      # `first`: it began with the request itself
        self.words: list[str] = []       # to be typed
        self.heard: list[str] = []       # the last answer
        self.done = False
        self.skip = 0                    # so many of its words stay as they are: the user has moved the cursor since


class Dictation:
    WAIT = 6.0                           # for the exact words of the last sentence

    def __init__(self, sentence=None, on=lambda: True):
        self.on = on                     # is the microphone on?
        self.said: list[Said] = []
        self.ended = 0.0                 # when the user said that it is enough
        self.typed = ""                  # what is in the field since the cursor was last moved
        self.lead = ""                   # a space, when there is text before the cursor
        self.count = 0
        self._change = threading.Condition()
        if sentence is not None:
            self.expect(sentence, True)

    # --- from the ear ----------------------------------------------------------------------
    def expect(self, sentence, first: bool = False) -> Said:
        with self._change:
            found = next((s for s in self.said if s.sentence is sentence), None)
            if not found:
                found = Said(sentence, first)
                self.said.append(found)
            return found

    def hear(self, text: str, sentence, sure: bool = False, done: bool = False) -> None:
        """The words of this sentence so far. `sure`: the speaker paused. `done`: these are the exact words."""
        one = self.expect(sentence)
        with self._change:
            if one.done or self.ended and not done:
                return
            one.done = done
            if one.first:
                rest = begins(text, done)
                if rest is None:         # written down differently at last: what was typed stays
                    return self._change.notify_all()
                text = rest[:1].upper() + rest[1:]            # "okay, so I will": the text begins here
            words = text.split()
            if sure or done:
                end = _ENDS.search(text)
                if end or means_stop(text):
                    self.ended = self.ended or time.perf_counter()
                    words = text[:end.start()].split() if end else []
                elif not words and not one.first:
                    words = one.words    # the exact words are missing, so the live ones have to do
                one.heard, one.words = words, words
            else:
                again = [plain(w) for w in words] == [plain(w) for w in one.heard]
                one.heard = words
                held = " ".join(words if again else words[:-1])
                agreed = held[:m.start()].split() if (m := _MAY_END.search(held)) else held.split()
                if agreed and not (len(agreed) <= len(one.words) and [plain(w) for w in one.words[:len(agreed)]] == [plain(w) for w in agreed]):
                    one.words = agreed
            self._change.notify_all()

    # --- on the agent's thread ---------------------------------------------------------------
    def _target(self) -> str:
        words = [w for s in self.said for w in s.words[s.skip:]]
        return self.lead + " ".join(words) if words else ""

    def run(self, agent) -> str:
        """Type until the user ends it. Returns what is wrong, or nothing. Raises Stopped at Esc or the stop button."""
        hands: Hands = agent.hands
        window = 0
        hands.arm()
        agent.runner.watch.typing_in = 0         # the user may go on in another window
        try:
            while self.on():
                hands.check()
                with self._change:
                    target = self._target()
                    left = self.ended and any(not s.done for s in self.said) and time.perf_counter() - self.ended < self.WAIT
                    if target == self.typed and not hands.meddled:
                        if self.ended and not left:
                            break
                        self._change.wait(0.05)
                        continue
                try:
                    if hands.meddled or desktop.foreground() != window:
                        hands.give_way()         # until the user has let go
                        if desktop.pid_of(desktop.foreground()) in desktop.OWN_PIDS:
                            hands.sleep(0.05)
                            continue
                        hands.meddled, window = False, desktop.foreground()
                        self._settle()
                        if problem := self._look(agent, window):
                            return problem
                        continue
                    self._write(hands, target, agent)
                except Interrupted:
                    continue
            return ""
        finally:
            hands.disarm()

    def _settle(self) -> None:
        """The cursor may be somewhere else now. What was typed stays, and only new words follow."""
        with self._change:
            left = len(self.typed.split())
            for s in self.said:
                n = min(left, len(s.words) - s.skip)
                s.skip, left = s.skip + n, left - n
            self.typed = self.lead = ""

    def _look(self, agent, window: int) -> str:
        """Can the cursor take text here?"""
        if window and desktop.blocks_input(window):
            return f'"{desktop.title(window)[:60]}" runs as administrator, and {SYSTEM} does not let me type there'
        scene = agent.runner.eyes.scene()
        field = scene.focused
        if field and field.role in NOT_TEXT:
            return "the cursor is not in a text field. Click where the text should go and say it again"
        if field and (reason := agent.runner.instructions.blocked_label(field.name)):
            raise Miss(reason)
        value = (field.value or "") if field and field.role in ("edit", "document", "combobox") else ""
        value = value.removesuffix("\r")          # a rich text box ends with one that nobody typed
        self.lead = " " if value and not value[-1].isspace() and not re.match(r"[a-z][a-z-]*:", value) else ""
        return ""

    def _write(self, hands: Hands, target: str, agent) -> None:
        same = common(self.typed, target)
        back = len(self.typed) - same
        app = desktop.describe(desktop.foreground())
        slow = bool(app) and app.exe.lower() in agent.runner.slow_apps
        while len(self.typed) > same:
            some = min(16, len(self.typed) - same)
            hands.erase(some)
            self.typed = self.typed[:-some]
        if back:
            hands.sleep(0.03 + 0.002 * back)     # the field must have done that before the text arrives
        for piece in re.findall(r"\s*\S+\s*?|\s+", target[same:]):
            if hands.meddled:
                raise Interrupted()
            if not hands.insert(piece):
                hands.type(piece, slow=slow)
            self.typed += piece
            self.count += 1
