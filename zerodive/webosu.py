"""Recognize a direct play request on the active web osu! standard tab."""
import re

from .undo import BROWSERS


def title_matches(title):
    return bool(re.match(r"^(?:wosu!|web\s*osu!?)(?:$|\s+[-–—|])", title.strip(), re.I))


def active(scene):
    window = scene.window
    if not window or window.exe.lower() not in BROWSERS or not title_matches(window.title):
        return False
    if scene.focused and scene.focused.role in ("edit", "combobox"):
        return False
    # Ignore background tab names and documents embedded in a different site.
    documents = [c for c in scene.controls if c.role == "document" and c.name]
    return not documents or any(title_matches(c.name) for c in documents)


def installed(scene):
    """The osu! program itself is in front. It reports no controls, so only the picture tells a menu from a running song."""
    return bool(scene.window) and (scene.window.exe or "").lower() == "osu!.exe"


HINT = ("The game on the screen is osu!, and this PC plays its songs by itself. When the user wants it played, write rhythm rings z x (with other keys if they named some), never play. "
        "If the picture shows a pause, a failed song or a menu, click what starts the song (Retry, Continue, or the song) and write rhythm rings z x right behind it, in the same reply. "
        "Only when notes fall in columns, as in osu!mania, it is rhythm lanes with the key of every column.")


def menu_visible(scene):
    """A visible menu needs a choice before any notes can appear."""
    return any(c.role in ("button", "menuitem") and c.enabled and
               c.name.strip().lower() in ("retry", "resume", "select song", "start game", "play beatmap")
               for c in scene.controls)


def requested(task):
    words = " ".join(re.sub(r"[^a-z0-9']+", " ", task.lower()).split())
    return bool(re.fullmatch(
        r"(?:(?:hey|yeah|okay|ok|zero ?dive|now|please) )*"
        r"(?:(?:(?:can|could|would|will) you|i (?:want|need) you to) )?(?:please )?"
        r"(?:start playing|play|keep playing) "
        r"(?:(?:(?:this|the|that) )?(?:(?:web ?|w)?osu(?: standard)?(?: game)?|game|song|map|beatmap)"
        r"|this(?: one)?|it)(?: for me)?(?: from the (?:start|beginning|first note))?(?: please)?", words))
