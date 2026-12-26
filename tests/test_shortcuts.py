"""The summon shortcut ("Open ZeroDive"): parsing, checks, capture, and re-registering on the fly."""
import queue
import threading
import time
from types import SimpleNamespace

import pytest

from zerodive import app as app_module
from zerodive import shortcuts
from zerodive.app import App


# ------------------------------------------------------------------ parsing and formatting
@pytest.mark.parametrize("given,want", [
    ("Ctrl+Alt+Space", "Ctrl+Alt+Space"),
    ("control+option+space", "Ctrl+Alt+Space"),
    ("ALT+CTRL+J", "Ctrl+Alt+J"),
    ("Shift+Ctrl+F9", "Ctrl+Shift+F9"),
    ("win+shift+k", "Shift+Win+K"),
    ("cmd+ctrl+1", "Ctrl+Win+1"),
    ("Ctrl+Alt+,", "Ctrl+Alt+,"),
    ("Ctrl+Alt+pageup", "Ctrl+Alt+PageUp"),
    ("Ctrl+Alt+Return", "Ctrl+Alt+Enter"),
    ("F9", "F9"),
    ("Ctrl+Alt+Space+Shift", "Ctrl+Alt+Shift+Space"),
])
def test_supported_shortcuts_are_normalised(given, want):
    assert shortcuts.normalize(given) == want
    assert shortcuts.parse(want) is not None


@pytest.mark.parametrize("given", ["", None, "Ctrl", "Ctrl+Alt", "Ctrl+A+B", "Hyper+K", "Ctrl++Space", "Ctrl+Alt+", "Ctrl+Alt+Space!x", 42])
def test_nonsense_is_rejected(given):
    assert shortcuts.normalize(given) is None
    assert not shortcuts.check(given)[0]


def test_display_is_platform_spellable(monkeypatch):
    import sys
    monkeypatch.setattr(sys, "platform", "win32")
    assert shortcuts.display("Ctrl+Alt+Space") == "Ctrl + Alt + Space"
    assert shortcuts.display("Ctrl+Win+J") == "Ctrl + Win + J"
    assert shortcuts.display("not a key") == "not a key"


def test_default_is_usable_and_free():
    assert shortcuts.DEFAULT_SUMMON == "Ctrl+Alt+Space"
    assert shortcuts.check(shortcuts.DEFAULT_SUMMON) == (True, "")


@pytest.mark.parametrize("spec,mention", [
    ("Ctrl+Alt+G", "microphone"),
    ("Control+Option+G", "microphone"),
    ("Ctrl+Alt+Shift+G", "keyboard bar"),
    ("Win+L", "reserved"),
    ("Alt+Tab", "reserved"),
    ("Ctrl+Alt+Delete", "reserved"),
])
def test_fixed_and_reserved_shortcuts_are_refused(spec, mention):
    ok, problem = shortcuts.check(spec)
    assert not ok and mention in problem.lower()


@pytest.mark.parametrize("spec", ["A", "Shift+A", "Ctrl+Shift", "1"])
def test_need_a_real_modifier_or_a_function_key(spec):
    ok, problem = shortcuts.check(spec)
    assert not ok
    assert ok is False


@pytest.mark.parametrize("spec", ["Ctrl+J", "Alt+Space", "Ctrl+Shift+Space", "F9", "Shift+F9", "Ctrl+Alt+Shift+K", "Win+Shift+S"])
def test_reasonable_choices_are_accepted(spec):
    assert shortcuts.check(spec) == (True, "")


# ------------------------------------------------------------------ reading a key press
@pytest.mark.parametrize("keysym,want", [
    ("space", "Space"), ("Return", "Enter"), ("BackSpace", "Backspace"), ("Prior", "PageUp"), ("Next", "PageDown"),
    ("Up", "Up"), ("Tab", "Tab"), ("f5", "F5"), ("F12", "F12"), ("a", "A"), ("Z", "Z"), ("7", "7"),
    ("comma", ","), ("period", "."), ("slash", "/"), ("bracketleft", "["), ("minus", "-"), ("equal", "="),
])
def test_keysyms_become_tokens(keysym, want):
    assert shortcuts.key_from_keysym(keysym) == want


@pytest.mark.parametrize("keysym", ["Control_L", "Shift_R", "Alt_L", "Win_L", "dead", "BackSpaceX", "", "F25"])
def test_other_keysyms_are_not_keys(keysym):
    assert shortcuts.key_from_keysym(keysym) is None


def test_a_pressed_combination_becomes_a_shortcut():
    assert shortcuts.from_pressed(["Ctrl", "Alt"], "space") == ("Ctrl+Alt+Space", "")
    assert shortcuts.from_pressed(["alt", "ctrl"], "j") == ("Ctrl+Alt+J", "")
    assert shortcuts.from_pressed([], "f9") == ("F9", "")
    assert shortcuts.from_pressed(["Shift"], "F9") == ("Shift+F9", "")
    # A bare letter is refused, with a reason.
    spec, problem = shortcuts.from_pressed([], "a")
    assert spec is None and "Hold Ctrl" in problem
    # The microphone shortcut cannot be taken over.
    spec, problem = shortcuts.from_pressed(["Ctrl", "Alt"], "g")
    assert spec is None and "microphone" in problem
    # A key that is not supported.
    spec, problem = shortcuts.from_pressed(["Ctrl"], "Shift_L")
    assert spec is None and problem


# ------------------------------------------------------------------ summoning the bar
def fake_app():
    app = App.__new__(App)
    calls = []
    app.calls = calls
    app.closing, app.busy, app.waiting, app.screen_reader = False, False, "", False
    app.panel = SimpleNamespace(shown=True, close=lambda: calls.append("panel.close"))
    app.x, app.y, app.home, app.away = 10, 10, (500, 14), True
    app.ear = SimpleNamespace(on=False)
    app.typing = 0.0

    def home():
        app.x, app.y, app.away = app.home[0], app.home[1], False
        calls.append("home")

    app._go_home = home
    app.root = SimpleNamespace(deiconify=lambda: calls.append("deiconify"), lift=lambda: calls.append("lift"),
                               attributes=lambda *a: calls.append("topmost"), focus_force=lambda: calls.append("root.focus"))
    app._partial = lambda t: calls.append(("partial", t))
    app._reachable = lambda: calls.append("reachable")
    app._type_here = lambda: calls.append("type_here")
    app._show_status = lambda: calls.append("status")
    app._announce = lambda *a: calls.append("announce")
    app.toggle_mic = lambda: (setattr(app.ear, "on", True), calls.append("toggle_mic"))
    return app


def test_summon_opens_bar_home_starts_listening_and_types():
    a = fake_app()
    App._summon(a)
    assert a.calls[0] == "panel.close"
    assert "home" in a.calls and "type_here" in a.calls and "toggle_mic" in a.calls
    assert a.calls.index("home") < a.calls.index("type_here") < a.calls.index("toggle_mic")
    assert (a.x, a.y) == a.home and a.away is False and a.typing > 0 and a.ear.on is True
    assert a.calls[-1] == "status"


def test_summon_keeps_the_microphone_alone_when_listening_or_busy():
    a = fake_app()
    a.ear.on = True
    App._summon(a)
    assert "toggle_mic" not in a.calls and "type_here" in a.calls
    for busy, waiting in ((True, ""), (False, "confirm"), (False, "ask")):
        a = fake_app()
        a.busy, a.waiting = busy, waiting
        App._summon(a)
        assert "toggle_mic" not in a.calls and "type_here" in a.calls


# ------------------------------------------------------------------ changing it while running
def make_hotkey_app(monkeypatch, reject=()):
    calls = []

    def fake_hotkey(pressed, shifted, taken, summon=None, spec="", report=None, stop=None):
        calls.append(spec)
        ok = spec not in reject
        if report:
            report(ok, "" if ok else f"{shortcuts.display(spec)} is already used by another program or Windows.")
        while not stop.is_set():
            time.sleep(0.005)

    monkeypatch.setattr(app_module.desktop, "hotkey", fake_hotkey)
    a = App.__new__(App)
    a.ui = queue.Queue()
    a.hotkey_spec, a.hotkey_ok, a.hotkey_problem = shortcuts.DEFAULT_SUMMON, True, ""
    a._hotkey_stop, a._hotkey_thread = None, None
    a.saved, a.added = [], []
    a._save = lambda **kw: a.saved.append(kw)
    a._add = lambda kind, text, *rest: a.added.append((kind, text))
    a._announce = lambda *rest: None
    a.calls = calls
    return a


def pump(a, done_when, timeout=3.0):
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        while not a.ui.empty():
            a.ui.get_nowait()()
        if done_when():
            return True
        time.sleep(0.01)
    return False


def test_hotkey_can_be_changed_and_is_saved(monkeypatch):
    a = make_hotkey_app(monkeypatch)
    got = []
    App.set_hotkey(a, "Control+Alt+J", lambda ok, msg: got.append((ok, msg)))
    assert pump(a, lambda: got)
    assert got[0][0] is True and "Ctrl + Alt + J" in got[0][1]
    assert a.hotkey_spec == "Ctrl+Alt+J" and a.hotkey_ok is True
    assert a.saved == [{"hotkey": "Ctrl+Alt+J"}]
    assert a.calls == ["Ctrl+Alt+J"]
    App._stop_hotkeys(a)


def test_a_refused_hotkey_keeps_the_old_one(monkeypatch):
    a = make_hotkey_app(monkeypatch, reject={"Ctrl+Alt+K"})
    got = []
    App.set_hotkey(a, "Control+Alt+K", lambda ok, msg: got.append((ok, msg)))
    assert pump(a, lambda: got)
    assert pump(a, lambda: len(a.calls) >= 2)
    assert got[0][0] is False and "already used" in got[0][1]
    assert a.hotkey_spec == shortcuts.DEFAULT_SUMMON and a.saved == []
    assert a.calls == ["Ctrl+Alt+K", shortcuts.DEFAULT_SUMMON]      # tries the new one, restores the old one
    assert pump(a, lambda: a.hotkey_ok is True)
    App._stop_hotkeys(a)


def test_unsupported_or_fixed_shortcuts_fail_before_any_registration(monkeypatch):
    a = make_hotkey_app(monkeypatch)
    got = []
    App.set_hotkey(a, "Ctrl+Alt+G", lambda ok, msg: got.append((ok, msg)))
    assert got and got[0][0] is False and "microphone" in got[0][1]
    got.clear()
    App.set_hotkey(a, "NotAKey", lambda ok, msg: got.append((ok, msg)))
    assert got and got[0][0] is False
    assert a.calls == [] and a._hotkey_thread is None


def test_pausing_while_capturing_releases_and_restores_the_shortcuts(monkeypatch):
    a = make_hotkey_app(monkeypatch)
    a._hotkey_thread = None
    App._listen_hotkeys(a, "Ctrl+Alt+Space")
    assert pump(a, lambda: a._hotkey_thread is not None and a._hotkey_thread.is_alive())
    first = a._hotkey_thread
    App.pause_hotkeys(a)
    assert a._hotkey_thread is None and not first.is_alive() and a.calls == ["Ctrl+Alt+Space"]
    App.resume_hotkeys(a)
    assert pump(a, lambda: a._hotkey_thread is not None and a._hotkey_thread.is_alive())
    assert a.calls == ["Ctrl+Alt+Space", "Ctrl+Alt+Space"]
    App._stop_hotkeys(a)


def test_changing_to_the_same_shortcut_is_a_no_op(monkeypatch):
    a = make_hotkey_app(monkeypatch)
    got = []
    App.set_hotkey(a, "control+alt+space", lambda ok, msg: got.append((ok, msg)))
    assert got and got[0][0] is True and "already the shortcut" in got[0][1]
    assert a.calls == [] and a.saved == []
