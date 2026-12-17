"""LLM backends. See :mod:`docscout.llm.base` for the shared schema and rules."""

from __future__ import annotations

import logging
from typing import Any

from docscout.errors import ConfigError
from docscout.llm.base import (
    ClaimCheck,
    ClaimContext,
    Draft,
    HelpAnswer,
    HelpContext,
    LLMClient,
    LLMError,
    LLMLimitReached,
    LLMUnavailable,
    RepoContext,
    Review,
    apply_review,
)

__all__ = ["Draft", "LLMClient", "LLMError", "LLMUnavailable", "RepoContext", "Review", "apply_review", "make_client"]

PROVIDERS = ("ollama", "openai_compatible")
log = logging.getLogger(__name__)


class FallbackClient:
    """The configured model, and a second one asked when the first can't answer after its own
    retries: busy, down, unknown, or a malformed answer. ``name`` is the model that answered last."""

    def __init__(self, primary: LLMClient, fallback: LLMClient) -> None:
        self.primary, self.fallback = primary, fallback
        self.name = primary.name

    def _ask(self, method: str, *args: Any) -> Any:
        try:
            answer = getattr(self.primary, method)(*args)
            self.name = self.primary.name
            return answer
        except LLMError as exc:
            log.info("%s couldn't answer (%s); asking %s", self.primary.name, exc, self.fallback.name)
        answer = getattr(self.fallback, method)(*args)
        self.name = self.fallback.name
        return answer

    def review(self, ctx: RepoContext, readme_chars: int = 1500, think: bool = False) -> Review:
        return self._ask("review", ctx, readme_chars, think)

    def draft(self, ctx: RepoContext, issue: str | None = None) -> Any:
        return self._ask("draft", ctx, issue)

    def claims(self, ctx: ClaimContext) -> ClaimCheck:
        return self._ask("claims", ctx)

    def help_request(self, ctx: HelpContext) -> HelpAnswer:
        return self._ask("help_request", ctx)

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, *, temperature: float = 0) -> dict[str, Any]:
        try:
            answer = self.primary.chat(messages, tools, temperature=temperature)  # type: ignore[attr-defined]
            self.name = self.primary.name
            return answer
        except LLMLimitReached:  # a day's limit: the run stops, instead of going on with the other model
            raise
        except LLMError as exc:  # as in _ask: busy, down, unknown or malformed; a bad key fails both
            log.info("%s couldn't answer (%s); asking %s", self.primary.name, exc, self.fallback.name)
        self.name = self.fallback.name  # before asking, so a failure is the fallback's, with its attempts
        return self.fallback.chat(messages, tools, temperature=temperature)  # type: ignore[attr-defined]

    @property
    def last_statuses(self) -> list[int]:
        """The attempts of the last request, the fallback's after the primary's."""
        return list(getattr(self.primary, "last_statuses", [])) + (list(getattr(self.fallback, "last_statuses", [])) if self.name == self.fallback.name else [])

    @property
    def last_waited(self) -> float:
        """Seconds the last request waited for the provider's limits, on both models if both were asked."""
        return getattr(self.primary, "last_waited", 0.0) + (getattr(self.fallback, "last_waited", 0.0) if self.name == self.fallback.name else 0.0)

    def unload(self) -> None:
        self.primary.unload()
        self.fallback.unload()

    def close(self) -> None:
        self.primary.close()
        self.fallback.close()


def make_client(llm_cfg: dict[str, Any], api_key: str | None = None) -> LLMClient:
    """The configured model, with ``fallback_model`` behind it when one is set. There's no
    "none": only projects the model has reviewed are reported."""
    client = _one_client(llm_cfg, api_key)
    fallback = str(llm_cfg.get("fallback_model") or "").strip()
    if fallback and fallback != llm_cfg["model"]:
        return FallbackClient(client, _one_client({**llm_cfg, "model": fallback}, api_key))
    return client


def make_chat_client(llm_cfg: dict[str, Any], api_key: str | None = None, pacer: Any = None) -> Any:
    """A client with ``chat`` for the evidence agent (M8 step 8d), which calls tools through the
    OpenAI-compatible chat API: a hosted provider as configured, or Ollama's own OpenAI-compatible
    endpoint (``/v1``). With ``fallback_model``, the second model answers when the first can't.

    A call that times out is asked at most twice (16 Dec). With a fallback, the fallback takes the
    second try at once: in the trial's run after, 9 of the 10 calls that timed out on Gemma 4 31B
    timed out on all 4 of its tries, 13 minutes in all, before the 26B was asked.

    ``pacer`` (:class:`docscout.llm.pacing.Pacer`), shared by the clients of one run, keeps them all
    under the provider's limits (17 Dec)."""
    from docscout.llm.openai_compat import OpenAICompatClient

    def one(model: str, timeout_retries: int) -> OpenAICompatClient:
        base = str(llm_cfg["base_url"]).rstrip("/")
        timeout = float(llm_cfg.get("timeout_seconds", 300))
        if llm_cfg["provider"] == "ollama":
            return OpenAICompatClient(base_url=base + "/v1", model=model, api_key=None, timeout=timeout, timeout_retries=timeout_retries, pacer=pacer)
        if llm_cfg["provider"] != "openai_compatible":
            raise ConfigError(f"unknown LLM provider {llm_cfg['provider']!r} (use ollama or openai_compatible)")
        return OpenAICompatClient(base_url=base, model=model, api_key=api_key, timeout=timeout, timeout_retries=timeout_retries, pacer=pacer)

    fallback = str(llm_cfg.get("fallback_model") or "").strip()
    if fallback and fallback != llm_cfg["model"]:
        return FallbackClient(one(str(llm_cfg["model"]), timeout_retries=0), one(fallback, timeout_retries=1))  # type: ignore[arg-type]
    return one(str(llm_cfg["model"]), timeout_retries=1)


def _one_client(llm_cfg: dict[str, Any], api_key: str | None) -> LLMClient:
    provider = llm_cfg["provider"]
    if provider == "none":
        raise ConfigError(
            'DocScout needs a model to review projects ([llm] provider = "none" is no longer supported). '
            "Use a local one (docscout set --llm ollama) or a hosted one (docscout set --llm openai_compatible)."
        )
    if provider == "ollama":
        from docscout.llm.ollama import OllamaClient

        return OllamaClient(
            base_url=llm_cfg["base_url"],
            model=llm_cfg["model"],
            num_ctx=int(llm_cfg.get("num_ctx", 4096)),
            timeout=float(llm_cfg.get("timeout_seconds", 300)),
        )
    if provider == "openai_compatible":
        from docscout.llm.openai_compat import OpenAICompatClient

        return OpenAICompatClient(
            base_url=llm_cfg["base_url"],
            model=llm_cfg["model"],
            api_key=api_key,
            timeout=float(llm_cfg.get("timeout_seconds", 300)),
        )
    raise ConfigError(f"unknown LLM provider {provider!r} (use ollama or openai_compatible)")
