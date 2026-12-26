"""Rhythm games: finding the notes in painted frames, and pressing on time without a model."""
import contextlib
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from test_goal import control, make  # noqa: F401 - make is a fixture
from test_reflex import RECT, play  # noqa: F401 - play is a fixture
from zerodive import hands as hands_module
from zerodive.hands import Hands, Quick
from zerodive.rhythm import Lanes, Rings
from zerodive.script import BadLine, parse

HIGH, WIDE = RECT[3] - RECT[1], RECT[2] - RECT[0]
R, EARLY = 38, 0.8                           # size of a circle, and how long before its time it shows up
YS, XS = np.mgrid[:HIGH, :WIDE].astype(np.float32)


def draw(img, x, y, r, line, colour):
    """A soft-edged ring, or a disc when `line` is 0."""
    l, u, rr, b = max(int(x - r - 6), 0), max(int(y - r - 6), 0), int(x + r + 7), int(y + r + 7)
    far = np.hypot(XS[u:b, l:rr] - x, YS[u:b, l:rr] - y)
    a = np.clip((line / 2 + 0.5 - np.abs(far - r)) if line else r + 0.5 - far, 0, 1)[..., None]
    img[u:b, l:rr] = (img[u:b, l:rr] * (1 - a) + np.array(colour) * a).astype(np.uint8)


def rings_at(t, notes, gone=()):
    img = np.full((HIGH, WIDE, 3), 30, np.uint8)
    for n, (due, x, y) in reversed(list(enumerate(notes))):
        if due - EARLY < t < due + 0.05 and n not in gone:
            draw(img, x, y, R, 0, (60, 100, 190))
            draw(img, x, y, R - 2, 4, (255, 255, 255))
            draw(img, x, y, R * (1 + 3 * max(due - t, 0) / EARLY), 3, (250, 220, 120))
    return img


RINGS = [(1.2, 200, 200), (1.9, 420, 260), (2.3, 600, 400), (2.6, 604, 404), (3.1, 300, 420)]        # the fourth lies on the third


def lanes_at(t, notes, speed=460, line=500, gone=()):
    img = np.full((HIGH, WIDE, 3), 30, np.uint8)
    img[line - 10:line - 7, 240:560] = img[line + 7:line + 10, 240:560] = 130
    for n, (due, lane, long) in enumerate(notes):
        y, top = line - (due - t) * speed, line - (due + long - t) * speed
        if n not in gone and y > -10 and top < HIGH:
            img[max(int(top) - 10, 0):max(int(y) + 10, 0), 244 + lane * 80:316 + lane * 80] = (90, 190, 235)
    return img


LANES = [(1.3 + 0.3 * k, (k * 3) % 4, 0.0) for k in range(8)] + [(4.0, 1, 0.6), (4.4, 3, 0.0)]


def seen(eyes, paint, until):
    """Feed frames as they come. Which notes would be pressed, and when."""
    pressed, t = [], 0.0
    while t < until:
        for n in eyes.feed(t, paint(t)):
            if n.due <= t + 0.017:
                n.done = True
                pressed.append(n)
        t += 1 / 60
    return pressed


def test_it_finds_every_closing_ring():
    found = seen(Rings(), lambda t: rings_at(t, RINGS), 3.3)
    assert len(found) == len(RINGS), [(n.x, n.y, n.due) for n in found]
    for n, (due, x, y) in zip(found, RINGS):
        assert abs(n.due - due) < 0.035 and abs(n.x - x) < 5 and abs(n.y - y) < 5


def slowly(monkeypatch, cost):
    """Learning takes `cost` seconds more for every frame."""
    learn = Rings._learn
    monkeypatch.setattr(Rings, "_learn", lambda self, *x: (time.sleep(cost), learn(self, *x)))


def test_quick_rings_are_found_when_learning_is_slower_than_the_game(monkeypatch):
    """The rings close within 0.3 seconds, at 60 pictures a second, and it learns from one picture while two arrive. That is counted
    and not timed: a slow computer would see too few pictures of such a short ring."""
    learn, go, done = Rings._learn, threading.Semaphore(0), threading.Semaphore(0)

    def one(self, *x):
        go.acquire()
        try:
            learn(self, *x)
        finally:
            done.release()
    monkeypatch.setattr(Rings, "_learn", one)
    notes = [(0.6 + 0.4 * k, 150 + 130 * (k % 5), 160 + 90 * (k % 4)) for k in range(10)]
    eyes, pressed = Rings(apart=True), []
    for k in range(264):
        t = k / 60
        for n in eyes.feed(t, rings_at(t, [(due, x, y) for due, x, y in notes if t > due - 0.3])):
            if n.due <= t + 0.017:
                n.done = True
                pressed.append(n)
        if k % 2 and eyes.pupil and not eyes.pupil.speed:
            go.release()
            assert done.acquire(timeout=20)
        elif eyes.pupil and eyes.pupil.speed:
            eyes.pupil.thread.join(5)
    eyes.close()
    go.release()                             # the thread can end
    late = [due for due, _, _ in notes if due > 2.5]
    assert sum(any(abs(n.due - due) < 0.05 for n in pressed) for due in late) >= len(late) - 1, [round(n.due, 2) for n in pressed]


def test_a_song_that_failed_too_soon_is_still_learned(monkeypatch):
    """One note, and then the song is over. What it saw is worked out afterwards."""
    slowly(monkeypatch, 0.03)
    eyes, start = Rings(apart=True), time.perf_counter()
    while (t := time.perf_counter() - start) < 4 and not eyes.speed:
        eyes.feed(t, rings_at(t, RINGS[:1]))
        time.sleep(0.008)
    eyes.close()
    assert eyes.own and abs(eyes.radius * eyes.step - R) < 4


def test_a_known_song_is_played_from_the_first_note():
    first = Rings()
    seen(first, lambda t: rings_at(t, RINGS), 3.3)
    again = Rings()
    again.recall(first.radius, first.speed, 0.0)
    again._learn = lambda *x: pytest.fail("it knows this song")
    assert len(seen(again, lambda t: rings_at(t, RINGS), 3.3)) == len(RINGS)


def test_a_wrong_memory_of_a_song_is_dropped():
    eyes = Rings()
    eyes.recall(9.0, 900.0, 0.0)
    seen(eyes, lambda t: np.full((HIGH, WIDE, 3), 30, np.uint8), 6.5)
    assert not eyes.speed


def test_circles_that_stand_still_are_no_notes():
    def paint(t):
        img = np.full((HIGH, WIDE, 3), 30, np.uint8)
        for x in (200, 400, 600):
            draw(img, x, 300, R, 4, (255, 255, 255))
            draw(img, x, 300, 2 * R, 3, (250, 220, 120))
        return img
    assert not seen(Rings(), paint, 1.5)


def test_it_finds_falling_notes_after_the_first_few():
    eyes = Lanes(4)
    found = seen(eyes, lambda t: lanes_at(t, LANES), 4.9)
    assert len(found) >= len(LANES) - 3 and eyes.speed
    for n in found:
        due, lane, long = min(LANES, key=lambda m: abs(m[0] - n.due))
        assert n.lane == lane and abs(n.due - due) < 0.02
        assert not long or abs(n.end - due - long) < 0.03


class Pressed:
    """Takes the place of the mouse and the keys."""

    def __init__(self, count):
        self.count, self.held, self.log, self.at = count, {}, [], (0, 0)

    def move(self, x, y):
        self.at = x - RECT[0], y - RECT[1]
        return True

    def down(self, n):
        self.held[n] = 1
        self.log.append((time.perf_counter(), n, *self.at))

    def up(self, n):
        self.held.pop(n, None)

    def let_go(self):
        self.held.clear()


@pytest.mark.parametrize("line, kind", [("rhythm rings z x", "rings"), ("rhythm lanes d f j k", "lanes")])
def test_it_plays_in_real_time(play, monkeypatch, line, kind):  # noqa: F811
    start = time.perf_counter()
    paint = (lambda: rings_at(time.perf_counter() - start, RINGS)) if kind == "rings" else (lambda: lanes_at(time.perf_counter() - start, LANES))
    r = play(paint)
    monkeypatch.setattr(type(r), "BREAK", 1.5)
    quick = Pressed(2 if kind == "rings" else 4)
    r.hands.check = lambda: None
    r.hands.playing = lambda x, y, *names: contextlib.nullcontext(quick)
    result = r.do_rhythm(parse(line))
    notes = RINGS if kind == "rings" else LANES
    assert result.status == "weak" and len(quick.log) >= len(notes) - (0 if kind == "rings" else 3), (result, quick.log)
    for t, n, x, y in quick.log:
        due, a, b = min(notes, key=lambda m: abs(m[0] - (t - start)))
        assert abs(t - start - due) < 0.09
        assert np.hypot(x - a, y - b) < R if kind == "rings" else n == a
    assert kind == "lanes" or len({n for _, n, _, _ in quick.log}) == 2          # it takes turns with the two keys
    assert not quick.held


def test_without_a_song_it_says_so(play, monkeypatch):  # noqa: F811
    r = play(lambda: np.full((HIGH, WIDE, 3), 30, np.uint8))
    monkeypatch.setattr(type(r), "INTRO", 0.3)
    r.hands.check = lambda: None
    r.hands.playing = lambda x, y, *names: contextlib.nullcontext(Pressed(1))
    result = r.do_rhythm(parse("rhythm rings"))
    assert result.status == "fail" and "no notes" in result.note


def test_every_key_comes_up_again(monkeypatch):
    sent = []
    keys = SimpleNamespace(key=lambda vk, up=False: (vk, up), post=lambda *e: sent.extend(e) or True, KEYS={"z": 90, "x": 88},
                           buttons_down=lambda: False, esc_down=lambda: False)
    monkeypatch.setattr(hands_module, "keys", keys)
    hands = Hands(watch_user=False)
    with pytest.raises(RuntimeError):
        with hands.playing(5, 5, "z", "x") as quick:
            assert isinstance(quick, Quick)
            quick.down(0)
            quick.down(1)
            raise RuntimeError
    assert sorted(sent) == [(88, False), (88, True), (90, False), (90, True)]


def test_the_words_for_it():
    assert parse("rhythm rings z x").words == ("rings", "z", "x")
    assert parse("rhythm lanes d f j k").words == ("lanes", "d", "f", "j", "k")
    assert parse("rhythm rings").words == ("rings",)
    for bad in ("rhythm", "rhythm drums a b", "rhythm lanes", "rhythm lanes d", "rhythm lanes d d", "rhythm rings zz"):
        with pytest.raises(BadLine):
            parse(bad)
