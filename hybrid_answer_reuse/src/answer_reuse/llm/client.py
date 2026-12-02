"""OpenAI-compatible answer client and a network-free Mock that counts calls."""

import hashlib
from typing import Protocol

import httpx2
from openai import OpenAI

from answer_reuse.llm.settings import LLMSettings

SYSTEM_PROMPT = (
    "You answer questions from learners of English. "
    "Give a short, correct explanation with one example sentence."
)


class CompletionError(ValueError):
    """The server returned no usable assistant text."""


class AnswerLLM(Protocol):
    """Anything that can answer one question and report how often it was called."""

    calls: int

    def answer(self, question: str) -> str:
        """Answer a question.

        Args:
            question: Learner question text.

        Returns:
            Answer text.
        """
        ...


class OpenAICompatibleLLM:
    """Answer questions through any server that speaks the Chat Completions API.

    Attributes:
        settings: Endpoint and model configuration.
        calls: Number of completed requests.
    """

    def __init__(self, settings: LLMSettings, *, http_client: httpx2.Client | None = None):
        """Create the SDK client.

        Args:
            settings: Endpoint and model configuration.
            http_client: Optional transport, used by tests to stay offline.
        """
        self.settings = settings
        self.calls = 0
        self._client = OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
            timeout=settings.timeout_seconds,
            max_retries=0,
            http_client=http_client,
        )

    def answer(self, question: str) -> str:
        """Send one non-streaming request.

        Args:
            question: Learner question text.

        Returns:
            Assistant text.

        Raises:
            CompletionError: No choices, an unfinished completion, a refusal or empty text.
        """
        options = {} if self.settings.temperature is None else {"temperature": self.settings.temperature}
        response = self._client.chat.completions.create(
            model=self.settings.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question},
            ],
            **options,
        )
        self.calls += 1
        if not response.choices:
            raise CompletionError("Completion has no choices.")
        choice = response.choices[0]
        if choice.finish_reason != "stop":
            raise CompletionError("Completion did not finish normally.")
        message = choice.message
        if message is None or message.refusal or not isinstance(message.content, str) or not message.content.strip():
            raise CompletionError("Completion contains no assistant text.")
        return message.content

    def close(self) -> None:
        """Release the HTTP connection pool."""
        self._client.close()


class MockLLM:
    """Return a fixed placeholder answer and count calls, without any network access.

    The text says it is a Mock so it cannot be mistaken for a real answer.

    Attributes:
        calls: Number of questions answered.
    """

    def __init__(self) -> None:
        """Start with zero calls."""
        self.calls = 0

    def answer(self, question: str) -> str:
        """Produce a deterministic placeholder for a question.

        Args:
            question: Learner question text.

        Returns:
            Placeholder text tagged with a short hash of the question.
        """
        self.calls += 1
        tag = hashlib.sha256(question.encode()).hexdigest()[:8]
        return f"[mock answer {tag}] No model was called; this marks where an LLM answer would go."

    def close(self) -> None:
        """Nothing to release."""
