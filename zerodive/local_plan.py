"""Run a small set of independent, verified reactions on the foreground screen.

The only way out to the desktop is Runner.run. No background input thread:
all rules share each reading, and each input invalidates that reading.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, TYPE_CHECKING

from .eyes import ACTIONABLE, Control, Scene, labels
from .result import Miss, Result
from .script import Action, Target
from .verification import number_in

if TYPE_CHECKING:
    from .runner import Runner


def _words(text: str) -> str:
    return " ".join(text.casefold().split())


@dataclass
class Reaction:
    case: Action
    target: Control
    initial: tuple | None
    proof: tuple
    key: tuple
    due: float
    fired: bool = False
    verified: bool = False


class LocalPlan:
    def __init__(self, runner: Runner, action: Action, clock: Callable[[], float]):
        self.r, self.action, self.clock = runner, action, clock
        self.task, self.baseline = runner.task, runner.seen
        self.progress = runner._reactions
        self.rules: list[Reaction] = []
        self.current: Reaction | None = None

    def _control(self, t: Target, scene: Scene, *, reading=False, roles=()) -> Control | None:
        if t.id is not None:
            old = self.baseline.by_id(t.id)
            if not old:
                raise Miss(f"no #{t.id} in the original list")
            if old.key:
                found = [c for c in scene.controls if c.key == old.key and c.role == old.role]
            else:
                found = [c for c in scene.controls if c.role == old.role and c.name == old.name
                         and c.auto_id == old.auto_id]
            if not reading:
                found = [c for c in found if c.name == old.name]
        else:
            found = [c for c in scene.controls if _words(c.name) == _words(t.name)]
        # Chrome also exposes a button's caption as a separate StaticText.
        found = [c for c in found if (not roles or c.role in roles) and self.r._in_scope(scene, c, t.near)]
        if reading and t.name and len(found) > 1:
            controls = [c for c in found if c.role in ACTIONABLE]
            if controls and all(c.role == "text" or c in controls for c in found):
                found = controls
        if len(found) > 1:
            raise Miss(f"ambiguous target {t}. Name its row with by")
        return found[0] if found else None

    def _target(self, step: Action, scene: Scene) -> Control:
        valid = ("edit", "combobox") if step.verb == "type" else (
            "button", "link", "menuitem", "checkbox", "radio", "tab", "listitem")
        c = self._control(step.target, scene, roles=valid)
        if not c:
            raise Miss(f"the input needs one visible {step.verb} target: {step.target}")
        if step.verb == "type" and (not c.key or self.r._is_command_line(scene)):
            raise Miss("a plan can only type in an identifiable form field")
        return c

    def _reading(self, case: Action, scene: Scene) -> Control | None:
        # Newly appearing messages must be independent of text we just entered.
        if case.words[0] in ("there", "gone") and case.target.name:
            scene = self.r._without_own(scene)
        return self._control(case.target, scene, reading=True)

    def _ready(self, rule: Reaction, scene: Scene) -> bool:
        case = rule.case
        c = self._reading(case, scene)
        if case.words[0] == "there":
            return c is not None
        if case.words[0] == "gone":
            return c is None and not scene.truncated
        return self.r._condition(case, c, rule.initial)

    def _verified(self, rule: Reaction, scene: Scene) -> bool:
        check = rule.case.verify
        if check.words[0] == "value":
            c = self._control(check.target, scene, reading=True)
            return bool(c and self.r._value_matches(check, c))
        return self.r.receipt(check, scene)

    @staticmethod
    def _moves_along(button: Control, reading: Control) -> bool:
        """A button with the live price on it, next to that price."""
        now = number_in(reading.value) if reading.value else number_in(reading.name)
        if not now:
            return False
        return any(abs(float(x.replace(",", "")) - float(now)) <= abs(float(now)) * 0.02 for x in re.findall(r"\d[\d,]*\.\d+", button.name))

    def _prepare(self) -> None:
        base = self.baseline
        if not base or not base.window or not base.readable:
            raise Miss("the plan needs a readable foreground window")
        deadline = self.clock() + self.action.amount
        if self.r.deadline is not None:
            deadline = min(deadline, self.r.deadline)
        if self.r.changes.window is None:
            self.r.changes.observe(base, self.clock())
        for case in self.action.cases:
            if reason := self.r.instructions.conflict(case.then, base):
                raise Miss(reason)
            target = self._target(case.then, base)
            c = self._reading(case, base)
            how = case.words[0]
            if how == "there" and c or how in ("gone", "changes") and not c:
                raise Miss(f"the baseline does not establish a new event for {case.target}")
            if how == "gone" and base.truncated:
                raise Miss("the baseline is incomplete")
            if case.then.verb == "click" and how in ("<", ">", "<=", ">=") and c and self._moves_along(target, c):
                raise Miss(f'"{target.name[:60]}" has a number that will change together with what you watch, so this button will not be the same one then. '
                           "Get everything ready now, such as opening the form and filling in the limit, and watch with a last button that has no such number")
            initial = (f"{c.name} {c.value}".strip(), c.state) if c else None
            proof = self.r.check_key(case.verify, base)
            # The time limit and the wording of a receipt are not part of the
            # identity. Rewriting either must not grant another input.
            trigger = self.r.check_key(case, base)
            key = (base.window.hwnd, trigger, self.r._field_key(base, target), case.then.verb)
            if any(old.key == key or old.proof == proof for old in self.rules):
                raise Miss("duplicate condition or verification")
            previous = self.progress.get(key)
            if previous and (previous.proof != proof or previous.case.then.text != case.then.text):
                raise Miss("a repeat of this plan cannot change its input or required proof")
            rule = Reaction(case, target, initial, proof, key, deadline)
            if previous:
                rule.due = min(previous.due, deadline)
                rule.fired, rule.verified = previous.fired, previous.verified
            if not rule.fired and self._verified(rule, base):
                raise Miss("the proposed proof was already visible. Check the existing result first")
            self.rules.append(rule)
        for rule in self.rules:
            self.progress[rule.key] = rule
            self.r._exact_checks.add(rule.proof)
            if not rule.verified:
                self.r.checks[rule.proof] = rule.case.verify.raw

    def _screen(self) -> Scene:
        self.r.hands.check()
        scene = self.r.eyes.scene()
        self.r._same_window(scene)
        if (self.r.hands.meddled or self.r.task != self.task or self.r.seen is not self.baseline or self.r._reactions is not self.progress
                or not scene.readable):
            raise Miss("the request, user input or screen changed during the plan")
        if scene.truncated:
            raise Miss("the plan needs a complete list to distinguish similar controls")
        self.r.changes.observe(scene, self.clock())
        if any(not rule.verified and self.clock() >= rule.due for rule in self.rules):
            raise Miss("plan timed out. Inspect remaining results without repeating inputs")
        return scene

    def place(self) -> tuple[Control, Scene]:
        scene = self._screen()
        return self._target(self.current.case.then, scene), scene

    def check_input(self, control: Control, *, focused=False) -> None:
        """Called again by the runner after any permission wait and before input."""
        rule = self.current
        scene = self._screen()
        step = rule.case.then
        c = self._target(step, scene)
        if (not c.enabled or self.r._busy(scene) or c.rect != control.rect or c.key != control.key or c.name != control.name
                or c.key != rule.target.key or c.name != rule.target.name or c.role != rule.target.role
                or focused and not c.focused or not self._ready(rule, scene) or self._verified(rule, scene)):
            raise Miss("the target, condition or confirmation changed before input")
        if reason := self.r.instructions.conflict(step, scene):
            raise Miss(reason)

    def _dispatch(self, rule: Reaction, scene: Scene) -> Result:
        step, original = rule.case.then, rule.target
        target = self._target(step, scene)
        if (not target.enabled or target.role != original.role or target.name != original.name
                or original.key and target.key != original.key
                or not step.target.near and labels(self.baseline.controls).get(original.id) != labels(scene.controls).get(target.id)):
            raise Miss(f"the original row or control for {step.target} changed")
        if message := self.r.watch.check(step):
            raise Miss(message)
        self.current = rule
        if self.r.workflow:
            # A different instance may have resumed this request during a long wait.
            self.r.workflow.save()
        self.check_input(target)
        # Reserve before dispatch. Even an interrupted result may have reached the app.
        rule.fired = True
        self.r._plan = self
        try:
            return self.r.run(step)
        finally:
            self.r._plan = None
            self.current = None

    def run(self) -> Result:
        self._prepare()
        try:
            result = self._watch()
        except Miss as e:
            result = Result("fail", str(e), look=True)
        if not result.proves:
            # An input can be interrupted after dispatch. An uncertain action
            # needs a check, even when another condition never fired at all.
            states = [f"{n} " + ("verified" if rule.verified else "attempted, check first" if rule.fired else "waiting")
                      for n, rule in enumerate(self.rules, 1)]
            result.note = " / ".join(states) + ". " + result.note
        return result

    def _watch(self) -> Result:
        while True:
            scene = self._screen()
            ready = []
            for rule in self.rules:
                if rule.verified:
                    continue
                if self._verified(rule, scene):
                    if not rule.fired:
                        raise Miss("the result appeared before input. Reconcile the existing result first")
                    self.r.checks.pop(rule.proof, None)
                    rule.verified = True
                elif not rule.fired and self._ready(rule, scene):
                    ready.append(rule)
            if all(rule.verified for rule in self.rules):
                return Result("ok", f"verified all {len(self.rules)} results", proves=True, after="list")
            if ready:
                # One input at a time. A simultaneous signal must still be true
                # on a fresh reading, including after a permission prompt.
                result = self._dispatch(min(ready, key=lambda rule: rule.due), scene)
                if not result.go_on:
                    return result
            else:
                self.r.hands.sleep(0.03)
