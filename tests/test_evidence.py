"""M8 (docs/PLAN.md section 23): the trial's test set stays well formed (step 8a), and the candidate
threads are found, ordered, read and stored without logins (step 8c). Nothing here calls GitHub or
a model."""

import json
import re
from datetime import timedelta
from pathlib import Path

from docscout.analyze import user_evidence

FIXTURE = Path(__file__).parent / "fixtures" / "m8" / "evidence.json"


# ---------------------------------------------------------------------- 8a: the trial's verdicts


def test_the_trials_verdicts_are_the_ones_the_plan_quotes():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    projects = data["projects"]
    assert len(projects) == 23 and len({p["repo"] for p in projects}) == 23
    counts = {v: sum(1 for p in projects if p["verdict"] == v) for v in ("strong", "met", "none")}
    assert counts == {"strong": 4, "met": 4, "none": 15}
    strong = {p["repo"]: p["issues"] for p in projects if p["verdict"] == "strong"}
    assert strong == {"Forceu/Gokapi": [411, 241], "ampache/ampache": [3935], "OpnForm/OpnForm": [954], "donetick/donetick": [621, 628]}
    for p in projects:
        assert p["note"] and set(p.get("signs", [])) <= set(data["signs"]), p["repo"]
        assert (p["verdict"] == "strong") == bool(p.get("signs")), p["repo"]  # strong needs a second sign
    assert "@" not in FIXTURE.read_text(encoding="utf-8")  # no usernames


# ---------------------------------------------------------------------- 8c: candidate threads


def search_node(number, title, *, asker="ana", assoc="NONE", replies=(("bo", "MEMBER", "2026-11-02T00:00:00Z"),), labels=(), updated="2026-11-03T00:00:00Z"):
    return {"number": number, "title": title, "url": f"https://github.com/org/app/issues/{number}", "createdAt": "2026-11-01T00:00:00Z",
            "updatedAt": updated, "closedAt": None, "authorAssociation": assoc, "author": {"login": asker},
            "labels": {"nodes": [{"name": name} for name in labels]},
            "comments": {"totalCount": len(replies), "nodes": [{"author": {"login": who}, "authorAssociation": a, "createdAt": at} for who, a, at in replies]}}  # fmt: skip


def thread_node(n):
    """The search node read in full: the text, the replies' text, labels added and linked PRs."""
    return {**n, "bodyText": "Which header does the API want for the token? I looked in the docs. " + "x" * 2000,
            "comments": {"nodes": [{**c, "bodyText": "Thanks @ana, see the Swagger page (cc @bo-dev)."} for c in n["comments"]["nodes"]]
                         + [{"author": {"login": "github-actions[bot]"}, "authorAssociation": "NONE", "createdAt": "2026-11-05T00:00:00Z", "bodyText": "Stale."}]},
            "timelineItems": {"nodes": [{"__typename": "LabeledEvent", "label": {"name": "documentation"}, "actor": {"login": "bo"}},
                                        {"__typename": "LabeledEvent", "label": {"name": "question"}, "actor": {"login": n["author"]["login"]}},
                                        {"__typename": "CrossReferencedEvent", "source": {"__typename": "PullRequest", "number": 77, "merged": True}}]}}  # fmt: skip


class Threads:
    """GitHub's search and thread reads for one repo: every search returns ``issues`` (or ``discussions``)."""

    def __init__(self, issues=(), discussions=()):
        self.issues, self.discussions = list(issues), list(discussions)
        self.queries, self.read = [], []

    def graphql(self, query, variables):
        self.queries.append(variables["q"])
        nodes = self.discussions if "type: DISCUSSION" in query else self.issues
        return {"search": {"issueCount": len(nodes), "discussionCount": 0, "nodes": nodes}}

    def graphql_batch(self, query):
        found = {}
        for alias, kind, number in re.findall(r"(\w+): (issue|discussion)\(number: (\d+)\)", query):
            self.read.append(int(number))
            node = next((n for n in (self.issues if kind == "issue" else self.discussions) if n["number"] == int(number)), None)
            if node:
                found[alias] = thread_node(node)
        return {"repository": found}, set()


def test_only_threads_an_outsider_asked_and_someone_else_answered_about_the_api_are_kept(now):
    kept = [
        search_node(1, "How do I authenticate with the API?"),
        search_node(7, "[BUG] GET /submissions returns field IDs through the API", replies=(("cy", "COLLABORATOR", "2026-11-01T02:00:00Z"),)),  # OpnForm #954
    ]
    dropped = [
        search_node(2, "API returns 500", assoc="MEMBER"),  # the team asked
        search_node(3, "Docs for the webhook payloads", asker="maint", assoc="CONTRIBUTOR"),  # a maintainer whose membership is private
        search_node(4, "Dark mode, please"),  # not about the API
        search_node(5, "API question", replies=()),  # nobody answered
        search_node(6, "API key rotation", replies=(("github-actions[bot]", "NONE", "2026-11-02T00:00:00Z"), ("ana", "NONE", "2026-11-02T00:00:00Z"))),
    ]
    gh = Threads(kept + dropped)
    ev = user_evidence.collect(gh, "org/app", {"maint"}, False, None, now)
    assert sorted(t["number"] for t in ev["threads"]) == [1, 7] and ev["found"] == 2
    assert gh.queries == [f"repo:org/app is:issue {q}" for q in user_evidence.QUERIES.values()]  # no Discussions: they're off
    assert ev["searches"] == {key: 7 for key in user_evidence.QUERIES} and ev["checked"] == now.isoformat(timespec="seconds")


def test_docs_questions_are_read_first_then_the_busiest_up_to_the_cap(now):
    # Ordered by engagement alone, popular bug reports came first and the trial's known issues were
    # 2nd to 23rd among their picks' candidates (19 Nov); docs-like first, they were 1st to 11th.
    busy_bug = search_node(10, "Bug: the API crashes on upload", replies=(("bo", "MEMBER", "2026-11-02T00:00:00Z"), ("cy", "NONE", "2026-11-02T00:00:00Z"), ("dee", "NONE", "2026-11-02T00:00:00Z")))
    question = search_node(11, "How do I page through the API?", replies=(("bo", "MEMBER", "2026-11-04T00:00:00Z"),))
    docs = search_node(12, "API docs: which fields are required?", replies=(("cy", "NONE", "2026-11-01T01:00:00Z"),))
    others = [search_node(20 + i, f"API rate limits {i}", replies=(("dee", "NONE", "2026-11-01T01:00:00Z"),)) for i in range(4)]
    ev = user_evidence.collect(Threads([busy_bug, question, docs, *others]), "org/app", set(), False, None, now, max_threads=5)
    assert [t["number"] for t in ev["threads"]] == [12, 11, 20, 21, 22] and ev["found"] == 7 and ev["read"] == 5
    asked = ev["threads"][1]
    assert (asked["people"], asked["replies"], asked["team_replied"], asked["waited_days"]) == (2, 1, True, 3.0)
    assert user_evidence.engagement(asked) == 3 + 2 + 0.5 + 0.5 and user_evidence.docs_like(asked) == 3
    assert user_evidence.MAX_THREADS == 12  # kept all 6 of the trial's known issues


def test_a_thread_is_stored_without_logins_and_read_again_only_when_it_changes(now):
    asked = search_node(1, "Which header does the API want for the token?", replies=(("bo", "MEMBER", "2026-11-02T00:00:00Z"), ("ana", "NONE", "2026-11-02T05:00:00Z"), ("cy", "NONE", "2026-11-03T00:00:00Z")))
    gh = Threads([asked], discussions=[{**search_node(9, "Swagger page for the API?"), "answerChosenAt": "2026-11-04T00:00:00Z"}])
    ev = user_evidence.collect(gh, "org/app", set(), True, None, now)
    issue = next(t for t in ev["threads"] if t["kind"] == "issue")
    assert [(m["who"], m["person"]) for m in issue["messages"]] == [("team", "p2"), ("asker", "p1"), ("other", "p3")]  # the bot's comment is left out
    assert issue["labels_added"] == ["documentation"] and issue["linked_prs"] == [{"number": 77, "merged": True}]  # the asker's own label isn't the team's call
    assert len(issue["text"]) == user_evidence.TEXT_CHARS and issue["text"].endswith("…")
    assert {t["kind"] for t in ev["threads"]} == {"issue", "discussion"} and "repo:org/app swagger" in gh.queries[-1]
    discussion = next(t for t in ev["threads"] if t["kind"] == "discussion")
    assert discussion["closed"] == "2026-11-04T00:00:00Z"  # answered
    stored = json.dumps(ev)
    assert issue["messages"][0]["text"] == "Thanks @someone, see the Swagger page (cc @someone)."  # mentions aren't kept either
    assert user_evidence._cut("Cannot find module '@bull-board/api'", 100) == "Cannot find module '@bull-board/api'"  # a package scope is
    assert not any(login in stored for login in ('"ana"', '"bo"', '"cy"', "@ana", "@bo-dev")) and '"login"' not in stored
    again = user_evidence.collect(gh, "org/app", set(), True, ev, now + timedelta(days=7))
    assert again["read"] == 0 and again["threads"] == ev["threads"] and gh.read == [9, 1]  # nothing changed: nothing read again
    gh.issues[0] = {**asked, "updatedAt": "2026-11-20T00:00:00Z"}
    assert user_evidence.collect(gh, "org/app", set(), True, again, now + timedelta(days=14))["read"] == 1 and gh.read == [9, 1, 1]


def test_a_recheck_stores_the_evidence_and_the_card_doesnt_show_it(tmp_path, now, monkeypatch):
    import random

    from conftest import AgreeingModel
    from test_keep_open import Looking
    from test_report_pipeline import fake_sources
    from test_review import TYPES

    from docscout.find.github import GitHubError
    from docscout.hosted.picks import open_picks
    from docscout.run import keep_open, pipeline
    from docscout.run.db import Store
    from docscout.settings.config import Config, load_defaults

    monkeypatch.setenv("DOCSCOUT_GITHUB_TOKEN", "test-token")
    values = load_defaults()
    values["report"]["dir"], values["report"]["min_effort_units"] = str(tmp_path / "reports"), 1
    cfg = Config(values=values, path=None, secrets_path=tmp_path / "secrets.env")
    store = Store(tmp_path / "docscout.db")
    monkeypatch.setattr(pipeline, "source_candidates", fake_sources("org/spec-app"))
    pipeline.run(Looking(), cfg, store, now, limit=10, sources=["repo_search"], rng=random.Random(1))
    asked = search_node(5, "How do I page through the API?")

    class WithIssues(Looking):
        broken = False

        def graphql(self, query, variables):
            if self.broken:
                raise GitHubError(502, "gave up after repeated failures")
            return {"search": {"issueCount": 1, "discussionCount": 0, "nodes": [asked]}}

        def graphql_batch(self, query):
            if "issue(number: 5)" in query:
                return {"repository": {"i5": thread_node(asked)}}, set()
            return super().graphql_batch(query)  # the look

    def step(gh, when):
        return keep_open.step(gh, store, cfg, when, lambda: AgreeingModel(), TYPES, keep_open.caps_for(cfg, daily=True))

    step(WithIssues(), now + timedelta(hours=6))  # the first look re-checks the pick
    ev = store.latest_finding("org/spec-app").details["evidence"]
    assert [t["number"] for t in ev["threads"]] == [5] and ev["found"] == 1
    assert "evidence" not in open_picks(store, now + timedelta(hours=6))[0]  # stored, not shown (step 8d shows it)
    failing = WithIssues()
    failing.broken = True
    step(failing, now + timedelta(days=8))  # the weekly re-check, with GitHub's search failing
    assert store.latest_finding("org/spec-app").details["evidence"] == ev  # kept as it was
    store.close()


def test_a_pinned_check_sees_each_thread_as_it_was_at_the_end_of_that_day():
    from datetime import datetime, timezone

    as_of = datetime(2026, 11, 2, 23, 59, 59, tzinfo=timezone.utc)
    later = {**search_node(9, "How do I call the API?"), "createdAt": "2026-11-05T00:00:00Z"}
    assert user_evidence.candidate(later, "issue", set(), as_of) is None  # opened after
    answered_after = search_node(3, "How do I call the API?", replies=(("bo", "MEMBER", "2026-11-04T00:00:00Z"),))
    assert user_evidence.candidate(answered_after, "issue", set(), as_of) is None
    node = {**search_node(1, "How do I call the API?", replies=(("bo", "MEMBER", "2026-11-02T00:00:00Z"), ("cy", "NONE", "2026-11-06T00:00:00Z"))),
            "closedAt": "2026-11-10T00:00:00Z"}  # fmt: skip
    c = user_evidence.candidate(node, "issue", set(), as_of, "org/app")
    assert (c["closed"], c["replies"], c["people"]) == (None, 1, 2)
    # The asker, as a hash: the same person in one repo, unlinkable across repos, no login.
    assert c["asker"] == user_evidence.asker_key("Org/App", "ANA") != user_evidence.asker_key("org/other", "ana") and "ana" not in c["asker"]
    gh = Threads(issues=[node])
    user_evidence.find(gh, "org/app", set(), False, as_of)
    assert gh.queries and all(q.endswith(" created:<=2026-11-02") for q in gh.queries)
    full = {**thread_node(node), "timelineItems": {"nodes": [
        {"__typename": "LabeledEvent", "label": {"name": "documentation"}, "actor": {"login": "bo"}, "createdAt": "2026-11-01T05:00:00Z"},
        {"__typename": "LabeledEvent", "label": {"name": "question"}, "actor": {"login": "bo"}, "createdAt": "2026-11-03T00:00:00Z"},
        {"__typename": "CrossReferencedEvent", "createdAt": "2026-11-02T01:00:00Z",
         "source": {"__typename": "PullRequest", "number": 77, "merged": True, "mergedAt": "2026-11-09T00:00:00Z"}}]}}  # fmt: skip
    thread = user_evidence._thread(full, c, set(), as_of)
    assert [m["person"] for m in thread["messages"]] == ["p2"]  # cy's reply came later
    assert thread["labels_added"] == ["documentation"] and thread["linked_prs"] == [{"number": 77, "merged": False}]
