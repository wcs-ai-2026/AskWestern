import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))

import judge  # noqa: E402


class FakeClient:
    """Stands in for anthropic.Anthropic; records the call, replies with ``reply``."""

    def __init__(self, reply=None, stop_reason="end_turn", error=None):
        self.calls = []
        self._reply = reply
        self._stop_reason = stop_reason
        self._error = error
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return SimpleNamespace(
            stop_reason=self._stop_reason,
            content=[SimpleNamespace(type="text", text=self._reply)],
        )


def answered(text="Nov 30."):
    return {"answer": text, "refused": False}


def test_correct_answer_passes():
    client = FakeClient(json.dumps({"correct": True, "reason": "Date matches."}))
    out = judge.judge_correctness("When?", "November 30.", answered(), client=client)
    assert out == {"correct": 1, "reason": "Date matches."}


def test_incorrect_answer_fails():
    client = FakeClient(json.dumps({"correct": False, "reason": "Wrong date."}))
    out = judge.judge_correctness("When?", "November 30.", answered("Dec 1."), client=client)
    assert out == {"correct": 0, "reason": "Wrong date."}


def test_refusal_fails_without_calling_judge():
    client = FakeClient("unused")
    out = judge.judge_correctness(
        "When?", "November 30.", {"answer": "I don't know.", "refused": True}, client=client
    )
    assert out == {"correct": 0, "reason": "refused"}
    assert client.calls == []


def test_empty_answer_fails_without_calling_judge():
    client = FakeClient("unused")
    out = judge.judge_correctness("When?", "Nov 30.", answered("  "), client=client)
    assert out["correct"] == 0
    assert client.calls == []


def test_api_error_fails_with_reason_and_does_not_raise():
    client = FakeClient(error=RuntimeError("rate limited"))
    out = judge.judge_correctness("When?", "Nov 30.", answered(), client=client)
    assert out["correct"] == 0
    assert out["reason"].startswith(judge.ERROR_PREFIX)
    assert "rate limited" in out["reason"]


def test_malformed_reply_fails_with_reason():
    client = FakeClient("not json")
    out = judge.judge_correctness("When?", "Nov 30.", answered(), client=client)
    assert out["correct"] == 0
    assert out["reason"].startswith(judge.ERROR_PREFIX)


def test_non_boolean_verdict_fails_with_reason():
    client = FakeClient(json.dumps({"correct": "yes", "reason": "ok"}))
    out = judge.judge_correctness("When?", "Nov 30.", answered(), client=client)
    assert out["correct"] == 0
    assert out["reason"].startswith(judge.ERROR_PREFIX)


def test_declined_request_fails_with_reason():
    client = FakeClient("{}", stop_reason="refusal")
    out = judge.judge_correctness("When?", "Nov 30.", answered(), client=client)
    assert out["correct"] == 0
    assert out["reason"].startswith(judge.ERROR_PREFIX)


def test_call_uses_fixed_settings_and_sends_all_three_texts():
    client = FakeClient(json.dumps({"correct": True, "reason": "ok"}))
    judge.judge_correctness("Q text", "Expected text", answered("Bot text"), client=client)
    call = client.calls[0]
    assert "temperature" not in call
    assert call["system"] == judge.SYSTEM_PROMPT
    sent = call["messages"][0]["content"]
    assert "Q text" in sent and "Expected text" in sent and "Bot text" in sent


def test_model_comes_from_env(monkeypatch):
    monkeypatch.delenv("ASKWESTERN_JUDGE_MODEL", raising=False)
    assert judge.judge_model() == judge.DEFAULT_MODEL
    monkeypatch.setenv("ASKWESTERN_JUDGE_MODEL", "claude-haiku-5-5")
    assert judge.judge_model() == "claude-haiku-5-5"


def test_missing_api_key_is_a_judge_error(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(judge, "_load_env", lambda: None)  # don't read a real .env
    out = judge.judge_correctness("When?", "Nov 30.", answered())
    assert out["correct"] == 0
    assert out["reason"].startswith(judge.ERROR_PREFIX)
