"""Evidence that a pick's docs gap costs users something: the candidate threads (M8 step 8c,
docs/PLAN.md section 23).

At each re-check of a listed pick (its first look, then at least weekly), three searches of its
issues, and one of its Discussions where they're on, find threads about the API docs. Code keeps
those where someone outside the project asked, someone else replied, and the title is about the
API; orders them by how much they look like a docs question, then by signs of cost; and reads the
best in full. On 19 Nov these searches and
this filter kept all 6 of the trial's evidence issues (Gokapi #411 and #241, Ampache #3935,
OpnForm #954, Donetick #621 and #628), at a median of 1 candidate a pick on a random 40.

Nothing here judges whether a thread is evidence: that's Gemma's question and code's checks, in
step 8d. So there's no bug-title rule (OpnForm #954 was filed as "[BUG] …" and answered "it's
intended"), and no date cutoff (Ampache's, from April 2024, is still current). The threads are
stored with the pick (``details["evidence"]``) and not shown. Logins aren't stored: in each
thread, people are p1 (the asker), p2 and so on, each marked as the project's team or not, and the
asker is kept only as a short salted hash, so step 8d can tell a second issue from someone else.

``as_of`` (step 8d's eval, 14 Dec) sees the threads as they were at the end of that day: created
by then, with the replies, labels and linked pull requests of that time, and open if they closed
later. Edits to the text since then can't be undone, and the labels the search orders by are
today's.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime
from typing import Any

from docscout.find.github import GitHub
from docscout.find.health import is_bot_login, parse_time

log = logging.getLogger(__name__)

# The trial's searches that found the 6 known issues: the first alone found all 6, the second 5.
QUERIES = {
    "api_example": 'api example OR undocumented OR "not documented"',
    "swagger": 'swagger OR openapi OR "api docs" OR "rest api"',
    "api_documentation": "api documentation",
}
DISCUSSIONS_QUERY = 'swagger OR openapi OR "api docs" OR "rest api" OR undocumented'  # search takes at most 5 operators
# A title about the API: on the random 40 of 19 Nov this cut the candidates from a median of 9 a
# pick to 1 and kept all 6 known issues.
API_TITLE = re.compile(r"\b(api|apis|swagger|openapi|endpoints?|rest|curl|webhooks?|docs|documentation|documented|undocumented)\b", re.IGNORECASE)
# What a docs question looks like, for the order threads are read in: a title about the docs, a title
# that asks, or a question or docs label; a title about a failure looks like a bug report instead.
DOCS_TITLE = re.compile(r"\b(docs?|documentation|documented|undocumented|swagger|openapi|reference|examples?|clarif\w*|explain\w*|spec(ification)?|definition)\b", re.IGNORECASE)
ASKING_TITLE = re.compile(r"\?|\b(how|what|which|why|where|when|can|can't|cannot|could|is there|does|do i|question|help)\b", re.IGNORECASE)
ASKING_LABEL = re.compile(r"\b(question|doc(s|umentation)?|support)\b", re.IGNORECASE)
BUG_TITLE = re.compile(r"\b(bug|crash\w*|errors?|fails?|failing|failed|broken|not working|exception|500)\b", re.IGNORECASE)
TEAM = {"OWNER", "MEMBER", "COLLABORATOR"}
# On 19 Nov, in that order, the trial's 6 known issues were 1st, 2nd, 4th, 4th, 6th and 11th among
# their picks' candidates (OpnForm #954 is titled like a bug report: "[BUG] … fetches Field IDs"). 12
# keeps them all; Gemma reads them best first in step 8d, and can stop at the first strong evidence.
MAX_THREADS = 12
TEXT_CHARS = 1200  # of the asker's text
REPLY_CHARS = 500  # of each reply
MAX_REPLIES = 8
READ_BATCH = 5  # threads read in one request

_SEARCH = """query($q: String!) { search(query: $q, type: %s, first: 100) { issueCount discussionCount nodes { ... on %s {
  number title url createdAt updatedAt %s authorAssociation author { login } labels(first: 10) { nodes { name } }
  comments(first: 30) { totalCount nodes { authorAssociation author { login } createdAt } } } } } }"""
_COMMENTS = "comments(first: 40) { nodes { authorAssociation author { login } createdAt bodyText } }"
_ISSUE = f"""number title url createdAt updatedAt closedAt bodyText authorAssociation author {{ login }}
  labels(first: 10) {{ nodes {{ name }} }} {_COMMENTS}
  timelineItems(first: 40, itemTypes: [LABELED_EVENT, CROSS_REFERENCED_EVENT]) {{ nodes {{ __typename
    ... on LabeledEvent {{ createdAt label {{ name }} actor {{ login }} }}
    ... on CrossReferencedEvent {{ createdAt source {{ __typename ... on PullRequest {{ number merged mergedAt }} }} }} }} }}"""
_DISCUSSION = f"""number title url createdAt updatedAt answerChosenAt bodyText authorAssociation author {{ login }}
  labels(first: 10) {{ nodes {{ name }} }} {_COMMENTS}"""


def _login(node: dict[str, Any] | None, key: str = "author") -> str:
    return str(((node or {}).get(key) or {}).get("login") or "").lower()


def _team(association: Any, login: str, maintainers: set[str]) -> bool:
    return association in TEAM or login in maintainers


def _by(at: Any, as_of: datetime | None) -> bool:
    """Whether something dated ``at`` had happened by ``as_of`` (always, without one)."""
    if as_of is None:
        return True
    when = parse_time(at)
    return when is not None and when <= as_of


def asker_key(full_name: str, login: str) -> str:
    """The asker, kept only to tell two issues from the same person apart: a short hash, salted
    with the repo, so it isn't a login and doesn't match across repos."""
    return hashlib.sha256(f"{full_name.lower()}:{login.lower()}".encode()).hexdigest()[:12]


def _days(start: str | None, end: str | None) -> float | None:
    a, b = parse_time(start), parse_time(end)
    return round((b - a).total_seconds() / 86400, 1) if a and b else None


_MENTION = re.compile(r"(?<![\w.@/])@[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?![\w/-])")  # not a package scope: @bull-board/api


def _cut(text: Any, limit: int) -> str:
    """Text as stored: spaces collapsed, @-mentions replaced (no usernames are kept), cut to ``limit``."""
    words = _MENTION.sub("@someone", re.sub(r"[ \t]+", " ", str(text or ""))).strip()
    return words if len(words) <= limit else words[: limit - 1] + "…"


def candidate(node: dict[str, Any], kind: str, maintainers: set[str], as_of: datetime | None = None,
              full_name: str = "") -> dict[str, Any] | None:  # fmt: skip
    """A search result worth reading, as stored, or None: someone outside the project asked, someone
    else (not a bot) replied, and the title is about the API. With ``as_of``, as it was then."""
    asker = _login(node)
    if not asker or is_bot_login(asker) or _team(node.get("authorAssociation"), asker, maintainers):
        return None
    if not _by(node.get("createdAt"), as_of):
        return None
    title = str(node.get("title") or "")
    if not API_TITLE.search(title):
        return None
    replies = [c for c in (node.get("comments") or {}).get("nodes") or []
               if c and _login(c) not in ("", asker) and not is_bot_login(_login(c)) and _by(c.get("createdAt"), as_of)]  # fmt: skip
    if not replies:
        return None
    closed = node.get("closedAt") or node.get("answerChosenAt")
    return {
        "kind": kind,
        "number": int(node["number"]),
        "title": _cut(title, 200),
        "url": node.get("url"),
        "created": node.get("createdAt"),
        "closed": closed if _by(closed, as_of) else None,
        "asker": asker_key(full_name, asker),
        "updated": node.get("updatedAt"),
        "people": len({asker} | {_login(c) for c in replies}),
        "replies": len(replies),
        "team_replied": any(_team(c.get("authorAssociation"), _login(c), maintainers) for c in replies),
        "labels": [str(label["name"]) for label in (node.get("labels") or {}).get("nodes") or [] if label],
        "waited_days": _days(node.get("createdAt"), min(str(c.get("createdAt") or "") for c in replies) or None),
    }


def docs_like(c: dict[str, Any]) -> int:
    """How much a thread's title and labels look like a docs question, for ordering only."""
    title = str(c.get("title") or "")
    asking = bool(ASKING_TITLE.search(title)) or any(ASKING_LABEL.search(label) for label in c.get("labels") or [])
    return 4 * bool(DOCS_TITLE.search(title)) + 3 * asking - 2 * (bool(BUG_TITLE.search(title)) and not DOCS_TITLE.search(title))


def engagement(c: dict[str, Any]) -> float:
    """Signs a thread cost someone time, for ordering among equally docs-like ones: the team
    answered, how many people took part and replied, and a wait of 2 days or more. Ordered by this
    alone, popular bug reports came first, and the known issues were 2nd to 23rd (19 Nov)."""
    return 3 * bool(c["team_replied"]) + c["people"] + 0.5 * min(c["replies"], 6) + 0.5 * ((c.get("waited_days") or 0) >= 2)


def order(c: dict[str, Any]) -> tuple[Any, ...]:
    return (-docs_like(c), -engagement(c), c["kind"], c["number"])


def find(gh: GitHub, full_name: str, maintainers: set[str], discussions: bool,
         as_of: datetime | None = None) -> tuple[dict[str, int], list[dict[str, Any]]]:  # fmt: skip
    """(results per search, the candidates best first). 3 searches, 4 with Discussions. Raises GitHubError."""
    until = f" created:<={as_of.date().isoformat()}" if as_of else ""
    searches = [(key, f"repo:{full_name} is:issue {q}{until}", "issue") for key, q in QUERIES.items()]
    if discussions:
        searches.append(("discussions", f"repo:{full_name} {DISCUSSIONS_QUERY}{until}", "discussion"))
    counts: dict[str, int] = {}
    found: dict[tuple[str, int], dict[str, Any]] = {}
    for key, query, kind in searches:
        shape = ("ISSUE", "Issue", "closedAt") if kind == "issue" else ("DISCUSSION", "Discussion", "answerChosenAt")
        result = gh.graphql(_SEARCH % shape, {"q": query}).get("search") or {}
        counts[key] = int(result.get("issueCount") or result.get("discussionCount") or 0)
        for node in result.get("nodes") or []:
            if node and node.get("number") is not None and (kind, int(node["number"])) not in found:
                c = candidate(node, kind, maintainers, as_of, full_name)
                if c:
                    found[(kind, c["number"])] = c
    return counts, sorted(found.values(), key=order)


def _thread(node: dict[str, Any], c: dict[str, Any], maintainers: set[str], as_of: datetime | None = None) -> dict[str, Any]:
    asker = _login(node)
    people = {asker: "p1"}
    messages = []
    for comment in (node.get("comments") or {}).get("nodes") or []:
        login = _login(comment)
        if not comment or not login or is_bot_login(login) or not _by(comment.get("createdAt"), as_of):
            continue
        who = "asker" if login == asker else "team" if _team(comment.get("authorAssociation"), login, maintainers) else "other"
        person = people.setdefault(login, f"p{len(people) + 1}")
        messages.append({"who": who, "person": person, "created": str(comment.get("createdAt") or "")[:10], "text": _cut(comment.get("bodyText"), REPLY_CHARS)})
        if len(messages) >= MAX_REPLIES:
            break
    events = [e for e in (node.get("timelineItems") or {}).get("nodes") or [] if e and (as_of is None or _by(e.get("createdAt"), as_of))]
    # Only people with triage access can add a label, so one someone else added is the team's call
    # (a template's labels are added by the asker).
    added = {str(e["label"]["name"]) for e in events if e.get("__typename") == "LabeledEvent" and e.get("label")
             and _login(e, "actor") not in ("", asker) and not is_bot_login(_login(e, "actor"))}  # fmt: skip
    prs = [{"number": int(s["number"]), "merged": bool(s.get("merged")) and (as_of is None or _by(s.get("mergedAt"), as_of))}
           for e in events if e.get("__typename") == "CrossReferencedEvent"
           for s in [e.get("source") or {}] if s.get("__typename") == "PullRequest" and s.get("number") is not None]  # fmt: skip
    return {**c, "updated": node.get("updatedAt") or c.get("updated"), "text": _cut(node.get("bodyText"), TEXT_CHARS), "messages": messages,
            "labels_added": sorted(added), "linked_prs": prs[:5]}  # fmt: skip


def read(gh: GitHub, full_name: str, chosen: list[dict[str, Any]], maintainers: set[str],
         as_of: datetime | None = None) -> dict[tuple[str, int], dict[str, Any]]:  # fmt: skip
    """The chosen threads in full, ``READ_BATCH`` to a request. A deleted one is left out. Raises GitHubError."""
    owner, name = full_name.split("/", 1)
    threads: dict[tuple[str, int], dict[str, Any]] = {}
    for start in range(0, len(chosen), READ_BATCH):
        aliases = {f"{c['kind'][0]}{c['number']}": c for c in chosen[start : start + READ_BATCH]}
        body = " ".join(f"{alias}: {c['kind']}(number: {int(c['number'])}) {{ {_ISSUE if c['kind'] == 'issue' else _DISCUSSION} }}" for alias, c in aliases.items())
        data, _missing = gh.graphql_batch(f"query {{ repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) {{ {body} }} }}")
        repo = data.get("repository") or {}
        for alias, c in aliases.items():
            if repo.get(alias):
                threads[(c["kind"], c["number"])] = _thread(repo[alias], c, maintainers, as_of)
    return threads


def collect(gh: GitHub, full_name: str, maintainers: set[str], discussions: bool, old: dict[str, Any] | None, now: datetime,
            max_threads: int = MAX_THREADS, as_of: datetime | None = None) -> dict[str, Any]:  # fmt: skip
    """The pick's candidate threads, as kept in ``details["evidence"]``. A thread read before is
    read again only when it changed. Raises GitHubError, so evidence is never half collected."""
    counts, ordered = find(gh, full_name, maintainers, discussions, as_of)
    chosen = ordered[:max_threads]
    known = {(t["kind"], t["number"]): t for t in (old or {}).get("threads") or []}
    changed = [c for c in chosen if (known.get((c["kind"], c["number"])) or {}).get("updated") != c["updated"]]
    fresh = read(gh, full_name, changed, maintainers, as_of) if changed else {}
    threads = [fresh.get(key) or known[key] for c in chosen if (key := (c["kind"], c["number"])) in fresh or key in known]
    return {"checked": now.isoformat(timespec="seconds"), "searches": counts, "found": len(ordered), "read": len(fresh), "threads": threads}
