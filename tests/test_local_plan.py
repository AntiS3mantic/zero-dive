"""Local plans use fake clocks and hands. No desktop inputs or model calls."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from test_goal import make, control
from test_select import page
from zerodive import runner as module
from zerodive.eyes import Scene
from zerodive.instructions import Instructions
from zerodive.result import Result
from zerodive.script import BadLine, parse


A = '#1 = "Ready" click #2 verify "A recorded"'
B = '#3 = "Ready" click #4 verify "B recorded"'
PLAN = "when all 5s " + A + " | " + B


@pytest.mark.parametrize("body", [
    '0s ' + A, '121s ' + A, '5s ' + A + ' | ' + A,
    '5s ' + ' | '.join([A] * 9), '5s #1 changes press enter verify "OK"',
    '5s "Go" click #1 #2 verify "OK"', '5s "Go" click 10,20 verify "OK"',
    '5s "Go" type #2 "hey\\n" verify "OK"', '5s "Go" click #1 verify ""',
    '5s "Go" click #1 verify "OK" click #2', '5s "Go" click #1 verify "OK" |',
    '5s "Go" click #1 verify "OK" | "Go" click #2 verify "OK"',
])
def test_invalid_plan_is_rejected_before_any_input(body):
    with pytest.raises(BadLine):
        parse("when all " + body)


def test_plan_is_one_line_with_quoted_delimiters():
    a = parse('when all 12s "A | B" type #2 "verify | this" verify #2 = "verify | this"')
    assert a.verb == "when" and a.amount == 12 and len(a.cases) == 1
    assert a.cases[0].then.text == "verify | this" and a.cases[0].verify.words == ("value",)


def panel(a="Waiting", b="Waiting", *receipts):
    return [control(1, "text", a, (0, 0, 80, 20)), control(2, "button", "Record A", (90, 0, 170, 20)),
            control(3, "text", b, (0, 40, 80, 60)), control(4, "button", "Record B", (90, 40, 170, 60)),
            *[control(5 + n, "text", t, (0, 80+n*25, 150, 100+n*25)) for n, t in enumerate(receipts)]]


@pytest.fixture
def simulation(page, monkeypatch):
    r, _, _ = page("")
    window = r.eyes.scene().window
    world = SimpleNamespace(r=r, time=0., actions=[], frame=lambda: panel(), after=lambda t: None, window=window)
    def sleep(s):
        world.time += s
    r.seen = Scene(window, panel())
    r.eyes.scene = lambda: Scene(world.window, world.frame())
    r.hands.sleep = sleep
    monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter=lambda: world.time))
    def click(step):
        world.actions.append(str(step.target))
        world.after(step)
        return Result("weak", "input only")
    monkeypatch.setattr(r, "do_click", click)
    return world


def test_simultaneous_events_and_delayed_receipts(simulation):
    w = simulation
    w.frame = lambda: panel("Ready", "Ready", *(["A recorded", "B recorded"] if w.time >= .2 and len(w.actions) == 2 else []))
    result = w.r.run(parse(PLAN))
    assert w.actions == ["#2", "#4"] and w.time >= .2
    assert result.status == "ok" and result.proves and not w.r.checks
    w.r.run(parse(PLAN))
    assert w.actions == ["#2", "#4"]


def test_second_condition_can_arrive_first(simulation):
    w = simulation
    def frame():
        return panel("Ready" if w.time >= .4 else "Waiting", "Ready",
                     *(["B recorded"] if "#4" in w.actions else []),
                     *(["A recorded"] if "#2" in w.actions else []))
    w.frame = frame
    assert w.r.run(parse(PLAN)).status == "ok"
    assert w.actions == ["#4", "#2"]


def test_missing_receipt_cannot_repeat_or_renew_deadline(simulation):
    w = simulation
    w.frame = lambda: panel("Ready", "Waiting")
    result = w.r.run(parse(PLAN))
    assert result.status == "fail" and "1 attempted" in result.note and "2 waiting" in result.note
    assert 5 <= w.time < 5.2 and w.actions == ["#2"]
    assert len(w.r.checks) == 2
    w.r.run(parse(PLAN))
    assert w.time < 5.2 and w.actions == ["#2"]


def test_evidence_cant_be_preexisting_or_negated(simulation):
    w = simulation
    w.r.seen.controls = panel("Waiting", "Waiting", "A recorded")
    w.frame = lambda: panel("Ready", "Waiting", "A recorded")
    assert w.r.run(parse("when all 2s " + A)).status == "fail"
    assert not w.actions
    w.r.next_task()
    w.r.seen.controls = panel()
    w.frame = lambda: panel("Ready", "Waiting", "Not A recorded")
    assert w.r.run(parse("when all 2s " + A)).status == "fail"
    assert w.actions == ["#2"]


@pytest.mark.parametrize("interrupt", ["window", "user", "task", "target", "trigger"])
def test_second_input_needs_fresh_evidence_and_control(simulation, interrupt):
    w = simulation
    w.frame = lambda: panel("Ready", "Ready")
    def after(step):
        if interrupt == "user":
            w.r.hands.meddled = True
        if interrupt == "window":
            w.window = SimpleNamespace(hwnd=100, title="Different page")
        if interrupt == "task":
            w.r.task = "Now do something else"
        if interrupt == "target":
            w.frame = lambda: panel("Ready", "Ready")[:3]
        if interrupt == "trigger":
            w.frame = lambda: panel("Ready", "Waiting")
    w.after = after
    assert w.r.run(parse(PLAN)).status == "fail"
    assert w.actions == ["#2"]


def test_all_branches_checked_before_starting(simulation):
    w = simulation
    w.r.instructions = Instructions.read("Don't type anything", "")
    w.frame = lambda: panel("Ready", "Ready")
    assert w.r.run(parse(PLAN.replace("click #4", 'type #4 "hello"'))).status == "fail"
    assert not w.actions


def test_agent_checks_every_action_before_dispatch(make):
    a = make(PLAN.replace("click #4", 'type #4 "hello"') + "\n", 'done "Nothing typed."\n', controls=panel())
    a.runner.run = lambda step: pytest.fail("dispatched an incompatible plan")
    a.run("Record A and B when ready. Don't type anything.")
    assert "not to type" in a.model.asked[-1][0]


def test_agent_dispatches_one_plan_and_observes_before_done(make):
    a = make(PLAN + '\ndone "Guessed."\n', 'done "Both recorded."\n', controls=panel())
    calls = []
    def dispatch(step):
        calls.append(step)
        return Result("ok", "both", proves=True, after="list")
    a.runner.run = dispatch
    out = a.run("Record A and B when ready.")
    assert out.answer == "Both recorded." and len(calls) == 1 and len(calls[0].cases) == 2


@pytest.fixture
def desktop(page, monkeypatch):
    """Keep real Runner input and permissions, replacing only OS and timing dependencies."""
    r, did, _ = page("")
    window = r.eyes.scene().window
    w = SimpleNamespace(r=r, time=0., controls=panel("Ready", "Ready"), did=did)
    r.seen = Scene(window, panel())
    r.eyes.scene = lambda *a, **k: Scene(window, list(w.controls))
    r.hands.sleep = lambda s: setattr(w, "time", w.time + s)
    r.hands.glide = r.hands.move = lambda *a: None
    monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter=lambda: w.time))
    monkeypatch.setattr(module.desktop, "foreground", lambda: 1)
    monkeypatch.setattr(module.desktop, "root_at", lambda x, y: 1)
    monkeypatch.setattr(module.desktop, "pid_of", lambda hwnd: 7)
    monkeypatch.setattr(module.desktop, "exe_of", lambda pid: "app.exe")
    monkeypatch.setattr(module.desktop, "title", lambda hwnd: "Page")
    monkeypatch.setattr(r, "_picture", lambda *args: None)
    monkeypatch.setattr(r, "_copies", lambda: 0)
    return w


def test_real_click_path_moves_with_the_row_and_runs_once(desktop):
    w = desktop
    w.controls[1] = replace(w.controls[1], rect=(200, 0, 280, 20))
    def click(x, y, *args):
        w.did.append((x, y))
        w.controls.append(control(5, "text", "A recorded"))
    w.r.hands.click = click
    result = w.r.run(parse("when all 2s " + A))
    assert result.proves and w.did == [(240, 10)] and w.r._plan is None


def test_real_typing_path_checks_the_field(desktop):
    w = desktop
    field = replace(control(2, "edit", "Quantity", (90, 0, 170, 20)), focused=True)
    w.controls[1] = w.r.seen.controls[1] = field
    def insert(text):
        w.did.append(text)
        w.controls[1] = replace(field, value=text)
        return True
    w.r.hands.insert = insert
    plan = parse('when all 3s #1 = "Ready" type #2 "45" verify #2 = "45"')
    result = w.r.run(plan)
    assert result.proves and w.did == ["45"]


def test_named_field_and_its_caption_are_one_value(desktop):
    w = desktop
    field = replace(control(2, "edit", "Quantity", (90, 0, 170, 20)), focused=True)
    w.controls[1] = w.r.seen.controls[1] = field
    w.controls.append(control(5, "text", "Quantity"))
    w.r.seen.controls.append(w.controls[-1])
    w.r.hands.insert = lambda value: w.controls.__setitem__(1, replace(field, value=value)) or True
    result = w.r.run(parse('when all 3s #1 = "Ready" type "Quantity" "45" verify "Quantity" = "45"'))
    assert result.proves


@pytest.mark.parametrize("change", ["timeout", "stale", "wrong row"])
def test_no_input_when_approval_arrives_too_late(desktop, monkeypatch, change):
    w = desktop
    w.controls[1] = w.r.seen.controls[1] = replace(w.controls[1], name="Submit")
    approved = []
    def approve(*args):
        approved.append(True)
        if change == "timeout":
            w.time += 6
        if change == "stale":
            w.controls[0] = replace(w.controls[0], name="Closed")
        if change == "wrong row":
            w.controls[1] = replace(w.controls[1], key=("another",))
    monkeypatch.setattr(w.r, "_ask", approve)
    result = w.r.run(parse("when all 5s " + A))
    assert approved and result.status == "fail" and not w.did and w.r._plan is None


def test_no_action_if_screen_corrects_itself_during_hover(desktop):
    w = desktop
    w.r.hands.glide = w.r.hands.move = lambda *a: w.controls.__setitem__(0, replace(w.controls[0], name="Closed"))
    result = w.r.run(parse("when all 2s " + A))
    assert result.status == "fail" and not w.did


def test_reworded_receipt_does_not_replace_the_original_or_report_success(simulation):
    w = simulation
    w.frame = lambda: panel("Ready", "Waiting", *(["A recorded"] if w.actions else []))
    assert w.r.run(parse("when all 2s " + A)).proves
    result = w.r.run(parse("when all 2s " + A.replace("A recorded", "Other result")))
    assert not result.proves and w.actions == ["#2"]


def test_only_an_exact_recheck_can_resolve_a_plan_receipt(simulation):
    w = simulation
    w.frame = lambda: panel("Ready", "Waiting", "Not A recorded")
    assert w.r.run(parse("when all 1s " + A)).status == "fail"
    assert not w.r.holds(parse('expect "A recorded"'), w.r.eyes.scene())


def test_globally_unique_label_is_required_for_named_input(simulation):
    w = simulation
    w.frame = lambda: panel("Ready", "Waiting") + [control(5, "button", "Record A")]
    result = w.r.run(parse('when all 1s #1 = "Ready" click "Record A" verify "A recorded"'))
    assert result.status == "fail" and not w.actions


def test_button_caption_does_not_count_as_a_second_button(simulation):
    w = simulation
    w.frame = lambda: panel("Ready", "Waiting", *(["A recorded"] if w.actions else [])) + [
        control(6, "text", "Record A", (90, 0, 170, 20))]
    result = w.r.run(parse('when all 1s #1 = "Ready" click "Record A" verify "A recorded"'))
    assert result.proves and len(w.actions) == 1
