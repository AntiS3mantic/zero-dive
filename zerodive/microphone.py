"""Which microphone ZeroDive listens to.

A plugged-in headset should win over the built-in microphone of the laptop or PC, even when Windows keeps the
built-in one as its default recording device. The choice is made every time the microphone is opened (device
list refreshed first), because a headset can be plugged in after ZeroDive started. Windows lists every
microphone under several host APIs (MME, DirectSound, WASAPI, ...); MME is tried first because it accepts
16 kHz on every device, while WASAPI refuses 16 kHz when a device runs at 48 kHz.
"""
from __future__ import annotations

HEADSET_WORDS = (
    "headset", "headphone", "headphones", "earphone", "earphones", "earbud", "earbuds", "airpod", "airpods",
    "buds", "hands-free", "hands free", "handsfree", "bluetooth", "wireless", "jabra", "plantronics",
    "logitech", "hyperx", "steelseries", "razer", "corsair", "sennheiser", "bose", "beats", "gaming",
    "usb audio", "usb pnp", "usb mic", "usb headset", "usb microphone",
)
# Inputs that are not a microphone anyone talks into: they only repeat what the PC plays, or take a cable.
NOT_MIC_WORDS = ("stereo mix", "what u hear", "loopback", "wave out", "line in", "aux in", "auxiliary", "mixed output")
HOST_ORDER = ("MME", "Windows DirectSound", "Windows WASAPI", "Windows WDM-KS")


def is_headset(name: str) -> bool:
    """Does this device name sound like a headset (or a plugged USB headset microphone)?"""
    low = str(name or "").lower()
    return any(word in low for word in HEADSET_WORDS)


def is_microphone(name: str) -> bool:
    """Could somebody talk into it? A stereo mix or a loopback is not a microphone, unless it calls itself a headset."""
    low = str(name or "").lower()
    return is_headset(name) or not any(word in low for word in NOT_MIC_WORDS)


def rank(devices, default_input=None, hostapis=None, prefer: str = "") -> list[int]:
    """Input-capable device indices, best first.

    Order: a device named by `prefer` (e.g. from ZERODIVE_MIC), then headset microphones, then the system's
    default input, then other microphones; stereo mixes and loopbacks come last. Inside one group the host
    APIs are tried in HOST_ORDER, then device order as listed."""
    hostapis = list(hostapis or [])

    def name(i: int) -> str:
        return str(devices[i].get("name") or "")

    def api(i: int) -> int:
        try:
            host = str(hostapis[int(devices[i].get("hostapi", -1))])
        except (IndexError, ValueError, TypeError):
            host = ""
        return HOST_ORDER.index(host) if host in HOST_ORDER else len(HOST_ORDER)

    def tier(i: int) -> int:
        n = name(i)
        if prefer and prefer.lower() in n.lower():
            return -1
        if not is_microphone(n):
            return 3
        if is_headset(n):
            return 0
        return 1 if i == default_input else 2

    inputs = [i for i, d in enumerate(devices) if int(d.get("max_input_channels") or 0) > 0]
    return sorted(inputs, key=lambda i: (tier(i), api(i), i))


def open_input(sd, callback, rate: int, block: int, prefer: str = "", refresh: bool = True):
    """Open and start a mono float32 input stream at `rate` on the best microphone available now.

    `sd` is the sounddevice module (injectable for tests). PortAudio's device list is refreshed first unless
    `refresh` is False (a speech clip is playing), so a headset plugged in since the last time is seen. The
    ranked microphones are tried in turn; if none is listed or none opens, the system default device is tried.
    Returns (stream, device name); raises when even the default cannot be opened."""
    if refresh:
        try:
            sd._terminate()
            sd._initialize()
        except Exception:  # noqa: BLE001 - a backend or a stand-in without these helpers
            pass
    try:
        devices = list(sd.query_devices())
        hostapis = [str(h.get("name", "")) for h in sd.query_hostapis()]
        default = sd.default.device[0]
        default = default if isinstance(default, int) and default >= 0 else None
    except Exception:  # noqa: BLE001 - no listing: the default device is the only way
        devices, hostapis, default = [], [], None

    def make(device=None):
        return sd.InputStream(device=device, samplerate=rate, blocksize=block, channels=1, dtype="float32", callback=callback)

    for i in rank(devices, default, hostapis, prefer):
        stream = None
        try:
            stream = make(i)
            stream.start()
            return stream, str(devices[i].get("name") or i)
        except Exception:  # noqa: BLE001 - this microphone cannot be opened; try the next one
            if stream is not None:
                try:
                    stream.close()
                except Exception:  # noqa: BLE001
                    pass
    stream = make(None)
    try:
        stream.start()
    except Exception:
        try:
            stream.close()
        except Exception:  # noqa: BLE001
            pass
        raise
    return stream, "default"
