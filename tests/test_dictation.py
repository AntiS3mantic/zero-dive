""""Keep typing as I speak": the words go to the text cursor while they are said, until "stop typing"."""
import threading
import time
from types import SimpleNamespace

import pytest

from test_early import bar  # noqa: F401 - bar is a fixture
from test_goal import make  # noqa: F401 - make is a fixture
from zerodive import dictation as d
from zerodive.dictation import Dictation, begins, might_begin
from zerodive.hands import Interrupted, Stopped
from zerodive.voice import Sentence


@pytest.mark.parametrize("said, rest", [
    ("Keep typing as I keep talking, okay? So I will be there", "So I will be there"), ("So continue typing as I speak. And the test", "And the test"),
    ("So I wanted to start typing as I speak. Okay, I will", "I will"), ("Type what I say", ""), ("please write down everything I say", ""),
    ("Start dictation, hello", "hello"), ("Can you type while I talk", ""), ("I mean, keep typing whatever I say from now on. Hi", "Hi"),
    ("Type what I say into the chat", None), ("Type hello world", None), ("Type what I said yesterday", None), ("Keep typing", None), ("Open Notepad", None)])
def test_what_asks_for_typing_along(said, rest):
    assert begins(said) == rest


def test_nothing_else_begins_while_it_may_still_become_that():
    assert might_begin("Keep typing as I keep.") and might_begin("So I want to start") and begins("Keep typing.", True) == ""
    assert not might_begin("Open Brave and") and not might_begin("Type hello world")


class Field:
    """Hands that write into a field."""

    def __init__(self, text=""):
        self.text, self.meddled, self.log, self.stop = text, False, [], False

    arm = disarm = give_way = lambda self: None
    sleep = staticmethod(time.sleep)

    def check(self):
        if self.stop:
            raise Stopped("you pressed Esc")

    def insert(self, piece):
        if self.meddled:
            raise Interrupted()
        self.text += piece
        self.log.append(self.text)
        return True

    def erase(self, n):
        self.text = self.text[:-n]


@pytest.fixture
def typing(monkeypatch):
    """A dictation that is running: (dictation, hands, thread, what it returned)."""
    monkeypatch.setattr(d.desktop, "foreground", lambda: 5)
    monkeypatch.setattr(d.desktop, "pid_of", lambda hwnd: -1)
    monkeypatch.setattr(d.desktop, "blocks_input", lambda hwnd: False)
    monkeypatch.setattr(d.desktop, "describe", lambda hwnd: None)
    running = []

    def start(text="", role="edit", first=None):
        hands, out = Field(text), []
        eyes = SimpleNamespace(scene=lambda: SimpleNamespace(focused=SimpleNamespace(role=role, name="f", value=hands.text)))
        agent = SimpleNamespace(hands=hands, runner=SimpleNamespace(eyes=eyes, watch=SimpleNamespace(typing_in=1), slow_apps=set(),
                                                                   instructions=SimpleNamespace(blocked_label=lambda name: "")))
        on = [True]
        now = Dictation(first, lambda: on[0])

        def work():
            try:
                out.append(now.run(agent))
            except Stopped as e:
                out.append(e)
        t = threading.Thread(target=work, daemon=True)
        t.start()
        running.append((on, t))
        return now, hands, t, out
    yield start
    for on, t in running:
        on[0] = False
        t.join(2)
        assert not t.is_alive()


def reads(hands, text):
    end = time.perf_counter() + 2
    while hands.text != text and time.perf_counter() < end:
        time.sleep(0.01)
    assert hands.text == text


def test_words_are_typed_before_the_sentence_is_over_and_put_right_afterwards(typing):
    now, hands, t, out = typing("Notes.", first="a")
    now.hear("Keep typing as I speak, okay", "a")
    now.hear("Keep typing as I speak, okay so we meat to", "a")
    reads(hands, "Notes. So we meat")                         # "to" may be the beginning of "tomorrow"
    now.hear("Keep typing as I speak, okay so we meat tomorrow", "a", sure=True)
    reads(hands, "Notes. So we meat tomorrow")
    now.hear("Until", "b")
    now.hear("Until then rest", "b")
    reads(hands, "Notes. So we meat tomorrow Until then")
    now.hear("Keep typing as I speak, okay? So we meet tomorrow.", "a", done=True)
    reads(hands, "Notes. So we meet tomorrow. Until then")
    now.hear("Until then, rest.", "b", done=True)
    now.hear("Stop typing.", "c", done=True)
    t.join(2)
    assert hands.text == "Notes. So we meet tomorrow. Until then, rest." and out == [""]


def test_the_words_that_end_it_are_not_typed(typing):
    now, hands, t, out = typing()
    for text in ("See you", "See you soon.", "See you soon. Okay, stop", "See you soon. Okay, stop typing"):
        now.hear(text, "a")
    now.hear("See you soon. Okay, stop typing.", "a", sure=True)
    now.hear("See you soon. Okay, stop typing.", "a", done=True)
    t.join(2)
    assert hands.text == "See you soon." and out == [""] and not any("stop" in x.lower() for x in hands.log)


def test_stopping_something_else_is_text(typing):
    now, hands, t, _ = typing()
    now.hear("So stop stressing.", "a", done=True)
    reads(hands, "So stop stressing.")
    assert not now.ended


def test_nothing_before_the_moved_cursor_is_changed(typing):
    now, hands, t, _ = typing()
    now.hear("We meat here", "a", sure=True)
    reads(hands, "We meat here")
    hands.text, hands.meddled = "Other", True                 # the user clicked into another field
    time.sleep(0.15)
    now.hear("We meet here today.", "a", done=True)
    reads(hands, "Other today.")


def test_a_button_gets_no_keys(typing):
    now, hands, t, out = typing(role="button")
    now.hear("Hello there", "a", done=True)
    t.join(2)
    assert not hands.text and "not in a text field" in out[0]


def test_esc_ends_it(typing):
    now, hands, t, out = typing()
    hands.stop = True
    t.join(2)
    assert str(out[0]) == "you pressed Esc"


# --- the bar -----------------------------------------------------------------------------------
@pytest.fixture
def along(bar):  # noqa: F811
    bar.doing = ""
    bar.ear = SimpleNamespace(on=True, forget=lambda: None, close=lambda: setattr(bar.ear, "on", False))
    return bar


def test_it_begins_while_the_user_speaks_and_takes_the_place_of_a_plan(along):
    sentence = Sentence([], "")
    along.busy = True                                         # getting ready for "so I want to"
    assert along._dictate("Keep typing as I speak. Hello every", False, sentence) and sentence.taken
    along.ui.get_nowait()()
    assert along.jobs.get_nowait() is along.typing_along and along.agent.hands.reason and along.typing_along.said[0].words == ["Hello"]
    assert along._dictate("Open Brave", False, other := Sentence([], ""))            # text now, and no order
    assert len(along.typing_along.said) == 2
    along._heard("", False, other)
    other.write(0, "Open Brave.")
    time.sleep(0.1)
    assert along.typing_along.said[1].done and along.jobs.empty()


def test_the_stop_button_ends_it_and_later_words_are_orders_again(along):
    along._dictate("Type what I say", True, Sentence([], ""))
    now = along.typing_along
    along.stop()
    assert along.typing_along is None and not now.on() and not along.ear.on
    along.ui.get_nowait()()
    assert not any(x is now for x in along.jobs.queue) and not along._dictate("Open Brave and", False, Sentence([], ""))


def test_a_service_without_live_words_types_sentence_by_sentence(along):
    along.set_speaker = along._transcript = lambda *a: None
    along.submit("Keep typing as I speak. Hello there.", spoken=True)
    assert along.typing_along.said[0].words == ["Hello", "there."] and along.typing_along.said[0].done
