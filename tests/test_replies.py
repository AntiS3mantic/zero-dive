"""Replies that do not keep to one command per line, notes that come in time, and the same button for the next item."""
from dataclasses import replace
import time

import pytest

from test_everyday import form  # noqa: F401
from test_forms import quiet  # noqa: F401
from test_goal import control, make  # noqa: F401
from test_reflex import blank, play  # noqa: F401
from test_second import Slow, until
from zerodive.observation import Changes
from zerodive.eyes import Scene
from zerodive.script import BadLine, parse, whole
from zerodive.second import Second
from zerodive.window import Window


def steps(*text):
    return [a.raw for line in whole(text) if (a := parse(line))]


@pytest.mark.parametrize("line,step", [
    ("The price is at 64.45, so I'll open its actions first.click #89", "click #89"),
    ('It is still closed. click "Save as"', 'click "Save as"'),
    ("The list goes on below, to check the dates.scroll down 5", "scroll down 5"),
    ("I'll wait for it to drop to \"Disconnected\".<|start|>assistant to=when \"Disconnected\" click #45", 'when "Disconnected" click #45'),
    ("Only guesses so far. I'll keep watching.<|start|>assistant to=watch<|message|>20", "watch 20"),
    ("<|start|>assistant to=click #105", "click #105"),
    ('click "Pause"</br>', 'click "Pause"'),
])
def test_a_command_stuck_to_a_thought_is_still_carried_out(line, step):
    assert steps(line) == [step]


@pytest.mark.parametrize("line", [
    "I should not click #4 yet, for it is too early",
    'The page says "Wait for the code. Then click #4"',
    'It reads "Do not touch this.click #4',
    "Next I will open the box.click the green one",
    "The time is 10.30 and nothing has come. Look at the list",
])
def test_a_command_that_is_only_talked_about_is_not(line):
    assert list(whole([line])) == [line]
    with pytest.raises(BadLine):
        parse(line)


@pytest.mark.parametrize("line", [
    'type #4 "All is ready.click #5"', 'type #4 "<|start|>assistant to=click #5"', 'done "It is done.click #5"',
    'say "I am ready.look"', 'click "Terms.look"',
])
def test_what_a_command_holds_is_left_alone(line):
    assert list(whole([line])) == [line]


def test_a_remark_behind_typing_and_a_thought_with_a_number_sign():
    assert parse('type #17 "north 5\\n" (#17 was edit "Boat command")').text == "north 5\n"
    assert parse("#Settings dialog: Large is #31") is None


# --- the same button for the next item ----------------------------------------------------

def test_the_way_to_the_checkout_is_no_payment(form):  # noqa: F811
    r = form("Proceed To Checkout")
    r.do("click #2")
    r.do("click #2")
    assert len(r.world.clicks) == 2


@pytest.mark.parametrize("first,then", [("Evening tour (20417-3)", "Evening tour (20417-5)"), ("Visit on 3/14/27", "Visit on 3/15/27"), ("Wed, Mar 10", "Thu, Mar 11")])
def test_another_number_or_date_is_another_item(form, first, then):  # noqa: F811
    r = form("Pay")
    r.controls[2] = replace(r.controls[2], name=first)
    r.do("click #2")
    r.do("click #2")
    assert len(r.world.clicks) == 1
    r.controls[2] = replace(r.controls[2], name=then)
    r.do("click #2")
    assert len(r.world.clicks) == 2


@pytest.mark.parametrize("after", ["Held for 14:39", "Held for 14:12", "3 people are looking", "Order 2026-1201 received"])
def test_a_clock_a_count_or_a_receipt_is_not(form, after):  # noqa: F811
    r = form("Pay")
    r.controls[2] = replace(r.controls[2], name="Held for 14:52" if "Held" in after else "4 people are looking")
    r.do("click #2")
    r.controls[2] = replace(r.controls[2], name=after)
    r.do("click #2")
    assert len(r.world.clicks) == 1


def opened(r, monkeypatch, *inside):
    """The click brings a dialog with these controls."""
    from zerodive.result import Result
    page = list(r.controls)

    def react(scene, picture, act, *a):
        act()
        if not any(c.role == "dialog" for c in scene.controls):
            r.controls[:] = page + [control(4, "dialog", "Question", (200, 0, 500, 300)), *inside]
        return Result("ok")
    monkeypatch.setattr(r, "_react", react)
    return page


def test_a_button_that_only_asks_may_ask_again_but_its_answer_counts_once(form, monkeypatch):  # noqa: F811
    r = form("Notify")
    page = opened(r, monkeypatch, control(5, "button", "Notify", (210, 200, 300, 230)))
    first = r.do("click #2")
    assert first.status == "ok" and len(r.controls) == 5, first.note
    out = r.do("click #5")
    assert out.status == "ok", out.note
    r.controls[:] = page
    assert r.do("click #2").status == "ok"                  # the question once more
    assert "already attempted" in r.do("click #5").note    # but not the same answer
    assert len(r.world.clicks) == 3


@pytest.mark.parametrize("inside", [
    [control(5, "text", "Payment received", (210, 100, 300, 130)), control(6, "button", "Send receipt", (210, 200, 300, 230))],
    [control(5, "button", "Close", (210, 200, 300, 230))],
])
def test_a_dialog_with_the_receipt_is_no_question(form, monkeypatch, inside):  # noqa: F811
    r = form("Pay")
    page = opened(r, monkeypatch, *inside)
    r.do("click #2")
    r.controls[:] = page
    assert "already attempted" in r.do("click #2").note and len(r.world.clicks) == 1


# --- the second look ------------------------------------------------------------------------

def test_notes_outlive_a_change_on_the_screen_but_not_another_window():
    changes = Changes()
    look = lambda *names, hwnd=7, title="x": changes.observe(Scene(Window(hwnd, title, "x", 1, "chrome.exe", (0, 0, 800, 600)), [control(n, "text", x) for n, x in enumerate(names, 1)]), 1)
    look("Price 64.45")
    place = changes.place
    look("Price 64.50", title="another page")
    assert changes.place == place
    look("Mail", hwnd=8)
    assert changes.place != place


def test_a_doubt_names_the_control_and_came_after_the_line():
    s = Second(Slow("Open: press #13 when it comes\nMistake: #9 is High, not Current\n"))
    since = time.perf_counter()
    s.look("a", "", "", 0)
    s.model.go.set()
    assert until(lambda: not s.busy)
    assert "not Current" in s.doubts(since, ["#9"])
    assert not s.doubts(since, ["#13"]) and not s.doubts(since, ["#90"]) and not s.doubts(time.perf_counter(), ["#9"])
    s.close()


def test_a_waiting_step_stops_for_a_doubt(form):  # noqa: F811
    r = form("Next", "High")
    r.controls[0] = replace(r.field, value="64.47")
    r.doubts = lambda since, things: "#1 is High, not Current" if "#1" in things else ""
    out = r.do("when #1 > 64.50 click #2")
    assert out.status == "weak" and "not Current" in out.note and not r.world.clicks
    r.doubts = None
    r.controls[0] = replace(r.field, value="64.55")
    assert r.do("when #1 > 64.50 click #2").status == "ok" and len(r.world.clicks) == 1
