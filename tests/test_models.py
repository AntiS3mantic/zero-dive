import json

import pytest

from zerodive import models
from zerodive.models import Model, levels_of, nearest


def test_nearest_effort():
    assert nearest("high", ["none", "low", "high", "max"]) == "high"
    assert nearest("medium", ["none", "low", "high", "max"]) == "low"      # never more than was asked for
    assert nearest("none", ["low", "medium", "high"]) == "low"
    assert nearest("", ["none", "low"]) == "none"
    assert nearest("high", []) == ""


def test_efforts_of_providers():
    assert levels_of("deepseek", "deepseek-flash") == ["none", "low", "high", "max"]
    assert "none" not in levels_of("moonshot", "kimi-k3.2-flash")
    assert "minimal" not in levels_of("gemini", "gemini-4-pro")
    assert levels_of("anthropic", "claude-haiku-5-5") == []


def test_each_provider_hears_the_effort_its_own_way(monkeypatch):
    monkeypatch.setattr(models, "CONFIG", {p.key: "k" for p in models.PROVIDERS.values() if p.key})
    monkeypatch.setattr(models, "CHOICE", {})
    assert Model("openrouter:a/b", "low").extra["reasoning"] == {"effort": "low"}
    assert Model("openrouter:a/b", "none").extra["reasoning"] == {"enabled": False}
    assert Model("deepseek", "none").extra == {"thinking": {"type": "disabled"}}
    assert Model("deepseek", "high").extra == {"thinking": {"type": "enabled"}, "reasoning_effort": "high"}
    assert Model("groq:x", "medium").extra == {"reasoning_effort": "medium"}
    assert Model("anthropic", "high").extra == {}
    assert Model("deepseek", "high")._length(1200) == 13200                # thinking gets room of its own
    assert Model("deepseek", "high", {"most": 8000})._length(1200) == 8000


def test_a_key_is_saved_without_touching_the_rest(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text("# note\nGROQ_API_KEY=old\nZERODIVE_VISION=never\n", encoding="utf-8")
    monkeypatch.setattr(models, "ENV", env)
    monkeypatch.setattr(models, "CONFIG", {})
    models.save_env("GROQ_API_KEY", " new \n")
    models.save_env("OPENAI_API_KEY", "x")
    assert env.read_text(encoding="utf-8").splitlines() == ["# note", "GROQ_API_KEY=new", "ZERODIVE_VISION=never", "OPENAI_API_KEY=x"]
    for wrong in ("", "two words", "a\nB=c"):
        try:
            models.save_env("GROQ_API_KEY", wrong)
            raise AssertionError(wrong)
        except ValueError:
            pass


# --- replies that stop mid-plan, and hosts that refuse pictures ---------------------------------
def _streaming(handler, spec="opencodego:deepseek-v4.1-flash-fast"):
    import httpx
    m = Model(spec, "")
    m.http = httpx.Client(transport=httpx.MockTransport(handler))
    return m


def _sse(*items):
    return "".join("data: " + (x if isinstance(x, str) else json.dumps(x)) + "\n\n" for x in items)


def _answer(text=None, finish=None, done=True):
    chunk = {"choices": [{"delta": {"content": text} if text else {}, "finish_reason": finish}]}
    return _sse(chunk) + ("data: [DONE]\n\n" if done else "")


def test_a_reply_that_stops_mid_plan_never_hands_over_the_half_written_line():
    import httpx
    partial = _sse({"choices": [{"delta": {"content": 'click "Save"\nclick 12'}, "finish_reason": None}]})   # no [DONE], no finish reason
    m = _streaming(lambda request: httpx.Response(200, text=partial))
    got = []
    with pytest.raises(models.IncompleteReply):
        for line in models.lines(m.stream("s", "hi")):
            got.append(line)
    assert got == ['click "Save"']                       # the complete line only; "click 12" stays unsent
    assert issubclass(models.IncompleteReply, models.ModelError)


@pytest.mark.parametrize("finish", ["max_tokens", "length"])
def test_a_reply_cut_by_the_token_limit_is_incomplete_when_text_was_written(finish):
    import httpx
    m = _streaming(lambda request: httpx.Response(200, text=_answer("click 12", finish)))
    with pytest.raises(models.IncompleteReply):
        "".join(m.stream("s", "hi"))


@pytest.mark.parametrize("body", [
    _answer("done", "stop", True),                                                            # finish reason and [DONE]
    _answer("done", "stop", False),                                                           # finish reason alone
    _answer("done", None, True),                                                              # [DONE] alone
    _sse({"choices": [{"delta": {"content": "done"}, "finish_reason": "stop"}]}),             # finish reason alone, no [DONE]
])
def test_a_reply_with_a_finish_or_done_marker_is_accepted(body):
    import httpx
    m = _streaming(lambda request: httpx.Response(200, text=body))
    assert "".join(m.stream("s", "hi")) == "done"


def test_a_reply_stopped_by_the_provider_says_so():
    import httpx
    m = _streaming(lambda request: httpx.Response(200, text=_answer("part", "content_filter")))
    with pytest.raises(models.ModelError) as e:
        "".join(m.stream("s", "hi"))
    assert "stopped the reply (content_filter)" in str(e.value) and not isinstance(e.value, models.IncompleteReply)


def test_a_host_that_refuses_pictures_gets_the_words_alone(monkeypatch):
    import httpx
    monkeypatch.setitem(models.CONFIG, "OPENROUTER_API_KEY", "x")
    asked, broken = [], False

    def handle(request):
        nonlocal broken
        content = json.loads(request.content)["messages"][1]["content"]
        asked.append(content)
        if broken or isinstance(content, list):
            return httpx.Response(400, json={"error": {"message": "The worker rejected the request. Check its input and parameters."}})
        return httpx.Response(200, text=_answer("look", "stop"))
    m = _streaming(handle, "openrouter:deepseek/deepseek-v4.1-flash-1214")
    m.vision = True
    assert "".join(m.stream("s", "what now", "abcd")) == "look"
    assert isinstance(asked[0], list) and asked[1:] == ["what now" + models.UNSENT] and not m.vision
    broken = True                                            # refused without the picture too: then the picture was not the reason
    m = _streaming(handle, "openrouter:deepseek/deepseek-v4.1-flash-1214")
    m.vision = True
    with pytest.raises(models.ModelError):
        "".join(m.stream("s", "what now", "abcd"))
    assert m.vision


def test_when_an_error_names_the_picture_the_model_is_told_it_was_not_sent():
    m = Model("opencodego:deepseek-v4.1-flash-fast", "")
    body = {"messages": [{"role": "system", "content": "s"}, {"role": "user", "content": [{"type": "text", "text": "hi"}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,x"}}]}]}
    assert m._drop_unsupported("image input is not supported", body) is True
    assert body["messages"][1]["content"] == "hi" + models.UNSENT and m.vision is False
