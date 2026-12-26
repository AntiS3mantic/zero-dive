"""An app opens while the user is still speaking, and the stop button ends everything but ZeroDive."""
import queue
import time
from types import SimpleNamespace

import numpy as np
import pytest

from test_goal import make  # noqa: F401 - make is a fixture
from test_quick import LOUD, QUIET, ear_with
from zerodive import agent as agent_module
from zerodive.agent import Opened, opens_first
from zerodive.app import FORGET, App, Early
from zerodive.runner import Apps, Result
from zerodive.voice import Sentence


@pytest.mark.parametrize("said, paused, app", [
    ("Open brave and set", False, "brave"), ("Open calculator, then edit.", False, "calculator"), ("Okay, can you open Notepad and wri", False, "Notepad"),
    ("Open Brave. Search for", False, "Brave"), ("Open Brave", False, ""), ("Open note", False, ""), ("Open Brave.", True, "Brave"),
    ("Please open Spotify", True, "Spotify"), ("Don't open Brave and", True, ""), ("How do I open Brave and", True, ""), ("Close Brave and", True, ""),
    ("Open it and", True, ""), ("Search for mango and open Brave", True, ""), ("", True, "")])
def test_only_a_request_that_begins_with_opening_something(said, paused, app):
    assert opens_first(said, paused) == app


def test_an_app_by_its_exact_name(monkeypatch):
    monkeypatch.setattr(Apps, "_load", lambda self: self._ready.set())
    apps = Apps()
    apps._apps = {"Chrome Remote Desktop": "a", "Google Chrome": "b", "Brave": "c", "Microsoft Store": "d"}
    assert [apps.exact(x) for x in ("chrome", "brave", "store", "bra", "microsoft", "")] == ["Google Chrome", "Brave", "Microsoft Store", "", "", ""]
    assert apps.find("Chrome") == ("Google Chrome", "b") and apps.find("remote desktop") == ("Chrome Remote Desktop", "a")


# --- the ear ---------------------------------------------------------------------------------
def whole(text):
    return type("Whole", (), {"model": "whole", "problem": "", "warm": lambda self: None, "__call__": lambda self, sound, names=(), wanted=None: text})()


def test_the_words_so_far_come_while_the_user_speaks(monkeypatch):
    ear, got, _, _ = ear_with(whole("Open Brave and search for mango."), monkeypatch)
    seen = []
    ear.quick = lambda sound, names, wanted: "Open Brave and"
    ear.peeked = lambda text, paused: seen.append((text, paused, len(got))) or True
    ear.feed(np.concatenate([LOUD(1.5), QUIET(1.0)]))
    assert seen == [("Open Brave and", False, 0)]            # before the sentence was over, and only once
    assert got[0].take(1) == "Open Brave and search for mango."


def test_a_short_pause_is_told(monkeypatch):
    ear, got, _, _ = ear_with(whole("Open Brave."), monkeypatch)
    seen = []
    ear.quick = lambda sound, names, wanted: "Open Brave"
    ear.peeked = lambda text, paused: seen.append((paused, len(got))) and False
    ear.feed(np.concatenate([LOUD(0.5), QUIET(0.4)]))
    assert (True, 0) in seen


def test_its_own_voice_opens_nothing(monkeypatch):
    ear, got, _, _ = ear_with(whole("Open Brave and"), monkeypatch)
    ear.quick = lambda sound, names, wanted: "Open Brave and"
    ear.peeked = lambda text, paused: pytest.fail("it obeyed itself")
    ear.zerodive_says("Open Brave and look")
    ear.feed(np.concatenate([LOUD(0.8), QUIET(1.0)]))
    assert ear._peeking is None


# --- the agent -------------------------------------------------------------------------------
@pytest.fixture
def opener(make, monkeypatch):  # noqa: F811
    def build(*replies, open_already=False):
        a, ran = make(*replies), []
        monkeypatch.setattr(agent_module.desktop, "shown", lambda hwnd: True)
        monkeypatch.setattr(agent_module.desktop, "activate", lambda hwnd, timeout=1.0: True)
        a.runner.apps._apps = {"Brave": "x"}
        a.runner.window = lambda name: SimpleNamespace(hwnd=7, title="New Tab - Brave", exe="brave.exe") if open_already or ran else None
        a.runner.run = lambda action: ran.append(action.raw) or Result("ok", '"New Tab - Brave" is in front')
        return a, ran
    return build


def test_the_whole_request_does_not_open_it_again(opener):
    a, ran = opener()
    a.open_early("Brave")
    out = a.run("Open Brave.", spoken=True)
    assert ran == ['open "Brave"'] and (out.status, out.calls) == ("done", 0) and a._opened is None
    a._opened = Opened("Brave", 'open "Brave"', "", 7, time.perf_counter() - 60)
    a._last = "", 0.0
    a.run("Open Brave.")                                      # much later it opens as always
    assert ran[-1] == 'open "Brave"' and len(ran) == 2


def test_the_model_is_told_what_is_open_already(opener):
    a, ran = opener('done "ok"\n')
    a.open_early("Brave")
    a.run("Open Brave and search for mango.", spoken=True)
    assert ran == ['open "Brave"'] and "do not open it again" in a.model.asked[0][0]


def test_a_window_that_is_open_comes_to_the_front(opener):
    a, ran = opener(open_already=True)
    a.open_early("Brave")
    assert ran == ['focus "Brave"']


# --- the bar ---------------------------------------------------------------------------------
@pytest.fixture
def bar(make):  # noqa: F811
    a = App.__new__(App)
    a.ui, a.jobs, a.answers, a.waiting, a.busy, a.mouth, a.ear, a.said = queue.Queue(), queue.Queue(), queue.Queue(), "", False, None, None, []
    a.closing, a.typing, a.draft, a.panel = False, 0.0, False, SimpleNamespace(shown=False)
    a._partial, a._add, a._subtitled, a._show_status = lambda t: None, lambda *x: None, lambda *x: False, lambda: None
    a.agent = make()
    a.agent.runner.apps._apps = {"Brave": "x"}
    a.agent.hands.stop = lambda reason: setattr(a.agent.hands, "reason", reason)
    return a


def test_the_bar_opens_a_known_app_only_when_it_is_idle(bar):
    assert not bar._peeked("Open Bravo and", False) and bar._peeked("Open Brave and", False)
    bar.ui.get_nowait()()
    assert bar.jobs.get_nowait().title == "Brave"
    bar.busy = True
    assert not bar._peeked("Open Brave and", False)
    bar._open_early("Brave")                                  # a task began in between
    assert bar.jobs.empty()


def test_stop_ends_the_task_and_not_zerodive(bar):
    bar.busy = True
    bar.jobs.put(("next", "", None, True))
    bar.stop()
    assert bar.agent.hands.reason == "you pressed stop" and bar.jobs.empty() and not bar.closing


def test_stop_also_ends_a_question(bar):
    bar.busy, bar.waiting = True, "confirm"
    bar.stop()
    assert bar.answers.get_nowait() is None and bar.agent.hands.reason and not bar.waiting


def test_stop_drops_what_was_said_but_not_yet_written_down(bar):
    said = []
    bar.submit = lambda text, **_: said.append(text)
    sentence = Sentence(np.zeros(10), "")
    bar._heard("", False, sentence)
    bar.stop()
    sentence.write(0, "Delete everything.")
    bar.ui.get(timeout=2)()
    assert said == [""]


def test_stop_while_it_does_nothing_takes_the_drawings_away(bar):
    bar.jobs.put(FORGET)
    bar.jobs.put(Early("Brave", 0.0))
    bar.stop()
    assert [bar.jobs.get_nowait() for _ in range(2)] == [FORGET, None] and bar.jobs.empty() and not bar.agent.hands.reason


def test_stop_on_a_draft_leaves_the_bar_idle(bar):
    bar.busy = True                                           # set while it got ready for these words
    bar.jobs.put(("now draw", "", Sentence(np.zeros(10), "now draw")))
    bar.stop()
    assert not bar.busy and bar.jobs.get_nowait() is None
