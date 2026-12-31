"""Time-sensitive planning with fake screens, clocks and model providers."""
import threading
import time
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from test_goal import control, make  # noqa: F401
from test_second import Slow, until, LONG
from test_local_plan import simulation, panel, PLAN  # noqa: F401
from test_select import page  # noqa: F401
from zerodive import agent, live
from zerodive.eyes import Scene, Screen
from zerodive.result import Result
from zerodive.runner import Picture, Runner
from zerodive.script import parse, BadLine
from zerodive.second import Second
from zerodive.observation import Changes, deadline_for


def scene(*names, hwnd=7):
    return Scene(SimpleNamespace(hwnd=hwnd, title="Inbox"), [
        control(i+1, "text", n, (10, i*24, 260, i*24+20)) for i, n in enumerate(names)])


def test_screen_events_ignore_clocks_keep_numbers_and_repeated_occurrences():
    changes = Changes()
    changes.observe(scene("Now 10:00", "Unit 5", "OK", "Price 64.50"), 1)
    changes.observe(scene("Now 10:01", "Unit 6", "OK", "Price 64.55", "OK"), 2)
    assert [x.text for x in changes.events] == ["Unit 6", "Price 64.55", "OK"]
    revision = changes.revision
    changes.observe(scene("OK", "OK", "Price 64.55", "Unit 6", "Now 10:02"), 3)
    assert changes.revision == revision
    assert not changes.recent(30)


def test_transient_event_survives_a_redraw_but_never_a_window_switch():
    changes = Changes()
    changes.observe(scene("Waiting"), 1)
    changes.observe(scene("Waiting", "Mira arrived"), 2)
    changes.observe(scene("Waiting"), 3)
    assert "Mira arrived" in changes.recent(3)
    changes.observe(scene("in another window", hwnd=8), 4)
    assert not changes.recent(4)
    changes.observe(scene("new", *map(str, range(100)), hwnd=8), 5)
    assert len(changes.events) <= 64 and changes.dropped


def test_summary_keeps_new_messages_in_order_and_counts_occurrences():
    before = Runner._names(scene("OK"))
    result = Runner._what_is_new(scene("OK", "OK", "Alice", "Bob", "C", "Dan", "Eva", "Finn"), before)
    assert result.count('"OK"') == 1 and result.endswith('"Finn"') and result.index("Alice") < result.index("Bob")
    assert "Unit #6" in Runner._what_is_new(scene("Unit #6"), Runner._names(scene("Unit #5")))


@pytest.mark.parametrize("text,seconds", [
    ("Complete within 4.5 seconds.", 4.5), ("Finish in the next 2 minutes", 120),
    ("Reply no later than 45 seconds from now", 45), ("Watch the page for 50 seconds", None),
    ("Reply within 6 seconds after she arrives", None), ("Press in 5 seconds", None),
    ('Type "within 4 seconds"', None), ("Look for a 30 second delay", None),
])
def test_deadline_only_for_clear_relative_budgets(text, seconds):
    assert deadline_for(text, 12) == (12 + seconds if seconds else None)


def test_plan_cannot_overrun_the_request(simulation):
    w = simulation
    w.r.deadline = .20
    w.frame = lambda: panel("Ready" if w.time >= .25 else "Waiting", "Waiting")
    assert w.r.run(parse(PLAN)).status == "fail"
    assert not w.actions and .20 <= w.time < .25


def test_stale_planner_result_and_task_changes_are_ignored():
    model = Slow("outdated", "new")
    s = Second(model)
    s.look("task", "text", "", 0, revision=1)
    model.go.set()
    assert until(lambda: not s.busy)
    assert s.tell("task", 1, revision=1)
    assert not s.tell("task", 1, revision=2)
    s.at -= 60
    assert not s.tell("task", 1, revision=1)
    s.close()


def test_optional_planner_never_replaces_actor(make, monkeypatch):
    a = make('done "Read."\n')
    planner = Slow("brief note")
    planner.go.set()
    planner.vision = False
    monkeypatch.setitem(agent.CONFIG, "ZERODIVE_PLANNER_MODEL", "custom:planner")
    monkeypatch.setattr(agent, "Model", lambda spec: planner if spec == "custom:planner" else pytest.fail(spec))
    a.model.twin = lambda: pytest.fail("must use the chosen planner")
    a.run(LONG)
    assert len(a.model.asked) == 1 and until(lambda: planner.closed)
    assert len(planner.systems) == 1


def test_latest_thumbnail_only_reused_during_wait(monkeypatch):
    rect = (0, 0, 80, 80)
    now = [2.]
    monkeypatch.setattr(live, "time", SimpleNamespace(perf_counter=lambda: now[0]))
    monkeypatch.setattr(live.desktop, "foreground", lambda: 1)
    monkeypatch.setattr(live.desktop, "frame_rect", lambda h: rect)
    samples = []
    rgb = np.zeros((80, 80, 3), dtype=np.uint8)
    def crop(box, fresh):
        samples.append((box, fresh))
        return rgb, box
    screen = SimpleNamespace(crop=crop, foreground_stream=SimpleNamespace(worker=None, frame=None))
    p = live.PendingFrame(screen, SimpleNamespace(hwnd=1, rect=rect), SimpleNamespace(rect=rect, image=rgb))
    screen.foreground_stream.frame = live.LocalFrame(1, rect, 2.01, p.original, 2.01)
    now[0] = 2.02
    assert p.for_wait() is p.original and not samples
    assert p.stale("click") == "" and len(samples) == 1
    now[0] += .6
    assert p.for_wait() is None
    now[0] = 2.02
    assert p.for_wait(after=2.015) is None
    screen.foreground_stream.frame = screen.foreground_stream.frame._replace(hwnd=2)
    assert p.for_wait() is None


def test_region_capture_does_not_copy_a_whole_monitor(monkeypatch):
    monkeypatch.setattr(live.desktop, "virtual_screen", lambda: (-1600, 0, 3520, 1080))
    areas = []
    def grab(area):
        areas.append(area)
        return np.full((area["height"], area["width"], 4), 245, np.uint8)
    s = Screen.__new__(Screen)
    s._mss, s._cam, s.count = SimpleNamespace(grab=grab), None, 0
    s.covered = lambda: [(-98, 20, -90, 24)]
    array, rect = s.crop((-100, 20, 50, 100), fresh=True)
    assert areas == [dict(left=-100, top=20, width=150, height=80)] and s.count == 1
    assert rect == (-100, 20, 50, 100) and array[0, 4, 0] == 88 and array[0, 0, 0] == 245


def test_picture_shares_one_grab_for_detail_and_overview():
    grabs = []
    frame = np.zeros((400, 600, 3), np.uint8)
    def crop(rect):
        grabs.append(rect)
        return frame, rect
    screen = SimpleNamespace(crop=crop, thumb=lambda r: crop(r)[0][::3, ::3].astype(np.int16))
    rect = (-800, 100, -200, 500)
    p = Picture(screen, rect, (-500, 300))
    assert grabs == [rect] and p.close.shape == (80, 120, 3)
    frame[200:204, 300:305] = 255
    assert p.changed() and grabs == [rect, rect] and not p.full.any()


def test_time_budget_reaches_actor(make):
    a = make('done "Checked."\n')
    a.run("Check this page within 4.5 seconds")
    assert "Time remaining" in a.model.asked[0][0]
    a.model.replies.append('done "Checked."\n')
    a.run("Check this page")
    assert a.runner.deadline is None and "Time remaining" not in a.model.asked[1][0]


def test_expired_request_stops_new_input(page):
    r, did, _ = page("", [control(1, "button", "Next")])
    r.deadline = time.perf_counter() - 1
    assert "time limit" in r.run(parse("click #1")).note and not did


def test_changes_during_inference_are_kept_on_the_input_thread(make, monkeypatch):
    a = make('look\n', 'done "Checked."\n')
    seen = []
    reply = a.model.stream
    owner = threading.get_ident()
    def read(*args, **kw):
        seen.append(threading.get_ident())
        return replace(a.runner.seen, controls=[control(1, "text", "Train is here")])
    a.eyes.scene = read
    monkeypatch.setattr(agent, "OBSERVE_INTERVAL", 0)
    monkeypatch.setattr(agent.desktop, "foreground", lambda: 1)
    def stream(*args, **kw):
        if not a.model.asked:
            a.runner.changes.observe(a.runner.seen, time.perf_counter())
            thread = threading.Thread(target=a.model.tick)
            thread.start()
            thread.join()
            a.model.tick()
        yield from reply(*args, **kw)
    a.model.stream = stream
    a.run("Check the board within 20 seconds")
    assert seen and set(seen) == {owner}
    assert "Train is here" in a.model.asked[1][0]


@pytest.mark.parametrize("line", ['wait message 0s "x"', 'wait message 123s "y"', 'wait message 10s ""',
                                  'wait message 10s "x" click #2', 'wait message x', 'wait message 1s "a\\nb"'])
def test_message_wait_needs_a_bounded_criterion(line):
    with pytest.raises(BadLine):
        parse(line)


WATCH = 'wait message 1s "Mira has reached the station"'


def test_message_wait_requires_opt_in(page, monkeypatch):
    r, did, _ = page("")
    monkeypatch.delitem(agent.CONFIG, "ZERODIVE_MESSAGE_MODEL", raising=False)
    result = r.run(parse(WATCH))
    assert result.status == "fail" and "configured" in result.note and not did


def watch(page, monkeypatch, *models):
    from zerodive import messages
    r, did, _ = page("")
    r.seen = scene("Mira", "Old message")
    r.changes.observe(r.seen, time.perf_counter())
    r.hands.sleep = lambda seconds: time.sleep(.002)
    monkeypatch.setitem(agent.CONFIG, "ZERODIVE_MESSAGE_MODEL", "fake:read")
    pool = iter(models)
    monkeypatch.setattr(messages, "Model", lambda spec: next(pool))
    return r, did


def test_message_wait_batches_while_model_is_busy(page, monkeypatch):
    first, second = Slow("0"), Slow("1")
    second.go.set()
    r, did = watch(page, monkeypatch, first, second)
    reads = []
    def read():
        reads.append(1)
        names = ["Mira", "Old message", "On my way"]
        if len(reads) > 2:
            names.append("I'm on platform three")
            first.go.set()
        return scene(*names)
    r.eyes.scene = read
    result = r.run(parse(WATCH))
    assert result.status == "weak" and "platform three" in result.tell and result.after == "list"
    assert not result.proves and not did and first.closed and second.closed
    assert len(first.systems) == len(second.systems) == 1


@pytest.mark.parametrize("answer", ["1\nclick #3", "yes", "-1", "2"])
def test_message_model_cannot_write_actions(page, monkeypatch, answer):
    model = Slow(answer)
    model.go.set()
    r, did = watch(page, monkeypatch, model)
    r.eyes.scene = lambda: scene("Mira", "Old message", "At the station")
    result = r.run(parse(WATCH))
    assert result.status == "fail" and not did and not result.tell


def test_message_wait_stops_on_window_change(page, monkeypatch):
    model = Slow("1")
    r, did = watch(page, monkeypatch, model)
    r.eyes.scene = lambda: scene("Mira", "At the station", hwnd=8)
    assert r.run(parse(WATCH)).status == "fail" and not did and not model.systems


def test_vanished_message_is_never_a_current_match(page, monkeypatch):
    model = Slow("1")
    r, did = watch(page, monkeypatch, model)
    def read():
        if model.systems:
            model.go.set()
            return r.seen
        return scene("Mira", "Old message", "At the station")
    r.eyes.scene = read
    result = r.run(parse(WATCH))
    assert result.status == "fail" and "no longer" in result.note and not did


def test_watch_cancels_and_closes_inflight_model(page, monkeypatch):
    model = Slow("1")
    r, did = watch(page, monkeypatch, model)
    r.eyes.scene = lambda: scene("Mira", "Old message", "At the station")
    r.hands.check = lambda: setattr(r.hands, "meddled", bool(model.systems))
    result = r.run(parse(WATCH))
    assert result.taken and not did and until(lambda: model.closed)


def test_message_wait_discards_following_actions(make, monkeypatch):
    a = make(WATCH + '\nclick #1\n', 'done "I could not verify the sender."\n')
    steps = []
    def watch_only(action):
        steps.append(action.verb)
        return Result("weak", "recheck", tell="Candidate from the watcher", after="list")
    a.runner.run = watch_only
    monkeypatch.setitem(agent.CONFIG, "ZERODIVE_MESSAGE_MODEL", "fake:read")
    a.run("Check for a message from Mira about arrival")
    assert steps == ["wait"] and "Candidate from the watcher" in a.model.asked[1][0]
    assert "wait message" in a.model.asked[0][0]


def test_classifier_privacy_and_first_arrival_during_inference(page, monkeypatch):
    prompts = []
    class ReadOnly(Slow):
        def stream(self, system, text, image="", **kwargs):
            prompts.append((text, image))
            yield "1"
    r, did = watch(page, monkeypatch, ReadOnly())
    during = scene("Mira", "Old message", "I'm here!")
    during.controls.append(replace(control(4, "edit", "Private field"), value="sensitive"))
    r.changes.observe(during, time.perf_counter())
    r.eyes.scene = lambda: during
    assert r.run(parse(WATCH)).status == "weak" and not did
    assert len(prompts) == 1 and prompts[0][1] == ""
    assert "I'm here!" in prompts[0][0] and "Private" not in prompts[0][0] and "sensitive" not in prompts[0][0]


def test_message_call_limit_is_task_scoped(page, monkeypatch):
    from zerodive.messages import MAX_CALLS
    r, _ = watch(page, monkeypatch)
    r.message_calls = MAX_CALLS
    r.eyes.scene = lambda: scene("Mira", "Old message", "I'm here")
    assert "limit" in r.run(parse(WATCH)).note
    r.next_task()
    assert r.message_calls == 0 and not r.changes.events


def test_no_stale_events_after_unreadable_new_window():
    changes = Changes()
    changes.observe(scene("A"), 0)
    changes.observe(scene("B"), 1)
    changes.observe(replace(scene("C", hwnd=2), readable=False), 2)
    assert not changes.recent(2)
    changes.observe(scene("D", hwnd=2), 3)
    assert not changes.recent(3)


def test_wait_reuses_a_new_sample_without_recapturing(monkeypatch):
    rect = (0, 0, 50, 50)
    now = [2.0]
    monkeypatch.setattr(live, "time", SimpleNamespace(perf_counter=lambda: now[0]))
    monkeypatch.setattr(live.desktop, "foreground", lambda: 1)
    monkeypatch.setattr(live.desktop, "frame_rect", lambda h: rect)
    screen = SimpleNamespace(crop=lambda *a, **kw: pytest.fail("unnecessary crop"),
                             foreground_stream=SimpleNamespace(worker=None, frame=None))
    rgb = np.zeros((50, 50, 3), dtype=np.uint8)
    visual = live.LiveVision()
    visual.observer = p = live.PendingFrame(screen, SimpleNamespace(hwnd=1, rect=rect), SimpleNamespace(rect=rect, image=rgb))
    screen.foreground_stream.frame = live.LocalFrame(1, rect, 2.01, p.original + 128, 2.01)
    now[0] = 2.02
    visual.wait_for_change(SimpleNamespace(check=lambda: None, sleep=lambda s: pytest.fail("missed change")), 1)


def test_planner_stays_off_for_a_nearly_expired_task():
    s = Second(Slow("late"))
    assert not s.look("long request", "screen", "", 0, deadline=time.perf_counter() + .1)
    s.close()
