"""The picks from the last 7 days as plain data for the website.

Built from DocScout's own database after each run. Every string is cleaned as in the
reports (no control or bidirectional characters, one line, limited length), and the
website's templates escape it again as HTML. Links are kept only when they're GitHub URLs
DocScout builds and trusts; anything else becomes plain text.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from docscout.analyze.gaps import Gap, finding_key, kind_label
from docscout.run.db import Store, StoredFinding
from docscout.llm import help_requests
from docscout.llm.review import model_label
from docscout.run.sanitize import blob_url, clean, is_github_url, repo_url

WEEK = timedelta(days=7)
NEW_FOR = timedelta(days=1)  # picks reported this recently are labeled "New"
FREE_PICKS = 3
EFFORT = {"S": "Small job", "M": "Medium job", "L": "Big job"}
_EMOJI_CODE = re.compile(r":[a-z0-9_+-]{1,30}:")  # GitHub shows ":baby:" as an emoji; elsewhere it's noise


# The kind of work a pick needs (M8 step 8b), worked out from its measured gaps. Writers turned some
# kinds down in the contribution skill's trial (a guide page, an audit), and filter by it.
WORK_KINDS = {
    "descriptions": "Descriptions in the spec",
    "examples": "Examples in the spec",
    "annotations": "Descriptions and examples in the code the spec is generated from",
    "page": "Endpoint docs in a Markdown page",
}
_DESCRIBING = {"description", "parameters", "fields", "errors", "success_schema", "overview", "security", "tags", "servers"}
_EXAMPLES = {"request_example", "response_example"}
MIN_WORK = 5  # operations or fields a kind needs to be named (the size cutoff, [report] min_effort_units)
ONE_PERSON = 0.9  # the top committer's share of the recent commits at which the card says so
ONE_PERSON_MIN_COMMITS = 10


def work_kinds(gap: Gap, min_units: int = MIN_WORK) -> list[str]:
    """What the work is: descriptions or examples in a hand-written spec, the code a generated
    spec comes from, or a Markdown page of endpoint docs. Empty when DocScout measured none."""
    if gap.kind == "prose":
        return ["page"]
    if gap.kind != "spec" or not gap.findings:
        return []
    if gap.generated:
        return ["annotations"]
    sizes = {"descriptions": 0, "examples": 0}
    for f in gap.findings:
        key = f.check or finding_key(vars(f))
        group = "examples" if key in _EXAMPLES else "descriptions" if key in _DESCRIBING else None
        if group:
            sizes[group] = max(sizes[group], len(f.examples) + f.more)
    named = [kind for kind in ("descriptions", "examples") if sizes[kind] >= min_units]
    return named or [max(sizes, key=lambda kind: sizes[kind])]


def work_label(kinds: list[str]) -> str | None:
    if kinds == ["descriptions", "examples"]:
        return "Descriptions and examples in the spec"
    return WORK_KINDS.get(kinds[0]) if kinds else None


def _one_person(stats: dict[str, Any]) -> str | None:
    share, commits = stats.get("top_committer_share"), int(stats.get("commits_90d") or 0)
    if share is None or share < ONE_PERSON or commits < ONE_PERSON_MIN_COMMITS:
        return None
    return f"One person made {round(share * 100)}% of the last {commits} commits, so reviews may wait on them"


def _taken(issue: dict[str, Any]) -> dict[str, Any]:
    why = "is assigned to someone" if issue.get("assigned") else "waits on " + ", ".join(f"#{n}" for n in issue.get("waits_on") or [])
    return {**_issue(issue), "why": why}


def _trusted(url: str) -> str | None:
    return url if is_github_url(url) else None


def _biggest(findings: list) -> Any:
    """The gap that covers the most operations or endpoints; the first one on a tie."""
    return max(findings, key=lambda f: len(f.examples) + f.more)


def pick(finding: StoredFinding, rank: int, now: datetime | None = None) -> dict[str, Any]:
    d = finding.details
    reported = datetime.fromisoformat(finding.reported).astimezone(timezone.utc) if finding.reported else None
    name = finding.full_name
    gap = Gap.from_dict(d.get("gap") or {"kind": "spec", "score": 0})
    review = d.get("review") or {}
    repo = d.get("repo") or {}
    checks = d.get("checks") or {}
    stats = d.get("stats") or {}
    findings = []
    for f in gap.findings[:6]:
        examples = ", ".join(clean(e, 80) for e in f.examples[:2])
        more = f" and {f.more} more" if f.more else ""
        findings.append(clean(f.text, 300) + (f" (e.g. {examples}{more})" if examples else ""))
    kinds = work_kinds(gap)
    return {
        "rank": rank,
        "reported": reported.isoformat(timespec="seconds") if reported else None,  # sortable: always UTC
        "found": f"{reported.day} {reported:%b}" if reported else None,
        "new": bool(reported and now and now - reported < NEW_FOR),
        "full_name": clean(name, 140),
        "url": _trusted(repo_url(name)),
        "score": round(float(finding.score)),
        "stars": repo.get("stars"),
        "language": clean(repo.get("language") or "", 40) or None,
        "description": clean(_EMOJI_CODE.sub("", str(repo.get("description") or "")), 300) or None,
        "topics": [clean(t, 50) for t in (repo.get("topics") or [])[:15]],  # searched, not shown (hosted.search)
        "gap_heading": clean(kind_label(gap.kind, d.get("api_label", "API")), 80),
        "gap_summary": clean(gap.summary, 200),
        "gap_file": clean(gap.location, 200) if gap.location else None,
        "gap_file_url": _trusted(blob_url(name, d.get("head_sha"), gap.location)) if gap.location else None,
        "findings": findings,
        "headline": clean(_biggest(gap.findings).text, 160) if gap.findings else clean(gap.summary, 160),
        "effort": EFFORT.get(str(d.get("effort") or "")),
        "outside_prs": int(stats.get("outsider_merged_180d") or 0),
        "suggestion": clean(gap.suggestion, 400) or None,
        "published": [clean(p, 140) for p in gap.published[:3]],
        "check_manually": [clean(p, 140) for p in gap.check_manually[:3]],
        "model": model_label(str(review.get("model") or "")) if review else None,
        "why": clean(review.get("why") or "", 600) or None,
        "first_steps": [clean(s, 300) for s in (review.get("first_steps") or [])[:3]],
        "claimed": [clean(c, 300) for c in checks.get("claimed") or []],
        "claimed_out": claimed_out(finding),
        # A chip only when a claim takes work off: a feature PR that describes one field leaves
        # every operation to do (osk-backend, 6 Nov), so it's a line under Before you start only.
        "partly": bool(checks.get("claimed")) and ("claims" not in d or (d["claims"].get("work_left") is not None and d["claims"]["work_left"] < (d["claims"].get("work") or 0))),
        "stale_offers": [clean(c, 300) for c in checks.get("stale_offers") or []],
        "work_left": (d.get("claims") or {}).get("work_left"),
        "work": (d.get("claims") or {}).get("work"),
        "work_noun": (d.get("claims") or {}).get("noun") or "operations",
        "checked": (d.get("watch") or {}).get("looked") or d.get("claims_checked"),  # when it was last checked (M6)
        "claim_checked": bool(checks.get("claim_checked")),  # unchecked picks show no claim label
        "requirements": [clean(r, 220) for r in checks.get("requirements") or []],
        "local_setup": clean(checks.get("local_setup") or "", 60) or None,
        # Only a help request that asks for this work is shown as one (help_requests); other
        # API-docs issues are shown as related, and the rest not at all.
        "issues": [_issue(i) for i in (d.get("issues") or [])[:3] if help_requests.counts(i)],
        "related": [_issue(i) for i in (d.get("issues") or [])[:3] if help_requests.related(i)],
        # M8 step 8b: requests someone has taken, the kind of work, and the project's prospects.
        "taken": [_taken(i) for i in (d.get("issues") or [])[:3] if help_requests.taken(i)],
        "work_kinds": kinds,
        "work_kind": work_label(kinds),
        "slowed": clean(stats.get("slowed") or "", 200) or None,
        "one_person": _one_person(stats),
        "name_clash": [{"full_name": clean(r.get("full_name") or "", 140), "url": _trusted(repo_url(str(r.get("full_name") or ""))), "stars": int(r.get("stars") or 0)}
                       for r in (d.get("name_clash") or {}).get("repos") or []][:2],  # fmt: skip
    }


def _issue(issue: dict[str, Any]) -> dict[str, Any]:
    return {"title": clean(f"#{issue.get('number')} {issue.get('title', '')}", 140), "url": _trusted(str(issue.get("html_url", "")))}


def newest_positions(picks: list[dict[str, Any]]) -> dict[int, int]:
    """Each pick's place newest first (the day it was found, then the best score), the website's
    and the API's "newest first"; equal picks keep their published order."""
    order = sorted(range(len(picks)), key=lambda i: (str(picks[i].get("reported") or ""), picks[i].get("score") or 0), reverse=True)
    return {i: place for place, i in enumerate(order)}


def open_picks(store: Store, now: datetime, min_units: int = 0) -> list[dict[str, Any]]:
    """Every open pick (M6, ``[picks] keep_open``): reported and not since taken off the list, and
    either found in the last 7 days or through its first checks under M6. Best first, with the
    ones someone is on last. The free 3 are the best found in the last 7 days, topped up with
    older picks when the week has fewer; they're marked ``free``."""
    found = []
    for f in store.reported_since(now - 520 * WEEK):
        recent = bool(f.reported) and now - datetime.fromisoformat(f.reported).astimezone(timezone.utc) < WEEK
        if _too_small(f, min_units) or not (recent or (f.details.get("watch") or {}).get("listed")):
            continue
        found.append((f, recent))
    found.sort(key=lambda pair: claimed_out(pair[0]))  # stable: best first within each
    startable = [f.full_name for f, _ in found if not claimed_out(f)]
    week = [f.full_name for f, recent in found if recent and not claimed_out(f)]
    free = set((week + [name for name in startable if name not in week])[:FREE_PICKS])
    return [{**pick(f, rank, now), "free": f.full_name in free} for rank, (f, _) in enumerate(found, 1)]


def claimed_out(finding: StoredFinding) -> bool:
    """True when open PRs and live offers leave less work than the size cutoff (M6, claims per
    gap). A claim checked before 6 Nov had no measure of the work left: any claim counted."""
    d = finding.details
    checks = d.get("checks") or {}
    return bool(checks.get("claimed_out")) if "claims" in d else bool(checks.get("claimed"))


def _too_small(finding: StoredFinding, min_units: int) -> bool:
    units = (finding.details.get("gap") or {}).get("effort_units")
    return units is not None and units < min_units


def weekly_picks(store: Store, now: datetime, min_units: int = 0) -> list[dict[str, Any]]:
    """Every project reported in the last 7 days and still open, best first with the ones someone
    may be on last. Gaps covering fewer than ``min_units`` operations or endpoints are left out
    (``[report] min_effort_units``: the rule a run applies, so earlier picks drop out too)."""
    found = [f for f in store.reported_since(now - WEEK) if not _too_small(f, min_units)]
    # Projects someone may already be on go after the rest (best first within each), so the
    # free picks are ones a writer can start. The daily run checks every pick again for claims.
    found.sort(key=claimed_out)
    return [pick(f, rank, now) for rank, f in enumerate(found, 1)]
