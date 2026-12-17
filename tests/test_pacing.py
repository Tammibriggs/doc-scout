"""Pacing requests to a model by its provider's tokens a minute (docscout.llm.pacing, M8 step 8d)."""

import contextlib
import heapq
import itertools
import json
import logging
import math
import sys
import threading

import httpx
import pytest

from docscout.llm import FallbackClient
from docscout.llm.base import LLMError, LLMLimitReached
from docscout.llm.openai_compat import OpenAICompatClient
from docscout.llm.pacing import Pacer, RateLimit, estimate_tokens, read_rate_limit

A_MINUTE = "GenerateContentPaidTierInputTokensPerModelPerMinute"
A_DAY = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"


def google_429(wait="47.101761022s", delay="47s", quota=A_MINUTE, value="16000"):
    """Google's answer past its limit, as it came on 17 Dec, except for a help link."""
    said = "Generate content input tokens per minute limit exceeded on Tier 1. See https://aistudio.google.com/docs/rate-limits."
    return httpx.Response(429, json=[{"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message":
        "You exceeded your current quota, please check your plan and billing details.\n* Quota exceeded for metric: "
        "generativelanguage.googleapis.com/generate_content_paid_tier_input_token_count, limit: 16000, model: gemma-4-31b, description: "
        f"{said}\nPlease retry in {wait}.", "details": [
            {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [
                {"description": said, "quotaMetric": "generativelanguage.googleapis.com/generate_content_paid_tier_input_token_count", "quotaId": quota,
                 "quotaDimensions": {"model": "gemma-4-31b", "location": "global"}, "quotaValue": value}]},
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay}]}}])  # fmt: skip


class Clock:
    """Time for one thread: sleeping moves it on."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class SharedClock(Clock):
    """Time for threads that only wait: one runs at a time, and time moves on when they all sleep."""

    def __init__(self, threads):
        super().__init__()
        self.awake, self.sleeping, self.next, self.order, self.changed = threads, [], None, itertools.count(), threading.Condition()

    def sleep(self, seconds):
        with self.changed:
            me = (self.now + seconds, next(self.order))
            heapq.heappush(self.sleeping, me)
            self.done()
            while self.next != me:
                self.changed.wait(timeout=10)
            self.next = None

    def done(self):
        with self.changed:
            self.awake -= 1
            if self.awake == 0 and self.sleeping:
                self.next, self.awake = heapq.heappop(self.sleeping), 1
                self.now = self.next[0]
                self.changed.notify_all()


def together(clock, *work):
    def run(each):
        each()
        clock.done()

    threads = [threading.Thread(target=run, args=(each,), daemon=True) for each in work]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert not any(thread.is_alive() for thread in threads)


# ---------------------------------------------------------------------- what a 429 says


def test_googles_429_names_its_limit_and_how_long_to_wait():
    # The wait is in the message; the details round it down, and a request sent then would be refused again.
    assert read_rate_limit(google_429()) == RateLimit(wait=47.101761022, name=A_MINUTE, tokens=16000, too_long=False)
    assert read_rate_limit(google_429(wait="512.3ms", delay="0s")).wait == pytest.approx(0.5123)
    unsaid = read_rate_limit(httpx.Response(429, json={"error": {"message": "busy", "details": [{"retryDelay": "47s"}]}}))
    assert unsaid == RateLimit(wait=47.0)


@pytest.mark.parametrize(("answer", "wait"), [
    (httpx.Response(429, headers={"Retry-After": "7"}, text="Too many requests"), 7.0),
    (httpx.Response(429, json={"error": {"message": "Rate limit reached. Please try again in 1m2.5s."}}), 62.5),
    (httpx.Response(429, headers={"Retry-After": "Fri, 18 Dec 2026 08:00:00 GMT"}), None),
    (httpx.Response(429, headers={"Retry-After": "0"}, json={"error": "busy"}), None),
    (httpx.Response(429, json=[]), None),
])  # fmt: skip
def test_other_providers_give_the_wait_in_a_header_or_the_message_or_not_at_all(answer, wait):
    assert read_rate_limit(answer) == RateLimit(wait=wait)


@pytest.mark.parametrize("answer", [
    google_429(wait="31s", quota=A_DAY, value="14400"),  # Google's short wait doesn't end a day's limit
    google_429(wait="5h3m2.1s"),
    httpx.Response(429, json={"error": {"message": "You've used your requests per day. Please try again in 20s."}}),
])  # fmt: skip
def test_a_limit_for_the_day_or_a_long_wait_is_too_long_for_a_run(answer):
    assert read_rate_limit(answer).too_long


def test_a_requests_tokens_are_estimated_from_all_the_text_sent():
    tools = [{"type": "function", "function": {"name": "list_specs"}}]
    messages = [{"role": "user", "content": "x" * 100}, {"role": "tool", "content": "y" * 50},
                {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "function": {"name": "search", "arguments": "z" * 30}}]}]  # fmt: skip
    characters = 100 + 50 + len("search") + 30
    assert estimate_tokens({"model": "m", "messages": messages}) == math.ceil(characters / 3.6)
    assert estimate_tokens({"model": "m", "messages": messages, "tools": tools}) == math.ceil((characters + len(json.dumps(tools))) / 3.6)


# ---------------------------------------------------------------------- whose turn it is


def refused_at_first(clock, model="gemma", wait=10.0):
    """A pacer whose first request got a 429: the provider asks it to wait until ``wait``, where the minutes it counts start."""
    pacer = Pacer(clock=clock, sleep=clock.sleep)
    turn = pacer.turn(model, 5000)
    assert pacer.wait(turn) == 0.0  # nothing waits before the first 429
    assert pacer.refused(turn, RateLimit(wait=wait, tokens=16000)) == wait + 3
    return pacer


def sent(requests):
    """When each request, as (the second it comes, its tokens), is sent, with minutes starting at 10 s, 70 s, …"""
    clock, times = SharedClock(len(requests)), {}
    pacer = refused_at_first(clock)

    def ask(name, comes, tokens):
        clock.sleep(comes)
        waited = pacer.wait(pacer.turn("gemma", tokens))
        assert waited == pytest.approx(clock.now - comes)
        times[name] = round(clock.now, 3)

    together(clock, *(lambda name=name, request=request: ask(name, *request) for name, request in requests.items()))
    return times


def test_after_a_429_requests_wait_as_long_as_it_says_and_each_minute_takes_15000_tokens():
    # 15/16 of the limit, from 3 s after the minute starts. What fits goes at once, first come first served.
    assert sent({"a": (0, 5000), "b": (1, 5000), "c": (2, 5000), "d": (3, 5000)}) == {"a": 13, "b": 13, "c": 13, "d": 73}
    # One too large for what's left waits for the next minute, and a smaller one behind it doesn't have to.
    assert sent({"a": (0, 9000), "b": (1, 8000), "c": (2, 4000)}) == {"a": 13, "b": 73, "c": 13}
    # One sent in a minute's last 2 s may reach the provider in the next, so it counts in both.
    assert sent({"a": (66, 9000), "b": (71, 9000)}) == {"a": 66, "b": 73}
    assert sent({"a": (69, 9000), "b": (71, 9000)}) == {"a": 69, "b": 133}
    # One larger than 15,000 may still be under the provider's limit: it goes alone.
    assert sent({"a": (0, 100), "b": (1, 15500), "c": (74, 100)}) == {"a": 13, "b": 73, "c": 133}


def test_the_providers_own_count_replaces_the_estimate_and_each_model_has_its_own_limit():
    clock = Clock()
    pacer = refused_at_first(clock, "gemma-31b")
    assert pacer.wait(pacer.turn("gemma-26b", 9000)) == 0.0
    turn = pacer.turn("gemma-31b", 9000)
    assert pacer.wait(turn) == 13.0
    pacer.counted(turn, 6000)
    assert pacer.wait(pacer.turn("gemma-31b", 9000)) == 0.0  # 6,000 + 9,000; with the estimate, it would wait
    assert pacer.wait(pacer.turn("gemma-31b", 1)) == 60.0


def test_a_request_interrupted_while_it_waits_leaves_the_line():
    clock = Clock()
    pacer = refused_at_first(clock)
    sleep, pacer._sleep = pacer._sleep, lambda seconds: (_ for _ in ()).throw(KeyboardInterrupt)
    with pytest.raises(KeyboardInterrupt):
        pacer.wait(pacer.turn("gemma", 9000))
    pacer._sleep = sleep
    assert pacer.wait(pacer.turn("gemma", 9000)) == 13.0  # not 73: the first one isn't holding the room


# ---------------------------------------------------------------------- the client, with a pacer


def gemmas(*answers):
    """The evidence agent's two models with one pacer, answered in turn; (client, the models asked, the clock)."""
    clock, asked, left = Clock(), [], list(answers)
    pacer = Pacer(clock=clock, sleep=clock.sleep)

    def answer(req):
        asked.append(json.loads(req.content)["model"].split("-")[2])
        return left.pop(0)

    def gemma(model):
        return OpenAICompatClient(base_url="https://llm.example/v1", model=model, api_key="k", transport=httpx.MockTransport(answer), sleep=clock.sleep,
                                  pacer=pacer)  # fmt: skip

    return FallbackClient(gemma("gemma-4-31b-it"), gemma("gemma-4-26b-a4b-it")), asked, clock


def ok(tokens=5000):
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "ok"}}], "usage": {"prompt_tokens": tokens}})


HI = [{"role": "user", "content": "hi"}]


def test_a_429_is_waited_out_on_the_same_model_and_logged_in_full_once(caplog):
    caplog.set_level(logging.INFO, logger="docscout")
    client, asked, clock = gemmas(google_429(), google_429(wait="20s"), ok(), ok())
    assert client.chat(HI)["choices"][0]["message"]["content"] == "ok"
    assert asked == ["31b", "31b", "31b"] and client.last_statuses == [429, 429, 200]
    assert clock.now == client.last_waited == pytest.approx(47.101761022 + 3 + 20 + 3)
    client.chat(HI)
    assert client.last_statuses == [200] and client.last_waited == 0.0  # each request's own
    first, second = [r.getMessage() for r in caplog.records]
    assert first.startswith(f"gemma-4-31b-it answered 429 ({A_MINUTE}): every request to it waits 50 s. The whole answer: ")
    assert '"quotaValue":"16000"' in first.replace(" ", "") and "Please retry in 47.101761022s." in first and "\n" not in first
    assert second == f"gemma-4-31b-it answered 429 ({A_MINUTE}): every request to it waits 23 s."


def test_a_limit_for_the_day_stops_the_run_instead_of_asking_the_other_model(caplog):
    client, asked, clock = gemmas(google_429(wait="31s", quota=A_DAY))
    with pytest.raises(LLMLimitReached, match=r"too long to wait out \(429\): You exceeded your current quota"):
        client.chat(HI)
    assert asked == ["31b"] and clock.now == 0.0 and client.last_statuses == [429]
    assert f"gemma-4-31b-it answered 429, for a limit a run can't wait out ({A_DAY}). The whole answer: " in caplog.text


def test_the_other_model_is_asked_after_five_refusals_in_a_row_or_for_a_request_over_the_limit():
    client, asked, _ = gemmas(*[google_429()] * 5, ok())
    client.chat(HI)
    assert asked == ["31b"] * 5 + ["26b"] and client.last_statuses == [429] * 5 + [200]
    assert client.last_waited == pytest.approx(4 * (47.101761022 + 3))  # the 26B, with a limit of its own, didn't wait

    client, asked, clock = gemmas(google_429(), ok())
    client.chat([{"role": "user", "content": "x" * 60_000}])  # about 16,700 tokens: no minute has room for it
    assert asked == ["31b", "26b"] and clock.now == 0.0


def test_a_429_that_doesnt_say_how_long_is_retried_as_a_busy_answer():
    client, asked, clock = gemmas(httpx.Response(429, text="slow down"), httpx.Response(503), ok())
    client.chat(HI)
    assert asked == ["31b"] * 3 and client.last_statuses == [429, 503, 200] and clock.now == 25.0  # 5 s, then 20 s


def test_three_projects_at_a_time_are_rarely_refused_and_never_lose_a_call_to_googles_limit():
    # Google as measured on 17 Dec: fixed minutes of 16,000 tokens, a request's own included, that don't start with the clock's
    # and move now and then. The wait it states ends at the clock's next minute, so it doesn't tell where its own starts.
    calls = [(2000, 24.0), (7500, 80.0), (4500, 50.0), (3000, 16.0), (6000, 62.0)]  # tokens, and the seconds an answer takes

    def ask_google(with_pacer):
        clock, minutes, refusals, lost = SharedClock(3), {}, [], []
        pacer = Pacer(clock=clock, sleep=clock.sleep) if with_pacer else None

        def project(first):
            asking = {}

            def google(req):
                start = 25.0 if clock.now < 700 else 51.0
                minute = (start, math.floor((clock.now - start) / 60))
                if minutes.get(minute, 0) + asking["tokens"] > 16000:
                    left = 60 - clock.now % 60
                    clock.sleep(0.5)
                    return google_429(wait=f"{left:.9f}s", delay=f"{int(left)}s")
                minutes[minute] = minutes.get(minute, 0) + asking["tokens"]
                clock.sleep(asking["seconds"])
                return ok(asking["tokens"])

            client = OpenAICompatClient(base_url="https://llm.example/v1", model="gemma-4-31b-it", api_key="k", transport=httpx.MockTransport(google),
                                        sleep=clock.sleep, pacer=pacer)  # fmt: skip
            clock.sleep(first)  # they don't start in the same instant
            for i in range(25):
                asking["tokens"], asking["seconds"] = calls[(first + i) % len(calls)]
                try:
                    client.chat([{"role": "user", "content": "x" * int(asking["tokens"] * 3.6)}])
                except LLMError:  # the evidence agent would ask the other model
                    lost.append(client.last_statuses)
                refusals.append(client.last_statuses.count(429))

        together(clock, *(lambda first=first: project(first) for first in range(3)))
        return sum(refusals), max(refusals), len(lost)

    refused, for_one_call, lost = ask_google(with_pacer=True)
    assert refused < 10 and for_one_call <= 2 and lost == 0
    refused, _, lost = ask_google(with_pacer=False)  # waits of 5, 20 and 60 s, and then the call fails
    assert refused > 30 and lost > 0


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the user folders come from the XDG variables on Linux")
def test_the_projects_one_command_checks_share_one_pacer(tmp_path, monkeypatch):
    from docscout import cli
    from docscout.run import evidence

    for folder in ("CONFIG", "DATA", "CACHE"):
        monkeypatch.setenv(f"XDG_{folder}_HOME", str(tmp_path / folder.lower()))
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    clients, at_a_time = [], []

    def run(gh, rest, client, tracer, repos, *, make_client, parallel, **others):
        clients.extend([client, make_client(), make_client()])
        at_a_time.append(parallel)
        return {"picks": [], "totals": {}}, tmp_path / "run.json"

    monkeypatch.setattr(evidence, "run", run)
    monkeypatch.setattr(cli, "_github", lambda cfg: contextlib.nullcontext())
    assert cli.main(["evidence", "org/app", "org/api"]) == 0
    assert at_a_time == [3]  # by default, since the trial's run of 17 Dec
    pacers = {getattr(c, "primary", c)._pacer for c in clients}
    assert len(clients) == 3 and len(pacers) == 1 and isinstance(pacers.pop(), Pacer)
