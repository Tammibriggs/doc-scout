"""The website: every open pick, the best 3 found this week free and the rest for subscribers.

Run it with ``uvicorn --factory docscout.hosted.web:from_env``. It reads, from the environment:
``MONGODB_URI``, ``STRIPE_SECRET_KEY``, ``SESSION_SECRET`` (signs the subscriber cookie) and
``PUBLIC_URL`` (where Stripe sends people back).

The page uses no JavaScript, so its Content-Security-Policy allows no scripts at all.
The paywall is enforced here, on the server: a visitor's page only ever contains the picks
they may see. Atlas keeps each pick in two parts, joined when read (:mod:`docscout.hosted.atlas`),
and a page asks only for what it shows: the free picks, a page of 10, or the fields the search reads.
Templates escape every value (Jinja2 autoescape), and links are only the GitHub URLs prepared in
:mod:`docscout.hosted.picks`.

The API (``/api``, 16 Nov) gives every open pick as JSON, free and read-only, for the contribution
skill (``skills/propose-api-docs-contribution``) and anyone's AI agent: the website's filters,
search and orders, in pages, and one pick in full. Free for now, so it bypasses the website's
paywall; payments are still in Stripe's test mode. It reads the list from Atlas once per
published version.
"""

from __future__ import annotations

import hashlib
import hmac
import math
import os
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.routing import Route
from starlette.templating import Jinja2Templates

from docscout.hosted import atlas_database, required_secret
from docscout.hosted.billing import PRICE_CENTS, BillingError
from docscout.hosted.picks import EFFORT, FREE_PICKS, newest_positions
from docscout.hosted.search import MAX_QUERY, search, suggestions
from docscout.run.sanitize import clean, is_github_url

COOKIE = "docscout_pass"
PER_PAGE = 10  # picks per page for subscribers
# Subscribers' filters (8 Nov): the job's size, the kind of work (M8), and only picks whose
# maintainers asked for help.
# Visitors get none, since a filter would show them picks beyond the free 3. Anyone can search
# (hosted.search): subscribers see what matches, visitors how many match and the free ones that do.
SIZES = {"small": "S", "medium": "M", "big": "L"}
SIZE_CHOICES = [(None, "Any size"), ("small", "Small"), ("medium", "Medium"), ("big", "Big")]
# The kind of work (M8 step 8b, hosted.picks.work_kinds): writers turn some kinds down.
WORK_CHOICES = [(None, "Any kind"), ("descriptions", "Descriptions"), ("examples", "Examples"), ("annotations", "In the code"), ("page", "Docs page")]
WORK = {value: name for value, name in WORK_CHOICES if value}
PASS_SECONDS = 31 * 24 * 3600  # a month's subscription, plus a day
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
        "form-action 'self' https://checkout.stripe.com; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
API_LIMIT = 50  # picks per page of /api/picks unless asked
API_MAX_LIMIT = 100
API_HEADERS = {"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff", "Access-Control-Allow-Origin": "*"}
# What /api/picks shows of each pick, enough to shortlist; /api/picks/{owner}/{repo} has every field.
SUMMARY = ("full_name", "url", "rank", "score", "reported", "new", "checked", "language", "stars", "description", "topics",
           "effort", "gap_heading", "headline", "published", "outside_prs", "claimed_out", "partly", "work", "work_left", "work_noun",
           "work_kinds", "work_kind", "slowed")  # fmt: skip



def ago(iso: str | None, now: float) -> str | None:
    """"2 hours ago", for when a pick was last checked; None when unknown."""
    from datetime import datetime

    if not iso:
        return None
    try:
        seconds = now - datetime.fromisoformat(iso).timestamp()
    except ValueError:
        return None
    if seconds < 3600:
        return "within the hour"
    hours = int(seconds // 3600)
    if hours < 48:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    return f"{hours // 24} days ago"

def picks_link(*, page: int = 1, sort: str = "best", size: str | None = None, help_only: bool = False, q: str | None = None, work: str | None = None) -> str:
    """The list's address with these choices: only the ones that differ from the defaults."""
    params = [("q", q)] if q else []
    params += [("page", str(page))] if page > 1 else []
    params += [("sort", "latest")] if sort == "latest" else []
    params += [("size", size)] if size in SIZES else []
    params += [("work", work)] if work in WORK else []
    params += [("help", "1")] if help_only else []
    return ("/?" + urlencode(params) if params else "/") + "#picks"


def _whole(value: str) -> int | None:
    """A whole number from a query parameter, or None."""
    return int(value) if value.isdigit() else None


def _iso(when: datetime | None) -> str | None:
    """A publish time for the API; Atlas returns times without a timezone (UTC)."""
    if when is None:
        return None
    return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).isoformat(timespec="seconds")


def sign_pass(subscription_id: str, expires: int, secret: str) -> str:
    payload = f"{subscription_id}.{expires}"
    mac = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{mac}"


def valid_pass(token: str | None, secret: str, now: float) -> bool:
    """True for an unexpired pass this server signed."""
    parts = (token or "").split(".")
    if len(parts) != 3 or not parts[1].isdigit():
        return False
    subscription_id, expires, mac = parts
    expected = hmac.new(secret.encode(), f"{subscription_id}.{expires}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, expected) and int(expires) > now


def create_app(
    atlas: Any, stripe: Any, *, secret: str, public_url: str, source_url: str | None = None, clock: Callable[[], float] = time.time
) -> Starlette:
    secure_cookie = public_url.startswith("https://")
    source_url = source_url if source_url and is_github_url(source_url) else None

    def page(request: Request, status: int = 200, **context: Any) -> Response:
        resp = templates.TemplateResponse(request, "index.html", context, status_code=status)
        resp.headers.update(SECURITY_HEADERS)
        return resp

    async def index(request: Request) -> Response:
        # Atlas keeps each pick in two parts (hosted.atlas): the page asks only for what it shows
        listing = atlas.listing()
        total = listing.count
        subscribed = valid_pass(request.cookies.get(COOKIE), secret, clock())
        pages, number, sort, size, help_only, work = 1, 1, "best", None, False, None
        q = clean(request.query_params.get("q", "")[:MAX_QUERY], MAX_QUERY) or None  # cut, not shortened with "…"
        free = total
        searched: list[dict[str, Any]] = []  # what a suggested search looks through: the searched fields only
        found: list[str] = []  # the names a search matched, in order
        if subscribed:  # pages of PER_PAGE; visitors see only the free picks, so they need no pages, sorting or filters
            where: dict[str, Any] = {}
            if request.query_params.get("sort") == "latest":  # newest first, then best first within a day
                sort = "latest"
            if request.query_params.get("size") in SIZES:
                size = request.query_params["size"]
                where["effort"] = EFFORT[SIZES[size]]
            if request.query_params.get("work") in WORK:
                work = request.query_params["work"]
                where["work_kinds"] = work  # a pick can need more than one kind
            if request.query_params.get("help") == "1":
                help_only = True
                where["asked_for_help"] = True  # the "Maintainers asked for help" chip
            if q:  # searched in memory over four fields; the page's picks are then asked for by name
                searched = atlas.list_picks(listing, where, sort, searched_only=True)
                found = [p["full_name"] for p in search(searched, q)]
                matching = len(found)
            else:
                matching = atlas.count_picks(listing, where)
            pages = max(1, math.ceil(matching / PER_PAGE))
            requested = request.query_params.get("page", "1")
            number = min(pages, max(1, int(requested))) if requested.isdigit() else 1
            start = (number - 1) * PER_PAGE
            if q:
                shown = atlas.picks_named(listing, found[start : start + PER_PAGE])
            else:
                shown = atlas.list_picks(listing, where, sort, skip=start, limit=PER_PAGE)
        else:  # the free picks (M6: the best found this week); a list published before has no flags
            shown = atlas.free_picks(listing, FREE_PICKS)
            free, matching = len(shown), total
            if q:  # how many of all the picks match, and the free ones among them
                searched = atlas.list_picks(listing, searched_only=True)
                matched = {p["full_name"] for p in search(searched, q)}
                matching = len(matched)
                shown = [p for p in shown if p.get("full_name") in matched]
        shown = [{**p, "checked_ago": ago(p.get("checked"), clock())} for p in shown]

        def link(**changes: Any) -> str:  # the current choices, with some changed; a change starts again at page 1
            return picks_link(**{"sort": sort, "size": size, "help_only": help_only, "q": q, "work": work, **changes})

        return page(
            request,
            picks=shown,
            hidden=0 if subscribed else matching - len(shown),
            free=free,
            q=q,
            suggestions=suggestions(searched) if q and not matching else [],
            page_number=number,
            pages=pages,
            sort=sort,
            size=size,
            help_only=help_only,
            work=work,
            filtered=bool(size or help_only or q or work),
            active_count=int(bool(size)) + int(help_only) + int(bool(work)),
            size_name=dict(SIZE_CHOICES).get(size),
            work_name=WORK.get(work or ""),
            matching=matching,
            sizes=SIZE_CHOICES,
            works=WORK_CHOICES,
            link=link,
            total=total,
            subscribed=subscribed,
            updated=listing.updated,
            price=f"${PRICE_CENTS / 100:.0f}",
            test_mode=getattr(stripe, "test_mode", True),
            source_url=source_url,
            notice={"failed": "The payment didn't go through, so nothing was charged.", "unavailable": "Payments aren't available right now. Please try again later."}.get(
                request.query_params.get("payment", "")
            ),
        )

    async def subscribe(request: Request) -> Response:
        try:
            url = stripe.start_checkout(public_url)
        except BillingError:
            return RedirectResponse("/?payment=unavailable", status_code=303)
        return RedirectResponse(url, status_code=303)

    async def subscribed(request: Request) -> Response:
        session = stripe.paid_session(request.query_params.get("session_id", ""))
        if session is None:
            return RedirectResponse("/?payment=failed", status_code=303)
        atlas.record_subscription(session)
        resp = RedirectResponse("/", status_code=303)
        expires = int(clock()) + PASS_SECONDS
        resp.set_cookie(COOKIE, sign_pass(session["_id"], expires, secret), max_age=PASS_SECONDS, httponly=True, secure=secure_cookie, samesite="lax")
        return resp

    async def healthz(request: Request) -> Response:
        return PlainTextResponse("ok")

    # ------------------------------------------------------------------ the API (free, read-only)

    read: dict[str, Any] = {}  # the published version the API last read, and its picks

    def current() -> tuple[Any, list[dict[str, Any]]]:
        """The published list, read from Atlas once per version (the job publishes every 6 hours)."""
        listing = atlas.listing()
        if read.get("version") != listing.version:
            read.clear()
            read.update(version=listing.version, picks=atlas.list_picks(listing))
        return listing, read["picks"]

    def api(data: dict[str, Any], status: int = 200) -> Response:
        return JSONResponse(data, status_code=status, headers=API_HEADERS)

    def detail_url(pick: dict[str, Any]) -> str:
        return f"{public_url.rstrip('/')}/api/picks/{pick.get('full_name')}"

    async def api_index(request: Request) -> Response:
        listing = atlas.listing()
        base = public_url.rstrip("/")
        return api({
            "about": "DocScout's open picks: open-source projects that serve a REST API, have measured gaps in their API docs, "
                     "and merge pull requests from outside contributors. Checked every 6 hours. Free and read-only.",
            "updated": _iso(listing.updated),
            "total": listing.count,
            "endpoints": {
                f"{base}/api/picks": {
                    "what": f"open picks, best first, {API_LIMIT} a page; each with a summary and the link to the whole pick",
                    "q": "words a project is about, as in the website's search (\"ai\", \"payments\", \"go\")",
                    "size": "small, medium or big: the job's size (the card's effort)",
                    "work": "descriptions, examples, annotations or page: the kind of work (descriptions or examples in a "
                            "hand-written spec, the code a generated spec comes from, or a Markdown page of endpoint docs)",
                    "help": "1: only picks whose maintainers asked for this work",
                    "sort": "best (the default) or latest: newest first",
                    "page": "1 and up",
                    "limit": f"picks per page, 1 to {API_MAX_LIMIT}",
                },
                f"{base}/api/picks/{{owner}}/{{repo}}": {"what": "one open pick with every field the website shows"},
            },
            "skill": "https://github.com/Tammibriggs/doc-scout/tree/main/skills/propose-api-docs-contribution",
        })

    async def api_picks(request: Request) -> Response:
        params = request.query_params
        size, sort, help_only, work = params.get("size"), params.get("sort", "best"), params.get("help", "0"), params.get("work")
        page, limit = _whole(params.get("page", "1")), _whole(params.get("limit", str(API_LIMIT)))
        problems = []
        if size is not None and size not in SIZES:
            problems.append(f"size must be one of {', '.join(SIZES)}")
        if work is not None and work not in WORK:
            problems.append(f"work must be one of {', '.join(WORK)}")
        if sort not in ("best", "latest"):
            problems.append("sort must be best or latest")
        if help_only not in ("0", "1"):
            problems.append("help must be 1 or 0")
        if page is None or page < 1:
            problems.append("page must be a whole number from 1")
        if limit is None or not 1 <= limit <= API_MAX_LIMIT:
            problems.append(f"limit must be a whole number from 1 to {API_MAX_LIMIT}")
        if problems:
            return api({"error": "; ".join(problems)}, 400)
        assert page is not None and limit is not None
        listing, picks = current()
        chosen = picks
        if sort == "latest":  # as on the website: the day it was found, then the best score
            places = newest_positions(picks)
            chosen = [picks[i] for i in sorted(range(len(picks)), key=places.__getitem__)]
        if size:
            chosen = [p for p in chosen if p.get("effort") == EFFORT[SIZES[size]]]
        if work:
            chosen = [p for p in chosen if work in (p.get("work_kinds") or [])]
        if help_only == "1":
            chosen = [p for p in chosen if p.get("issues")]
        q = clean(params.get("q", "")[:MAX_QUERY], MAX_QUERY) or None
        if q:
            chosen = search(chosen, q)
        start = (page - 1) * limit
        return api({
            "updated": _iso(listing.updated),
            "total": len(picks),
            "matching": len(chosen),
            "page": page,
            "pages": max(1, math.ceil(len(chosen) / limit)),
            "limit": limit,
            "picks": [{**{k: p.get(k) for k in SUMMARY}, "asked_for_help": bool(p.get("issues")), "detail": detail_url(p)}
                      for p in chosen[start : start + limit]],
        })  # fmt: skip

    async def api_pick(request: Request) -> Response:
        name = f"{request.path_params['owner']}/{request.path_params['repo']}"
        listing, picks = current()
        pick = next((p for p in picks if str(p.get("full_name", "")).lower() == name.lower()), None)
        if pick is None:
            return api({"error": f"{clean(name, 140)} isn't an open pick now", "picks": f"{public_url.rstrip('/')}/api/picks"}, 404)
        return api({"updated": _iso(listing.updated), "pick": {**pick, "asked_for_help": bool(pick.get("issues"))}})

    return Starlette(
        routes=[
            Route("/", index),
            Route("/subscribe", subscribe, methods=["POST"]),
            Route("/subscribed", subscribed),
            Route("/healthz", healthz),
            Route("/api", api_index),
            Route("/api/picks", api_picks),
            Route("/api/picks/{owner}/{repo}", api_pick),
        ]
    )


def from_env() -> Starlette:
    from docscout.hosted.atlas import Atlas
    from docscout.hosted.billing import Stripe

    key = required_secret("STRIPE_SECRET_KEY")
    stripe = Stripe(key)
    stripe.test_mode = not key.startswith("sk_live_")  # type: ignore[attr-defined]
    return create_app(
        Atlas(required_secret("MONGODB_URI"), database=atlas_database()),
        stripe,
        secret=required_secret("SESSION_SECRET"),
        public_url=os.environ.get("PUBLIC_URL", "http://localhost:8000"),
        source_url=os.environ.get("SOURCE_URL", "https://github.com/Tammibriggs/doc-scout"),
    )
