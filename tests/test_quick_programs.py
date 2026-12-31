"""Short programs on normal screens, with a pretend clock, screen and hands. No desktop input and no model."""
from types import SimpleNamespace

import pytest

from test_goal import control as plain, make  # noqa: F401 - make is a fixture
from test_select import page  # noqa: F401 - a fixture
from zerodive import runner as runner_module
from zerodive.eyes import Scene
from zerodive.result import Result
from zerodive.runner import Denied
from zerodive.script import BadLine, parse, whole


def control(*args, **more):
    c = plain(*args)
    for name, value in more.items():
        setattr(c, name, value)
    return c


def rows(price="50", *more, pay=True):
    return [control(1, "text", "Price:", (0, 0, 50, 20)), control(2, "text", price, (60, 0, 100, 20)), control(3, "edit", "Quantity", (0, 30, 100, 50)),
            control(4, "button", "Add line", (0, 60, 80, 80)), control(5, "button", "Place order", (0, 90, 80, 110), enabled=pay), *more]


def program(body, seconds=10):
    return parse(next(iter(whole([f"quick {seconds}", *body.strip("\n").splitlines(), "end"]))))


@pytest.fixture
def world(page, monkeypatch):
    r, _, _ = page("")
    window = r.eyes.scene().window
    w = SimpleNamespace(r=r, time=0.0, did=[], frame=lambda: rows(), after=lambda a: None, window=window, result=Result("weak", "input only"))
    clock = SimpleNamespace(perf_counter=lambda: w.time)

    def sleep(s):
        w.time += max(s, 0.01)
    r.eyes.scene = lambda *a, **k: Scene(w.window, w.frame())
    r.seen = r.eyes.scene()
    r.hands.sleep = sleep
    r.hands.check = lambda: None
    r.hands.meddled = False
    r.hands.sent = 0
    r.watch.check = lambda *a, **k: ""
    monkeypatch.setattr(runner_module, "time", clock)

    def step(a):
        if a.verb == "quick":
            return r.do_quick(a)
        if r._plan:                              # what a real click does right before the input
            target = r._plan.place()[0] if a.target else None
            if w.between:
                w.between()
            r._plan.check_input(target) if target else r._plan.approve()
        r.hands.sent += 1
        w.did.append((a.verb, r.seen.by_id(a.target.id).name if a.target else a.text, a.text))
        w.after(a)
        return w.result
    w.between = None
    monkeypatch.setattr(r, "run", step)
    w.go = lambda body, seconds=10: r.run(program(body, seconds))
    return w


# --- reading the program ---------------------------------------------------------------------
def test_a_program_is_one_action_up_to_its_end():
    lines = list(whole(["# buy it", "quick 40s:", "```python", "x = 1", "if x:", '    click("Go")', "```", "end", 'done "ok"']))
    a = parse(lines[1])
    assert len(lines) == 3 and a.verb == "quick" and a.amount == 40 and a.text == 'x = 1\nif x:\n    click("Go")' and "\n" not in a.raw


@pytest.mark.parametrize("line", ["quick 0\nx = 1", "quick 121\nx = 1", "quick 5\n", "quick 5", "quick"])
def test_a_program_needs_a_time_and_lines(line):
    with pytest.raises(BadLine):
        parse(line)


def test_one_that_was_cut_off_is_not_run():
    cut, = whole(["quick 10", 'click("Add line")', 'x = 1'])
    with pytest.raises(BadLine, match="end alone"):
        parse(cut)


@pytest.mark.parametrize("body", ["import os", "().__class__", "open('x')", 'click("Add line")\nno_such()', "ui.__self__.r", "find('Price:')._c", "try:\n    click('Add line')\nexcept Exception:\n    pass"])
def test_what_is_not_allowed_stops_it_before_any_input(world, body):
    result = world.go('click("Add line")\n' + body)
    assert result.status == "fail" and "not started" in result.note and not world.did


def test_endless_sums_end(world, monkeypatch):
    def passes():
        world.time += 0.01
        return world.time
    monkeypatch.setattr(runner_module, "time", SimpleNamespace(perf_counter=passes))
    result = world.go("while True:\n    pass")
    assert result.status == "fail" and "TooSlow" in result.note and world.time < 3


def test_its_time_is_its_time(world):
    result = world.go("while True:\n    sleep(1)", 5)
    assert result.status == "weak" and "time was up" in result.note and 4.5 < world.time < 5.5


# --- waiting and choosing the moment ------------------------------------------------------------
def test_it_acts_at_the_moment_and_checks_again(world):
    world.frame = lambda: rows("38" if world.time > 3 else "50")
    result = world.go('def cheap():\n    return number("Price:") <= 40\nif until(cheap, 8):\n    final("Place order", cheap)\nnote(number("Price:"))')
    assert result.status == "ok" and world.did == [("click", "Place order", "")] and 3 < world.time < 3.5 and "38" in result.tell


def test_what_changes_before_the_click_holds_it(world):
    price = ["38"]
    world.frame = lambda: rows(price[0])
    world.between = lambda: price.__setitem__(0, "44")
    result = world.go('final("Place order", lambda: number("Price:") <= 40)')
    assert result.status == "fail" and "no longer true" in result.note and not world.did


def test_a_button_that_went_grey_is_not_pressed(world):
    on = [True]
    world.frame = lambda: rows("38", pay=on[0])
    world.between = lambda: on.__setitem__(0, False)
    assert world.go('final("Place order", lambda: True)').status == "fail" and not world.did


def test_a_final_button_needs_final_and_works_once(world):
    assert "Use final(" in world.go('click("Place order")').note
    assert "needs a check" in world.go('final("Place order")').note and not world.did
    result = world.go('final("Place order", lambda: True)\nfinal("Place order", lambda: True)')
    assert "pressed by this program already" in result.note and len(world.did) == 1


@pytest.mark.parametrize("name, needs", [("Cancel", False), ("Cancel order 4", True), ("Cancel changes", False), ("Yes, cancel it", True), ("Next", False), ("Send", True), ("Delete", True), ("Confirm booking", True)])
def test_which_buttons_cannot_be_taken_back(world, name, needs):
    assert world.r.weighty(name) == needs


def test_enter_that_sends_needs_a_check(world):
    field = control(3, "edit", "Message", (0, 30, 100, 50), value="hello", focused=True)
    world.frame = lambda: [field]
    assert "can send this" in world.go('press("enter")').note and not world.did
    assert world.go('press("enter", lambda: text("Message") == "hello")').status == "ok" and world.did == [("press", "enter", "enter")]


def test_no_still_means_no(world):
    def deny(a):
        raise Denied("You said no.")
    world.after = deny
    with pytest.raises(Denied):
        world.go('final("Place order", lambda: True)\nclick("Add line")')
    assert len(world.did) == 1 and world.r._plan is None


def test_what_the_agent_objects_to_is_not_done(world):
    world.r.vet = lambda step, scene: "the user said not to"
    assert "the user said not to" in world.go('click("Add line")').note and not world.did


@pytest.mark.parametrize("what", ["window", "user", "task"])
def test_it_ends_when_something_else_happens(world, what):
    def happens():
        if world.time > 1:
            if what == "window":
                world.window = SimpleNamespace(**{**{f: getattr(world.window, f) for f in world.window.__dataclass_fields__}, "hwnd": 99})
            elif what == "user":
                world.r.hands.meddled = True
            else:
                world.r.task = "something else"
        return rows()
    world.frame = happens
    result = world.go('until(lambda: says("Ready"), 5)\nclick("Add line")')
    assert result.status == "fail" and not world.did and world.time < 2 and result.taken == (what == "user")


def test_a_step_that_fails_ends_it(world):
    world.result = Result("fail", "it did not work")
    result = world.go('click("Add line")\nclick("Add line")')
    assert result.status == "fail" and "it did not work" in result.note and len(world.did) == 1


def test_a_label_gives_what_stands_beside_it(world):
    world.frame = lambda: [control(1, "text", "Status:", (0, 0, 50, 20)), control(2, "text", "Sent", (60, 0, 100, 20)), control(3, "text", "Other", (60, 40, 100, 60))]
    assert "says Sent" in world.go('note("says", text("Status:"))').tell


# --- finding -----------------------------------------------------------------------------------
def two():
    return [control(1, "header", "Room A", (0, 0, 100, 20)), control(2, "button", "Open", (0, 30, 60, 50)), control(3, "header", "Room B", (0, 100, 100, 120)), control(4, "button", "Open", (0, 130, 60, 150))]


def test_one_of_several_needs_its_row(world):
    world.frame = two
    result = world.go('click("Open")')
    assert result.status == "fail" and "2 controls match" in result.note and "Room A" in result.note and not world.did
    seen = []
    world.after = lambda a: seen.append(a.target.id)
    assert world.go('click("Open", by="Room B")').status == "ok" and seen == [4]


def test_news_has_what_came_while_the_model_was_writing(world):
    r = world.r
    r.changes.observe(r.seen, 0.0)
    r.seen_sequence = r.changes.sequence
    r.changes.observe(Scene(world.window, rows("50", control(9, "text", "The library is open", (0, 200, 100, 220)))), 0.5)
    result = world.go("for n in news():\n    note(n.name)\nnote(len(news()))")
    assert "The library is open" in result.tell and result.tell.count("The library is open") == 1


# --- in a task ----------------------------------------------------------------------------------
def task(make, monkeypatch, *replies, **kw):
    agent, did = make(*replies, **kw), []
    monkeypatch.setattr(agent.runner, "run", lambda a: did.append(a.verb) or Result("ok", "it worked", tell="Your program took 1.0 s"))
    return agent, did


def test_a_program_in_a_reply(make, monkeypatch):
    agent, did = task(make, monkeypatch, 'quick 10\nclick("Button 1")\nend\n', *['done "Did it."\n'] * 3)
    out = agent.run("press button 1")
    assert did == ["quick"] and out.status == "done" and "Your program took" in agent.model.asked[1][0]


def test_done_is_held_once_when_the_request_goes_on(make, monkeypatch):
    agent, _ = task(make, monkeypatch, "click #1\n", *['done "Did it."\n'] * 4)
    out = agent.run("press button 1 every time the light goes out")
    held = [text for text, *_ in agent.model.asked if "every part of the request" in text]
    assert out.status == "done" and len(held) == 1 and "every time" in held[0]
    agent, _ = task(make, monkeypatch, "click #1\n", *['done "Did it."\n'] * 4)
    agent.run("press button 1")
    assert not any("every part of the request" in text for text, *_ in agent.model.asked)


def test_it_is_told_what_was_open_already(make):
    agent = make(*['done "ok"\n'] * 4, controls=[control(1, "text", "Counter 3 is open"), control(2, "text", "Weather")])
    agent.run("press the bell as soon as counter 4 opens")
    said = agent.model.asked[0][0]
    assert 'not the event itself: "Counter 3 is open"' in said and '"Weather"' not in said.split("not the event itself:")[1].split("\n")[0]


@pytest.mark.parametrize("line, clocks, tells, want", [("wait", False, True, 50), ("wait", True, True, 10), ("wait", False, False, 1), ("wait 30", True, True, 30), ("wait 200s", False, True, 50)])
def test_how_long_a_wait_is(make, line, clocks, tells, want):
    agent = make()
    agent.task = "press it as soon as the library opens"
    assert agent._waits_for
    agent.runner.deadline = None
    assert agent._watch_for(parse(line), [1] * clocks, tells) == want


def test_words_that_came_and_went_are_told(make):
    agent = make()
    r, window = agent.runner, SimpleNamespace(hwnd=1, title="x")
    first = Scene(window, [control(1, "text", "Queue"), control(2, "text", "12 waiting")])
    r.changes.observe(first, 0.0)
    since = r.changes.sequence
    r.changes.observe(Scene(window, [*first.controls, control(3, "text", "Gate open")]), 1.0)
    r.changes.observe(Scene(window, [control(1, "text", "Queue"), control(2, "text", "11 waiting")]), 2.0)
    said = agent._came_by(first, since)
    assert "Gate open" in said and '"11 waiting"' not in said
    assert not agent._came_by(first, r.changes.sequence)
