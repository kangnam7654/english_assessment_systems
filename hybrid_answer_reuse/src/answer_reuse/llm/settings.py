"""Connection settings for an OpenAI-compatible Chat Completions server."""

import math
import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


@dataclass(frozen=True)
class LLMSettings:
    """Validated endpoint, model and request options.

    Attributes:
        base_url: API root such as ``http://localhost:11434/v1``.
        model: Model name sent with each request.
        api_key: Credential; excluded from ``repr``.
        timeout_seconds: Request timeout.
        temperature: Optional sampling temperature.
    """

    base_url: str = "http://localhost:11434/v1"
    model: str = "gpt-oss:20b"
    api_key: str = field(default="local", repr=False)
    timeout_seconds: float = 60
    temperature: float | None = 0

    def __post_init__(self) -> None:
        """Reject malformed URLs, blank names and invalid limits.

        Raises:
            ValueError: A field is invalid.
        """
        url = urlsplit(self.base_url)
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            raise ValueError("LLM base_url must be an HTTP(S) API root without credentials, query or fragment.")
        if not self.model.strip() or not self.api_key.strip():
            raise ValueError("LLM model and api_key must be nonblank.")
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("LLM timeout must be positive and finite.")
        if self.temperature is not None and not 0 <= self.temperature <= 2:
            raise ValueError("LLM temperature must be between 0 and 2.")

    @classmethod
    def from_env(cls) -> "LLMSettings":
        """Read ``ANSWER_REUSE_LLM_*`` variables.

        ``OPENAI_API_KEY`` is not read, so a key set for another tool is never sent here.

        Returns:
            Settings built from the environment and defaults.

        Raises:
            ValueError: A remote endpoint has no API key, or a value is invalid.
        """
        base_url = os.environ.get("ANSWER_REUSE_LLM_BASE_URL", cls.base_url)
        api_key = os.environ.get("ANSWER_REUSE_LLM_API_KEY")
        if api_key is None:
            if urlsplit(base_url).hostname not in _LOCAL_HOSTS:
                raise ValueError("Set ANSWER_REUSE_LLM_API_KEY for a remote endpoint.")
            api_key = "local"
        return cls(
            base_url=base_url,
            model=os.environ.get("ANSWER_REUSE_LLM_MODEL", cls.model),
            api_key=api_key,
            timeout_seconds=float(os.environ.get("ANSWER_REUSE_LLM_TIMEOUT_SECONDS", "60")),
        )
