"""The second look thinks beside the steps: they never wait for it, and its notes are only for the request they are about."""
import threading
import time

from test_goal import FakeModel, make  # noqa: F401 - make is a fixture
from zerodive.models import ModelError
from zerodive.second import Second

LONG = "Open the shop page, find the blue lamp that costs less than twenty euros, put two of them into the basket and tell me what the total is"


class Slow(FakeModel):
    """Answers when it is told to."""

    def __init__(self, *replies):
        super().__init__(*replies)
        self.go, self.closed = threading.Event(), 0
        self.systems = []

    def stream(self, system, text, image="", **kw):
        self.systems.append(system)
        while not self.go.wait(0.005):
            self.tick()
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        yield reply

    def close(self):
        self.closed += 1


def until(what):
    for _ in range(400):
        if what():
            return True
        time.sleep(0.005)
    return False


def test_notes_come_later_and_only_for_their_request():
    model = Slow("- the lamp is still open\n")
    s = Second(model)
    assert s.look("a", "text", "", 0) and not s.look("a", "text", "", 20) and s.tell("a", 1) == ""
    model.go.set()
    assert until(lambda: not s.busy)
    assert "the lamp is still open" in s.tell("a", 3) and "3 steps ago" in s.tell("a", 3)
    assert s.tell("b", 3) == ""


def test_it_looks_again_after_some_steps_or_when_something_is_wrong():
    model = Slow("one", "two", "three")
    model.go.set()
    s = Second(model)
    assert s.look("a", "", "", 0) and until(lambda: not s.busy)
    assert not s.look("a", "", "", 1) and s.look("a", "", "", 1, urgent=True) and until(lambda: not s.busy)
    assert not s.look("a", "", "", 2) and s.look("a", "", "", 1 + Second.EVERY) and until(lambda: not s.busy)


def test_a_failure_changes_nothing():
    said = []
    model = Slow(ModelError("busy"))
    model.go.set()
    s = Second(model, lambda **e: said.append(e))
    s.look("a", "", "", 0)
    assert until(lambda: not s.busy) and s.tell("a", 1) == "" and said[0]["second"] == "failed"


def test_the_end_of_the_task_ends_it():
    model = Slow("late")
    s = Second(model)
    s.look("a", "", "", 0)
    s.close()
    assert until(lambda: model.closed == 1) and s.tell("a", 1) == ""


def test_the_steps_do_not_wait_and_get_the_notes(make):  # noqa: F811
    a = make('click "Button 1"\nlook\n', 'click "Button 2"\nlook\n', 'done "It is 30 euros."\n')
    beside = Slow("- two lamps, not one\n")
    a.model.twin = lambda: beside
    second = a.model.stream

    def stream(*args, **kw):
        if len(a.model.asked) == 1:            # the first step is done, and only now the notes come
            assert "two lamps, not one" not in args[1]
            beside.go.set()
            assert until(lambda: a._second.notes)
        yield from second(*args, **kw)
    a.model.stream = stream
    out = a.run(LONG)
    assert out.answer == "It is 30 euros." and until(lambda: beside.closed)
    assert "two lamps, not one" not in a.model.asked[1][0] and "two lamps, not one" in a.model.asked[2][0]
    assert a._second is None


def test_a_short_request_gets_none(make):  # noqa: F811
    a = make('done "ok"\n')
    a.model.twin = lambda: (_ for _ in ()).throw(AssertionError("no second look is needed"))
    assert a.run("press the button").answer == "ok"
