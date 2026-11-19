"""Before you contribute: is it already claimed, and are there extra steps?

These never hide a repo or change its score; they warn about things that otherwise
surprise contributors after the work is done. Each requirement quotes the sentence it
matched, so you can judge it yourself; requirements are plain-text matching, so they work
for any language. Whether someone is already on the gap is Gemma's call
(:mod:`docscout.llm.claims`): this module only gathers the open PRs and comments it reads.

Free checks (from data already fetched) run during analysis; the ones that cost API
calls (open PRs, issue comments, CONTRIBUTING and the PR template) run only for items
that make it into the report.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from docscout.analyze.tree import has_path
from docscout.find.github import GitHub, GitHubError

_SENTENCE = re.compile(r"[^.!?\n]*(?:[.!?]|\n|$)")
REQUIREMENTS = {
    "CLA required": re.compile(r"contributor licen[cs]e agreement|\bCLA\b|cla[- ]assistant", re.IGNORECASE),
    "Commits need sign-off (DCO)": re.compile(r"signed-off-by|\bDCO\b|developer certificate of origin", re.IGNORECASE),
}
# A requirement stated as absent doesn't count (M8, from the contribution skill's trial, 16-19 Nov):
# vibemon's "This project does not currently require a Contributor License Agreement or Developer
# Certificate of Origin sign-off" and cocoon's "There is no contributor license agreement to sign"
# were shown as requirements. A negation earlier in the sentence counts, unless what follows it is
# about signing ("if you have not signed the CLA", "can't accept PRs without a signed CLA") or a
# condition ("we do not merge PRs unless you sign the CLA").
_NEGATION = re.compile(r"\b(?:no|not|never|neither|nor|without)\b|n't\b", re.IGNORECASE)
_STILL_REQUIRED = re.compile(r"\b(?:signed|unless|until|must|please|otherwise)\b", re.IGNORECASE)
# Whole words only: "free-llm-api-hub" is a repo name, not a mention of LLMs (17 Oct). Terms that
# describe using AI for the work count with any policy word; tool and model names need more (below).
_AI_USE_TERMS = re.compile(r"(?<![\w/-])(AI[- ]generated|generated (?:by|with|using) AI|AI[- ]assisted|AI[- ]written|written (?:by|with|using) AI)(?![\w/-])", re.IGNORECASE)
_AI_TOOLS = re.compile(r"(?<![\w/-])(AI tools?|AI assistants?|LLMs?|large language models?|ChatGPT|Copilot|Claude|Gemini)(?![\w/-])", re.IGNORECASE)
# Links are dropped before looking for an AI policy: a contributors badge for that repo was quoted
# as one (17 Oct). CLA checks keep them, since a cla-assistant badge is a real sign of a CLA.
_LINK = re.compile(r"\]\([^)\s]*\)|<?https?://[^\s)>\]]+>?")
_AI_POLICY_WORDS = re.compile(r"\b(contribut\w*|pull requests?|PRs?|accept\w*|prohibit\w*|disclos\w*|ban\w*|not allowed|reject\w*)\b", re.IGNORECASE)
# A tool's name is a policy only next to policy words, or to the work and a verb for using it, and
# only in CONTRIBUTING or the PR template (M8): READMEs name tools as features. Matched before:
# chatvector's README ("contributors interested in … LLM orchestration"), cocoon's README ("Claude
# subscription token … rejected keys block the step") and sortie's CONTRIBUTING ("You do not need
# access to Jira, GitHub, or Claude to contribute").
_AI_POLICY_STRONG = re.compile(r"\b(polic(?:y|ies)|disclos\w*|prohibit\w*|forbid\w*|ban(?:s|ned)?|not allowed|not permitted|not accepted)\b", re.IGNORECASE)
_AI_WORK = re.compile(r"\b(contribut\w*|pull requests?|PRs?|patch(?:es)?|commits?|submissions?|submit\w*)\b", re.IGNORECASE)
_AI_USE = re.compile(r"\b(use[sd]?|using|generat\w*|assist\w*|writ\w*|wrote|produc\w*|creat\w*|author\w*)\b", re.IGNORECASE)
_SETUP_HEADINGS = re.compile(r"^#{1,6}[ \t]+.*\b(development|developing|running locally|run locally|getting started|install\w*|build\w* from source|setup)\b", re.IGNORECASE | re.MULTILINE)
CONTRIBUTING = re.compile(r"^(\.github/|docs/)?contributing(\.\w+)?$", re.IGNORECASE)
PR_TEMPLATE = re.compile(r"^(\.github/|docs/)?(pull_request_template\.md|PULL_REQUEST_TEMPLATE\.md)$", re.IGNORECASE)


@dataclass
class Checks:
    claimed: list[str] = field(default_factory=list)  # signs someone is already on it
    requirements: list[str] = field(default_factory=list)  # 'CLA required ("…" in CONTRIBUTING.md)'
    local_setup: str = "unclear"  # easy (…) | documented | unclear
    claim_checked: bool = False
    stale_offers: list[str] = field(default_factory=list)  # offers older than 30 days, with no PR (M6)
    claimed_out: bool = False  # open PRs and live offers leave less work than the size cutoff (M6)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _quote(text: str, match: re.Match[str], limit: int = 140) -> str:
    for sentence in _SENTENCE.finditer(text):
        if sentence.start() <= match.start() < sentence.end():
            words = " ".join(sentence.group(0).split())
            return words if len(words) <= limit else words[: limit - 1] + "…"
    return match.group(0)


def _sentence_start(text: str, match: re.Match[str]) -> int:
    for sentence in _SENTENCE.finditer(text):
        if sentence.start() <= match.start() < sentence.end():
            return sentence.start()
    return match.start()


def negated(text: str, match: re.Match[str]) -> bool:
    """True if the sentence says the matched requirement doesn't apply ("there is no CLA")."""
    before = text[_sentence_start(text, match) : match.start()]
    return any(not _STILL_REQUIRED.search(before[neg.end() :]) for neg in _NEGATION.finditer(before))


def _ai_policy(sentence: str, source: str) -> bool:
    if _AI_USE_TERMS.search(sentence):
        return bool(_AI_POLICY_WORDS.search(sentence))
    if source == "README" or not _AI_TOOLS.search(sentence):
        return False
    return bool(_AI_POLICY_STRONG.search(sentence) or (_AI_WORK.search(sentence) and _AI_USE.search(sentence)))


def find_requirements(text: str, source: str) -> list[str]:
    found = []
    for label, pattern in REQUIREMENTS.items():
        match = next((m for m in pattern.finditer(text) if not negated(text, m)), None)
        if match:
            found.append(f'{label} ("{_quote(text, match)}" in {source})')
    prose = _LINK.sub(" ", text)
    for match in sorted([*_AI_USE_TERMS.finditer(prose), *_AI_TOOLS.finditer(prose)], key=lambda m: m.start()):
        if _ai_policy(_quote(prose, match, limit=400), source):
            found.append(f'AI-contribution policy ("{_quote(prose, match)}" in {source})')
            break
    return found


def local_setup(tree: list[dict[str, Any]], readme: str | None) -> str:
    if has_path(tree, r"^(docker-compose[\w.-]*\.ya?ml|compose\.ya?ml)$"):
        return "easy (docker-compose)"
    if has_path(tree, r"^\.devcontainer/"):
        return "easy (devcontainer)"
    if has_path(tree, r"^dockerfile$"):
        return "easy (Dockerfile)"
    if readme and _SETUP_HEADINGS.search(readme):
        return "documented"
    return "unclear"


def free_checks(tree: list[dict[str, Any]], readme: str | None) -> tuple[Checks, dict[str, str]]:
    """Checks from data already fetched, plus the paths the paid checks will read."""
    checks = Checks(local_setup=local_setup(tree, readme), requirements=find_requirements(readme or "", "README"))
    if has_path(tree, r"^\.clabot$"):
        checks.requirements.append("CLA required (.clabot file)")
    paths = {}
    for entry in tree:
        path = entry.get("path", "")
        if entry.get("type") == "blob" and CONTRIBUTING.match(path) and "contributing" not in paths:
            paths["contributing"] = path
        elif entry.get("type") == "blob" and PR_TEMPLATE.match(path) and "pr_template" not in paths:
            paths["pr_template"] = path
    return checks, paths


def claim_signals(gh: GitHub, full_name: str, issues: list[dict[str, Any]]) -> tuple[list[dict], list[dict]]:
    """What Gemma reads to decide whether someone is already on the gap: the open pull requests,
    and the comments on the first 2 help-request issues (each with its ``issue``). About 1-3 API
    calls; raises GitHubError."""
    pulls = gh.list_open_pulls(full_name)
    comments = []
    for issue in issues[:2]:
        comments += [{**c, "issue": issue} for c in gh.list_issue_comments(full_name, int(issue["number"]))]
    return pulls, comments


def requirement_checks(gh: GitHub, full_name: str, checks: Checks, paths: dict[str, str], head_sha: str | None) -> Checks:
    """Requirements in CONTRIBUTING and the PR template (a CLA, sign-off, an AI policy)."""
    seen = {r.split(" (")[0] for r in checks.requirements}
    for key in ("contributing", "pr_template"):
        path = paths.get(key)
        if not path:
            continue
        try:
            content = gh.get_file(full_name, path, ref=head_sha, max_bytes=256 * 1024)
        except GitHubError:
            continue
        for requirement in find_requirements((content or b"").decode("utf-8", "replace"), path):
            if requirement.split(" (")[0] not in seen:
                checks.requirements.append(requirement)
                seen.add(requirement.split(" (")[0])
    return checks
