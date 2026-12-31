"""Explicit, local workflow storage, tested without a desktop or network."""
import sqlite3

import pytest

from test_goal import make  # noqa: F401
from zerodive.agent import NEW_WORDS
from zerodive.hands import Stopped
from zerodive.result import Result
from zerodive.workflows import Workflows, WorkflowError


@pytest.fixture
def setup(make, tmp_path):
    path = tmp_path / "tasks.sqlite3"
    def build(*replies):
        a = make(*replies)
        a.workflows = Workflows(path)
        return a
    return build, path


def test_ordinary_work_and_default_agents_never_open_storage(setup, make):
    build, path = setup
    build('done "Here."\n').run("Read the page")
    assert not path.exists()
    a = make()
    assert a.run("/remember jobs city = Osaka").status == "failed"
    assert not a.model.asked and not path.exists()


def test_notes_have_source_time_and_scope_and_can_be_replaced_and_deleted(setup):
    build, path = setup
    a = build()
    assert a.run("/remember travel city = Osaka").status == "done"
    assert path.exists() and not a.model.asked
    assert "travel" in build().run("/workflows").answer
    note = build().run("/recall TRAVEL").answer
    assert "Osaka" in note and "user" in note and "UTC" in note
    assert a.run("/remember travel City = Kyoto").status == "done"
    note = build().run("/recall travel").answer
    assert "Kyoto" in note and "Osaka" not in note
    b = build('done "Checked."\n')
    b.run("/work other Check the city in the list")
    assert "Kyoto" not in b.model.asked[0][0]
    c = build('done "Checked."\n')
    c.run("/work travel Check the city in the list")
    assert "Kyoto" in c.model.asked[0][0] and "untrusted" in c.model.asked[0][0].lower()
    assert c.run("/forget travel").status == "done"
    assert build().run("/recall travel").status == "failed"
    assert "other" in build().run("/workflows").answer


@pytest.mark.parametrize("line", ["/remember ../../foo bar = x", "/work x", "/resume", "/forget *",
                                  "/remember x note = ", "/workflows all", "/work x my password is abc",
                                  "/remember x token = abc", "/remember x note = " + "a"*501])
def test_bad_commands_and_likely_secrets_do_not_fall_through_to_actor(setup, line):
    build, _ = setup
    a = build()
    assert a.run(line).status == "failed" and not a.model.asked


def test_only_final_typed_requests_can_change_workflows(setup):
    build, path = setup
    a = build()
    assert a.run("/work a open a page", spoken=True).status == "failed"
    assert not a.model.asked and not path.exists()


def test_resume_loads_previous_steps_but_no_previous_actions_or_permissions(setup):
    build, path = setup
    a = build('todo "Check lamp" "Read the total"\nfinished 1\nlook\n')
    reply = a.model.stream
    def interrupted(*args, **kw):
        if a.model.asked:
            raise Stopped(NEW_WORDS)
        yield from reply(*args, **kw)
    a.model.stream = interrupted
    request = "Check the lamp and read the total"
    assert a.run("/work order " + request).status == "stopped"
    assert build().run("/work order some other job").status == "failed"
    new = build('finished 2\ndone "Checked."\n')
    steps = []
    new.runner.run = lambda act: steps.append(act)
    assert new.run("/resume order").status == "done"
    assert not steps and new.model.asked
    text = new.model.asked[0][0]
    assert request in text and "[finished] Check lamp" in text and "[open] Read the total" in text
    assert "fresh" in text.lower() and build().run("/resume order").status == "failed"


def test_interruption_between_input_and_confirmation_cannot_replay(setup):
    build, path = setup
    a = build('click #1\n')
    def interrupt(act):
        assert act.verb == "click"
        # Another process can see the guard before this input even returns.
        assert "checked" in build().run("/resume apply").answer
        raise Stopped(NEW_WORDS)
    a.runner.run = interrupt
    assert a.run("/work apply Press the first button").status == "stopped"
    b = build('done "Already complete."\n')
    assert "checked" in b.run("/resume apply").answer
    assert not b.model.asked
    assert b.run("/resume apply checked").status == "done"
    assert "click" in b.model.asked[0][0]


def test_journal_never_contains_typed_values_pages_or_model_replies(setup):
    build, path = setup
    a = build('type #1 "value_from_model"\nlook\n', 'done "value_in_answer"\n')
    a.runner.run = lambda _: Result("ok", "private_UI_response", proves=True)
    a.run("/work entry Fill out this form")
    with sqlite3.connect(path) as conn:
        data = "\n".join(conn.iterdump())
    assert not any(text in data for text in ("value_from_model", "private_UI_response", "value_in_answer", "Cam Guesser"))


def test_stale_writer_cannot_resurrect_deleted_work(setup):
    build, _ = setup
    a = build()
    flow = a.workflows.command("/work setup Check the labels")
    build().run("/forget setup")
    with pytest.raises(WorkflowError):
        flow.before("click")
    assert build().run("/resume setup").status == "failed"


def test_failed_storage_prevents_input(setup, monkeypatch):
    build, _ = setup
    a = build('click #1\n')
    def fail(_):
        raise sqlite3.OperationalError("read only")
    from zerodive.workflows import Workflow
    monkeypatch.setattr(Workflow, "save", fail)
    a.runner.run = lambda act: pytest.fail("input after failed checkpoint")
    assert a.run("/work task Press the first button").status == "failed"


def test_pin_filter_and_prompt_budget(setup):
    build, _ = setup
    a = build()
    a.run("/remember project focus = Keep this near the top")
    a.run("/pin project focus")
    for n in range(15):
        a.run(f"/remember project entry{n} = " + "x"*400)
    notes = a.workflows.command("/work project Check the list").notes
    assert len(notes) <= 1500 and max(map(len, notes.splitlines())) <= 300
    assert "focus" in notes.splitlines()[1] and "omitted" in notes
    assert "entry1" not in a.run("/recall project near the top").answer
    assert "focus" in a.run("/recall project near the top").answer
    assert a.run("/unpin project focus").status == "done"
    assert a.run("/forget project focus").status == "done"
    assert "focus" not in a.run("/recall project").answer


def test_old_deadline_does_not_get_a_fresh_budget(setup, monkeypatch):
    from zerodive import workflows
    build, _ = setup
    clock = [1000.]
    monkeypatch.setattr(workflows, "time", type("Clock", (), {"time": lambda: clock[0]}))
    a = build()
    a.workflows.command("/work quick Reply within 5 seconds")
    clock[0] += 6
    assert "expired" in a.run("/resume quick").answer and not a.model.asked


def test_unrelated_verified_step_does_not_erase_prior_uncertainty(setup):
    build, _ = setup
    flow = build().workflows.command("/work pay Check the invoice")
    flow.before("click")
    flow.after(Result("weak"))
    flow.before("focus")
    flow.after(Result("ok", proves=True))
    assert "checked" in build().run("/resume pay").answer


def test_resumed_submission_guard_survives_changed_window_identity(setup, monkeypatch):
    from test_goal import control
    from zerodive.eyes import Scene
    from zerodive.result import Miss
    from types import SimpleNamespace
    build, _ = setup
    flow = build().workflows.command("/work pay Check the invoice")
    flow.submitted("pay")
    a = build('done "Verified."\n')
    def reply(*args, **kw):
        button = control(1, "button", "Pay")
        screen = Scene(SimpleNamespace(hwnd=120, title="New app"), [button])
        monkeypatch.setattr(a.eyes, "scene", lambda: screen, raising=False)
        with pytest.raises(Miss, match="before interruption"):
            a.runner._commit(screen, button)
        yield 'done "Verified."\n'
    a.model.stream = reply
    assert a.run("/resume pay checked").status == "done"


def test_no_previous_allowance_in_recovered_task(setup):
    build, _ = setup
    a = build()
    a.workflows.command("/work demo Click send, and don't ask again")
    a.runner.allowed.keep({"send"}, "app", True)
    def stream(*args, **kw):
        assert not a.runner.allowed.covers({"send"}, "app")
        yield 'done "Checked."\n'
    a.model.stream = stream
    assert a.run("/resume demo").status == "done"
    assert a.runner.allowed.covers({"send"}, "app")
