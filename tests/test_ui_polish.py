"""UI polish: green "On" statuses in the settings, the bar's quiet-minute shrink, and the ongoing-task bubble."""
import queue
from types import SimpleNamespace

import pytest

from zerodive import taskbubble
from zerodive.app import App
from zerodive.panel import Panel


# --- settings: status colours and the removed Close row ---------------------------------------------
def test_an_on_setting_is_green_and_off_stays_gray():
    from zerodive import panel as panel_module
    assert Panel._value_colour("On") == panel_module.ON
    assert Panel._value_colour("On \u00b7 Codex") == panel_module.ON
    assert Panel._value_colour("On \u00b7 Hermes") == panel_module.ON
    for plain in ("Off", "3 min", "Never", "Built-in", "Not run", "On this PC", "Ready", ""):
        assert Panel._value_colour(plain) == panel_module.DIM, plain
    assert panel_module.ON != panel_module.DIM and panel_module.ON != panel_module.BLUE


# --- the bar's automatic shrink ---------------------------------------------------------------------
def shrink_app():
    app = App.__new__(App)
    app.unit = 2.0
    app.full_wide, app.small_wide = 600, 232
    app.wide, app.x, app.y = 600, 1000, 100
    app.home, app.away, app.dragged = (1000, 100), False, False
    app.shrink, app.last_used = 0.0, 1000.0
    app.over = app.busy = app.draft = False
    app.waiting, app.typing, app.card_high, app.words, app.hint = "", 0.0, 0, "", ""
    app.panel = SimpleNamespace(shown=False)
    app.layouts, app.places = [], []
    app._compact_layout = lambda compact: (setattr(app, "_compact_now", compact), app.layouts.append(compact))
    app._place = lambda: app.places.append((app.x, app.wide))
    return app


def test_the_bar_stays_full_until_a_quiet_minute_has_passed():
    app = shrink_app()
    assert app._shrink_wanted(1000.0) == 0.0 and app.last_used == 1000.0
    assert app._shrink_wanted(1059.9) == 0.0
    assert app._shrink_wanted(1060.0) == 1.0


@pytest.mark.parametrize("flag,value", [("over", True), ("busy", True), ("waiting", "ask"), ("typing", 1000.0),
                                        ("draft", True), ("card_high", 120), ("words", "hello"), ("hint", "Talk to ZeroDive")])
def test_any_use_keeps_the_bar_full_and_restarts_the_minute(flag, value):
    app = shrink_app()
    setattr(app, flag, value)
    app.last_used = 0.0
    assert app._shrink_wanted(5000.0) == 0.0
    assert app.last_used == 5000.0
    setattr(app, flag, False if flag not in ("waiting", "words", "hint") else "")
    assert app._shrink_wanted(5059.0) == 0.0 and app._shrink_wanted(5060.0) == 1.0


def test_open_settings_or_card_keep_the_bar_full():
    app = shrink_app()
    app.last_used = 0.0
    app.panel.shown = True
    assert app._shrink_wanted(5000.0) == 0.0 and app.last_used == 5000.0
    app.panel.shown, app.card_high, app.last_used = False, 100, 0.0
    assert app._shrink_wanted(5000.0) == 0.0 and app.last_used == 5000.0


def test_the_bar_folds_into_a_centred_pill_and_back_under_the_mouse():
    app = shrink_app()
    centre = app.x + app.wide / 2
    for _ in range(4):                                  # 4 ticks of 0.25: full -> compact in ~180 ms
        app._shrink_tick(1061.0)
        assert app.x + app.wide / 2 == pytest.approx(centre)
    assert app.shrink == 1.0 and app.wide == 232 and app.x == 1184
    assert app._compact_now is True and app.layouts[-1] is True
    before = len(app.places)
    app._shrink_tick(1061.045)                          # nothing more to do while compact and idle
    assert len(app.places) == before
    app.over = True                                     # the mouse reaches the pill: it opens again
    for _ in range(4):
        app._shrink_tick(1062.0)
        assert app.x + app.wide / 2 == pytest.approx(centre)
    assert app.shrink == 0.0 and app.wide == 600 and app.x == 1000
    assert app._compact_now is False and app.layouts[-1] is False
    assert app.last_used == 1062.0                      # hovering counts as use: a fresh minute starts on leaving


def test_the_compact_pill_is_centred_on_the_full_bar_even_when_it_was_moved_aside():
    app = shrink_app()
    app.away, app.x = True, 2000                         # e.g. stepped aside for a drawing; keep its own centre
    app.shrink = 0.75
    app._apply_shrink()
    assert app.wide == 324 and app.x == 2000 + 300 - 162


# --- the ongoing-task bubble ------------------------------------------------------------------------
def busy_app(**changes):
    app = SimpleNamespace(busy=True, general="", waiting="", doing="  Open   Notepad\tand type hello world ", task_since=100.0,
                          agent=SimpleNamespace(todo=[]), jobs=queue.Queue(), panel=SimpleNamespace(shown=False), typing=0.0,
                          paused=False, timer="", pondering=False)
    for name, value in changes.items():
        setattr(app, name, value)
    return app


def test_nothing_is_shown_when_no_task_is_ongoing():
    assert taskbubble.snapshot(busy_app(busy=False), 120.0) is None
    assert taskbubble.snapshot(busy_app(busy=False, waiting=""), 120.0) is None
    assert taskbubble.snapshot(busy_app(busy=False, general=""), 120.0) is None


def test_the_bubble_shows_the_task_status_time_and_subtasks():
    app = busy_app(agent=SimpleNamespace(todo=[("Open Notepad", True), ("Type hello world", False)]))
    snap = taskbubble.snapshot(app, 112.9)
    assert snap["task"] == "Open Notepad and type hello world"     # whitespace tidied
    assert snap["status"] == "Working\u2026"
    assert snap["todos"] == [("Open Notepad", True), ("Type hello world", False)]
    assert snap["more"] == 0 and snap["queued"] == 0 and snap["elapsed"] == 12


def test_only_four_subtasks_are_listed_and_the_rest_are_counted():
    todo = [(f"Step {n}", n == 1) for n in range(1, 7)]
    snap = taskbubble.snapshot(busy_app(agent=SimpleNamespace(todo=todo)), 101.0)
    assert [words for words, _ in snap["todos"]] == ["Step 1", "Step 2", "Step 3", "Step 4"]
    assert snap["more"] == 2 and snap["elapsed"] == 1


def test_waiting_requests_behind_the_current_one_are_counted():
    app = busy_app()
    app.jobs.put(("do the next thing", "", None, False))
    app.jobs.put(("and another", "during", None, True))
    app.jobs.put(None)
    app.jobs.put(("", "new chat"))
    app.jobs.put("a plain string")
    assert taskbubble.snapshot(app, 101.0)["queued"] == 2


@pytest.mark.parametrize("changes,status", [
    ({"waiting": "confirm"}, "Waiting for your permission"),
    ({"waiting": "ask"}, "Waiting for your answer"),
    ({"panel": SimpleNamespace(shown=True)}, "Paused for the settings"),
    ({"typing": 100.0}, "Paused while you type"),
    ({"paused": True}, "Paused, the mouse is yours"),
    ({"timer": "Waiting, about 5 seconds left"}, "Waiting, about 5 seconds left"),
    ({"general": "Hermes is answering"}, "Hermes is answering"),
    ({"pondering": True}, "Thinking\u2026"),
])
def test_the_status_line_follows_the_task_state(changes, status):
    assert taskbubble.snapshot(busy_app(**changes), 101.0)["status"] == status


def test_a_task_without_words_gets_a_placeholder_and_the_clock_reads_minutes_and_seconds():
    snap = taskbubble.snapshot(busy_app(doing=""), 161.0)
    assert snap["task"] == "Working on your request\u2026" and snap["elapsed"] == 61
    assert [taskbubble.clock(n) for n in (0, 7, 61, 3599)] == ["0:00", "0:07", "1:01", "59:59"]
    assert taskbubble.clock(-5) == "0:00"


def test_the_bubble_hides_safely_before_it_was_ever_drawn():
    bubble = taskbubble.TaskBubble(SimpleNamespace(unit=1.0))
    bubble.update(None)
    assert bubble.visible is False and bubble.rect is None and bubble.canvas is None
    bubble.hide()
    assert bubble.visible is False and bubble.rect is None


def test_a_long_line_is_cut_with_an_ellipsis():
    bubble = taskbubble.TaskBubble.__new__(taskbubble.TaskBubble)
    bubble.canvas = SimpleNamespace(measure=lambda text, size, wide: (len(text) * size, size))
    shown = bubble._fit("a very long task description that cannot fit", 10, 120)
    assert shown.endswith("\u2026") and len(shown) <= 12
    assert bubble._fit("short", 10, 120) == "short"
    assert bubble._fit("   ", 10, 120) == ""
