"""Ordinary use that the strict checks must leave alone: the next message, fields that format, results in other words."""
from dataclasses import replace
import time
from types import SimpleNamespace

import numpy as np
import pytest

from test_forms import quiet  # noqa: F401
from test_goal import control, make  # noqa: F401
from test_live import visual  # noqa: F401
from test_reflex import blank, play  # noqa: F401
from zerodive import live, runner as module
from zerodive.agent import describe
from zerodive.eyes import Pane, Scene
from zerodive.result import Result
from zerodive.script import BadLine, parse
from zerodive.verification import same_entry
from zerodive.window import Window


@pytest.fixture
def form(play, quiet, monkeypatch):
    """A field and a button. `shows` is what the field makes of the typed text."""
    def build(button="Submit", name="Value", shows=lambda text: text, role="button"):
        field = replace(control(1, "edit", name), focused=True)
        r = play(blank, [field, control(2, role, button, (10, 50, 90, 70)), control(3, "text", "Item A", (10, 80, 90, 95))])
        r.hands.check = r.hands.give_way = lambda: None
        clock = SimpleNamespace(t=0.0)
        monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter=lambda: clock.t, time=lambda: clock.t))
        r.hands.sleep = lambda s: setattr(clock, "t", clock.t + s)
        r.hands.insert = lambda t: r.controls.__setitem__(0, replace(field, value=shows(t))) or True
        for guard in ("_guard", "_guard_enter"):
            monkeypatch.setattr(r, guard, lambda *a: None)
        monkeypatch.setattr(r, "_copies", lambda: 0)
        monkeypatch.setattr(r, "_is_command_line", lambda s: False)
        monkeypatch.setattr(r, "_react", lambda scene, pic, act, *a: (act(), Result("ok"))[1])

        def do(line):
            r.seen = r.eyes.scene()
            return r.run(parse(line))
        r.do, r.field = do, field
        return r
    return build


def test_a_second_message_with_the_same_button(form):
    r = form("Send", "Message")
    for n, words in enumerate(("hi", "how are you"), 1):
        assert r.do(f'type #1 "{words}"').status == "ok"
        r.do("click #2")
        assert len(r.world.clicks) == n
        r.controls[0] = r.field


@pytest.mark.parametrize("name", ["Send", "Confirm", "Book", "Delete", "Transfer", "Post"])
def test_the_same_button_for_the_next_item(form, name):
    r = form(name)
    r.do("click #2")
    r.controls[2] = replace(r.controls[2], name="Item B")
    r.do("click #2")
    assert len(r.world.clicks) == 2


@pytest.mark.parametrize("name", ["Pay", "Submit", "Place order"])
@pytest.mark.parametrize("after", ["Item A", "Processing your order", "Order submitted", ""])
def test_a_final_action_is_not_repeated_blindly(form, name, after):
    r = form(name)
    r.do('type #1 "45"')
    r.do("click #2")
    r.controls[2] = replace(r.controls[2], name=after)
    r.do("click #2")
    r.controls[0] = r.field                  # the form was emptied, and the same is entered again
    r.do('type #1 "45"')
    r.do("click #2")
    assert len(r.world.clicks) == 1


def test_a_field_of_the_page_before_does_not_block_the_order(form):
    r = form("Place Order", "Card Number")
    assert r.do('type #1 "4242"').status == "ok"
    r.controls[0] = control(4, "header", "Review Your Order")
    assert r.do("click #2").status == "ok" and len(r.world.clicks) == 1 and not r.checks


def test_a_form_that_comes_back_empty_starts_anew(form):
    r = form("Submit", "Card Number")
    r.do('type #1 "4242"')
    r.controls[0] = control(4, "header", "Shopping Cart")
    r._leave_fields(r.eyes.scene())
    r.controls[0] = r.field
    assert not r._fields


def test_a_cleared_search_box_does_not_block_the_order(form):
    r = form("Add to Cart and Pay", "Search Site Number or Loop")
    r.do('type #1 "044"')
    r.controls[0] = r.field
    assert r.do("click #2").status == "ok" and len(r.world.clicks) == 1


def test_a_pay_button_that_comes_up_brings_its_picture_along(visual, monkeypatch):
    agent = visual("press f1\n", "click #2\n", 'done "Paid."\n', 'done "Paid."\n')
    scene, did = agent.runner.look(), []

    def run(action):
        did.append((action.raw, len(agent.model.asked)))
        scene.controls[1] = replace(scene.controls[1], name="Place order")
        agent.eyes.screen.shown = agent.eyes.screen.shown + 90
        return Result("ok", "now shows something")
    monkeypatch.setattr(agent.runner, "run", run)
    agent.run("order it")
    assert did == [("press f1", 1), ("click #2", 2)]
    assert [image for _, image, _ in agent.model.asked][:2] == [True, True]


def test_the_model_is_told_what_goes_on_out_of_sight():
    window = Window(1, "Help", "x", 1, "chrome.exe", (0, 0, 800, 600))
    text = lambda down: describe(Scene(window, [control(1, "text", "Commands")], panes=[Pane((100, 100, 500, 500), down, None, "v")]))
    assert "Goes on further down, out of sight: the part around 300,300 (now at 0%)" in text(0.0)
    assert "further down" not in text(100.0) and "further down" not in text(None)


def test_one_moment_with_a_time_limit_is_an_ordinary_when():
    a = parse('when all 45s #7 > 64.50 click #13')
    assert (a.verb, a.words, a.text, a.amount, a.cases, a.then.raw) == ("when", (">",), "64.50", 45, (), "click #13")
    with pytest.raises(BadLine):
        parse('when all 45s #7 > 64.50 click #13 | #8 = "Open" click #14')


def test_its_time_limit_holds(form):
    r = form("Submit", "Price")
    r.controls[0] = replace(r.field, value="64.45")
    start = time.perf_counter()
    out = r.do('when all 1s #1 > 64.50 click #2')
    assert out.status == "fail" and "within 1 s" in out.note and not r.world.clicks and time.perf_counter() - start < 3


@pytest.mark.parametrize("settled", [False, True])
def test_a_video_is_no_event_but_what_stays_changed_is(settled):
    """The ball goes to another place in the picture each time. Next to it, words in a picture can come up.
    When they come up between the two looks of one comparison, only the new look after 3 seconds shows them."""
    base, looks = np.zeros((90, 160, 3), np.uint8), []

    def crop(rect, fresh=True):
        now = base.copy()
        at = 8 * (len(looks) % 3)
        now[at:at + 8, at:at + 8] = 255
        if settled and len(looks) >= 2:
            now[60:80, 120:150] = 255
        looks.append(at)
        return now, rect
    watch = live.LiveVision.__new__(live.LiveVision)
    watch.observer = SimpleNamespace(rect=(0, 0, 160, 90), original=live.sample(base), screen=SimpleNamespace(crop=crop), in_view=lambda: True)
    start = time.perf_counter()
    watch.wait_for_change(SimpleNamespace(check=lambda: None, sleep=time.sleep), 2.2, tells=True)
    waited = time.perf_counter() - start
    assert waited < 2 if settled else waited >= 2.15


def test_a_video_of_few_pictures_is_no_event():
    """A new picture every 0.4 seconds, so two looks right after each other are mostly the same."""
    start = time.perf_counter()

    def crop(rect, fresh=True):
        now = np.zeros((90, 160, 3), np.uint8)
        at = 8 * (int((time.perf_counter() - start) / 0.4) % 9)
        now[at:at + 8, at:at + 8] = 255
        return now, rect
    watch = live.LiveVision.__new__(live.LiveVision)
    watch.observer = SimpleNamespace(rect=(0, 0, 160, 90), original=live.sample(crop(0)[0]), screen=SimpleNamespace(crop=crop), in_view=lambda: True)
    watch.wait_for_change(SimpleNamespace(check=lambda: None, sleep=time.sleep), 2, tells=True)
    assert time.perf_counter() - start >= 1.95


@pytest.mark.parametrize("label, held", [("Order for 64.47", True), ("Submit", False), ("Order for 7.50", False)])
def test_a_button_with_the_watched_price_on_it_is_refused_at_once(form, label, held):
    r = form(label, "Last")
    r.controls[0] = replace(r.field, value="64.45")
    out = r.do('when all 1s #1 > 64.50 click #2 verify "Order form"')
    assert out.status == "fail" and not r.world.clicks and ("will change together" in out.note) is held


def test_a_file_can_have_the_name_of_an_action(form):
    r = form("Transfer", role="listitem")
    r.do("doubleclick #2")
    assert len(r.world.clicks) == 1


FORMATS = [("5551234567", "(555) 123-4567"), ("4500", "$4,500.00"), ("Kyoto", "Kyoto, Japan"), ("ab12cd", "AB12CD"), ("kyoto", "Kyoto")]


@pytest.mark.parametrize("want,shown", FORMATS)
def test_a_field_that_formats_does_not_block_the_form(form, want, shown):
    r = form(shows=lambda text: shown)
    assert r.do(f'type #1 "{want}"').status == "ok"
    assert r.do("click #2").status == "ok" and len(r.world.clicks) == 1 and not r.checks


@pytest.mark.parametrize("want,shown,same", [*((a, b, True) for a, b in FORMATS),
    ("5", "15", False), ("5", "-5", False), ("5", "5%", False), ("5", "5.5", False), ("$1", "€1", False), ("005", "5", False),
    ("North", "Northwest", False), ("North", "North Carolina", False), ("5551234567", "(555) 123-4568", False),
    ("1234567", "-1234567", False), ("1234567", "12345.67", False), ("youtube", "youtube.com", True), ("you", "youtube.com", False),
])
def test_only_the_format_may_differ(want, shown, same):
    assert same_entry(want, shown) is same


@pytest.mark.parametrize("dots", ["(password)", "•••••••"])
def test_a_password_does_not_block_signing_up(form, dots):
    r = form("Sign up", "Password", lambda text: dots)
    typed = r.do('type #1 "made-up"')
    assert typed.status == "weak" and typed.go_on
    assert r.do("click #2").status == "ok" and len(r.world.clicks) == 1 and not r.checks


@pytest.mark.parametrize("typed,shown", [("youtube", "youtube.com"), ("you", "youtube.com")])
def test_enter_after_the_address_bar_completed_it(form, typed, shown):
    r, sent = form(name="Address and search bar", shows=lambda text: shown), []
    r.hands.type = lambda text, *a, **k: sent.append(text)
    r.do(rf'type #1 "{typed}\n"')
    assert sent == ["\n"]


def test_a_check_in_better_words_counts(make):
    a = make('expect "Saved"\n', 'expect "Changes saved"\ndone "Your changes are saved"\n')
    calls = iter(["fail", "ok"])
    a.runner.run = lambda action: Result(next(calls))
    out = a.run("Save the document")
    assert (out.status, out.answer) == ("done", "Your changes are saved")


def test_a_denial_in_more_words_does_not_count(make):
    a = make('expect "Saved"\n', 'expect "Not saved"\ndone "Saved"\n', *['done "Saved"\n'] * 3)
    calls = iter(["fail", "ok"])
    a.runner.run = lambda action: Result(next(calls))
    assert a.run("Save the document").status == "failed"


def test_after_the_reminder_new_evidence_in_other_words_counts(make):
    a = make('expect "Order placed"\n', 'done "Ordered"\n', 'expect "Thank you for your purchase"\ndone "Ordered"\n')
    calls = iter(["fail", "ok"])
    a.runner.run = lambda action: Result(next(calls))
    a.runner.is_news = lambda action: True
    out = a.run("Place the order")
    assert (out.status, out.answer) == ("done", "Ordered")
