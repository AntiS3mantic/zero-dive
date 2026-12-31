"""Verification of actual fields, conditional inputs and evidence for completion."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from test_forms import quiet
from test_goal import control, make
from test_live import visual
from test_reflex import blank, play
from test_select import moment, page, price
from zerodive import runner as module
from zerodive.agent import Agent
from zerodive.eyes import Scene
from zerodive.result import Result
from zerodive.script import parse


def test_condition_keeps_the_full_amount():
    job = SimpleNamespace(task="If the reading is above $64.50, flag the row.")
    assert Agent._waits_for.fget(job) == "If the reading is above $64.50"


@pytest.mark.parametrize("want,actual,ok", [
    ("5", "5", True), ("5", "15", False), ("5", "-5", False),
    ("64.50", "64.501", False), ("64.50", "64.5", True),
    ("005", "5", False), ("5", "005", False), ("5", "5%", False),
    ("North", "Northwest", False), ("North", "North", True),
    ("$1,025.00", "$1025", True), ("$1", "€1", False),
    ("2027-01-14", "01/14/2027", True), ("2027-01-02", "02/01/2027", False),
    ("2027-01-14", "01/15/2027", False),
])
def test_field_readback(play, quiet, monkeypatch, want, actual, ok):
    field = replace(control(1, "edit", "Value"), focused=True)
    r = play(blank, [field])
    r.hands.insert = lambda text: r.controls.__setitem__(0, replace(field, value=actual)) or True
    monkeypatch.setattr(r, "_is_command_line", lambda scene: False)
    clock = SimpleNamespace(t=0.)
    monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter=lambda: clock.t))
    r.hands.sleep = lambda s: setattr(clock, "t", clock.t + s)
    result = r.do_type(parse(f'type "{want}"'))
    assert (result.status == "ok") is ok


@pytest.mark.parametrize("actual", ["", "15", "-5", "5"])
def test_wrong_empty_or_different_field_never_gets_enter(play, quiet, monkeypatch, actual):
    field = replace(control(1, "edit", "Amount"), focused=True)
    r = play(blank, [field])
    after = replace(field, value=actual, key=(2,) if actual == "5" else field.key)
    r.hands.insert = lambda text: r.controls.__setitem__(0, after) or True
    monkeypatch.setattr(r, "_is_command_line", lambda scene: False)
    r.hands.sleep = lambda s: None
    ticks = iter(range(100))
    monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter=lambda: next(ticks) / 4))
    monkeypatch.setattr(r, "_guard_enter", lambda scene: pytest.fail("tried to submit"))
    assert r.do_type(parse(r'type "5\n"')).status != "ok"


@pytest.mark.parametrize("value,expected", [
    ("Open now", True), ("Not open", False), ("Reopened", False),
    ("Open later", False), ("Opens at noon", False),
])
def test_state_equality(moment, value, expected):
    _, issued = moment('when #1 = "Open" click #2', price("Closed"), price(value))
    assert bool(issued) is expected


@pytest.mark.parametrize("text,expected", [
    ("Row 35 reading 14", False), ("$1,025.22", True), ("−$21.01", False),
    ("20.0000000000000001", True), ("20.00", False), ("12,34", False), ("B204", False),
])
def test_single_number(moment, text, expected):
    _, issued = moment("when #1 > 20 click #2", price("12"), price(text))
    assert bool(issued) is expected


def test_single_candidate_needs_its_label(moment):
    a = control(3, "text", "Unit A", (80, 0, 160, 20))
    b = replace(a, name="Unit B")
    line = 'when "Open" by "Unit A" click #2'
    for label in (a, b):
        _, issued = moment(line, price("Closed", label), price("Open", label))
        assert bool(issued) is (label == a)


def test_a_plain_event_also_rejects_a_negated_status(moment):
    for value in ("Not open", "Not yet open", "Unopened", "Opens tomorrow"):
        _, issued = moment('when "Open" click #2', price("Closed"), price(value))
        assert not issued


def test_scope_is_preserved_across_similar_rows(page):
    runner, _, _ = page("")
    a = control(1, "text", "Unit A", (0, 5, 60, 25))
    b = control(2, "text", "Unit B", (0, 35, 60, 55))
    click = control(3, "button", "Submit", (80, 35, 170, 55))
    scene = Scene(None, [a, b, click])
    assert not runner._match_name(scene, parse('click "Submit" by "Unit A"').target)
    assert runner._match_name(scene, parse('click "Submit" by "Unit B"').target) == [click]


def test_empty_field_label_is_not_value(page):
    r, _, _ = page("")
    r.seen = Scene(None, [control(1, "edit", "Open")])
    assert not r.holds(parse('expect #1 = "Open"'), r.seen)


def test_expect_uses_value_not_label_or_partial_match(page):
    runner, _, _ = page("")
    for actual in ("15", "-5", "5", "5.00"):
        c = replace(control(1, "edit", "5"), value=actual)
        runner.seen = Scene(None, [c])
        assert runner.holds(parse('expect #1 = "5"'), runner.seen) == (actual in ("5", "5.00"))


def test_no_repeated_claim_overrides_a_failed_check(visual):
    agent = visual('expect "Order confirmed"\n', 'done "Both orders confirmed"\n',
                   'done "Both orders confirmed"\n', 'done "Unable to verify"\n')
    agent.eyes.scene = agent.runner.look
    agent.hands.sent = 0
    agent.runner.run = lambda action: Result("fail", "not visible")
    out = agent.run("Check that both orders are confirmed")
    assert out.status == "failed" or out.answer == "Unable to verify"


def test_positive_recheck_releases_only_the_matching_requirement(make):
    a = make('expect "First confirmed"\n', 'expect "Second confirmed"\n', 'expect "First confirmed"\n',
             'done "Both confirmed"\n', 'expect "Second confirmed"\ndone "Both confirmed"\n')
    calls = iter(["fail", "fail", "ok", "ok"])
    a.runner.run = lambda action: Result(next(calls))
    out = a.run("Read the confirmations")
    assert len(a.model.asked) == 5
    assert out.answer == "Both confirmed" and out.status == "done"


def test_duplicate_submit_blocked_despite_clock_tick(play, quiet, monkeypatch):
    r = play(blank, [control(1, "button", "Submit"), control(2, "text", "10:11")])
    monkeypatch.setattr(r, "_guard", lambda *args: None)
    monkeypatch.setattr(r, "_copies", lambda: 0)
    monkeypatch.setattr(r, "_react", lambda scene, pic, act: (act(), Result("weak"))[1])
    r.hands.check = r.hands.give_way = lambda: None
    r.seen = r.eyes.scene()
    r.run(parse('click "Submit"'))
    r.controls[1] = replace(r.controls[1], name="10:12")
    result = r.run(parse('click #1'))
    assert len(r.world.clicks) == 1 and result.status == "fail"
    r.next_task()
    r.run(parse('click #1'))
    assert len(r.world.clicks) == 2


@pytest.mark.parametrize("recreated", [False, True])
def test_a_reset_value_blocks_the_next_submission(play, quiet, monkeypatch, recreated):
    field = replace(control(1, "edit", "Amount"), focused=True)
    r = play(blank, [field, control(2, "button", "Submit", (10, 50, 90, 70))])
    r.hands.check = r.hands.give_way = lambda: None
    monkeypatch.setattr(r, "_guard", lambda *args: None)
    monkeypatch.setattr(r, "_is_command_line", lambda scene: False)
    monkeypatch.setattr(r, "_copies", lambda: 0)
    monkeypatch.setattr(r, "_react", lambda scene, pic, act: (act(), Result("ok"))[1])
    r.hands.insert = lambda text: r.controls.__setitem__(0, replace(field, value=text)) or True
    r.seen = r.eyes.scene()
    assert r.run(parse('type #1 "13"')).status == "ok"
    r.controls[0] = replace(field, value="15", key=(99,) if recreated else field.key)
    assert r.run(parse('click #2')).status == "fail"
    assert not r.world.clicks
    r.controls[0] = replace(field, value="13")
    assert r.run(parse('click #2')).status == "ok"
    assert len(r.world.clicks) == 1
