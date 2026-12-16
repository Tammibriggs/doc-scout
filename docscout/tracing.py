"""Sentry Agent Tracing for the evidence agent (M8 step 8d, docs/PLAN.md section 23). Optional.

When ``SENTRY_DSN`` is set (an environment variable, or a line in secrets.env) and the Sentry SDK is
installed (``pip install -e '.[tracing]'``), each pick ``docscout evidence`` checks becomes one trace:
the GitHub requests that gather its threads and files, then for each thread one ``invoke_agent``
span holding a ``chat`` span per model call and an ``execute_tool`` span per lookup, then the
checks code makes. The spans follow Sentry's manual instrumentation for agents: their names,
``sentry.op`` and the ``gen_ai.*`` attributes, with messages in its ``{role, parts}`` shape and
Gemma's thinking as reasoning parts. Without a DSN or the SDK, nothing is sent and nothing changes.

What goes to Sentry: the prompt, each thread as DocScout reads it (no logins), the tool calls and
results, the answers, token counts and timings. No secrets: the SDK adds no trace headers to
GitHub's or Google's requests (``trace_propagation_targets``), its HTTP spans keep the method, the
address and the status but no headers, where the keys travel, and it sends no user data.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

log = logging.getLogger(__name__)

AGENT_NAME = "DocScout evidence"


class _NoSpan:
    """Stands in for a span when nothing is sent."""

    status: Any = None

    def set_attribute(self, key: str, value: Any) -> None:
        pass

    def set_attributes(self, attributes: dict[str, Any]) -> None:
        pass


def _clean(attributes: dict[str, Any]) -> dict[str, Any]:
    """Span attributes take only primitives: None is left out, and anything else becomes JSON."""
    out: dict[str, Any] = {}
    for key, value in attributes.items():
        if value is None:
            continue
        out[key] = value if isinstance(value, (str, bool, int, float)) else json.dumps(value, ensure_ascii=False, default=str)
    return out


class Tracer:
    """Spans for one ``docscout evidence`` command; does nothing without Sentry."""

    def __init__(self, sdk: Any = None) -> None:
        self._sdk = sdk

    @property
    def enabled(self) -> bool:
        return self._sdk is not None

    @contextmanager
    def span(self, name: str, op: str, attributes: dict[str, Any] | None = None) -> Iterator[Any]:
        if self._sdk is None:
            yield _NoSpan()
            return
        with self._sdk.start_span(name=name, attributes=_clean({"sentry.op": op, **(attributes or {})})) as span:
            yield span

    @contextmanager
    def trace(self, name: str, op: str, attributes: dict[str, Any] | None = None) -> Iterator[Any]:
        """A span that starts a trace of its own: one per pick."""
        if self._sdk is not None:
            self._sdk.new_trace()
        with self.span(name, op, attributes) as span:
            yield span

    def set(self, span: Any, attributes: dict[str, Any]) -> None:
        if self._sdk is not None:
            span.set_attributes(_clean(attributes))

    def failed(self, span: Any, error_type: str, message: str = "") -> None:
        """Mark a span as failed, as Sentry's Tool Errors widget expects."""
        if self._sdk is None:
            return
        span.status = "error"
        span.set_attribute("error.type", error_type)
        if message:
            span.set_attribute("sentry.status.message", message[:500])

    def conversation(self, conversation_id: str | None) -> None:
        """Group the AI spans that follow into one conversation (or stop grouping, with None)."""
        if self._sdk is None:
            return
        scope = self._sdk.get_current_scope()
        if conversation_id:
            scope.set_conversation_id(conversation_id)
        elif hasattr(scope, "remove_conversation_id"):
            scope.remove_conversation_id()

    def capture(self, exc: BaseException) -> None:
        """Send an error that code caught and carried on from, linked to the trace it happened in."""
        if self._sdk is not None:
            self._sdk.capture_exception(exc)

    def flush(self, timeout: float = 15.0) -> None:
        if self._sdk is not None:
            self._sdk.flush(timeout=timeout)


def setup(dsn: str | None, *, environment: str, release: str) -> Tracer:
    """Start sending to Sentry when there's a DSN and the SDK is installed; otherwise a Tracer that does nothing."""
    if not dsn:
        return Tracer(None)
    try:
        import sentry_sdk
    except ImportError:
        log.warning("SENTRY_DSN is set, but the Sentry SDK isn't installed (pip install -e '.[tracing]'), so nothing is traced")
        return Tracer(None)
    sentry_sdk.init(
        dsn=dsn,
        traces_sample_rate=1.0,  # every run: an agent's failures are what tracing is for
        environment=environment,
        release=release,
        data_collection={"user_info": False},  # SDK 3.x's send_default_pii=False: no IP address or user
        trace_propagation_targets=[],  # no trace headers on GitHub's or Google's requests
    )
    return Tracer(sentry_sdk)


# ---------------------------------------------------------------------- messages, as Sentry shows them

# "<thought>", and also "<thought" and a line break, with the ">" on the next line or nowhere and no
# closing tag (14 Dec: 4 of the trial's run after's 5 slowest answers, shown in Sentry as the answer).
_THOUGHT = re.compile(r"<thought\b\s*>?(.*?)(?:</thought>|$)", re.DOTALL)


def split_thought(content: str | None) -> tuple[str, str]:
    """(thinking, the rest): Gemma on Google's endpoint puts its thinking in ``<thought>`` tags
    inside the answer's text (13 Dec). Thinking that isn't closed runs to the end of the text."""
    text = content or ""
    thoughts = [m.group(1).strip() for m in _THOUGHT.finditer(text)]
    rest = _THOUGHT.sub("", text).strip()
    return "\n\n".join(t for t in thoughts if t), rest


def parts_message(message: dict[str, Any], names: dict[str, str] | None = None) -> dict[str, Any] | None:
    """An OpenAI-style chat message in Sentry's ``{role, parts}`` shape; None for the system
    message, which goes in ``gen_ai.system_instructions``. ``names`` gives each tool call's tool,
    by call id, since a tool message doesn't name it."""
    role = message.get("role")
    if role == "system":
        return None
    if role == "tool":
        call_id = message.get("tool_call_id")
        return {"role": "tool", "parts": [{"type": "tool_call_response", "id": call_id, "name": (names or {}).get(str(call_id)),
                                           "content": message.get("content")}]}  # fmt: skip
    parts: list[dict[str, Any]] = []
    if role == "assistant":
        thought, text = split_thought(message.get("content"))
        if thought:
            parts.append({"type": "reasoning", "content": thought})
        if text:
            parts.append({"type": "text", "content": text})
        for call in message.get("tool_calls") or []:
            fn = call.get("function") or {}
            try:
                arguments: Any = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                arguments = fn.get("arguments")
            parts.append({"type": "tool_call", "id": call.get("id"), "name": fn.get("name"), "arguments": arguments})
    else:
        parts.append({"type": "text", "content": message.get("content") or ""})
    return {"role": role or "user", "parts": parts}


def parts_messages(messages: list[dict[str, Any]], names: dict[str, str] | None = None) -> list[dict[str, Any]]:
    return [m for m in (parts_message(x, names) for x in messages) if m is not None]


def provider_name(llm_cfg: dict[str, Any]) -> str:
    """The provider as OpenTelemetry names it: Google's Gemini API, Ollama, or another one."""
    base = str(llm_cfg.get("base_url") or "")
    if "generativelanguage.googleapis.com" in base:
        return "gcp.gemini"
    if llm_cfg.get("provider") == "ollama":
        return "ollama"
    return "openai"
