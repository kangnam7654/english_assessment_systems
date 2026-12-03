"""OpenAI-compatible client against an offline transport, and settings."""

import json

import httpx2
import pytest

from answer_reuse.llm import CompletionError, LLMSettings, MockLLM, OpenAICompatibleLLM


def client_returning(body: dict, seen: list) -> OpenAICompatibleLLM:
    """Build a client whose HTTP layer returns a fixed body.

    Args:
        body: JSON response body.
        seen: List that receives each request payload.

    Returns:
        Client wired to the offline transport.
    """

    def handler(request: httpx2.Request) -> httpx2.Response:
        """Record the request body and return the canned completion.

        Args:
            request: Request sent by the OpenAI SDK.

        Returns:
            HTTP 200 response carrying ``body``.
        """
        seen.append(json.loads(request.content))
        return httpx2.Response(200, json=body)

    return OpenAICompatibleLLM(
        LLMSettings(model="test-model"),
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )


def completion(content: str | None, finish_reason: str = "stop") -> dict:
    """Wrap text in a Chat Completions response.

    Args:
        content: Assistant text.
        finish_reason: Completion status.

    Returns:
        Response dictionary.
    """
    return {
        "id": "c1",
        "object": "chat.completion",
        "created": 0,
        "model": "test-model",
        "choices": [{"index": 0, "finish_reason": finish_reason, "message": {"role": "assistant", "content": content}}],
    }


def test_client_sends_question_and_counts_call():
    """The question goes in the user message and the call is counted."""
    seen: list = []
    llm = client_returning(completion("Use 'an' before a vowel sound."), seen)
    assert llm.answer("a or an?") == "Use 'an' before a vowel sound."
    assert seen[0]["model"] == "test-model"
    assert seen[0]["messages"][-1] == {"role": "user", "content": "a or an?"}
    assert llm.calls == 1


@pytest.mark.parametrize("body", [completion(None), completion("cut", finish_reason="length")])
def test_client_rejects_unusable_completion(body):
    """Empty or truncated answers raise."""
    with pytest.raises(CompletionError):
        client_returning(body, []).answer("q")


def test_mock_is_deterministic_and_labelled():
    """The Mock never pretends to be a real answer."""
    llm = MockLLM()
    assert llm.answer("q") == llm.answer("q")
    assert "mock" in llm.answer("q")
    assert llm.calls == 3


def test_settings_require_key_for_remote_endpoint(monkeypatch):
    """A remote URL without ANSWER_REUSE_LLM_API_KEY is refused; OPENAI_API_KEY is ignored."""
    monkeypatch.setenv("ANSWER_REUSE_LLM_BASE_URL", "https://api.example.com/v1")
    monkeypatch.delenv("ANSWER_REUSE_LLM_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "should-not-be-used")
    with pytest.raises(ValueError):
        LLMSettings.from_env()
    monkeypatch.setenv("ANSWER_REUSE_LLM_API_KEY", "k")
    assert LLMSettings.from_env().api_key == "k"
