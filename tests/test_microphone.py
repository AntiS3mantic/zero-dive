"""Which microphone ZeroDive opens: a plugged-in headset first, the system default next, never a loopback
if a real microphone works; plus the floating close button's place above the bar."""
import sys
import types

from zerodive import microphone, voice
from zerodive.app import App

HOSTS = ["MME", "Windows DirectSound", "Windows WASAPI", "Windows WDM-KS"]


def dev(name, api, inputs=2):
    return {"name": name, "hostapi": api, "max_input_channels": inputs, "default_samplerate": 48000.0}


# index:  0 sound mapper, 1 Realtek MME, 2 headset MME, 3 speakers (no input), 4 Realtek DirectSound,
#         5 headset DirectSound, 6 headset WASAPI, 7 Realtek WASAPI, 8 stereo mix
DEVICES = [
    dev("Microsoft Sound Mapper - Input", 0),
    dev("Microphone (Realtek(R) Audio)", 0),
    dev("Headset Microphone (Jabra Evolve2 65)", 0),
    dev("Speakers (Realtek(R) Audio)", 0, inputs=0),
    dev("Microphone (Realtek(R) Audio)", 1),
    dev("Headset Microphone (Jabra Evolve2 65)", 1),
    dev("Headset Microphone (Jabra Evolve2 65)", 2),
    dev("Microphone (Realtek(R) Audio)", 2),
    dev("Stereo Mix (Realtek(R) Audio)", 2),
]


def test_a_plugged_headset_microphone_wins_over_the_builtin_one():
    order = microphone.rank(DEVICES, default_input=1, hostapis=HOSTS)
    assert order[:4] == [2, 5, 6, 1]                 # headset on MME, DirectSound, WASAPI; then the default built-in microphone
    assert 3 not in order                            # an output-only device is never opened for input
    assert order[-1] == 8                            # a stereo mix is the last resort


def test_without_a_headset_the_default_microphone_is_used_as_before():
    plain = [d for d in DEVICES if "Headset" not in d["name"]]
    order = microphone.rank(plain, default_input=1, hostapis=HOSTS)
    assert order[0] == 1 and plain[order[0]]["name"] == "Microphone (Realtek(R) Audio)"   # the system default, on MME
    assert order[-1] == plain.index(DEVICES[8])      # Stereo Mix last, even though WASAPI lists it too


def test_a_real_microphone_beats_a_stereo_mix_even_when_the_mix_is_the_default():
    order = microphone.rank(DEVICES, default_input=8, hostapis=HOSTS)
    assert order[0] == 2 and order[-1] == 8


def test_a_chosen_microphone_name_always_wins():
    devices = DEVICES + [dev("Microphone (Yeti Nano)", 2)]
    order = microphone.rank(devices, default_input=1, hostapis=HOSTS, prefer="Yeti")
    assert order[0] == len(devices) - 1
    order = microphone.rank(devices, default_input=1, hostapis=HOSTS, prefer="Array")
    assert order[0] == 2                             # no match: the headset still comes first


def test_headset_names_it_recognizes():
    for name in ("Headset Microphone (Jabra)", "AirPods Pro", "WH-1000XM5 Hands-Free AG Audio", "Microphone (USB Audio Device)",
                 "Pixel Buds", "Logitech G733 Gaming Headset"):
        assert microphone.is_headset(name), name
    for name in ("Microphone (Realtek(R) Audio)", "Microphone Array (Realtek(R) Audio)", "Stereo Mix", "Line In"):
        assert not microphone.is_headset(name), name
    assert microphone.is_microphone("Microphone Array (Realtek)") and not microphone.is_microphone("Stereo Mix (Realtek)")
    assert not microphone.is_microphone("What U Hear") and microphone.is_microphone("Headset Microphone")


class FakeStream:
    def __init__(self, device, fail):
        self.device, self.fail, self.started, self.closed = device, fail, False, False

    def start(self):
        if self.fail:
            raise RuntimeError("Invalid sample rate")
        self.started = True

    def close(self):
        self.closed = True


class FakeSD:
    def __init__(self, devices=None, default=1, failing=(), listing=True):
        self.devices, self.failing, self.listing = devices if devices is not None else DEVICES, set(failing), listing
        self.tries, self.refreshed, self.streams = [], [], []
        self.default = types.SimpleNamespace(device=[default, 0])
        self.InputStream = self._input

    def _input(self, device=None, **kw):
        self.tries.append(device)
        assert kw["samplerate"] == voice.RATE and kw["channels"] == 1 and kw["blocksize"] == voice.BLOCK and kw["dtype"] == "float32"
        s = FakeStream(device, device in self.failing)
        self.streams.append(s)
        return s

    def query_devices(self):
        if not self.listing:
            raise RuntimeError("listing failed")
        return self.devices

    def query_hostapis(self):
        return [{"name": h} for h in HOSTS]

    def _terminate(self):
        self.refreshed.append("terminate")

    def _initialize(self):
        self.refreshed.append("initialize")


def test_opening_tries_the_headset_first_and_refreshes_the_device_list():
    sd = FakeSD(default=1)
    stream, name = microphone.open_input(sd, lambda *_: None, voice.RATE, voice.BLOCK)
    assert sd.tries == [2] and stream.started and name == "Headset Microphone (Jabra Evolve2 65)"
    assert sd.refreshed == ["terminate", "initialize"]


def test_a_headset_that_will_not_open_falls_back_to_the_next_microphone():
    sd = FakeSD(default=1, failing={2, 5, 6})        # all three host API entries of the headset refuse 16 kHz
    stream, name = microphone.open_input(sd, lambda *_: None, voice.RATE, voice.BLOCK)
    assert sd.tries[:4] == [2, 5, 6, 1] and stream.started and name == "Microphone (Realtek(R) Audio)"
    assert all(s.closed for s in sd.streams[:-1])    # the ones that failed are closed again


def test_when_nothing_listed_opens_the_system_default_is_tried_last():
    sd = FakeSD(default=1, failing={2, 5, 6, 1, 0, 4, 7, 8})
    stream, name = microphone.open_input(sd, lambda *_: None, voice.RATE, voice.BLOCK)
    assert sd.tries[-1] is None and stream.started and name == "default"
    sd = FakeSD(default=1, failing={2, 5, 6, 1, 0, 4, 7, 8, None})
    try:
        microphone.open_input(sd, lambda *_: None, voice.RATE, voice.BLOCK)
        raise AssertionError("opening should have failed")
    except RuntimeError as e:
        assert "Invalid sample rate" in str(e)
    assert sd.streams[-1].closed


def test_without_a_device_listing_the_default_is_used():
    sd = FakeSD(listing=False)
    stream, name = microphone.open_input(sd, lambda *_: None, voice.RATE, voice.BLOCK)
    assert sd.tries == [None] and name == "default" and stream.started


def test_no_refresh_while_a_speech_clip_is_playing():
    sd = FakeSD(default=1)
    microphone.open_input(sd, lambda *_: None, voice.RATE, voice.BLOCK, refresh=False)
    assert sd.refreshed == [] and sd.tries == [2]


def test_the_ear_opens_the_chosen_microphone(monkeypatch):
    calls = []

    class Stream:
        def start(self): calls.append("start")
        def stop(self): calls.append("stop")
        def close(self): calls.append("close")

    def fake_open(sd, callback, rate, block, prefer="", refresh=True):
        calls.append(("open", sd.__name__, rate, block, prefer, refresh))
        return Stream(), "Headset Microphone (Jabra Evolve2 65)"

    fake_sd = types.ModuleType("sounddevice")
    monkeypatch.setitem(sys.modules, "sounddevice", fake_sd)
    monkeypatch.setattr(voice.microphone, "open_input", fake_open)
    monkeypatch.setattr(voice, "CONFIG", {"ZERODIVE_MIC": "Jabra"})
    live = types.SimpleNamespace(want=lambda on: calls.append(("live", on)))
    ear = voice.Ear(lambda *a: None, live=live)
    ear.open()
    assert ear.on and ear.device == "Headset Microphone (Jabra Evolve2 65)"
    assert calls[0] == ("open", "sounddevice", 16000, 512, "Jabra", not voice._PLAYING)
    assert ("live", True) in calls
    ear.close()
    assert not ear.on and "stop" in calls and "close" in calls


# --- the floating close button --------------------------------------------------------------------
def test_the_close_button_floats_above_the_bar_and_inside_the_painted_margin():
    app = App.__new__(App)
    app.unit, app.x, app.y, app.wide = 2.25, 1000, 300, 676
    px = lambda n: round(n * app.unit)
    cx, cy = App._close_at(app)
    assert app.x < cx < app.x + app.wide
    assert cx + px(10) <= app.x + app.wide              # the whole disc is inside the bar's right edge
    assert cy + px(10) <= app.y                         # ... and above the bar body, not on top of it
    assert cy - px(10) >= app.y - px(22)                # ... and inside the top margin of the painted backdrop
    assert px(9) > px(11) * 0.7071                      # the dark disc hides the square corners of its window
