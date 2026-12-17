"""M8 step 8d (docs/PLAN.md section 23): the evidence agent and ``docscout evidence``. Gemma reads a
thread with tools, and code checks its answer and decides. Nothing here calls GitHub, a model or
Sentry: the model, GitHub and the Sentry SDK are stand-ins."""

from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pytest

from docscout import tracing
from docscout.analyze import evidence_verdict as verdicts
from docscout.analyze.evidence_inputs import FileCache, Pick, PickFiles, guide_paths, load_or_gather, outside_docs_fix, passages, snapshot_path
from docscout.analyze.spec_search import index_spec, shown
from docscout.llm import evidence_agent
from docscout.llm.base import LLMConnectionError, LLMDisconnected, LLMError, LLMUnavailable
from docscout.llm.evidence_agent import LAST_TURN, TEXT_NUDGE, Answer, ask
from docscout.run import evidence

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
SHA = "abc1234"

SPEC = {
    "openapi": "3.0.0",
    "info": {"title": "Forms API", "version": "1"},
    "paths": {
        "/forms/{id}/submissions": {
            "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
            "get": {
                "summary": "List a form's submissions",
                "parameters": [{"name": "status", "in": "query", "schema": {"type": "string", "enum": ["completed", "partial"]}}],
                "responses": {"200": {"description": "OK", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Submission"}}}}},
            }
        }
    },
    "components": {"schemas": {"Submission": {"type": "object", "properties": {
        "id": {"type": "string", "description": "The submission's ID, unique in the workspace"},
        "data": {"type": "object", "additionalProperties": {"type": "string"}},  # no description: the gap
    }}}},
}  # fmt: skip

# Like OpnForm #954: the API worked as designed, and the asker lacked the fact.
THREAD = {
    "kind": "issue", "number": 954, "url": "https://github.com/org/app/issues/954", "title": "GET /submissions returns field IDs instead of names",
    "created": "2026-03-01T00:00:00Z", "closed": None, "asker": "a1",
    "text": "The submission data comes back keyed by field IDs. Which field is each ID? I looked in the docs but found nothing about it.",
    "messages": [
        {"who": "team", "person": "p2", "created": "2026-03-02", "text": "This is by design: data is keyed by the field ID. A PR to document this would be welcome."},
        {"who": "asker", "person": "p1", "created": "2026-03-03", "text": "Thanks! I spent two hours on this before asking."},
    ],
    "labels_added": [], "linked_prs": [],
}  # fmt: skip

COUNTING = {
    "kind": "docs_question", "needed": "what the keys of data are", "fact": "meaning", "spec_file": "openapi.json", "spec_entry": "Submission.data",
    "docs_state_it": "no", "worked_as_designed": "yes", "design_quote": "This is by design: data is keyed by the field ID.",
    "cost_quote": "I spent two hours on this before asking", "asked_in_docs_quote": "I looked in the docs but found nothing about it",
    "invited_pr_quote": "A PR to document this would be welcome",
}  # fmt: skip


def spec_index(spec=SPEC):
    return index_spec(json.dumps(spec))


def described(text="The answers, keyed by the ID of each field of the form."):
    spec = json.loads(json.dumps(SPEC))
    spec["components"]["schemas"]["Submission"]["properties"]["data"]["description"] = text
    return spec


# ---------------------------------------------------------------------- the spec the tools search


def test_a_spec_is_indexed_as_operations_parameters_and_fields_named_as_the_scorer_names_them():
    index = spec_index()
    assert (index.title, index.version, index.operations) == ("Forms API", "OpenAPI 3.0.0", 1)
    names = [e.name for e in index.entries]
    assert names[:3] == ["GET /forms/{id}/submissions", "GET /forms/{id}/submissions parameter id", "GET /forms/{id}/submissions parameter status"]
    assert {"Submission.id", "Submission.data"} <= set(names)
    status = index.find("GET /forms/{id}/submissions parameter status")
    assert status.values == ["completed", "partial"] and status.documents("values") and not status.documents("meaning")
    assert not index.find("Submission.data").documents("meaning") and index.find("Submission.id").documents("meaning")
    assert index_spec("# Just a README") is None


def test_search_puts_names_first_and_find_takes_an_exact_or_unique_name():
    index = spec_index()
    assert index.search("submission data")[0].name == "Submission.data"
    assert index.search("unique workspace")[0].name == "Submission.id"  # from its description
    assert index.search("x") == [] and index.search("zebra") == []
    assert index.find("submission.DATA").name == "Submission.data"
    assert index.find("data").name == "Submission.data"  # the only name that ends with it
    assert index.find("id") is None  # Submission.id and the path parameter id: too vague
    assert shown(index.find("Submission.id"), chars=10)["description"] == "The submi…"


# ---------------------------------------------------------------------- code's checks and the verdict


class Files:
    """PickFiles' checks, on one spec now and as it was when the thread was opened."""

    def __init__(self, now=SPEC, then=SPEC, guides=None, readable=True, docs_since=None):
        self.now, self.then = spec_index(now) if now else None, spec_index(then) if then else None
        self._guides, self._readable, self.docs_since = guides or {}, readable, docs_since  # docs_since: when the API docs were added

    def entry(self, file, name):
        found = self.now.find(name) if self.now else None
        return ("openapi.json", found) if found else (None, None)

    def in_spec_descriptions(self, quote, matches):
        return bool(self.now) and any(matches(quote, [e.description, " ".join(e.values)]) for e in self.now.entries)

    def guides(self):
        return self._guides

    def spec_before(self, path, when):
        return ("0ld5ha1", self.then) if self.then else (None, None)

    def api_docs(self, spec_file=""):
        return "openapi.json"

    def existed_before(self, path, when):
        return self.docs_since is None or when > self.docs_since

    def readable(self):
        return self._readable


# Like THREAD, but the team says the docs don't cover it, and invites no pull request.
UNCOVERED = {**THREAD, "messages": [
    {"who": "team", "person": "p2", "created": "2026-03-02", "text": "This works as intended. Our docs don't cover the keys of data yet, sorry."},
    {"who": "asker", "person": "p1", "created": "2026-03-03", "text": "Thanks! I spent two hours on this before asking."},
]}  # fmt: skip


def test_quotes_are_found_whatever_the_quote_marks_markdown_case_or_spacing():
    assert verdicts.found_in("“Data is  keyed by the FIELD id”", ["This is by design: **data** is keyed by the `field` ID."])
    assert verdicts.found_in("I spent ... before asking", ["Thanks! I spent two hours on this before asking."])
    assert not verdicts.found_in("before asking ... I spent", ["Thanks! I spent two hours on this before asking."])  # out of order
    assert not verdicts.found_in("before asking", ["I spent two hours on this before asking."])  # too short to mean anything
    assert not verdicts.found_in("I waited three weeks for an answer", ["I spent two hours on this before asking."])


def test_a_docs_question_the_spec_left_unanswered_then_and_now_counts_with_its_signs():
    result = verdicts.check(Answer(**COUNTING), THREAD, Files())
    assert result["outcome"] == "counts" and result["why"] == "Submission.data lacked a description then and still does"
    assert result["signs"] == ["invited_pr", "asked_in_docs"] and result["rejected"] == []
    assert result["entry"] == {"file": "openapi.json", "name": "Submission.data", "documented_now": False, "then": {"commit": "0ld5ha1", "state": "undocumented"}}
    assert verdicts.decide([result], None) == {"verdict": "strong", "signs": ["asked_in_docs", "invited_pr"], "counting": [954]}


def test_a_quote_that_isnt_where_it_must_be_is_dropped_and_gives_no_sign():
    answer = Answer(**{**COUNTING, "invited_pr_quote": "I looked in the docs but found nothing about it",  # the asker's words, not the team's
                       "asked_in_docs_quote": "", "cost_quote": "I waited three weeks for an answer"})  # fmt: skip
    result = verdicts.check(answer, THREAD, Files())
    assert result["outcome"] == "counts" and result["signs"] == []
    assert result["rejected"] == ["cost_quote", "invited_pr_quote"]
    assert verdicts.decide([result], None)["verdict"] == "some"  # counting, with no second sign
    labelled = verdicts.check(answer, {**THREAD, "labels_added": ["documentation"]}, Files())
    assert labelled["signs"] == ["docs_label"] and verdicts.decide([labelled], None)["verdict"] == "strong"


def test_docs_that_state_the_fact_now_meet_the_demand_and_a_made_up_docs_quote_is_dropped():
    met = verdicts.check(Answer(**{**COUNTING, "spec_entry": "Submission.id", "docs_state_it": "yes", "docs_quote": "unique in the workspace"}), THREAD, Files())
    assert met["outcome"] == "met" and met["quotes"]["docs_quote"] == "unique in the workspace"
    assert verdicts.decide([met], None)["verdict"] == "history"
    guide = Files(guides={"docs/api.md": "## Submissions\nThe data object is keyed by field ID."})
    in_guide = verdicts.check(Answer(**{**COUNTING, "asked_in_docs_quote": "", "docs_state_it": "yes", "docs_quote": "data object is keyed by field ID"}), THREAD, guide)
    assert in_guide["outcome"] == "met" and in_guide["why"] == "the guides state it now"
    # Decision 1: the asker asked for it in the reference, so a guide doesn't meet the demand.
    asked = verdicts.check(Answer(**{**COUNTING, "docs_state_it": "yes", "docs_quote": "data object is keyed by field ID"}), THREAD, guide)
    assert asked["outcome"] == "counts"
    made_up = verdicts.check(Answer(**{**COUNTING, "docs_state_it": "yes", "docs_quote": "data is a map of field IDs to answers"}), THREAD, Files())
    assert "docs_quote" in made_up["rejected"] and made_up["outcome"] == "counts"


def test_the_spec_when_the_thread_was_opened_and_now_decide_the_outcome():
    # Described when the thread was opened: the asker could have read it.
    assert verdicts.check(Answer(**COUNTING), THREAD, Files(then=described()))["outcome"] == "no"
    # Described now, and Gemma didn't say the description misses the fact: code can't tell.
    some = verdicts.check(Answer(**{**COUNTING, "docs_state_it": "unclear"}), THREAD, Files(now=described(), then=SPEC))
    assert some["outcome"] == "some"
    # No spec then: what the docs lacked then can't be checked, so the project decides (16 Dec:
    # TeamPass #4556 and Ampache #4157 counted as "lacked a description then and still does").
    no_spec = verdicts.check(Answer(**{**COUNTING, "invited_pr_quote": ""}), THREAD, Files(then=None))
    assert no_spec["entry"]["then"]["state"] == "no spec" and no_spec["outcome"] == "some"
    assert no_spec["why"] == "Submission.data lacks a description, but openapi.json came after the thread, and no one from the project says the docs lack it"
    agreed = verdicts.check(Answer(**COUNTING), THREAD, Files(then=None))  # the team invited the pull request: history
    assert agreed["outcome"] == "met" and agreed["why"] == "openapi.json was added after the thread was opened"


def test_an_entry_with_a_description_counts_only_when_the_project_says_the_docs_lack_the_fact():
    # 14 Dec: Gokapi #411, dagu #534 and eudi #181 named entries with descriptions, and counted as
    # "lacked a description then and still does". Whether the words state the fact is Gemma's word.
    invited = verdicts.check(Answer(**COUNTING), THREAD, Files(now=described(), then=described()))
    assert invited["outcome"] == "counts" and invited["entry"]["documented_now"] is True
    assert invited["why"] == "Submission.data has a description, which Gemma says leaves the fact out, and someone from the project invited the pull request"
    alone = verdicts.check(Answer(**{**COUNTING, "invited_pr_quote": ""}), THREAD, Files(now=described(), then=described()))
    assert alone["outcome"] == "some" and alone["why"].endswith("and no one from the project says the docs lack it")
    # The spec came after the thread: what the project agreed was lacking is history.
    later = verdicts.check(Answer(**COUNTING), THREAD, Files(now=described(), then=None))
    assert later["outcome"] == "met" and later["why"] == "openapi.json was added after the thread was opened"


def test_bugs_other_kinds_and_threads_without_a_spec_entry():
    assert verdicts.check(Answer(**{**COUNTING, "worked_as_designed": "no"}), THREAD, Files())["outcome"] == "no"
    assert verdicts.check(Answer(**{**COUNTING, "kind": "feature_request"}), THREAD, Files())["why"] == "not a docs question: feature request"
    no_entry = {**COUNTING, "spec_entry": "", "spec_file": ""}
    # 14 Dec: 16 threads counted on Gemma's word alone. Now someone from the project must agree.
    invited = verdicts.check(Answer(**no_entry), THREAD, Files())
    assert invited["outcome"] == "counts"
    assert invited["why"] == "Gemma found no answer in the docs DocScout can read, and someone from the project invited the pull request"
    alone = {**no_entry, "invited_pr_quote": ""}
    assert verdicts.check(Answer(**alone), THREAD, Files())["outcome"] == "some"
    askers = Answer(**{**alone, "docs_missing_quote": "I looked in the docs but found nothing about it"})  # the asker's words
    assert verdicts.check(askers, THREAD, Files())["outcome"] == "some"
    said = verdicts.check(Answer(**{**alone, "docs_missing_quote": "Our docs don't cover the keys of data yet"}), UNCOVERED, Files())
    assert said["outcome"] == "counts" and said["why"].endswith("and someone from the project said the docs don't cover it")
    # The API docs came after the thread (bull-board #806, tugtainer #87): history.
    later = verdicts.check(Answer(**no_entry), THREAD, Files(docs_since="2026-06-01T00:00:00Z"))
    assert later["outcome"] == "met" and later["why"] == "openapi.json was added after the thread was opened"
    assert verdicts.check(Answer(**{**no_entry, "docs_state_it": "unclear"}), THREAD, Files())["outcome"] == "some"
    unreadable = Files(now=None, then=None, readable=False)
    assert verdicts.check(Answer(**{**alone, "docs_state_it": "unclear"}), THREAD, unreadable)["outcome"] == "some"
    assert verdicts.check(askers, THREAD, unreadable)["outcome"] == "some"  # the asker alone counted until 14 Dec
    assert verdicts.check(Answer(**no_entry), THREAD, unreadable)["why"] == "DocScout can't read the docs, and someone from the project invited the pull request"
    unknown = verdicts.check(Answer(**{**COUNTING, "spec_entry": "Submission.answers"}), THREAD, Files())
    assert "spec_entry" in unknown["rejected"]
    assert verdicts.check(None, THREAD, Files())["why"] == "Gemma gave no answer"
    busy = verdicts.check(None, THREAD, Files(), error='LLM provider error 503: [{"error": {"code": 503}}]')
    assert busy["outcome"] == "error" and busy["why"] == "no answer: LLM provider error 503"  # not Gemma's failure


def test_the_verdict_needs_a_counting_thread_and_a_second_sign():
    counts = {"outcome": "counts", "signs": [], "asker": "a1", "number": 1}
    assert verdicts.decide([counts, {**counts, "number": 2, "asker": "b2"}], None)["signs"] == ["second_issue"]
    assert verdicts.decide([counts, {**counts, "number": 2}], None)["verdict"] == "some"  # the same person twice
    # 16 Dec: an outside docs fix and the asker's own words are shown, but don't make it strong.
    fixed = verdicts.decide([counts], {"number": 1314, "title": "Document the API", "merged": "2026-05-01"})
    assert fixed == {"verdict": "some", "signs": ["outside_docs_fix"], "counting": [1]}
    assert verdicts.decide([{**counts, "signs": ["asked_in_docs"]}], {"number": 1314})["verdict"] == "some"  # godoxy #213
    for sign in ("invited_pr", "pointed_to_docs", "docs_label"):  # someone else: the team, a reply, a label
        assert verdicts.decide([{**counts, "signs": ["asked_in_docs", sign]}], None)["verdict"] == "strong"
    assert verdicts.decide([counts, {**counts, "number": 2, "asker": "b2"}], None)["verdict"] == "strong"  # a second asker
    assert verdicts.decide([{"outcome": "met"}, {"outcome": "no"}], {"number": 1})["verdict"] == "history"  # a fix alone isn't evidence
    assert verdicts.decide([{"outcome": "no"}], None)["verdict"] == "none"
    assert verdicts.decide([{"outcome": "error"}], None)["verdict"] == "not_checked"
    assert verdicts.decide([], None)["verdict"] == "none"


# ---------------------------------------------------------------------- the agent loop


class Client:
    """The model: answers each chat with the next canned reply, and keeps what it was sent."""

    model = "gemma-test"
    name = "openai_compatible:gemma-test"

    def __init__(self, *replies):
        self.replies, self.sent, self.last_statuses = list(replies), [], [200]

    def chat(self, messages, tools=None, *, temperature=0):
        self.sent.append({"messages": json.loads(json.dumps(messages)), "tools": [t["function"]["name"] for t in tools or []]})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def close(self):
        pass


def call(name, arguments, call_id=None):
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments)}}


def reply(*calls, content=None, usage=(1000, 40, 300)):
    return {"id": "resp-1", "model": "gemma-test", "choices": [{"index": 0, "finish_reason": "tool_calls" if calls else "stop",
            "message": {"role": "assistant", "content": content, "tool_calls": list(calls) or None}}],
            "usage": {"prompt_tokens": usage[0], "completion_tokens": usage[1], "total_tokens": sum(usage)}}  # fmt: skip


@pytest.fixture
def pick_files(tmp_path):
    files = FileCache(tmp_path / "cache")
    target = tmp_path / "cache" / "files" / "org__app" / SHA / "openapi.json"
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(SPEC))
    pick = Pick(full_name="org/app", as_of="2026-11-19", branch="main", commit=SHA, gathered="2026-12-14T12:00:00Z",
                specs=[{"path": "openapi.json", "title": "Forms API", "version": "OpenAPI 3.0.0", "operations": 1, "measured": True}])  # fmt: skip
    return PickFiles(GitHubStub(), pick, files)


class GitHubStub:
    """GitHub, for the files a check fetches: each spec was last changed at SHA."""

    def __init__(self):
        self.requests = []

    def get_json(self, path, params=None):
        self.requests.append(path)
        return [{"sha": SHA}]

    def get_file(self, full_name, path, ref=None, max_bytes=0):
        self.requests.append(f"{path}@{ref}")
        return None


def test_gemma_looks_the_fact_up_then_answers_with_submit_answer(pick_files):
    client = Client(reply(call("search_spec", {"words": "submission data"}, "c1")), reply(call("submit_answer", COUNTING, "c2")))
    run = ask(client, pick_files, THREAD, tracer=tracing.Tracer(), provider="gcp.gemini", conversation_id="ev-1")
    assert run.answer == Answer(**COUNTING) and run.error == ""
    assert [t.name for t in run.tools] == ["search_spec", "submit_answer"] and run.tools[0].results >= 1
    assert client.sent[0]["tools"] == ["list_specs", "search_spec", "search_guides", "submit_answer"]
    sent = client.sent[1]["messages"]
    assert sent[0]["role"] == "system" and "<thread>" in sent[1]["content"] and "p1 (the asker)" in sent[1]["content"]
    assert sent[2]["tool_calls"][0]["id"] == "c1"
    assert sent[3]["role"] == "tool" and sent[3]["tool_call_id"] == "c1" and json.loads(sent[3]["content"])["results"][0]["name"] == "Submission.data"
    assert run.totals() == {"input": 2000, "output": 80, "thinking": 600}


def test_answers_code_cant_read_get_a_second_chance(pick_files):
    broken = Client(reply(call("submit_answer", "{kind: docs_question", "c1")), reply(call("submit_answer", COUNTING, "c2")))
    run = ask(broken, pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-2")
    assert run.answer is not None and run.broken_answers == 1
    assert "valid JSON" in json.loads(broken.sent[1]["messages"][-1]["content"])["error"]
    in_text = Client(reply(content="<thought>It's a docs question.</thought>" + json.dumps(COUNTING)))
    run = ask(in_text, pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-3")
    assert run.answer == Answer(**COUNTING) and run.text_answers == 1 and len(run.calls) == 1
    chatty = Client(reply(content="I think the docs are missing this."), reply(call("submit_answer", COUNTING)))
    run = ask(chatty, pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-4")
    assert run.answer is not None and chatty.sent[1]["messages"][-1] == {"role": "user", "content": TEXT_NUDGE}
    assert chatty.sent[1]["messages"][-2] == {"role": "assistant", "content": "I think the docs are missing this."}


def test_the_last_round_offers_only_submit_answer(pick_files):
    client = Client(reply(call("search_spec", {"words": "data"}, "c1")), reply(call("search_guides", {"words": "data"}, "c2")),
                    reply(call("submit_answer", COUNTING, "c3")))  # fmt: skip
    run = ask(client, pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-5", max_rounds=3)
    assert run.answer is not None and client.sent[2]["tools"] == ["submit_answer"]
    assert client.sent[2]["messages"][-1] == {"role": "user", "content": LAST_TURN}
    endless = Client(reply(call("search_spec", {"words": "data"})), reply(call("search_spec", {"words": "field"})))
    run = ask(endless, pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-6", max_rounds=2)
    assert run.answer is None and run.error == "no answer" and [t.name for t in run.tools] == ["search_spec", "search_spec"]
    assert endless.sent[1]["messages"][2]["tool_calls"][0]["id"] == "call_0_0"  # a call without an id gets one


def test_a_failed_model_call_ends_the_thread_and_an_unusable_model_ends_the_run(pick_files):
    client, seen = Client(LLMError("LLM provider error 500: busy")), []
    run = ask(client, pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-7", after=lambda a, e: seen.append((a, e)) or {})
    assert run.answer is None and run.error == "LLM provider error 500: busy" and run.calls[0].attempts == [200]
    assert seen == [(None, "LLM provider error 500: busy")]  # code's check is told why there's no answer
    with pytest.raises(LLMUnavailable):
        ask(Client(LLMUnavailable("bad key")), pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-8")


def test_a_dropped_connection_is_waited_out_once_the_model_has_answered(pick_files):
    waits = []
    reconnect = evidence_agent.Reconnect(waits=(30, 120), sleep=waits.append)
    down = LLMConnectionError("Can't connect to the LLM provider")
    # Before any answer: a wrong address, or no network, so the run stops at once.
    with pytest.raises(LLMConnectionError):
        ask(Client(down), pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-10", reconnect=reconnect)
    assert waits == []
    client = Client(reply(call("search_spec", {"words": "submission data"}, "c1")), down, reply(call("submit_answer", COUNTING, "c2")))
    run = ask(client, pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-11", reconnect=reconnect)
    assert run.answer is not None and waits == [30] and [c.reconnects for c in run.calls] == [0, 1]
    # Once the waits run out, the run stops, as before.
    with pytest.raises(LLMUnavailable):
        ask(Client(down, down, down), pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-12", reconnect=reconnect)
    assert waits == [30, 30, 120]


def test_a_connection_closed_without_an_answer_is_waited_out_too(pick_files):
    # 16 Dec: TeamPass #4840 was lost when Google closed both models' connections, with the network up.
    waits = []
    reconnect = evidence_agent.Reconnect(waits=(30, 120), sleep=waits.append)
    closed = LLMDisconnected("the LLM provider closed the connection without answering: Server disconnected")
    run = ask(Client(closed), pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-13", reconnect=reconnect)
    assert run.answer is None and run.error.startswith("the LLM provider closed") and waits == []  # before any answer: one failed call
    client = Client(reply(call("search_spec", {"words": "submission data"}, "c1")), closed, reply(call("submit_answer", COUNTING, "c2")))
    run = ask(client, pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-14", reconnect=reconnect)
    assert run.answer is not None and waits == [30] and [c.reconnects for c in run.calls] == [0, 1]
    run = ask(Client(closed, closed, closed), pick_files, THREAD, tracer=tracing.Tracer(), provider="openai", conversation_id="ev-15", reconnect=reconnect)
    assert run.answer is None and run.calls[-1].reconnects == 2 and waits == [30, 30, 120]  # once the waits run out: the thread fails, the run goes on


def test_tool_mistakes_are_told_to_gemma(pick_files):
    box = evidence_agent.Toolbox(pick_files)
    for name, arguments, error in (("search_spec", {}, "needs words"), ("search_spec", {"words": "x", "file": "other.yaml"}, "isn't one of"),
                                   ("fetch_url", {}, "no tool named"), ("search_guides", "{oops", "valid JSON")):  # fmt: skip
        with pytest.raises(evidence_agent.ToolError, match=error):
            box.run(name, arguments)
    assert json.loads(box.run("search_guides", {"words": "data"})[0]) == {"results": [], "note": "The repo has no Markdown docs that DocScout found."}
    assert json.loads(box.run("list_specs", "")[0])["results"][0]["file"] == "openapi.json"


def test_tokens_count_thinking_whether_or_not_the_provider_reports_it():
    assert evidence_agent._usage({"usage": {"prompt_tokens": 81, "completion_tokens": 17, "total_tokens": 153}}) == (81, 17, 55)  # Google, 14 Dec
    details = {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150, "completion_tokens_details": {"reasoning_tokens": 30}}
    assert evidence_agent._usage({"usage": details}) == (100, 20, 30)
    assert evidence_agent._usage({}) == (0, 0, 0)


def test_the_thread_is_sent_without_logins_inside_delimiters():
    pick = Pick(full_name="org/app", as_of="2026-11-19", branch="main", commit=SHA, gathered="", gap={"kind": "spec", "score": 62, "summary": "fields lack descriptions", "findings": ["34% of fields have no description"]})
    text = evidence_agent.thread_message(pick, {**THREAD, "labels_added": ["documentation"], "linked_prs": [{"number": 7, "merged": True}]})
    assert "as it was on 2026-11-19" in text and "gap 62/100" in text and "- 34% of fields have no description" in text
    assert "Labels the project's team added: documentation." in text and "#7 (merged)" in text
    assert text.index("<thread>") < text.index("p2 (the project's team, 2026-03-02)") < text.index("</thread>")


# ---------------------------------------------------------------------- the trace


class Span:
    def __init__(self, name, attributes, parent):
        self.name, self.attributes, self.parent, self.status = name, dict(attributes or {}), parent, None

    def set_attribute(self, key, value):
        self.attributes[key] = value

    def set_attributes(self, attributes):
        self.attributes.update(attributes)


class Scope:
    def __init__(self, sdk):
        self.sdk = sdk

    def set_conversation_id(self, value):
        self.sdk.conversations.append(value)

    def remove_conversation_id(self):
        self.sdk.conversations.append(None)


class SDK:
    """The Sentry SDK's calls the tracer makes, kept as spans with their parents."""

    def __init__(self):
        self.spans, self.stack, self.traces, self.conversations, self.captured, self.flushed = [], [], 0, [], [], False

    @contextmanager
    def start_span(self, name, attributes=None):
        span = Span(name, attributes, self.stack[-1] if self.stack else None)
        self.spans.append(span)
        self.stack.append(span)
        try:
            yield span
        finally:
            self.stack.pop()

    def new_trace(self):
        self.traces += 1

    def get_current_scope(self):
        return Scope(self)

    def capture_exception(self, exc):
        self.captured.append(exc)

    def flush(self, timeout=None):
        self.flushed = True


def test_each_thread_is_an_invoke_agent_span_with_its_model_and_tool_calls(pick_files):
    sdk = SDK()
    thought = "<thought>Look the field up first.</thought>"
    client = Client(reply(call("search_spec", {"words": "submission data"}, "c1"), content=thought), reply(call("submit_answer", "{oops", "c2")),
                    reply(call("submit_answer", COUNTING, "c3")))  # fmt: skip
    run = ask(client, pick_files, THREAD, tracer=tracing.Tracer(sdk), provider="gcp.gemini", conversation_id="ev-9",
              after=lambda answer, error: {"docscout.outcome": "counts"})  # fmt: skip
    assert run.answer is not None
    agent = sdk.spans[0]
    assert agent.name == "invoke_agent DocScout evidence" and agent.parent is None
    assert [(s.name, s.attributes["sentry.op"]) for s in sdk.spans[1:]] == [
        ("chat gemma-test", "gen_ai.chat"), ("execute_tool search_spec", "gen_ai.execute_tool"), ("chat gemma-test", "gen_ai.chat"),
        ("execute_tool submit_answer", "gen_ai.execute_tool"), ("chat gemma-test", "gen_ai.chat"), ("execute_tool submit_answer", "gen_ai.execute_tool")]  # fmt: skip
    assert all(s.parent is agent for s in sdk.spans[1:])  # siblings: a model call ends before its tools run
    a = agent.attributes
    assert a["gen_ai.operation.name"] == "invoke_agent" and a["gen_ai.provider.name"] == "gcp.gemini" and a["gen_ai.conversation.id"] == "ev-9"
    assert a["gen_ai.usage.input_tokens"] == 3000 and a["gen_ai.usage.output_tokens"] == 1020 and a["gen_ai.usage.reasoning.output_tokens"] == 900
    assert a["docscout.broken_answers"] == 1 and a["docscout.outcome"] == "counts" and isinstance(a["gen_ai.tool.definitions"], str)
    first = sdk.spans[1].attributes
    assert json.loads(first["gen_ai.output.messages"])[0]["parts"][:2] == [
        {"type": "reasoning", "content": "Look the field up first."}, {"type": "tool_call", "id": "c1", "name": "search_spec", "arguments": {"words": "submission data"}}]  # fmt: skip
    assert "gen_ai.system_instructions" in first and not any(m["role"] == "system" for m in json.loads(first["gen_ai.input.messages"]))
    tool_reply = json.loads(sdk.spans[3].attributes["gen_ai.input.messages"])[-1]
    assert tool_reply == {"role": "tool", "parts": [{"type": "tool_call_response", "id": "c1", "name": "search_spec", "content": tool_reply["parts"][0]["content"]}]}
    broken = sdk.spans[4]
    assert broken.status == "error" and broken.attributes["error.type"] == "InvalidAnswer"
    assert sdk.conversations == ["ev-9", None]


def test_without_a_dsn_or_the_sdk_nothing_is_traced(monkeypatch):
    assert not tracing.setup(None, environment="local", release="docscout@0").enabled
    monkeypatch.setitem(sys.modules, "sentry_sdk", None)  # not installed
    tracer = tracing.setup("https://key@example.invalid/1", environment="local", release="docscout@0")
    assert not tracer.enabled
    with tracer.trace("evidence org/app", "docscout.evidence", {"x": None}) as span:
        tracer.set(span, {"a": 1})
        tracer.failed(span, "Oops")
        tracer.capture(ValueError("x"))
        tracer.conversation("ev-1")
    tracer.flush()


def test_messages_are_shown_in_sentrys_parts_shape():
    assert tracing.split_thought("<thought>a</thought>b") == ("a", "b") and tracing.split_thought("<thought>cut off") == ("cut off", "")
    assert tracing.split_thought(None) == ("", "")
    # 14 Dec: Google also opens the thinking with "<thought" and a line break, the ">" on the next line or nowhere.
    assert tracing.split_thought("<thought\nThe search found it.") == ("The search found it.", "")
    assert tracing.split_thought("<thought\n>So the spec lacks it.") == ("So the spec lacks it.", "")
    assert tracing.split_thought("<thoughts>a") == ("", "<thoughts>a")  # another word is text
    assert tracing.parts_message({"role": "assistant", "content": "<thought\nWait, check the spec."})["parts"] == [
        {"type": "reasoning", "content": "Wait, check the spec."}]  # fmt: skip
    assert tracing.parts_message({"role": "system", "content": "x"}) is None
    assert tracing.parts_message({"role": "user", "content": "hi"}) == {"role": "user", "parts": [{"type": "text", "content": "hi"}]}
    assert tracing.parts_message({"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "function": {"name": "f", "arguments": "{bad"}}]})["parts"] == [
        {"type": "tool_call", "id": "c1", "name": "f", "arguments": "{bad"}]  # fmt: skip
    assert tracing._clean({"a": None, "b": [1], "c": {"d": "é"}, "e": True}) == {"b": "[1]", "c": '{"d": "é"}', "e": True}
    assert tracing.provider_name({"base_url": "https://generativelanguage.googleapis.com/v1beta/openai"}) == "gcp.gemini"
    assert tracing.provider_name({"provider": "ollama", "base_url": "http://localhost:11434"}) == "ollama"


# ---------------------------------------------------------------------- what code gathers


def test_guides_are_cut_into_passages_under_their_headings():
    text = "# API\n\nIntro line.\n\n## Submissions\nThe data object is keyed by field ID.\nEach value is the answer.\n\n" + ("word " * 150)
    found = passages("docs/api.md", text)
    assert [p.text for p in found[:2]] == ["API | Intro line.", "Submissions | The data object is keyed by field ID. Each value is the answer."]
    assert found[1].line == 6 and {"submissions", "data", "keyed"} <= found[1].words
    assert [len(p.text) <= 515 for p in found] == [True] * 4  # 150 words: two more pieces
    assert passages("a.md", "x" * 1200)[0].text == "x" * 500


def test_guide_paths_put_the_readme_and_api_docs_first_and_skip_the_rest():
    tree = [{"path": p, "type": "blob", "size": 100} for p in ("docs/setup.md", "CHANGELOG.md", "docs/adr/001-api.md", "README.md",
            "docs/api/webhooks.md", "src/notes.md", ".github/ISSUE_TEMPLATE.md", "docs/contributing.md")]  # fmt: skip
    tree += [{"path": "docs/huge.md", "type": "blob", "size": 10**7}, {"path": "docs", "type": "tree"}]
    assert guide_paths(tree) == ["README.md", "docs/api/webhooks.md", "docs/setup.md", "src/notes.md"]


class Merged:
    """GitHub's search for merged pull requests."""

    def __init__(self, nodes):
        self.nodes, self.queries = nodes, []

    def graphql(self, query, variables):
        self.queries.append(variables["q"])
        return {"search": {"nodes": self.nodes}}


def merged_pr(number, login, merged, paths, assoc="CONTRIBUTOR", typename="User"):
    return {"number": number, "title": f"PR {number}", "mergedAt": merged, "authorAssociation": assoc, "author": {"login": login, "__typename": typename},
            "files": {"nodes": [{"path": p} for p in paths]}}  # fmt: skip


def test_an_outside_contributors_docs_fix_is_the_newest_docs_only_pr_merged_in_the_year_before():
    gh = Merged([
        merged_pr(1, "ana", "2026-05-01T00:00:00Z", ["docs/api.md"]),
        merged_pr(2, "ana", "2026-09-01T00:00:00Z", ["docs/api.md", "src/app.py"]),  # code too
        merged_pr(3, "bo", "2026-10-01T00:00:00Z", ["openapi.yaml"], assoc="MEMBER"),  # the team
        merged_pr(4, "dependabot", "2026-10-02T00:00:00Z", ["README.md"], typename="Bot"),
        merged_pr(5, "cy", "2026-10-03T00:00:00Z", ["CHANGELOG.md"]),  # only the changelog
        merged_pr(6, "dee", "2026-08-01T00:00:00Z", ["README.md"]),
        merged_pr(7, "eve", "2026-10-04T00:00:00Z", ["README.md"]),  # a maintainer by the PR history
    ])  # fmt: skip
    found = outside_docs_fix(gh, "org/app", {"eve"}, datetime(2026, 11, 19, 23, 59, 59, tzinfo=timezone.utc))
    assert found == {"number": 6, "title": "PR 6", "merged": "2026-08-01"}
    assert gh.queries[0].startswith("repo:org/app is:pr is:merged merged:2025-11-19..2026-11-19 ")


def test_files_are_cached_by_commit_and_paths_outside_the_repo_are_refused(tmp_path):
    class Files:
        def __init__(self):
            self.asked = []

        def get_file(self, full_name, path, ref=None, max_bytes=0):
            self.asked.append(path)
            return b"spec" if path == "openapi.json" else None

    gh, cache = Files(), FileCache(tmp_path)
    assert cache.get(gh, "org/app", SHA, "openapi.json", 100) == b"spec" == cache.get(gh, "org/app", SHA, "openapi.json", 100)
    assert cache.get(gh, "org/app", SHA, "gone.yaml", 100) is None is cache.get(gh, "org/app", SHA, "gone.yaml", 100)
    assert cache.get(gh, "org/app", SHA, "../../etc/passwd", 100) is None and cache.get(gh, "org/app", "main", "openapi.json", 100) is None
    assert gh.asked == ["openapi.json", "gone.yaml"]


def test_a_pinned_pick_is_gathered_once_and_read_from_its_snapshot_after(tmp_path, monkeypatch):
    from docscout.analyze import evidence_inputs

    gathered = []

    def gather(gh, rest, full_name, *, as_of, max_threads, files, now):
        gathered.append(max_threads)
        return Pick(full_name=full_name, as_of=as_of, branch="main", commit=SHA, gathered="", threads=[{"number": n} for n in range(max_threads)])

    monkeypatch.setattr(evidence_inputs, "gather", gather)
    args = {"as_of": "2026-11-19", "files": FileCache(tmp_path), "now": NOW, "data_root": tmp_path}
    first, saved = load_or_gather(None, None, "org/app", max_threads=3, **args)
    assert not saved and snapshot_path(tmp_path, "org/app", "2026-11-19").is_file()
    again, saved = load_or_gather(None, None, "org/app", max_threads=2, **args)
    assert saved and again.threads == first.threads[:2]
    load_or_gather(None, None, "org/app", max_threads=5, **args)  # more threads than were saved
    load_or_gather(None, None, "org/app", max_threads=2, fresh=True, **args)
    today, saved = load_or_gather(None, None, "org/app", max_threads=2, **{**args, "as_of": None})
    assert gathered == [3, 5, 2, 2] and not saved


# ---------------------------------------------------------------------- docscout evidence


def snapshot(root, threads, outside_fix=None, as_of="2026-11-19", full_name="org/app"):
    pick = Pick(full_name=full_name, as_of=as_of, branch="main", commit=SHA, gathered="2026-12-14T12:00:00Z", threads=threads, found=len(threads),
                specs=[{"path": "openapi.json", "title": "Forms API", "version": "OpenAPI 3.0.0", "operations": 1, "measured": True}],
                outside_fix=outside_fix)  # fmt: skip
    path = snapshot_path(root / "data", full_name, as_of)
    path.parent.mkdir(parents=True, exist_ok=True)
    from dataclasses import asdict

    path.write_text(json.dumps({**asdict(pick), "max_threads": 12}))
    spec = root / "cache" / "files" / full_name.replace("/", "__") / SHA / "openapi.json"
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text(json.dumps(SPEC))


def settings(**changes):
    return evidence.Settings(**{"as_of": "2026-11-19", "max_threads": 12, "max_rounds": 6, "run_id": "20261214-1200-abcd", "label": "before", **changes})


def test_a_pick_is_read_best_first_until_the_evidence_is_strong_and_the_run_is_saved(tmp_path):
    second = {**THREAD, "number": 1000, "asker": "b2"}
    snapshot(tmp_path, [THREAD, second])
    sdk, lines = SDK(), []
    client = Client(reply(call("search_spec", {"words": "submission data"}, "c1")), reply(call("submit_answer", COUNTING, "c2")))
    record, path = evidence.run(GitHubStub(), None, client, tracing.Tracer(sdk), [("org/app", "strong")], settings=settings(), provider="gcp.gemini",
                                now=NOW, data_root=tmp_path / "data", files=FileCache(tmp_path / "cache"), about={"model": "gemma-test"}, say=lines.append)  # fmt: skip
    pick = record["picks"][0]
    assert (pick["verdict"], pick["signs"], pick["threads_read"], pick["threads_kept"]) == ("strong", ["asked_in_docs", "invited_pr"], 1, 2)
    assert pick["from_snapshot"] and pick["threads"][0]["run"]["answer"]["spec_entry"] == "Submission.data"
    assert lines[0] == "org/app as of 2026-11-19: 2 threads to read (of 2 found), 1 spec file, 0 Markdown docs (saved inputs)"
    assert lines[1].startswith("  issue #954 counts: Submission.data lacked a description then and still does (signs: invited_pr, asked_in_docs)")
    assert lines[2].startswith("=> org/app: strong (the trial: strong), signs: asked_in_docs, invited_pr; 1 of 2 threads read")
    assert json.loads(path.read_text())["picks"][0]["verdict"] == "strong" and path.parent == tmp_path / "data" / "runs"
    t = record["totals"]
    assert (t["model_calls"], t["tool_calls"], t["answers"], t["quotes_kept"], t["input_tokens"], t["thinking_tokens"]) == (2, 1, 1, 4, 2000, 600)
    assert t["models"] == {"gemma-test": 2} and t["call_seconds_median"] is not None
    root = sdk.spans[0]
    assert sdk.traces == 1 and root.name == "evidence org/app" and root.attributes["docscout.verdict"] == "strong" and root.attributes["docscout.match"] is True
    assert [s.name for s in sdk.spans if s.parent is root] == ["gather the pick's threads and files", "invoke_agent DocScout evidence"]
    check = next(s for s in sdk.spans if s.name == "check the answer")
    assert check.parent.name == "invoke_agent DocScout evidence" and check.attributes["docscout.outcome"] == "counts"
    assert sdk.flushed


def test_a_pick_that_fails_is_kept_and_the_run_goes_on_but_an_unusable_model_stops_it(tmp_path):
    snapshot(tmp_path, [THREAD])
    sdk = SDK()

    class Broken(Client):
        def chat(self, messages, tools=None, *, temperature=0):
            raise KeyError("choices")  # a bug, as code would meet it

    args = {"settings": settings(), "provider": "openai", "now": NOW, "data_root": tmp_path / "data", "files": FileCache(tmp_path / "cache"),
            "about": {}, "say": lambda line: None}  # fmt: skip
    record, _ = evidence.run(GitHubStub(), None, Broken(), tracing.Tracer(sdk), [("org/app", None), ("org/app", None)], **args)
    assert [p["verdict"] for p in record["picks"]] == ["not_checked", "not_checked"] and "KeyError" in record["picks"][0]["error"]
    assert len(sdk.captured) == 2 and sdk.spans[0].status == "error" and record["totals"]["picks_failed"] == 2
    with pytest.raises(LLMUnavailable):
        evidence.run(GitHubStub(), None, Client(LLMUnavailable("bad key")), tracing.Tracer(), [("org/app", None)], **{**args, "settings": settings(run_id="r2")})
    stopped = json.loads((tmp_path / "data" / "runs" / "r2.json").read_text())
    assert stopped["stopped"].startswith("the model couldn't be used") and stopped["picks"] == []


def test_a_run_waits_out_a_dropped_connection_and_counts_it(tmp_path):
    snapshot(tmp_path, [THREAD])
    waits = []
    client = Client(reply(call("search_spec", {"words": "submission data"}, "c1")), LLMConnectionError("network is unreachable"),
                    reply(call("submit_answer", COUNTING, "c2")))  # fmt: skip
    record, _ = evidence.run(GitHubStub(), None, client, tracing.Tracer(), [("org/app", "strong")], settings=settings(), provider="openai", now=NOW,
                             data_root=tmp_path / "data", files=FileCache(tmp_path / "cache"), about={}, say=lambda line: None,
                             reconnect=evidence_agent.Reconnect(sleep=waits.append))  # fmt: skip
    assert record["picks"][0]["verdict"] == "strong" and waits == [30.0] and record["totals"]["reconnects"] == 1
    assert "1 dropped connection waited out" in evidence.totals_lines(record["totals"])[1]


def test_the_wait_for_the_providers_limit_is_in_the_trace_and_the_totals(tmp_path):
    snapshot(tmp_path, [THREAD])
    sdk = SDK()
    client = Client(reply(call("search_spec", {"words": "submission data"}, "c1")), reply(call("submit_answer", COUNTING, "c2")))
    client.last_statuses, client.last_waited = [429, 200], 50.1018
    record, _ = evidence.run(GitHubStub(), None, client, tracing.Tracer(sdk), [("org/app", "strong")], settings=settings(), provider="openai", now=NOW,
                             data_root=tmp_path / "data", files=FileCache(tmp_path / "cache"), about={}, say=lambda line: None)  # fmt: skip
    assert [s.attributes["docscout.waited_seconds"] for s in sdk.spans if s.name == "chat gemma-test"] == [50.1, 50.1]
    assert (record["totals"]["rate_limited"], record["totals"]["waited_seconds"]) == (2, 100.2)
    line = "The provider's limit: 2 answers of 429; calls waited 1m40s in all, counted in their times"
    assert line in evidence.totals_lines(record["totals"])
    assert not any("limit" in x for x in evidence.totals_lines(evidence.run_totals([{"seconds": 90.0, "threads_read": 1}])))  # nothing to say


def test_the_totals_tell_the_calls_that_failed_from_those_that_needed_another_try():
    # 17 Dec: of 18 calls that needed another try, 4 failed, yet the line read "4 failed, 18 answered after a retry"
    calls = [{"model": "m", "seconds": 1.0, "attempts": attempts, "error": error}
             for attempts, error in [([200], ""), ([429, 200], ""), ([0, 0, 0], "the LLM provider didn't answer in time")]]  # fmt: skip
    totals = evidence.run_totals([{"seconds": 3.0, "threads_read": 1, "threads": [{"run": {"calls": calls}}]}])
    assert evidence.totals_lines(totals)[1].startswith("Model calls: 3 (m 3): 2 needed more than one try, 1 failed; a call took 1.0 s (median)")


def test_picks_are_checked_three_at_a_time_each_with_its_own_client_and_saved_in_the_order_given(tmp_path):
    # 16 Dec: one at a time, the trial's run after took 6.7 hours, nearly all of it waiting for Gemma.
    import threading

    repos = ["a/one", "b/two", "c/three"]
    for name in repos:
        snapshot(tmp_path, [THREAD], full_name=name)
    together = threading.Barrier(3, timeout=10)  # each worker's first call waits until all 3 picks are being checked

    class Worker(Client):
        closed = False

        def chat(self, messages, tools=None, *, temperature=0):
            if not self.sent:
                together.wait()
            self.sent.append(messages)
            return reply(call("submit_answer", COUNTING, "c1"))

        def close(self):
            self.closed = True

    made, sdk, lines = [], SDK(), []

    def make_client():
        made.append(Worker())
        return made[-1]

    record, path = evidence.run(GitHubStub(), None, Client(), tracing.Tracer(sdk), [(r, "strong") for r in repos], settings=settings(), provider="openai",
                                now=NOW, data_root=tmp_path / "data", files=FileCache(tmp_path / "cache"), about={}, say=lines.append, parallel=3,
                                make_client=make_client)  # fmt: skip
    assert [p["repo"] for p in record["picks"]] == repos and [p["verdict"] for p in record["picks"]] == ["strong"] * 3
    assert record["parallel"] == 3 and [p["repo"] for p in json.loads(path.read_text())["picks"]] == repos
    assert len(made) == 3 and all(c.closed for c in made) and sum(len(c.sent) for c in made) == 3
    assert any(line.startswith("  [b/two] issue #954 counts: Submission.data lacked a description") for line in lines)  # each thread's line names its repo
    assert any(line.startswith("=> c/three: strong (the trial: strong)") for line in lines)
    assert sdk.traces == 3 and {c for c in sdk.conversations if c} == {evidence.conversation_id(settings().run_id, r, THREAD) for r in repos}
    assert record["totals"]["parallel"] == 3 and record["totals"]["pick_seconds"] == round(sum(p["seconds"] for p in record["picks"]), 1)
    # 16 Dec: a run of 3h06m, 2 at a time, printed the picks' times added up (6h04m) as its own
    two = evidence.run_totals([{"seconds": 3600.0, "threads_read": 12}, {"seconds": 1800.0, "threads_read": 4}], 3000.0, 2)
    assert evidence.totals_lines(two)[0] == "2 picks; 16 threads read in 50m00s, 2 at a time (the picks took 1h30m in all)"
    assert evidence.totals_lines(evidence.run_totals([{"seconds": 90.0, "threads_read": 1}]))[0] == "1 pick; 1 thread read in 1m30s"

    args = {"settings": settings(run_id="r3"), "provider": "openai", "now": NOW, "data_root": tmp_path / "data", "files": FileCache(tmp_path / "cache"),
            "about": {}, "say": lambda line: None, "parallel": 2}  # fmt: skip
    with pytest.raises(LLMUnavailable, match="bad key"):  # a model that can't be used stops every worker
        evidence.run(GitHubStub(), None, Client(), tracing.Tracer(), [(r, None) for r in repos], make_client=lambda: Client(LLMUnavailable("bad key")), **args)
    stopped = json.loads((tmp_path / "data" / "runs" / "r3.json").read_text())
    assert stopped["stopped"] == "the model couldn't be used: bad key" and stopped["picks"] == [] and stopped["parallel"] == 2
    with pytest.raises(ValueError, match="make_client"):  # several at a time can't share one client
        evidence.run(GitHubStub(), None, Client(), tracing.Tracer(), [(r, None) for r in repos], **args)


def test_the_trial_is_compared_with_the_verdicts_settled_by_hand():
    projects = evidence.trial_projects(evidence.TRIAL_FIXTURE)
    assert len(projects) == 23 and projects[0] == ("Forceu/Gokapi", "strong") and ("felixmosh/bull-board", "history") in projects
    assert evidence.trial_projects(evidence.TRIAL_FIXTURE, ["opnform/opnform"]) == [("OpnForm/OpnForm", "some")]  # expected since 14 Dec
    assert evidence.trial_projects(evidence.TRIAL_FIXTURE, ["ampache/ampache"]) == [("ampache/ampache", "some")]  # expected since 17 Dec
    picks = [{"repo": "a/a", "expected": "strong", "verdict": "strong"}, {"repo": "b/b", "expected": "strong", "verdict": "some"},
             {"repo": "c/c", "expected": "none", "verdict": "strong"}, {"repo": "d/d", "expected": "history", "verdict": "history"}]  # fmt: skip
    assert evidence.trial_lines(picks) == [
        "Strong found: 1 of 2 (missed: b/b)",
        '"Strong" among the 2 others: 1 (c/c)',
        "The trial's verdict -> DocScout's: history -> history: 1; none -> strong: 1; strong -> some: 1; strong -> strong: 1",
    ]
    assert evidence.conversation_id("20261214-1200-abcd", "Org/App.js", {"kind": "discussion", "number": 12}) == "ev-20261214-1200-abcd-org-app-js-d12"


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the user folders come from the XDG variables on Linux")
def test_the_command_refuses_what_it_cant_check(tmp_path, monkeypatch, capsys):
    from docscout import cli

    for folder in ("CONFIG", "DATA", "CACHE"):
        monkeypatch.setenv(f"XDG_{folder}_HOME", str(tmp_path / folder.lower()))
    assert cli.main(["evidence"]) == 2
    assert cli.main(["evidence", "--trial", "org/app"]) == 2  # --trial takes a file, and there's none there
    assert cli.main(["evidence", "not a repo"]) == 2
    assert cli.main(["evidence", "org/app", "--as-of", "2999-01-01"]) == 2
    assert cli.main(["evidence", "--trial", "--only", "nobody/nothing"]) == 2
    assert cli.main(["evidence", "org/app", "--parallel", "0"]) == 2
    err = capsys.readouterr().err
    assert "Name the projects to check" in err and "Expected OWNER/REPO" in err and "a day that's over" in err and "None of nobody/nothing" in err
    assert "--parallel takes 1 or more projects at a time, got 0" in err
