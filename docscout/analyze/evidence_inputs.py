"""What the evidence agent reads for one pick (M8 step 8d, docs/PLAN.md section 23), and the files
its tools search.

For a pick, code gathers: the commit of the default branch (today's, or the last one by the end of
``as_of``), the measured gap at that commit, the spec files and Markdown guides in the tree, the
candidate threads (step 8c, as they were then), and whether an outside contributor's docs fix was
merged in the year before. Gemma can't make DocScout fetch anything else.

Files are cached by commit, since a commit's files never change. With ``as_of``, the gathered
inputs are saved too (a snapshot), so the trial's runs before and after a change read the same
threads and files. Without it, a pick is gathered afresh each time.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from docscout.analyze import user_evidence
from docscout.analyze.apitypes.base import DocsContext
from docscout.analyze.spec_search import SpecIndex, index_spec, shown, tokens
from docscout.analyze.tree import is_owned_path
from docscout.find.github import GitHub, GitHubError, NotFound
from docscout.find.health import OUTSIDERS, is_bot_login, maintainers

log = logging.getLogger(__name__)

SNAPSHOT_VERSION = 1
MAX_SPECS = 6
MAX_SPEC_BYTES = 4 * 1024 * 1024  # Ampache's v8 spec is about 1.4 MB
MAX_GUIDES = 30
MAX_GUIDE_BYTES = 300 * 1024
GUIDE_RESULTS = 5
PASSAGE_CHARS = 500

_GUIDE = re.compile(r"\.(md|mdx|markdown)$", re.IGNORECASE)
_NOT_GUIDE = re.compile(r"(^|/)(changelog|changes|history|license|licence|code_of_conduct|security|authors|contributors|contributing|"
                        r"notice|funding|support|pull_request_template|issue_template)[\w.-]*$", re.IGNORECASE)  # fmt: skip
_INTERNAL = re.compile(r"(^|[/_-])(adrs?|rfcs?|decisions?|proposals?|design|audits?|internal|meetings?|archive|contributing)([/_-]|$)", re.IGNORECASE)
_API_WORDS = re.compile(r"(api|endpoint|rest|swagger|openapi|reference|integration|webhook|token|auth)", re.IGNORECASE)
_DOCS_PATH = re.compile(r"\.(md|mdx|markdown|rst|adoc|txt)$|(^|/)(docs?|documentation|website|wiki)/|(openapi|swagger)[^/]*\.(ya?ml|json)$", re.IGNORECASE)
_CHANGELOG = re.compile(r"(^|/)(changelog|changes|history|release[-_]?notes)[\w.-]*$", re.IGNORECASE)

_MERGED_PRS = """query($q: String!) { search(query: $q, type: ISSUE, first: 50) { nodes { ... on PullRequest {
  number title mergedAt authorAssociation author { login __typename } files(first: 30) { nodes { path } } } } } }"""


def cache_root() -> Path:
    import platformdirs

    return platformdirs.user_cache_path("docscout", appauthor=False) / "evidence"


def _slug(full_name: str) -> str:
    return full_name.replace("/", "__")


class FileCache:
    """Files by repo, commit and path, on disk: a commit's files never change. A missing or
    too-big file is remembered as missing."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def get(self, gh: GitHub, full_name: str, sha: str, path: str, max_bytes: int) -> bytes | None:
        if not path or ".." in Path(path).parts or Path(path).is_absolute() or not re.fullmatch(r"[0-9a-f]{7,64}", sha):
            return None
        target = self.root / "files" / _slug(full_name) / sha / path
        missing = target.with_name(target.name + ".missing")
        if target.is_file():
            return target.read_bytes()
        if missing.is_file():
            return None
        content = gh.get_file(full_name, path, ref=sha, max_bytes=max_bytes)
        target.parent.mkdir(parents=True, exist_ok=True)
        if content is None:
            missing.write_text("")
        else:
            target.write_bytes(content)
        return content

    def before(self, gh: GitHub, full_name: str, path: str, until: str) -> str | None:
        """The last commit that changed ``path`` before ``until`` (an ISO time), or None if the file
        didn't exist yet. Cached, since history before a past date doesn't change."""
        store = self.root / "history" / f"{_slug(full_name)}.json"
        known = json.loads(store.read_text()) if store.is_file() else {}
        key = f"{path}|{until}"
        if key not in known:
            commits = gh.get_json(f"/repos/{full_name}/commits", params={"path": path, "until": until, "per_page": 1})
            known[key] = str(commits[0]["sha"]) if isinstance(commits, list) and commits else ""
            store.parent.mkdir(parents=True, exist_ok=True)
            store.write_text(json.dumps(known, indent=1, sort_keys=True))
        return known[key] or None


@dataclass
class Pick:
    """A pick's inputs, as gathered (and as saved for ``as_of``)."""

    full_name: str
    as_of: str | None  # YYYY-MM-DD: the project as it was at the end of that day; None for today
    branch: str
    commit: str
    gathered: str  # when, ISO
    gap: dict[str, Any] | None = None
    specs: list[dict[str, Any]] = field(default_factory=list)  # path, title, version, operations, measured
    guides: list[str] = field(default_factory=list)
    threads: list[dict[str, Any]] = field(default_factory=list)
    found: int = 0  # candidate threads before the cap
    searches: dict[str, int] = field(default_factory=dict)
    outside_fix: dict[str, Any] | None = None
    version: int = SNAPSHOT_VERSION


def end_of(day: str) -> datetime:
    """The last second of a YYYY-MM-DD day, UTC."""
    from datetime import timezone

    return datetime.fromisoformat(day).replace(tzinfo=timezone.utc) + timedelta(days=1, seconds=-1)


def _iso(when: datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def commit_at(gh: GitHub, full_name: str, branch: str, as_of: datetime | None) -> str:
    if as_of is None:
        return str(gh.get_json(f"/repos/{full_name}/commits/{branch}")["sha"])
    commits = gh.get_json(f"/repos/{full_name}/commits", params={"sha": branch, "until": _iso(as_of), "per_page": 1})
    if not commits:
        raise GitHubError(404, f"{full_name} has no commits by {as_of.date()}")
    return str(commits[0]["sha"])


def guide_paths(tree: list[dict[str, Any]]) -> list[str]:
    """Markdown files that may hold the API's guides: the README first, then files about the API,
    then the docs folders, then the rest; not changelogs, licenses, templates or internal notes."""
    found = []
    for entry in tree:
        path = str(entry.get("path") or "")
        if entry.get("type") != "blob" or not _GUIDE.search(path) or not is_owned_path(path) or path.startswith("."):
            continue
        if _NOT_GUIDE.search(path) or _INTERNAL.search(path) or int(entry.get("size") or 0) > MAX_GUIDE_BYTES:
            continue
        found.append(path)

    def rank(path: str) -> tuple[int, int, str]:
        root_readme = "/" not in path and path.lower().startswith("readme")
        in_docs = bool(re.match(r"(?i)(docs?|documentation|website)/", path))
        return (0 if root_readme else 1 if _API_WORDS.search(path) else 2 if in_docs else 3, path.count("/"), path)

    return sorted(found, key=rank)[:MAX_GUIDES]


def _is_docs_change(paths: list[str]) -> bool:
    return bool(paths) and all(_DOCS_PATH.search(p) for p in paths) and not all(_CHANGELOG.search(p) for p in paths)


def outside_docs_fix(gh: GitHub, full_name: str, team: set[str], until: datetime) -> dict[str, Any] | None:
    """The newest docs-only pull request that an outside contributor got merged in the year before
    ``until``, or None: one search. A sign that the maintainers take outside docs work (step 5)."""
    start = (until - timedelta(days=365)).date().isoformat()
    query = f"repo:{full_name} is:pr is:merged merged:{start}..{until.date().isoformat()} docs OR documentation OR readme OR swagger OR openapi"
    nodes = (gh.graphql(_MERGED_PRS, {"q": query}).get("search") or {}).get("nodes") or []
    best = None
    for pr in nodes:
        if not pr or pr.get("number") is None:
            continue
        author = pr.get("author") or {}
        login = str(author.get("login") or "").lower()
        if not login or author.get("__typename") == "Bot" or is_bot_login(login) or login in team:
            continue
        if pr.get("authorAssociation") not in OUTSIDERS:
            continue
        if not _is_docs_change([str(f.get("path") or "") for f in (pr.get("files") or {}).get("nodes") or [] if f]):
            continue
        if best is None or str(pr.get("mergedAt") or "") > str(best.get("merged") or ""):
            best = {"number": int(pr["number"]), "title": user_evidence._cut(pr.get("title"), 120), "merged": str(pr.get("mergedAt") or "")[:10]}
    return best


def gather(gh: GitHub, rest: Any, full_name: str, *, as_of: str | None, max_threads: int, files: FileCache, now: datetime) -> Pick:
    """Everything the agent reads for one pick. ``rest`` is DocScout's REST API type, which finds
    the spec files and measures the gap as a run does. Raises GitHubError."""
    when = end_of(as_of) if as_of else None
    repo = gh.get_repo(full_name)
    branch = str(repo.get("default_branch") or "main")
    commit = commit_at(gh, full_name, branch, when)
    tree, _truncated = gh.get_tree(full_name, commit)
    pick = Pick(full_name=full_name, as_of=as_of, branch=branch, commit=commit, gathered=_iso(now))

    try:
        readme_path = next((e["path"] for e in tree if e.get("type") == "blob" and "/" not in e.get("path", "") and e["path"].lower().startswith("readme")), None)
        readme = files.get(gh, full_name, commit, readme_path, MAX_GUIDE_BYTES) if readme_path else None
        ctx = DocsContext(gh=gh, full_name=full_name, repo=repo, tree=tree, readme=readme.decode("utf-8", "replace") if readme else None,
                          head_sha=commit, type_confidence=1.0)  # fmt: skip
        gap = rest.analyze(ctx)
        if gap is not None:
            pick.gap = {"kind": gap.kind, "score": round(gap.score), "summary": gap.summary, "location": gap.location, "generated": gap.generated,
                        "findings": [f.text for f in gap.findings][:8], "check_manually": list(gap.check_manually)[:3]}  # fmt: skip
    except GitHubError as exc:
        log.info("couldn't measure %s's docs: %s", full_name, exc)

    own, clients = rest.spec_files(tree)
    measured = (pick.gap or {}).get("location") if (pick.gap or {}).get("kind") == "spec" else None
    for spec_file in (own + clients)[:MAX_SPECS]:
        content = files.get(gh, full_name, commit, spec_file.path, MAX_SPEC_BYTES)
        index = index_spec(content) if content else None
        if index is not None:
            pick.specs.append({"path": spec_file.path, "title": index.title, "version": index.version, "operations": index.operations,
                               "measured": spec_file.path == measured})  # fmt: skip
    pick.guides = guide_paths(tree)

    team = maintainers(gh.list_closed_pulls(full_name))
    evidence = user_evidence.collect(gh, full_name, team, bool(repo.get("has_discussions")), None, now, max_threads, as_of=when)
    pick.threads, pick.found, pick.searches = evidence["threads"], int(evidence["found"]), dict(evidence["searches"])
    pick.outside_fix = outside_docs_fix(gh, full_name, team, when or now)
    return pick


def snapshot_path(root: Path, full_name: str, as_of: str) -> Path:
    return root / "snapshots" / f"{_slug(full_name)}@{as_of}.json"


def load_or_gather(gh: GitHub, rest: Any, full_name: str, *, as_of: str | None, max_threads: int, files: FileCache, now: datetime,
                   data_root: Path, fresh: bool = False) -> tuple[Pick, bool]:  # fmt: skip
    """(the pick's inputs, whether they came from a snapshot saved under ``data_root``). Only
    ``as_of`` runs are saved."""
    if as_of:
        path = snapshot_path(data_root, full_name, as_of)
        if path.is_file() and not fresh:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("version") == SNAPSHOT_VERSION and int(data.get("max_threads", max_threads)) >= max_threads:
                data.pop("max_threads", None)
                pick = Pick(**data)
                pick.threads = pick.threads[:max_threads]
                return pick, True
    pick = gather(gh, rest, full_name, as_of=as_of, max_threads=max_threads, files=files, now=now)
    if as_of:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({**asdict(pick), "max_threads": max_threads}, indent=1, ensure_ascii=False), encoding="utf-8")
    return pick, False


# ---------------------------------------------------------------------- the files the tools search


@dataclass
class Passage:
    path: str
    line: int
    text: str
    words: frozenset[str]


def passages(path: str, text: str) -> list[Passage]:
    """A guide in pieces of at most about ``PASSAGE_CHARS``, each starting with the heading it's
    under: blocks between blank lines, joined while short. A piece is searched only on the words it
    shows, so a match is always one the model can read."""
    out: list[Passage] = []
    heading, block, start = "", [], 1

    def flush() -> None:
        body = " ".join(" ".join(block).split())
        if body:
            label = f"{heading} | " if heading and not body.startswith(heading) else ""
            out.append(Passage(path, start, label + body, frozenset(tokens(f"{heading} {body}"))))

    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            flush()
            heading, block = stripped.lstrip("#").strip()[:80], []
            continue
        if not stripped:
            if sum(len(b) + 1 for b in block) >= PASSAGE_CHARS // 2:
                flush()
                block = []
            continue
        for piece in _pieces(stripped, PASSAGE_CHARS):
            if block and sum(len(b) + 1 for b in block) + len(piece) > PASSAGE_CHARS:
                flush()
                block = []
            if not block:
                start = number
            block.append(piece)
    flush()
    return out


def _pieces(line: str, size: int) -> list[str]:
    """A long line cut between words into pieces of at most ``size`` characters (a word longer than
    that is cut too)."""
    pieces, current = [], ""
    for word in line.split():
        while len(word) > size:
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:size])
            word = word[size:]
        if current and len(current) + 1 + len(word) > size:
            pieces.append(current)
            current = ""
        current = f"{current} {word}" if current else word
    return [*pieces, current] if current else pieces


class PickFiles:
    """A pick's spec and guide files at its commit, read when a tool or a check first needs them."""

    def __init__(self, gh: GitHub, pick: Pick, files: FileCache) -> None:
        self.gh, self.pick, self.files = gh, pick, files
        self._specs: dict[tuple[str, str], SpecIndex | None] = {}
        self._guides: dict[str, str] | None = None
        self._passages: list[Passage] | None = None

    # --- specs

    def spec(self, path: str, sha: str | None = None) -> SpecIndex | None:
        key = (path, sha or self.pick.commit)
        if key not in self._specs:
            content = self.files.get(self.gh, self.pick.full_name, key[1], path, MAX_SPEC_BYTES)
            self._specs[key] = index_spec(content) if content else None
        return self._specs[key]

    def spec_before(self, path: str, when: str) -> tuple[str | None, SpecIndex | None]:
        """(the commit, the spec) as someone saw it at ``when``: the last change before then."""
        sha = self.files.before(self.gh, self.pick.full_name, path, when)
        return sha, (self.spec(path, sha) if sha else None)

    def spec_paths(self) -> list[str]:
        return [s["path"] for s in self.pick.specs]

    def api_docs(self, spec_file: str = "") -> str | None:
        """The file of API docs a thread is about: the spec Gemma named, else the docs DocScout
        measured (the gap's location: a spec or a Markdown page), else the first spec."""
        if spec_file and spec_file in self.spec_paths():
            return spec_file
        location = str((self.pick.gap or {}).get("location") or "")
        if location and "://" not in location:
            return location
        return next(iter(self.spec_paths()), None)

    def existed_before(self, path: str, when: str) -> bool:
        """Whether ``path`` existed when ``when`` (an ISO time) came: some commit had changed it.
        A file renamed since counts as new, which only makes a thread history, never evidence."""
        return self.files.before(self.gh, self.pick.full_name, path, when) is not None

    def list_specs(self) -> list[dict[str, Any]]:
        return [{"file": s["path"], "title": s["title"], "version": s["version"], "operations": s["operations"],
                 "measured_by_docscout": bool(s.get("measured"))} for s in self.pick.specs]  # fmt: skip

    def search_spec(self, words: str, file: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
        paths = [file] if file else self.spec_paths()
        results = []
        for path in paths:
            index = self.spec(path) if path in self.spec_paths() else None
            if index is not None:
                results += [(rank, path, e) for rank, e in enumerate(index.search(words, limit))]
        results.sort(key=lambda r: (r[0], r[1]))  # interleave files, the best of each first
        return [{"file": path, **shown(e)} for _rank, path, e in results[:limit]]

    def entry(self, file: str, name: str) -> tuple[str | None, Any]:
        """(the spec file, the entry) named ``name``: in ``file`` if given, else in any spec."""
        for path in [file] if file in self.spec_paths() else self.spec_paths():
            index = self.spec(path)
            found = index.find(name) if index else None
            if found is not None:
                return path, found
        return None, None

    def in_spec_descriptions(self, quote: str, matches: Any) -> bool:
        for path in self.spec_paths():
            index = self.spec(path)
            if index and any(matches(quote, [e.description, " ".join(e.values)]) for e in index.entries if e.description or e.values):
                return True
        return False

    # --- guides

    def guides(self) -> dict[str, str]:
        if self._guides is None:
            self._guides = {}
            for path in self.pick.guides:
                try:
                    content = self.files.get(self.gh, self.pick.full_name, self.pick.commit, path, MAX_GUIDE_BYTES)
                except NotFound:
                    content = None
                if content:
                    self._guides[path] = content.decode("utf-8", "replace")
        return self._guides

    def search_guides(self, words: str, limit: int = GUIDE_RESULTS) -> list[dict[str, Any]]:
        return self.find_in_guides(words, limit)[0]

    def find_in_guides(self, words: str, limit: int = GUIDE_RESULTS) -> tuple[list[dict[str, Any]], int]:
        """The ``limit`` passages that match the most of the words (then by folder depth, file and
        line), and how many passages match any of them."""
        if self._passages is None:
            self._passages = [p for path, text in self.guides().items() for p in passages(path, text)]
        wanted = [w for w in dict.fromkeys(tokens(words)) if len(w) > 1]
        if not wanted:
            return [], 0
        scored = [(-sum(1 for w in wanted if w in p.words), p.path.count("/"), p.path, p.line, p) for p in self._passages]
        matching = sorted((s for s in scored if s[0] < 0), key=lambda s: s[:4])
        return [{"file": p.path, "line": p.line, "text": p.text} for *_rest, p in matching[:limit]], len(matching)

    def readable(self) -> bool:
        """Whether DocScout can read any of the API's docs: a spec, or a guide besides the README."""
        return bool(self.pick.specs) or any("/" in path or not path.lower().startswith("readme") for path in self.pick.guides)
