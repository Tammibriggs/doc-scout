"""Hosted backend: any OpenAI-compatible chat completions API.

Covers OpenRouter, Groq, Together, OpenAI and similar, using ``base_url`` such as
``https://openrouter.ai/api/v1``. It asks for a JSON schema response; providers that
reject that get JSON mode with the schema written into the prompt instead.

Busy providers are retried with a pause: free tiers answer 429, and on 16 Oct Google's
Gemma endpoint answered 500 or 503 to about half the requests under load.

``chat`` (M8 step 8d, 14 Dec) is a plain chat completion with tools, for the evidence agent: it
returns the provider's answer as it came, and ``last_statuses`` keeps the status of each attempt.
Its clients share a pacer (17 Dec, :mod:`docscout.llm.pacing`): a request waits for room under the
provider's tokens a minute, and a 429 that says how long to wait is waited out on the same model.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable

import httpx

from typing import Any

RETRY_STATUSES = {429, 500, 502, 503, 504}
RETRY_WAITS = (5.0, 20.0, 60.0)  # seconds before each retry
MAX_RETRY_AFTER = 120.0
MAX_REFUSALS = 5  # 429s in a row that one request waits out, with a pacer, before it fails

from docscout.llm.base import (
    CLAIM_SCHEMA,
    DRAFT_SCHEMA,
    HELP_SCHEMA,
    REVIEW_SCHEMA,
    ClaimCheck,
    ClaimContext,
    Draft,
    HelpAnswer,
    HelpContext,
    LLMConnectionError,
    LLMDisconnected,
    LLMError,
    LLMLimitReached,
    LLMUnavailable,
    RepoContext,
    Review,
    build_claim_messages,
    build_draft_messages,
    build_help_messages,
    build_messages,
    parse_claims,
    parse_draft,
    parse_help,
    parse_review,
)
from docscout.llm.pacing import Pacer, estimate_tokens, read_rate_limit

log = logging.getLogger(__name__)


class OpenAICompatClient:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | None,
        timeout: float = 300,
        transport: httpx.BaseTransport | None = None,
        retry_waits: tuple[float, ...] = RETRY_WAITS,
        timeout_retries: int | None = None,
        sleep: Callable[[float], None] = time.sleep,
        pacer: Pacer | None = None,
    ) -> None:
        self.name = f"openai_compatible:{model}"
        self.model = model
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = httpx.Client(base_url=base_url.rstrip("/"), headers=headers, timeout=timeout, transport=transport)
        self._schema_mode = True
        self._retry_waits = retry_waits
        # Retries after a timeout, among those above: all of them unless set lower, as the evidence
        # agent does (16 Dec), so a model that timed out hands over to its fallback sooner.
        self._timeout_retries = len(retry_waits) if timeout_retries is None else timeout_retries
        self._sleep = sleep
        self._pacer = pacer
        self.last_statuses: list[int] = []  # each attempt of the last request: [503, 503, 200]
        self.last_waited = 0.0  # seconds the last request waited for the provider's limit, with a pacer

    def _post(self, payload: dict) -> httpx.Response:
        self.last_statuses, self.last_waited = [], 0.0
        timeouts = 0
        for wait in (*self._retry_waits, None):
            try:
                resp = self._send(payload)
            except httpx.ConnectError as exc:
                raise LLMConnectionError(f"Can't connect to the LLM provider at {self._client.base_url}. Check the address (--base-url) and your connection.") from exc
            except httpx.TimeoutException as exc:  # seen 16 Oct: a busy endpoint that never answered
                self.last_statuses.append(0)
                timeouts += 1
                if wait is None or timeouts > self._timeout_retries:
                    raise LLMError(f"the LLM provider didn't answer in time: {exc}") from exc
                self._sleep(wait)
                continue
            except (httpx.RemoteProtocolError, httpx.ReadError, httpx.WriteError) as exc:  # 16 Dec: both models, at once, with the network up
                raise LLMDisconnected(f"the LLM provider closed the connection without answering: {exc}") from exc
            except httpx.HTTPError as exc:
                raise LLMError(f"cannot reach LLM provider: {exc}") from exc
            self.last_statuses.append(resp.status_code)
            if resp.status_code not in RETRY_STATUSES or wait is None:
                return resp
            self._sleep(_retry_after(resp) or wait)
        raise AssertionError("unreachable")

    def _send(self, payload: dict) -> httpx.Response:
        """One try. With a pacer, the request waits for its turn first, and a 429 that says how long
        to wait isn't a failed try: the request waits and is sent again. Raises LLMLimitReached for
        a limit a run can't wait out, such as a day's."""
        if self._pacer is None:
            return self._client.post("/chat/completions", json=payload)
        turn = self._pacer.turn(self.model, estimate_tokens(payload))
        for _ in range(MAX_REFUSALS):
            self.last_waited += self._pacer.wait(turn)
            resp = self._client.post("/chat/completions", json=payload)
            if resp.status_code == 200 and (counted := _input_tokens(resp)):
                self._pacer.counted(turn, counted)
            if resp.status_code != 429:
                return resp
            limit = read_rate_limit(resp)
            whole = f" The whole answer: {' '.join(resp.text.split())}" if self._pacer.first(self.model, limit) else ""
            if limit.too_long:
                self.last_statuses.append(429)
                log.warning("%s answered 429, for a limit a run can't wait out (%s).%s", self.model, limit.name or "no name given", whole)
                raise LLMLimitReached(f"{self.model} reached a limit that's too long to wait out (429): {_provider_message(resp)}")
            if limit.wait is None:  # it doesn't say how long, so it's tried again as a busy answer
                return resp
            self.last_statuses.append(429)
            wait = self._pacer.refused(turn, limit)
            log.info("%s answered 429 (%s): every request to it waits %.0f s.%s", self.model, limit.name or "no name given", wait, whole)
            if limit.tokens and turn.tokens > limit.tokens:
                raise LLMError(f"LLM provider error 429: the request has about {turn.tokens:,} input tokens, and {self.model} takes {limit.tokens:,} a minute")
        raise LLMError(f"LLM provider error 429: refused {MAX_REFUSALS} times in a row, after the waits the provider asked for")

    def review(self, ctx: RepoContext, readme_chars: int = 1500, think: bool = False) -> Review:
        # Hosted reasoning models decide on thinking themselves; there's no common switch for it.
        return parse_review(self._structured(build_messages(ctx, readme_chars), REVIEW_SCHEMA, "review"))

    def draft(self, ctx: RepoContext, issue: str | None = None) -> Draft:
        return parse_draft(self._structured(build_draft_messages(ctx, issue), DRAFT_SCHEMA, "draft"))

    def claims(self, ctx: ClaimContext) -> ClaimCheck:
        return parse_claims(self._structured(build_claim_messages(ctx), CLAIM_SCHEMA, "claims"))

    def help_request(self, ctx: HelpContext) -> HelpAnswer:
        return parse_help(self._structured(build_help_messages(ctx), HELP_SCHEMA, "help_request"))

    def _structured(self, messages: list[dict[str, str]], schema: dict[str, Any], name: str) -> str:
        payload: dict = {"model": self.model, "messages": messages, "temperature": 0}
        if self._schema_mode:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": name, "schema": schema},
            }
            resp = self._post(payload)
            if resp.status_code == 400:
                self._schema_mode = False
        if not self._schema_mode:
            payload["response_format"] = {"type": "json_object"}
            schema_note = "\n\nReply with a JSON object matching this JSON schema:\n" + json.dumps(schema)
            payload["messages"] = [
                {**messages[0], "content": messages[0]["content"] + schema_note},
                messages[1],
            ]
            resp = self._post(payload)
        self._check(resp)
        try:
            return resp.json()["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"unexpected response shape: {resp.text[:200]}") from exc

    def _check(self, resp: httpx.Response) -> None:
        if resp.status_code in (401, 403):
            raise LLMUnavailable(f"The LLM provider rejected the API key ({resp.status_code}). Run `docscout init` again or set DOCSCOUT_LLM_API_KEY.")
        if resp.status_code == 402:  # 14 Dec, Google: "Your prepayment credits are depleted", for every call on both models
            raise LLMUnavailable(f"The LLM provider wants payment before it answers (402): {_provider_message(resp)}")
        if resp.status_code == 404:
            raise LLMUnavailable(f"The LLM provider doesn't know the model {self.model!r} (404). Check the name with `docscout set --model NAME`.")
        if resp.status_code >= 400:
            raise LLMError(f"LLM provider error {resp.status_code}: {resp.text[:200]}")

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, *, temperature: float = 0) -> dict[str, Any]:
        """One chat completion, with tools the model may call, as the provider answered it: the
        first choice's ``message`` and ``finish_reason``, ``usage`` and ``model``."""
        payload: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": temperature}
        if tools:
            payload["tools"] = tools
        resp = self._post(payload)
        self._check(resp)
        try:
            data = resp.json()
            if not isinstance(data["choices"][0]["message"], dict):
                raise TypeError("message isn't an object")
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise LLMError(f"unexpected response shape: {resp.text[:200]}") from exc
        return data

    def unload(self) -> None:
        pass

    def close(self) -> None:
        self._client.close()


def _provider_message(resp: httpx.Response) -> str:
    """The provider's own words for a failure: ``error.message`` from its JSON (Google wraps the
    object in a list), or the start of the body."""
    try:
        body = resp.json()
        if isinstance(body, list) and body:
            body = body[0]
        return str(body["error"]["message"])[:300]
    except (ValueError, KeyError, IndexError, TypeError):
        return resp.text[:200]


def _input_tokens(resp: httpx.Response) -> int | None:
    """The provider's own count of a request's input tokens, or None."""
    try:
        return int(resp.json()["usage"]["prompt_tokens"])
    except (ValueError, KeyError, TypeError):
        return None


def _retry_after(resp: httpx.Response) -> float | None:
    """The provider's Retry-After in seconds, capped; None when it's missing or a date."""
    try:
        return min(MAX_RETRY_AFTER, max(0.0, float(resp.headers.get("retry-after", ""))))
    except ValueError:
        return None
