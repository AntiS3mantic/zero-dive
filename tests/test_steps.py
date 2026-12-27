"""Every step of a request begins as soon as it has been said, while the user goes on speaking."""
import queue
import threading
import time

import numpy as np
import pytest

from test_early import bar  # noqa: F401 - a fixture
from test_goal import make  # noqa: F401 - a fixture
from test_quick import ear_with
from zerodive.agent import TOO_EARLY, first_steps
from zerodive.app import Sofar
from zerodive.runner import Denied, Result
from zerodive.voice import Sentence


@pytest.mark.parametrize("said, paused, steps", [
    ("Can you open Brave and I want you to", False, ""), ("Can you open Brave and I want you to search", False, "open Brave"),
    ("Can you open Brave and I want you to search Wikipedia over there? And also look up mango", False, "open Brave and I want you to search Wikipedia over there"),
    ("Can you open Brave and I want you to search Wikipedia over there?", True, "open Brave and I want you to search Wikipedia over there"),
    ("Open Brave and search for salt and pepper", False, "Open Brave"), ("Hey, listen, I want you to look up mango.", True, "look up mango"),
    ("Click the first video and scroll down.", True, "Click the first video and scroll down"), ("Search for", True, ""),
    ("Minimize the current tab and then open", False, "Minimize the current tab"), ("Minimize this and open Brave and go to the Wikipedia page", False, "Minimize this and open Brave"),
    ("Make the Brave window full screen. And then open the first link", False, "Make the Brave window full screen"), ("Can you maximize Brave and scroll", False, "maximize Brave"),
    ("Fullscreen the Brave window", True, "Fullscreen the Brave window")])
def test_which_steps_are_over(said, paused, steps):
    assert first_steps(said, paused) == (steps, True)


@pytest.mark.parametrize("said, steps", [
    ("Close Brave and open Chrome", ""), ("Open Chrome and close Brave and search for it", "Open Chrome"), ("Open Discord and send hi to Sam.", "Open Discord"),
    ("Open Notepad and type hello.", "Open Notepad"), ("Open Brave, no wait, open Chrome.", ""), ("Close all of them except the 64 tabs.", ""),
    ("Click delete and open Brave.", ""), ("What is on the screen?", ""), ("Play the game.", ""), ("I told him to open it and then he left.", ""),
    ("Open the shop and buy the first one.", "Open the shop"), ("Don't open Brave.", ""),
    ("Minimize all of them except Brave.", ""), ("Minimize everything.", ""), ("Make a new folder and open it.", ""), ("Make the text bigger.", ""), ("Minimize Brave, no, Chrome.", "")])
def test_what_cannot_be_put_right_waits_for_the_whole_request(said, steps):
    assert first_steps(said, True)[0] == steps


# --- the agent -------------------------------------------------------------------------------
def so_far(words, over=lambda: False):
    return Sofar("", time.perf_counter(), words=words, over=over)


@pytest.fixture
def agent(make):  # noqa: F811
    def build(*replies):
        a, ran = make(*replies), []
        a.runner.run = lambda action: ran.append(action.raw) or Result("ok", "fine")
        return a, ran
    return build


def test_the_whole_request_goes_on_from_the_steps_that_are_done(agent):
    a, ran = agent('click "Button 1"\n', 'done "ok"\n', 'click "Button 2"\ndone "Both."\n', 'done "Both."\n')
    a.begin(so_far("click the first button"))
    assert ran == ['click "Button 1"'] and not a.chat and "still speaking" in a.model.asked[0][0]
    out = a.run("Click the first button and send it.", spoken=True)
    assert ran == ['click "Button 1"', 'click "Button 2"'] and out.status == "done" and len(a.chat) == 1
    assert 'click "Button 1"' in a.model.asked[2][0] and "do not repeat it" in a.model.asked[2][0] and "The user is still speaking" not in a.model.asked[2][0]
    assert not a._begun and not a._finished


def test_this_window_is_not_minimized_twice(agent):
    a, ran = agent('done "Minimized it."\n')
    a.begin(so_far("minimize this"))
    assert ran == ["minimize this"]
    a.run("Minimize this tab.", exact=lambda: "Minimize this tab.")          # the same, in other words
    assert ran == ["minimize this"]


def test_nothing_is_asked_again_when_that_was_all(agent):
    a, ran = agent('click "Button 1"\n', 'done "Clicked."\n')
    a.begin(so_far("click the first button"))
    out = a.run("Can you click the first button?", exact=lambda: "Can you click the first button?")
    assert (out.status, out.answer) == ("done", "Clicked.") and len(a.model.asked) == 2 and len(ran) == 1 and len(a.chat) == 1


def test_the_next_step_is_taken_up_in_the_same_go(agent):
    a, ran = agent('click "Button 1"\n', 'click "Button 2"\n', 'done "ok"\n')
    speaking = so_far("click the first button")
    run = a.runner.run

    def then(action):
        speaking.words = "click the first button and click the second one"
        return run(action)
    a.runner.run = then
    a.begin(speaking)
    assert ran == ['click "Button 1"', 'click "Button 2"'] and "click the second one" in a.model.asked[1][0]
    assert a._finished[0] == "click the first button and click the second one"


@pytest.mark.parametrize("line", ['close "Brave"', "press ctrl+w", "press delete", 'click "Close"', 'ask "Which one?"', 'say "hello"', "undo", 'goal "win"', 'draw text "x"'])
def test_early_steps_never_do_what_must_wait(agent, line):
    a, ran = agent(line + "\n")
    a.say = a.write_out = lambda words: pytest.fail("it spoke")
    a.begin(so_far("click the first button"))
    assert not ran and not a._finished and a._early is None and a.out.answer in (TOO_EARLY, "") or not ran and a.out.status != "done"


def test_a_question_for_permission_waits(agent):
    a, _ = agent('click "Button 1"\n')
    a.runner.confirm = asked = lambda q: pytest.fail("it asked")
    a.runner.run = lambda action: a.runner.confirm("May I?") and None
    a.begin(so_far("click the first button"))
    assert a.out.answer == TOO_EARLY and a.runner.confirm is asked


def test_early_steps_make_way_while_the_model_still_thinks(agent):
    a, ran = agent()
    over = threading.Event()

    def slow(*_a, **_k):
        over.set()
        time.sleep(1.5)
        yield 'click "Button 1"\n'
    a.model.stream = slow
    began = time.perf_counter()
    a.begin(so_far("click the first button", over.is_set))
    assert not ran and time.perf_counter() - began < 1


# --- the bar ---------------------------------------------------------------------------------
def shown(bar):  # noqa: F811
    while not bar.ui.empty():
        bar.ui.get_nowait()()


def test_the_bar_takes_up_each_step_once(bar):  # noqa: F811
    s = Sentence(np.zeros(10), "")
    assert bar._progress("Can you open Brave", False, s) and bar.ui.empty()                   # not over yet, but no plan is needed
    assert bar._progress("Can you open Brave and search", False, s)
    shown(bar)
    job = bar.jobs.get_nowait()
    assert job.words == "open Brave" and not job.over()
    assert bar._progress("Can you open Brave and search Wikipedia and look up", False, s)
    shown(bar)
    assert bar.jobs.empty() and job.words == "open Brave and search Wikipedia"              # the one that runs goes on
    job.ended = True
    bar._progress("Can you open Brave and search Wikipedia and look up mango", True, s)
    shown(bar)
    assert bar.jobs.get_nowait().words == "open Brave and search Wikipedia and look up mango"


def test_the_steps_make_way_only_for_other_words(bar):  # noqa: F811
    s = Sentence(np.zeros(10), "")
    bar._progress("Open Brave and search Wikipedia", True, s)
    shown(bar)
    job = bar.jobs.get_nowait()
    bar.jobs.put(("Open Brave and search Wikipedia", "", s))
    assert not job.over()                     # not written down yet
    s.write(0, "Open Brave, and search Wikipedia.")
    assert not job.over()                     # just that
    s.text = "Open Brave and search Wikipedia for mango."
    assert job.over()
    bar.jobs.get_nowait()
    assert not job.over()
    bar.stops += 1
    assert job.over()


def test_nothing_begins_in_a_task_or_for_a_question(bar):  # noqa: F811
    s = Sentence(np.zeros(10), "")
    assert not bar._progress("What is on the screen", True, s)
    bar.busy = True
    assert not bar._progress("Open Brave and search", False, s) and bar.ui.empty()


def test_a_sentence_in_hand_gets_no_plan(monkeypatch):
    ear, _, _, _ = ear_with(type("W", (), {"model": "w", "problem": "", "warm": lambda self: None, "__call__": lambda *a, **k: ""})(), monkeypatch)
    ear.preview = lambda *a: pytest.fail("planned")
    ear.progress = lambda text, paused, sentence: True
    for _ in range(3):
        ear._tell_peek(ear._ticket, "Click the first red button and wait for it", True)
    ear.retire()
