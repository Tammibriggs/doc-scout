"""Pacing for a model whose provider limits its input tokens a minute (M8 step 8d, 17 Dec,
docs/PLAN.md section 23). One :class:`Pacer` is shared by all the projects ``docscout evidence``
checks at a time. Other commands don't use it.

Google takes 16,000 input tokens a minute for each Gemma 4 model in a project, and answers 429 past
that. Its docs don't say how it counts them, so this is measured, on the 1,349 requests to the 31B in
the trial's runs of 16 and 17 Dec, whose times and statuses Sentry keeps:

- Its minutes are fixed, not the last 60 seconds. They don't start when the clock's do, and their
  start moved 4 times in 6 hours.
- A request's own tokens count: it's refused when it would take the minute past the limit.

That explains all but 38 of the 1,349 answers. A 429 names the limit and says how long to wait
("Please retry in 47.1s"), but all 7 seen on 17 Dec point to the clock's next minute, not to where
Google's count starts again. So the pacer can't tell where Google's minutes start. Requests go at once
until the first 429; after it, the pacer counts in the clock's minutes, and keeps each under 15/16 of
the limit: 15,000 tokens.

The end of one of those and the start of the next can still pass 16,000 in one of Google's minutes, so
a 429 comes now and then (5 in the trial's run of 2 h 31 min, 3 projects at a time), and every request
waits it out. By then Google's count has started again: one of the clock's minutes alone never passes
the limit, so the minute that was full began in the one before.
"""

from __future__ import annotations

import bisect
import itertools
import json
import math
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

MINUTE = 60.0
SHARE = 15 / 16  # of the provider's limit: the rest covers the estimates
MARGIN = 3.0  # seconds after the provider's wait, and into each minute, before anything is sent; the wait can be rounded down (47.1 s as "47s")
OVERLAP = 2.0  # a request sent this late in a minute may reach the provider in the next one, so it counts in both
MAX_WAIT = 120.0  # a provider that asks for longer isn't counting by the minute
# Against Google's count for 410 calls of the trial's run of 17 Dec, this is 4% under to 7% over, 9 times in 10.
CHARACTERS_PER_TOKEN = 3.6

_DURATION = r"(?:\d+(?:\.\d+)?(?:ms|h|m|s))+"  # as Google writes them: "47.101761022s", "1h2m3s", "512.3ms"
_RETRY_IN = re.compile(rf"(?:retry|try again) in ({_DURATION})")
_UNITS = {"h": 3600.0, "m": 60.0, "s": 1.0, "ms": 0.001}


@dataclass(frozen=True)
class RateLimit:
    """What a 429 says: the limit that was hit, and how long to wait."""

    wait: float | None  # seconds; None when it doesn't say
    name: str = ""  # the provider's name for it: "GenerateContentPaidTierInputTokensPerModelPerMinute"
    tokens: int | None = None  # the limit, when it's on the input tokens of a minute
    too_long: bool = False  # a day's limit, or a wait past MAX_WAIT: a run can't wait it out


def read_rate_limit(resp: httpx.Response) -> RateLimit:
    """Google's 429 (seen in full on 17 Dec) has the wait in its message and, rounded down, in
    ``RetryInfo``, and the limit in ``QuotaFailure``. Other providers send ``Retry-After``."""
    try:
        body = resp.json()
        error = (body[0] if isinstance(body, list) else body)["error"]  # Google wraps it in a list
        message, details = str(error.get("message") or ""), [d for d in error.get("details") or [] if isinstance(d, dict)]
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        message, details = resp.text, []
    violations = [v for d in details for v in d.get("violations") or [] if isinstance(v, dict)]
    names = [str(v.get("quotaId") or v.get("quotaMetric") or "") for v in violations]
    said = _RETRY_IN.search(message)
    waits = [said.group(1) if said else None, *(d.get("retryDelay") for d in details), _number(resp.headers.get("retry-after"))]
    wait = next((s for s in map(_seconds, waits) if s), None)  # a wait of 0 says nothing
    tokens = next((int(v["quotaValue"]) for v, name in zip(violations, names)
                   if re.search(r"input_?token.*perminute", name, re.IGNORECASE) and str(v.get("quotaValue")).isdigit()), None)  # fmt: skip
    daily = any("perday" in name.lower() for name in names) if any(names) else "per day" in message.lower()
    return RateLimit(wait, ", ".join(n for n in names if n), tokens, too_long=daily or (wait is not None and wait > MAX_WAIT))


def _number(text: str | None) -> str | None:
    """A ``Retry-After`` in seconds, as a duration; None when it's missing or a date."""
    return f"{text}s" if text and re.fullmatch(r"\d+(?:\.\d+)?", text) else None


def _seconds(duration: Any) -> float | None:
    if not isinstance(duration, str) or not re.fullmatch(_DURATION, duration):
        return None
    return sum(float(n) * _UNITS[unit] for n, unit in re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", duration))


def estimate_tokens(payload: dict[str, Any]) -> int:
    """A chat request's input tokens, from its text: the messages, with the tool calls and the
    thinking sent back in them, and the tools."""
    characters = len(json.dumps(payload["tools"])) if payload.get("tools") else 0
    for message in payload["messages"]:
        characters += len(message.get("content") or "")
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            characters += len(str(function.get("name") or "")) + len(str(function.get("arguments") or ""))
    return math.ceil(characters / CHARACTERS_PER_TOKEN)


@dataclass(eq=False)
class Turn:
    """One request: its place in line for its model, and its tokens in the minute's count."""

    number: int
    model: str
    tokens: int  # the estimate, until the provider gives its count
    sent: float = 0.0


@dataclass
class _Model:
    line: list[Turn] = field(default_factory=list)  # waiting to be sent, first come first
    sent: list[Turn] = field(default_factory=list)  # sent, until their minute is over
    budget: int | None = None  # tokens to send in a minute; None until a 429 names the provider's limit
    minute: float = 0.0  # where the minutes counted start: the end of the last wait the provider asked for
    held: float = -math.inf  # after a 429, nothing goes before this


class Pacer:
    """Says when each request may go, so that all the workers together stay under each model's limit."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> None:
        self._clock, self._sleep = clock, sleep
        self._lock = threading.Lock()
        self._numbers = itertools.count()
        self._models: dict[str, _Model] = {}
        self._seen: set[tuple[str, str]] = set()

    def turn(self, model: str, tokens: int) -> Turn:
        return Turn(next(self._numbers), model, tokens)

    def wait(self, turn: Turn) -> float:
        """Wait until ``turn`` may be sent, and count it as sent. Returns the seconds it waited."""
        came = self._clock()
        with self._lock:
            model = self._models.setdefault(turn.model, _Model())
            bisect.insort(model.line, turn, key=lambda t: t.number)  # a refused request gets its old place back
        try:
            while True:
                with self._lock:
                    now = self._clock()
                    delay = self._delay(model, turn, now)
                    if delay <= 0:
                        model.line.remove(turn)
                        turn.sent = now
                        model.sent.append(turn)
                        return now - came
                self._sleep(delay)
        except BaseException:  # Ctrl-C while it waited
            with self._lock:
                if turn in model.line:
                    model.line.remove(turn)
            raise

    def _delay(self, model: _Model, turn: Turn, now: float) -> float:
        """Seconds until ``turn`` may go, or 0. First come, first served, except that a request too
        large for what's left of the minute has to wait for the next one anyway, so a smaller one
        behind it may go first."""
        if now < model.held:
            return model.held - now
        if model.budget is None:
            return 0.0
        start = model.minute + MINUTE * math.floor((now - model.minute) / MINUTE)
        if now < start + MARGIN:
            return start + MARGIN - now
        model.sent = [t for t in model.sent if t.sent >= start - OVERLAP]
        room = model.budget - sum(t.tokens for t in model.sent)
        for waiting in model.line:
            fits = waiting.tokens <= room or room == model.budget  # one larger than the budget goes alone in a minute
            if waiting is turn:
                return 0.0 if fits else start + MINUTE + MARGIN - now
            if fits:
                room -= waiting.tokens
        raise AssertionError("the request isn't in line")

    def counted(self, turn: Turn, tokens: int) -> None:
        """The provider's own count of the request's input tokens, in place of the estimate."""
        with self._lock:
            turn.tokens = tokens

    def refused(self, turn: Turn, limit: RateLimit) -> float:
        """The provider answered 429 with a wait, so it didn't count ``turn``. Every request to the
        model waits until it's over, plus the margin. Returns that wait in seconds."""
        assert limit.wait is not None
        with self._lock:
            model = self._models[turn.model]
            if turn in model.sent:
                model.sent.remove(turn)
            now = self._clock()
            free = now + limit.wait
            if limit.tokens:
                model.budget, model.minute = int(limit.tokens * SHARE), free
            model.held = max(model.held, free + MARGIN)
            return model.held - now

    def first(self, model: str, limit: RateLimit) -> bool:
        """Whether this is the run's first 429 for this limit of this model."""
        with self._lock:
            new = (model, limit.name) not in self._seen
            self._seen.add((model, limit.name))
            return new
