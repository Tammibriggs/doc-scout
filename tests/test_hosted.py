"""The hosted version: the picks, publishing them to Atlas, the website's paywall, Stripe Checkout and the daily job.

Atlas is replaced by mongomock and Stripe by fakes (Stripe's HTTP API by httpx.MockTransport), so
no test reaches a real service. Skipped unless the hosted extras and mongomock are installed.
"""

import json
import re
from datetime import timedelta
from pathlib import Path

import httpx
import pytest

pytest.importorskip("starlette")
pytest.importorskip("jinja2")
pytest.importorskip("pymongo")
mongomock = pytest.importorskip("mongomock")

from starlette.testclient import TestClient  # noqa: E402

from docscout.run.db import Store  # noqa: E402
from docscout.hosted import job  # noqa: E402
from bson import ObjectId  # noqa: E402

from docscout.hosted.atlas import Atlas  # noqa: E402
from docscout.hosted.billing import BillingError, Stripe  # noqa: E402
from docscout.hosted.picks import FREE_PICKS, weekly_picks  # noqa: E402
from docscout.hosted.web import COOKIE, create_app, sign_pass, valid_pass  # noqa: E402

SECRET = "test-secret"
PUBLIC = "https://docscout.test"


def details(name, *, description="Self-hosted uptime app", html_url=None, effort_units=None, findings=None, claimed=None, topics=None):
    return {
        "api_type": "rest",
        "api_label": "REST",
        "head_sha": "0123456789abcdef0123456789abcdef01234567",
        "gap": {
            "kind": "spec", "score": 60, "location": "api/openapi.yaml", "summary": "OpenAPI 3.1, 38 operations, hand-written",
            "findings": findings or [{"text": "21/38 operations have no description", "examples": ["POST /checks"], "more": 20}],
            "suggestion": "Fill in the missing descriptions.", "published": ["Docs website: docs.example.dev"], "effort_units": effort_units,
        },
        "repo": {"stars": 412, "language": "Go", "description": description, "topics": topics or []},
        "review": {"model": "openai_compatible:gemma-4-31b-it", "why": "Users need the webhook payloads.", "first_steps": ["Read CONTRIBUTING.md", "Describe POST /checks"]},
        "checks": {"claimed": claimed or [], "requirements": [], "local_setup": "easy (docker-compose)", "claim_checked": True},
        "issues": [{"number": 214, "title": "Document webhook payloads", "html_url": html_url or f"https://github.com/{name}/issues/214"}],
    }


def report(store, now, name, *, score=50.0, status="reported", **kw):
    run = store.start_run(now)
    store.save_repo(name, now, source="awesome_selfhosted")
    store.save_finding(run, name, now, api_type="rest", kind="spec", gap=60, score=score, effort="M", details=details(name, **kw))
    store.set_status(name, status, now)
    store.finish_run(run, now, status="ok", analyzed=1, new_items=1, api_calls=0)  # as `docscout run` does


def sample_picks(n):
    return [{"rank": i, "full_name": f"org/app{i}", "url": f"https://github.com/org/app{i}", "score": 90 - i, "stars": 100, "language": "Go",
             "description": None, "gap_heading": "REST API spec with gaps", "gap_summary": "OpenAPI 3.1", "gap_file": None, "gap_file_url": None,
             "findings": [], "headline": "OpenAPI 3.1", "effort": "Medium job", "outside_prs": 4, "suggestion": None, "published": [], "check_manually": [], "model": "Gemma", "why": None, "first_steps": [],
             "claimed": [], "requirements": [], "local_setup": None, "issues": []} for i in range(1, n + 1)]


class FakeAtlas(Atlas):
    """The real Atlas class, over mongomock, with these picks published (and GridFS's old file)."""

    def __init__(self, picks=(), state=None):
        super().__init__("", client=mongomock.MongoClient())
        self.state = state
        if picks:
            self.publish(list(picks), None)

    @property
    def picks(self):
        return self.current_picks()[0]

    @property
    def subscriptions(self):
        return {s["_id"]: s for s in self.db.subscriptions.find()}

    def load_state(self, path):
        if self.state is None:
            path.unlink(missing_ok=True)
            return False
        path.write_bytes(self.state)
        return True


class FakeStripe:
    test_mode = True

    def __init__(self):
        self.paid = {"cs_test_paid0000000001": {"_id": "cs_test_paid0000000001", "subscription": "sub_1", "customer": "cus_1"}}

    def start_checkout(self, public_url):
        return "https://checkout.stripe.com/c/pay/cs_test_paid0000000001"

    def paid_session(self, session_id):
        return self.paid.get(session_id)


def client(atlas, stripe=None, now=1_800_000_000.0):
    app = create_app(atlas, stripe or FakeStripe(), secret=SECRET, public_url=PUBLIC, clock=lambda: now)
    return TestClient(app, base_url=PUBLIC)


# ---------------------------------------------------------------------- weekly picks


def test_weekly_picks_are_this_weeks_open_reports_with_only_trusted_links(tmp_path, now):
    store = Store(tmp_path / "docscout.db")
    report(store, now, "org/best", score=80, html_url="https://evil.example/phish", description=":baby: Line one\x1b[31m\u202e hidden", topics=["llm", "self\u202ehosted"])
    report(store, now, "org/second", score=40)
    report(store, now - timedelta(days=8), "org/old")  # reported last week
    report(store, now, "org/waiting", status="new")  # not reported yet
    report(store, now, "org/finished", status="done")
    picks = weekly_picks(store, now)
    assert [p["full_name"] for p in picks] == ["org/best", "org/second"] and [p["rank"] for p in picks] == [1, 2]
    best = picks[0]
    assert best["url"] == "https://github.com/org/best"
    assert best["gap_file_url"] == "https://github.com/org/best/blob/0123456789abcdef0123456789abcdef01234567/api/openapi.yaml"
    assert best["issues"] == [{"title": "#214 Document webhook payloads", "url": None}]  # not a GitHub link: text only
    assert best["description"] == "Line one hidden"  # control and bidi characters removed
    assert best["topics"] == ["llm", "selfhosted"]  # for the search
    assert best["findings"] == ["21/38 operations have no description (e.g. POST /checks and 20 more)"]
    assert best["model"] == "Gemma" and best["first_steps"] == ["Read CONTRIBUTING.md", "Describe POST /checks"]
    assert best["published"] == ["Docs website: docs.example.dev"]


def test_picks_say_when_they_were_found_and_label_the_newest(tmp_path, now):
    store = Store(tmp_path / "docscout.db")
    two_days_ago, this_morning = now - timedelta(days=2), now - timedelta(hours=3)
    report(store, two_days_ago, "org/older", score=90)
    report(store, this_morning, "org/today", score=40)
    older, today = weekly_picks(store, now)  # still best first
    assert (older["full_name"], older["new"], today["new"]) == ("org/older", False, True)
    assert today["reported"] == this_morning.isoformat(timespec="seconds")
    assert older["found"] == f"{two_days_ago.day} {two_days_ago:%b}"


def test_gaps_too_small_to_be_worth_a_contribution_are_left_out(tmp_path, now):
    store = Store(tmp_path / "docscout.db")
    report(store, now, "org/big", effort_units=21)
    report(store, now, "org/tiny", score=90, effort_units=1)  # reported before the cutoff existed
    report(store, now, "org/unknown", score=30)  # size unknown: kept
    assert [p["full_name"] for p in weekly_picks(store, now, min_units=5)] == ["org/big", "org/unknown"]


def test_picks_someone_may_be_on_go_after_the_rest(tmp_path, now):
    store = Store(tmp_path / "docscout.db")
    report(store, now, "org/taken", score=90, claimed=["Open PR #9: docs: describe every endpoint"])
    report(store, now, "org/open", score=40)
    assert [(p["full_name"], p["rank"]) for p in weekly_picks(store, now)] == [("org/open", 1), ("org/taken", 2)]


def test_the_headline_is_the_biggest_gap(tmp_path, now):
    store = Store(tmp_path / "docscout.db")
    report(store, now, "org/app", findings=[
        {"text": "2/19 endpoints have no description", "examples": ["GET /a", "GET /b"], "more": 0},
        {"text": "19/19 endpoints have no response example", "examples": ["GET /a", "GET /b"], "more": 17},
    ])
    assert weekly_picks(store, now)[0]["headline"] == "19/19 endpoints have no response example"


# ---------------------------------------------------------------------- publishing to Atlas


def content_by_name(atlas):
    return {d["full_name"]: d for d in atlas.db.pick_content.find()}


def test_each_pick_is_a_small_part_per_version_and_its_content_stored_once(now):
    atlas = FakeAtlas()
    picks = sample_picks(4)
    picks[3]["reported"] = "2026-11-09T04:15:00+00:00"  # the newest
    picks[1]["issues"] = [{"title": "#3 Document the API", "url": None}]
    picks[0] |= {"checked": "2026-11-10T04:15:00+00:00", "free": True, "new": True}
    version = atlas.publish(picks, now)
    small = list(atlas.db.open_picks.find({}, {"_id": 0}).sort("position"))
    assert [d["full_name"] for d in small] == ["org/app1", "org/app2", "org/app3", "org/app4"] and {d["version"] for d in small} == {version}
    assert [d["newest_position"] for d in small] == [1, 2, 3, 0] and [d["asked_for_help"] for d in small] == [False, True, False, False]
    assert {k: small[0][k] for k in ("rank", "checked", "free", "new", "effort")} == {"rank": 1, "checked": "2026-11-10T04:15:00+00:00", "free": True, "new": True, "effort": "Medium job"}
    content = content_by_name(atlas)
    assert len(content) == 4 and {d["content"] for d in small} == {d["_id"] for d in content.values()}
    assert not {"rank", "checked", "free", "new", "version"} & {k for d in content.values() for k in d}  # what changes from run to run isn't in it
    assert atlas.db.picks.find_one({"_id": "published"}) | {"updated": None} == {"_id": "published", "version": version, "updated": None, "count": 4}
    assert "version" not in picks[0] and "content" not in picks[0]  # the caller's picks are left as they were
    listing = atlas.listing()
    assert (listing.version, listing.count) == (version, 4)
    assert atlas.list_picks(listing) == picks  # every pick comes back as it was published
    assert [p["full_name"] for p in atlas.list_picks(listing, order="latest", limit=2)] == ["org/app4", "org/app1"]
    assert atlas.list_picks(listing, {"asked_for_help": True}, searched_only=True) == [{"full_name": "org/app2", "description": None, "language": "Go"}]
    assert [p["full_name"] for p in atlas.picks_named(listing, ["org/app3", "org/gone", "org/app1"])] == ["org/app3", "org/app1"]
    assert {tuple(i["key"]) for i in atlas.db.open_picks.list_indexes()} >= {("version", "position"), ("version", "newest_position"), ("content",)}


def test_a_publish_writes_only_the_content_that_changed(now):
    atlas = FakeAtlas()
    first = [p | {"checked": "2026-11-10T04:15:00+00:00"} for p in sample_picks(5)]
    atlas.publish(first, now)
    stored = {d["_id"] for d in atlas.db.pick_content.find()}
    # The next run: every pick checked again, a new pick at the top moves every rank, and one pick's gap was measured again.
    second = [p | {"rank": p["rank"] + 1, "checked": "2026-11-10T10:15:00+00:00"} for p in first]
    second[2]["score"] = 99
    second.insert(0, sample_picks(1)[0] | {"full_name": "org/new", "url": "https://github.com/org/new", "checked": "2026-11-10T10:15:00+00:00"})
    atlas.publish(second, now)
    added = {d["_id"]: d["full_name"] for d in atlas.db.pick_content.find() if d["_id"] not in stored}
    assert sorted(added.values()) == ["org/app3", "org/new"]  # the other 4 picks kept their content
    assert atlas.picks == second


def test_a_publish_switches_versions_at_once_and_keeps_the_one_it_replaced(now):
    atlas = FakeAtlas()
    atlas.db.picks.insert_one({"_id": "current", "updated": None, "picks": sample_picks(2)})  # the list as one document, until 10 Nov
    atlas.db.repos.insert_one({"_id": "org/app1", "status": "reported"})
    first = atlas.publish(sample_picks(3), now)
    second = atlas.publish(sample_picks(5), now)
    assert {d["version"] for d in atlas.db.open_picks.find()} == {first, second}  # pages read during the switch still work
    assert atlas.listing().version == second and len(atlas.picks) == 5
    atlas.db.open_picks.insert_one({"version": str(ObjectId()), "full_name": "org/half-published"})  # a publish that failed midway
    third = atlas.publish(sample_picks(1), now)
    assert {d["version"] for d in atlas.db.open_picks.find()} >= {second, third} and first not in {d["version"] for d in atlas.db.open_picks.find()}
    fourth = atlas.publish(sample_picks(1), now)
    assert {d["version"] for d in atlas.db.open_picks.find()} == {third, fourth}  # the failed one goes once it's older
    assert len(atlas.db.picks.find_one({"_id": "current"})["picks"]) == 2 and atlas.db.repos.count_documents({}) == 1  # nothing else touched


def test_content_no_version_uses_is_deleted_a_publish_later(now):
    atlas = FakeAtlas()
    a, b, c = ([p] for p in sample_picks(3))  # three lists of one pick each, each with its own content
    atlas.publish(a, now)
    atlas.publish(b, now)  # a's version stays, for pages being read
    atlas.publish(c, now)
    assert "unused_since" in content_by_name(atlas)["org/app1"]  # no version uses it now: marked, not deleted
    atlas.publish(c, now)
    content = content_by_name(atlas)
    assert "org/app1" not in content and "unused_since" in content["org/app2"]  # unused at two publishes: deleted
    atlas.publish(b, now)  # used again before its second turn
    content = content_by_name(atlas)
    assert "unused_since" not in content["org/app2"] and atlas.picks == b
    assert "unused_since" not in content["org/app3"]  # the version before still uses it
    assert atlas.db.repos.count_documents({}) == 0 and atlas.db.subscriptions.count_documents({}) == 0


def test_a_publish_keeps_content_a_clean_up_deletes_at_the_same_moment(now, monkeypatch):
    atlas = FakeAtlas()
    picks = sample_picks(2)
    atlas.publish(picks, now)
    key = atlas.db.open_picks.find_one({"full_name": "org/app1"})["content"]
    atlas.db.open_picks.delete_many({})  # its version is long gone…
    atlas.db.pick_content.update_one({"_id": key}, {"$set": {"unused_since": "000000000000000000000000"}})  # …and a clean-up marked it
    unmark, calls = atlas.db.pick_content.update_many, []

    def cleaned_up_first(query, update, **kw):  # another run's clean-up deletes it just before this publish unmarks it
        if not calls:
            atlas.db.pick_content.delete_one({"_id": key})
        calls.append(query)
        return unmark(query, update, **kw)

    monkeypatch.setattr(atlas.db.pick_content, "update_many", cleaned_up_first)
    atlas.publish(picks, now)
    monkeypatch.undo()
    assert atlas.picks == picks  # stored again
    # And a clean-up deletes only content still marked: a publish that used it again unmarked it in between.
    atlas.db.pick_content.insert_one({"_id": "gone-and-back", "full_name": "org/x", "unused_since": "000000000000000000000000"})
    find = atlas.db.pick_content.aggregate

    def used_again_meanwhile(pipeline, **kw):
        found = list(find(pipeline, **kw))
        atlas.db.pick_content.update_one({"_id": "gone-and-back"}, {"$unset": {"unused_since": ""}})
        return iter(found)

    monkeypatch.setattr(atlas.db.pick_content, "aggregate", used_again_meanwhile)
    atlas.publish(picks, now)
    monkeypatch.undo()
    assert atlas.db.pick_content.find_one({"_id": "gone-and-back"}) is not None


def test_the_old_single_document_is_published_per_pick_and_kept(now):
    atlas = FakeAtlas()
    old = sample_picks(4)
    atlas.db.picks.insert_one({"_id": "current", "updated": now - timedelta(hours=1), "picks": old})
    listing = atlas.listing()  # the first page view after deploying, before the job's first run with this code
    assert listing.count == 4 and [p["full_name"] for p in atlas.picks] == [p["full_name"] for p in old]
    assert atlas.listing().version == listing.version  # once only
    atlas.publish(sample_picks(2), now)  # the job's next run
    assert atlas.listing().count == 2
    atlas.db.picks.update_one({"_id": "current"}, {"$set": {"updated": now + timedelta(hours=6), "picks": sample_picks(7)}})  # after a rollback
    assert atlas.listing().count == 7  # the newer one is shown
    assert atlas.db.picks.find_one({"_id": "current"})["picks"] == sample_picks(7)  # never changed or deleted


def test_a_page_asks_atlas_only_for_what_it_shows():
    class Counting(FakeAtlas):
        asked = []

        def list_picks(self, listing, where=None, order="best", **kw):
            found = super().list_picks(listing, where, order, **kw)
            self.asked.append(("searched fields" if kw.get("searched_only") else "picks", len(found)))
            return found

    picks = sample_picks(40)
    for p in picks:
        p["free"] = p["rank"] <= FREE_PICKS  # flagged when published (hosted.picks)
    atlas = Counting(picks)
    client(atlas).get("/")
    assert atlas.asked == [("picks", FREE_PICKS)]
    atlas.asked.clear()
    c = client(atlas)
    c.cookies.set(COOKIE, sign_pass("cs_test_paid0000000001", 2_000_000_000, SECRET))
    c.get("/?page=2")
    assert atlas.asked == [("picks", 10)]
    atlas.asked.clear()
    c.get("/?q=uptime")  # the search reads four fields of every pick, then asks for the page's 10 by name
    assert atlas.asked == [("searched fields", 40)]


# ---------------------------------------------------------------------- website


def test_visitors_see_the_top_picks_and_an_offer_for_the_rest():
    resp = client(FakeAtlas(sample_picks(7))).get("/")
    assert resp.status_code == 200
    assert resp.text.count('class="card pick"') == FREE_PICKS
    assert f"{7 - FREE_PICKS} more projects to choose from" in resp.text and 'action="/subscribe"' in resp.text
    assert f"org/app{FREE_PICKS}<" in resp.text and f"org/app{FREE_PICKS + 1}<" not in resp.text  # the rest never reach the page
    assert "4242 4242 4242 4242" in resp.text  # test mode is labeled
    assert '<a href="https://github.com/org/app1" target="_blank" rel="noopener">org/app1</a>' in resp.text  # GitHub opens in a new tab
    csp = resp.headers["content-security-policy"]
    assert "default-src 'none'" in csp and "script-src" not in csp  # no scripts allowed at all


def test_text_from_github_is_escaped():
    picks = sample_picks(1)
    picks[0].update(description='<script>alert(1)</script>', why='"><img src=x onerror=alert(1)>', url=None)
    resp = client(FakeAtlas(picks)).get("/")
    assert "<script>alert" not in resp.text and "&lt;script&gt;alert(1)&lt;/script&gt;" in resp.text
    assert "<img src=x" not in resp.text
    assert 'href="None"' not in resp.text and "<a href" not in resp.text.split('class="card pick"')[1].split("</li>")[0]


def test_a_paid_checkout_unlocks_every_pick():
    atlas = FakeAtlas(sample_picks(7))
    c = client(atlas)
    start = c.post("/subscribe", follow_redirects=False)
    assert start.status_code == 303 and start.headers["location"].startswith("https://checkout.stripe.com/")
    back = c.get("/subscribed", params={"session_id": "cs_test_paid0000000001"}, follow_redirects=False)
    assert back.status_code == 303 and back.headers["location"] == "/"
    assert "HttpOnly" in back.headers["set-cookie"] and "Secure" in back.headers["set-cookie"]
    assert "cs_test_paid0000000001" in atlas.subscriptions
    page = c.get("/")
    assert page.text.count('class="card pick"') == 7 and "more project" not in page.text and "every pick is shown" in page.text


def test_subscribers_page_through_every_pick():
    c = client(FakeAtlas(sample_picks(23)))
    c.cookies.set(COOKIE, sign_pass("cs_test_paid0000000001", 2_000_000_000, SECRET))
    first = c.get("/").text
    assert first.count('class="card pick"') == 10 and "Page 1 of 3" in first and 'href="/?page=2#picks"' in first
    last = c.get("/?page=3").text
    assert last.count('class="card pick"') == 3 and "org/app21" in last and "org/app20" not in last
    assert "Page 3 of 3" in c.get("/?page=99").text  # past the end: the last page
    assert "Page 1 of 3" in c.get("/?page=-2").text and "Page 1 of 3" in c.get("/?page=abc").text
    visitor = client(FakeAtlas(sample_picks(23))).get("/?page=2").text
    assert visitor.count('class="card pick"') == FREE_PICKS and "org/app1<" in visitor and "Page 2" not in visitor  # no pages behind the paywall


def test_subscribers_can_see_the_newest_first_and_visitors_keep_the_best():
    picks = sample_picks(12)
    for p in picks:
        p["reported"] = "2026-10-16T04:15:00+00:00"
    picks[10]["reported"] = picks[11]["reported"] = "2026-10-17T04:15:00+00:00"  # ranks 11 and 12 are the newest
    picks[11]["new"] = True
    c = client(FakeAtlas(picks))
    c.cookies.set(COOKIE, sign_pass("cs_test_paid0000000001", 2_000_000_000, SECRET))
    best = c.get("/").text
    assert re.findall(r">(org/app\d+)</a>", best)[:2] == ["org/app1", "org/app2"] and 'href="/?sort=latest#picks"' in best
    latest = c.get("/?sort=latest").text
    assert re.findall(r">(org/app\d+)</a>", latest)[:3] == ["org/app11", "org/app12", "org/app1"]  # newest day, then best first
    assert 'href="/?page=2&amp;sort=latest#picks"' in latest and latest.count('class="chip new"') == 1  # pages keep the order
    visitor = client(FakeAtlas(picks)).get("/?sort=latest").text
    assert re.findall(r">(org/app\d+)</a>", visitor) == [f"org/app{i}" for i in range(1, FREE_PICKS + 1)]
    assert "?sort=latest" not in visitor  # sorting is for subscribers


def subscriber(picks):
    c = client(FakeAtlas(picks))
    c.cookies.set(COOKIE, sign_pass("cs_test_paid0000000001", 2_000_000_000, SECRET))
    return c


def names(page):
    return re.findall(r">(org/app\d+)</a>", page)


def test_subscribers_can_filter_by_the_size_of_the_job_and_help_requests():
    picks = sample_picks(14)  # ranks 1-5 small, 6-9 big, 10-14 medium
    for p in picks[:5]:
        p["effort"] = "Small job"
    for p in picks[5:9]:
        p["effort"] = "Big job"
    picks[1]["issues"] = picks[6]["issues"] = [{"title": "#3 Document the API", "url": None}]
    c = subscriber(picks)
    small = c.get("/?size=small").text
    assert names(small) == [f"org/app{i}" for i in range(1, 6)] and "5 of 14 match" in small
    both = c.get("/?size=big&help=1").text
    assert names(both) == ["org/app7"] and "1 of 14 match" in both
    assert 'href="/?size=big#picks"' in both  # turning the help filter off keeps the size
    assert 'href="/?sort=latest&amp;size=big&amp;help=1#picks"' in both  # so does sorting
    assert 'href="/#picks">Clear filters' in both
    assert 'href="/?help=1#picks" aria-label="Remove the filter: big jobs">Big job' in both  # each active filter is a chip that removes it
    assert '<span class="count" aria-hidden="true">2</span>' in both  # the filter icon shows how many are on
    assert 'class="count"' not in c.get("/").text
    empty = c.get("/?size=medium&help=1").text
    assert names(empty) == [] and "No open picks match these filters" in empty
    ignored = c.get("/?size=huge&help=yes").text  # values the page doesn't offer change nothing
    assert len(names(ignored)) == 10 and " match" not in ignored
    visitor = client(FakeAtlas(picks)).get("/?size=big&help=1").text
    assert names(visitor) == [f"org/app{i}" for i in range(1, FREE_PICKS + 1)] and 'class="filters"' not in visitor  # filters are for subscribers


def test_pages_keep_the_filters():
    picks = sample_picks(25)
    for p in picks[:3]:
        p["effort"] = "Small job"  # the other 22 are medium
    first = subscriber(picks).get("/?size=medium").text
    assert "Page 1 of 3" in first and names(first)[0] == "org/app4" and 'href="/?page=2&amp;size=medium#picks"' in first


def test_subscribers_can_search_and_the_search_keeps_the_other_choices():
    picks = sample_picks(14)
    for p in picks[:4]:
        p["topics"] = ["llm"]
    picks[0]["effort"] = picks[1]["effort"] = "Small job"
    c = subscriber(picks)
    ai = c.get("/?q=AI").text
    assert names(ai) == ["org/app1", "org/app2", "org/app3", "org/app4"] and "4 of 14 match" in ai
    assert 'name="q" value="AI"' in ai  # the box keeps the search
    assert 'href="/#picks" aria-label="Remove the search: AI"' in ai and 'href="/#picks">Clear filters' in ai
    assert 'href="/?q=AI&amp;sort=latest#picks"' in ai  # sorting keeps the search
    small = c.get("/?q=AI&size=small&sort=latest").text
    assert names(small) == ["org/app1", "org/app2"] and "2 of 14 match" in small
    assert '<input type="hidden" name="sort" value="latest">' in small and '<input type="hidden" name="size" value="small">' in small  # a new search keeps them
    assert 'href="/?q=AI&amp;sort=latest#picks" aria-label="Remove the filter: small jobs"' in small
    none = c.get("/?q=blockchain").text
    assert names(none) == [] and "No open picks match “blockchain” right now" in none
    assert 'href="/?q=ai#picks">AI</a> (4)' in none  # broader words that find something
    assert len(names(c.get("/?q=").text)) == 10  # an empty search is no search


def test_visitors_see_how_many_picks_match_and_the_free_ones_that_do():
    picks = sample_picks(10)  # the first 3 are the free ones
    for p in (picks[1], picks[4], picks[5]):
        p["topics"] = ["llm"]
    picks[6]["description"] = "Invoices for small businesses"
    c = client(FakeAtlas(picks))
    ai = c.get("/?q=ai").text
    assert names(ai) == ["org/app2"] and "3 of 10 match, 1 of them free" in ai
    assert "2 more projects match “ai”" in ai and "The best 3 found this week are free. Subscribers see all 10." in ai
    finance = c.get("/?q=finance").text
    assert names(finance) == [] and "None of the free picks match “finance”, but 1 open pick does. Subscribe to see it." in finance
    assert "1 project matches “finance”" in finance
    nothing = c.get("/?q=rag").text
    assert names(nothing) == [] and "No open picks match “rag” right now" in nothing and 'href="/?q=ai#picks">AI</a> (3)' in nothing
    assert "Show every pick" not in nothing and 'class="offer"' not in nothing  # nothing hidden to subscribe for
    hostile = c.get("/", params={"q": '<script>alert(1)</script>' + "x" * 100}).text
    assert "<script>alert" not in hostile and "&lt;script&gt;alert(1)&lt;/script&gt;" in hostile and "x" * 41 not in hostile  # escaped, and cut at 60


def test_unpaid_or_forged_returns_unlock_nothing():
    atlas = FakeAtlas(sample_picks(7))
    c = client(atlas)
    back = c.get("/subscribed", params={"session_id": "cs_test_unpaid000000001"}, follow_redirects=False)
    assert back.headers["location"] == "/?payment=failed" and "set-cookie" not in back.headers and atlas.subscriptions == {}
    assert "go through, so nothing was charged" in c.get("/?payment=failed").text
    forged = client(atlas)
    forged.cookies.set(COOKIE, "cs_test_x.9999999999.deadbeef")
    assert forged.get("/").text.count('class="card pick"') == FREE_PICKS


def test_a_pass_is_valid_only_until_it_expires():
    token = sign_pass("cs_test_paid0000000001", 2_000, SECRET)
    assert valid_pass(token, SECRET, now=1_999) and not valid_pass(token, SECRET, now=2_000)
    assert not valid_pass(token, "another-secret", now=1_000)
    assert not valid_pass(token.replace("2000", "9000"), SECRET, now=1_000)  # a longer pass can't be forged


def test_payments_being_down_says_so_instead_of_failing():
    class Down(FakeStripe):
        def start_checkout(self, public_url):
            raise BillingError("Stripe error 500")

    c = client(FakeAtlas(sample_picks(7)), Down())
    assert c.post("/subscribe", follow_redirects=False).headers["location"] == "/?payment=unavailable"


# ---------------------------------------------------------------------- Stripe


def test_checkout_asks_stripe_for_a_2_dollar_monthly_subscription():
    sent = []

    def handler(req):
        sent.append((req.method, req.url.path, dict(httpx.QueryParams(req.content.decode()))))
        return httpx.Response(200, json={"url": "https://checkout.stripe.com/c/pay/cs_test_abc"})

    url = Stripe("sk_test_123", transport=httpx.MockTransport(handler)).start_checkout("https://docscout.test/")
    assert url == "https://checkout.stripe.com/c/pay/cs_test_abc"
    method, path, form = sent[0]
    assert (method, path) == ("POST", "/v1/checkout/sessions")
    assert form["mode"] == "subscription" and form["line_items[0][price_data][unit_amount]"] == "200"
    assert form["line_items[0][price_data][recurring][interval]"] == "month"
    assert form["success_url"] == "https://docscout.test/subscribed?session_id={CHECKOUT_SESSION_ID}"


def test_only_a_complete_paid_session_counts_and_no_email_is_kept():
    sessions = {
        "cs_test_paid0000000001": {"id": "cs_test_paid0000000001", "status": "complete", "payment_status": "paid", "subscription": "sub_1",
                                   "customer": "cus_1", "customer_details": {"email": "writer@example.com"}, "livemode": False, "created": 1},
        "cs_test_open0000000001": {"id": "cs_test_open0000000001", "status": "open", "payment_status": "unpaid"},
    }
    calls = []

    def handler(req):
        calls.append(req.url.path)
        sid = req.url.path.rsplit("/", 1)[1]
        return httpx.Response(200, json=sessions[sid]) if sid in sessions else httpx.Response(404, json={})

    stripe = Stripe("sk_test_123", transport=httpx.MockTransport(handler))
    paid = stripe.paid_session("cs_test_paid0000000001")
    assert paid == {"_id": "cs_test_paid0000000001", "subscription": "sub_1", "customer": "cus_1", "livemode": False, "created": 1}
    assert "writer@example.com" not in json.dumps(paid)
    assert stripe.paid_session("cs_test_open0000000001") is None
    assert stripe.paid_session("cs_test_missing00000001") is None
    calls.clear()
    assert stripe.paid_session("../../v1/customers") is None and calls == []  # not a session id: Stripe isn't asked


# ---------------------------------------------------------------------- daily job


def test_the_hosted_settings_check_more_than_a_laptop_run():
    from docscout.settings.config import load_config

    cfg = load_config(Path(__file__).parents[1] / "deploy" / "render.toml")
    assert cfg["discovery"]["daily_repo_budget"] == 200 and cfg["llm"]["reviews_per_run"] == 30 and cfg["report"]["max_items"] == 30
    assert cfg["llm"]["model"] == "gemma-4-31b-it" and cfg["notifications"]["run_finished"] is False


def atlas_with_db():
    return FakeAtlas()


def test_the_daily_job_keeps_docscouts_memory_in_atlas_collections(now, monkeypatch):
    from docscout import cli
    from docscout.find import health
    from docscout.hosted.atlas_store import AtlasStore

    monkeypatch.setattr(health, "utcnow", lambda: now)
    atlas = atlas_with_db()
    seen_args = []

    def first_run(argv):
        seen_args.append(argv)
        report(AtlasStore(atlas.db), now, "org/app")  # what `docscout run` does with [storage] backend = "atlas"
        return 0

    monkeypatch.setattr(cli, "main", first_run)
    assert job.main(atlas=atlas) == 0
    assert seen_args == [["--config", "deploy/render.toml", "run"]]
    assert [p["full_name"] for p in atlas.picks] == ["org/app"]
    assert atlas.db.repos.find_one({"_id": "org/app"})["status"] == "reported"  # a document, not a file

    def next_run(argv):
        assert AtlasStore(atlas.db).repo("org/app")["status"] == "reported"  # remembered
        raise RuntimeError("connection lost")

    monkeypatch.setattr(cli, "main", next_run)
    with pytest.raises(RuntimeError):
        job.main(atlas=atlas)
    assert len(atlas.picks) == 1  # published even after a failed run


def test_the_first_run_moves_the_sqlite_memory_kept_in_gridfs(tmp_path, now, monkeypatch):
    from docscout import cli
    from docscout.find import health
    from docscout.hosted.atlas_store import AtlasStore

    monkeypatch.setattr(health, "utcnow", lambda: now)
    old = Store(tmp_path / "docscout.db")
    report(old, now, "org/app")
    old.close()
    atlas = atlas_with_db()
    atlas.state = (tmp_path / "docscout.db").read_bytes()  # the GridFS file, until 18 Oct
    monkeypatch.setattr(cli, "main", lambda argv: 0)
    assert job.main(atlas=atlas) == 0
    assert AtlasStore(atlas.db).repo("org/app")["status"] == "reported" and [p["full_name"] for p in atlas.picks] == ["org/app"]
    assert job.move_sqlite_memory(atlas, AtlasStore(atlas.db)) is None  # once only: the collections aren't empty now
    assert atlas.db.findings.count_documents({}) == 1


# ---------------------------------------------------------------------- the API (free, read-only)


def api_sample():
    picks = sample_picks(12)
    for p in picks[:4]:
        p["effort"] = "Small job"
    for p in picks[4:6]:
        p["effort"] = "Big job"
    picks[1]["issues"] = picks[5]["issues"] = [{"title": "#3 Document the API", "url": None}]
    picks[2]["description"] = "Photo library with face search"
    picks[8]["reported"], picks[3]["reported"] = "2026-11-15T04:15:00+00:00", "2026-11-14T04:15:00+00:00"
    return picks


def test_the_api_gives_every_pick_free_with_the_websites_choices():
    picks = api_sample()
    c = client(FakeAtlas(picks))  # no subscription
    body = c.get("/api/picks").json()
    assert (body["total"], body["matching"], body["pages"], body["limit"]) == (12, 12, 1, 50)
    assert [p["full_name"] for p in body["picks"]] == [p["full_name"] for p in picks]
    first = body["picks"][0]
    assert first["detail"] == f"{PUBLIC}/api/picks/org/app1" and first["asked_for_help"] is False and "findings" not in first  # a summary
    site = subscriber(picks)
    for query in ("size=small", "size=big&help=1", "help=1", "sort=latest", "q=photo", "sort=latest&size=small"):
        listed = [p["full_name"] for p in c.get(f"/api/picks?{query}&limit=10").json()["picks"]]
        assert listed == names(site.get(f"/?{query}").text), query  # the same picks a subscriber's page shows
    page = c.get("/api/picks?limit=5&page=3").json()
    assert [p["full_name"] for p in page["picks"]] == ["org/app11", "org/app12"] and page["pages"] == 3
    assert c.get("/api/picks?page=9").json()["picks"] == []


def test_the_api_gives_one_pick_in_full():
    picks = api_sample()
    c = client(FakeAtlas(picks))
    resp = c.get("/api/picks/ORG/App2")  # names in any case
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("application/json")
    assert resp.headers["access-control-allow-origin"] == "*"
    assert resp.json()["pick"] == picks[1] | {"asked_for_help": True}
    gone = c.get("/api/picks/org/nothing")
    assert gone.status_code == 404 and "isn't an open pick" in gone.json()["error"]
    about = c.get("/api").json()
    assert about["total"] == 12 and f"{PUBLIC}/api/picks" in about["endpoints"]


def test_the_api_explains_choices_it_doesnt_offer():
    c = client(FakeAtlas(sample_picks(3)))
    for query, words in (("size=huge", "small, medium, big"), ("sort=old", "best or latest"), ("help=yes", "1 or 0"),
                         ("page=0", "page"), ("page=x", "page"), ("limit=0", "limit"), ("limit=101", "1 to 100")):  # fmt: skip
        resp = c.get(f"/api/picks?{query}")
        assert resp.status_code == 400 and words in resp.json()["error"], query


def test_the_api_reads_the_list_from_atlas_once_per_version(now):
    class Counting(FakeAtlas):
        reads = 0

        def list_picks(self, listing, *args, **kw):
            self.reads += 1
            return super().list_picks(listing, *args, **kw)

    atlas = Counting(sample_picks(5))
    c = client(atlas)
    c.get("/api/picks")
    c.get("/api/picks?size=small&q=app")
    c.get("/api/picks/org/app2")
    assert atlas.reads == 1
    atlas.publish(sample_picks(7), now)  # the job's next run
    assert c.get("/api/picks").json()["total"] == 7 and atlas.reads == 2


# ---------------------------------------------------------------------- M8 step 8b: the kind of work and prospects


def test_the_kind_of_work_comes_from_the_measured_gaps():
    from docscout.analyze.gaps import Finding, Gap
    from docscout.hosted.picks import work_kinds, work_label

    def spec(*findings, generated=False):
        return Gap(kind="spec", score=60, findings=[Finding(text, [f"op{i}" for i in range(2)], n - 2, key) for text, n, key in findings], generated=generated)

    descriptions = ("40/50 fields have no description", 40, "fields")
    examples = ("12/36 operations have no example of a successful response", 12, "response_example")
    few_examples = ("3/3 operations that take a request body have no request example", 3, "request_example")
    assert work_kinds(spec(descriptions, examples)) == ["descriptions", "examples"]
    assert work_kinds(spec(descriptions, few_examples)) == ["descriptions"]  # 3 is under the size cutoff
    assert work_kinds(spec(few_examples)) == ["examples"]  # the biggest, when none reaches the cutoff
    assert work_kinds(spec(descriptions, examples, generated=True)) == ["annotations"]
    assert work_kinds(Gap(kind="prose", score=50)) == ["page"] and work_kinds(Gap(kind="elsewhere", score=40)) == []
    assert work_label(["descriptions", "examples"]) == "Descriptions and examples in the spec" and work_label([]) is None
    legacy = Gap(kind="spec", score=60, findings=[Finding("9/9 operations have no request or response examples", ["a", "b"], 7)])
    assert work_kinds(legacy) == ["examples"]  # findings stored before 6 Nov have no key: their text says which


def test_subscribers_and_the_api_filter_by_the_kind_of_work():
    picks = sample_picks(12)
    for p in picks:
        p["work_kinds"], p["work_kind"] = ["descriptions"], "Descriptions in the spec"
    for p in picks[2:5]:
        p["work_kinds"], p["work_kind"] = ["descriptions", "examples"], "Descriptions and examples in the spec"
    picks[7]["work_kinds"], picks[7]["work_kind"] = ["annotations"], "Descriptions and examples in the code the spec is generated from"
    site = subscriber(picks)
    page = site.get("/?work=examples").text
    assert names(page) == ["org/app3", "org/app4", "org/app5"] and "3 of 12 match" in page
    assert 'href="/#picks" aria-label="Remove the filter: examples">Examples' in page and "Kind of work: descriptions and examples in the spec" in page
    assert 'href="/?size=small&amp;work=examples#picks"' in page  # another filter keeps this one
    assert names(site.get("/?work=annotations").text) == ["org/app8"] and len(names(site.get("/?work=nothing").text)) == 10
    api = client(FakeAtlas(picks))
    for query in ("work=examples", "work=annotations", "work=examples&size=medium"):
        listed = api.get(f"/api/picks?{query}&limit=10").json()["picks"]
        assert [p["full_name"] for p in listed] == names(site.get(f"/?{query}").text), query
    assert api.get("/api/picks?limit=1").json()["picks"][0]["work_kinds"] == ["descriptions"]
    wrong = api.get("/api/picks?work=audit")
    assert wrong.status_code == 400 and "descriptions, examples, annotations, page" in wrong.json()["error"]


def test_cards_say_when_a_project_has_slowed_one_person_commits_or_a_bigger_project_shares_its_name(tmp_path, now):
    from docscout.hosted.picks import open_picks

    store = Store(tmp_path / "docscout.db")
    report(store, now, "org/openbot", score=76)
    f = store.latest_finding("org/openbot")
    slowed = "Slowing down: 8 commits in the last 4 weeks, about 57 every 4 weeks in the 22 weeks before"
    d = {**f.details, "stats": {"slowed": slowed, "top_committer_share": 0.95, "commits_90d": 40},
         "name_clash": {"checked": now.isoformat(), "repos": [{"full_name": "CopilotKit/OpenBot", "stars": 12500}]}}
    store.set_review(f.finding_id, "accepted", f.score, d)
    card = open_picks(store, now)[0]
    assert card["slowed"] == slowed and card["one_person"] == "One person made 95% of the last 40 commits, so reviews may wait on them"
    page = client(FakeAtlas([card])).get("/").text
    assert '<li class="chip amber" title="' + slowed + '">Slowing down</li>' in page and slowed + "</li>" in page
    assert '<a href="https://github.com/CopilotKit/OpenBot" target="_blank" rel="noopener">CopilotKit/OpenBot</a> (★ 12,500)' in page
    store.close()
