"""Code's half of the evidence step (M8 step 8d, docs/PLAN.md section 23, points 4 and 5): check
Gemma's answer about a thread, then decide the pick's verdict. Gemma never decides it.

For a thread, code:
- finds every quote where it must be: the asker's in the asker's text, a reply's in the replies, an
  invitation to send a pull request in the team's replies, the docs' quote in the spec or a guide.
  A quote that isn't there is dropped, and counted;
- checks that the reference lacked the fact when the thread was opened and still does: the spec
  entry Gemma named, measured now and at the last commit before the thread, for the kind of fact
  (a description, an example, or possible values);
- counts the thread only when it's confirmed (point 4, decided 14 Dec after the trial's run before
  changes): by code, when the entry Gemma named still lacks that kind of fact and its spec existed
  when the thread was opened; or by the project, when someone from its team invited the pull
  request or said the docs don't cover it, about API docs that already existed when the thread was
  opened. Gemma's word alone, that the docs don't state the fact, makes a thread "some" at most. An
  entry in a spec that came after the thread is checked as code can't check it (16 Dec: TeamPass
  #4556 and Ampache #4157 counted on it in the trial's run after);
- gives the thread an outcome: **counts**, **met** (the docs state it now, or the API docs the
  project agreed were lacking came after the thread: history), **some** (it may count, but neither
  code nor the project confirms it), **no**, or **error** (no answer).

A pick is **strong** with a counting thread and a second sign from someone other than the asker: a
second counting issue from someone else, a maintainer inviting the pull request, a docs or question
label someone else added, or a reply pointing to the docs, the source or the Swagger page. Two signs
are kept with the verdict but don't make it strong (16 Dec): the asker looking in the docs or asking
for the fact there, which the asker alone gives (godoxy #213, "a single question" in the trial), and
an outside contributor's docs fix merged in the year before, which most picks have since they're
chosen for merging outside pull requests. A pick is **some** with a counting thread alone or one
that couldn't be checked, **history** when the demand was met, and **none** otherwise.
"""

from __future__ import annotations

from typing import Any

from docscout.analyze.evidence_inputs import PickFiles
from docscout.analyze.user_evidence import ASKING_LABEL

THREAD_SIGNS = ("invited_pr", "pointed_to_docs", "asked_in_docs", "docs_label")
STRONG_SIGNS = ("second_issue", "invited_pr", "pointed_to_docs", "docs_label")  # from someone other than the asker
VERDICTS = ("strong", "some", "history", "none", "not_checked")
# The trial's verdicts (tests/fixtures/m8/evidence.json) in the plan's words: "met" is history.
# OpnForm is expected "some" since 14 Dec: its only second sign, pull request #1314, is gone.
TRIAL_NAMES = {"strong": "strong", "met": "history", "some": "some", "none": "none"}

_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "`": "", "*": "", " ": " "})
_ELLIPSES = ("...", "…")


def norm(text: str) -> str:
    """Text as quotes are compared: curly quotes, Markdown marks, case and spacing aside."""
    return " ".join(str(text or "").translate(_QUOTES).lower().split()).strip(" '\".,;:!?()[]_-")


def found_in(quote: str, texts: list[str]) -> bool:
    """True if the quote is in one of the texts. A quote cut with "..." must have each piece, in
    order, in the same text, and the pieces must be at least 3 words long together."""
    pieces = [norm(p) for p in _split(quote)]
    pieces = [p for p in pieces if p]
    if not pieces or sum(len(p.split()) for p in pieces) < 3:
        return False
    for text in texts:
        haystack, at = norm(text), 0
        for piece in pieces:
            at = haystack.find(piece, at)
            if at < 0:
                break
            at += len(piece)
        else:
            return True
    return False


def _split(quote: str) -> list[str]:
    parts = [quote]
    for mark in _ELLIPSES:
        parts = [piece for part in parts for piece in part.split(mark)]
    return parts


def thread_parts(thread: dict[str, Any]) -> list[tuple[str, str]]:
    """(who, text) for each part of a thread: the asker's title and text, then each reply."""
    parts = [("asker", str(thread.get("title") or "")), ("asker", str(thread.get("text") or ""))]
    return parts + [(str(m.get("who") or "other"), str(m.get("text") or "")) for m in thread.get("messages") or []]


def check(answer: Any, thread: dict[str, Any], files: PickFiles, error: str = "") -> dict[str, Any]:
    """The thread's outcome, from Gemma's answer and code's checks (see the module's docstring).
    ``error`` is why there's no answer: the provider's failure, or "no answer" from Gemma."""
    base = {"kind": thread.get("kind"), "number": thread.get("number"), "url": thread.get("url"), "title": thread.get("title"),
            "asker": thread.get("asker"), "signs": [], "quotes": {}, "rejected": []}  # fmt: skip
    if answer is None:
        failed = error.split(":", 1)[0].strip()[:120] if error and error != "no answer" else ""
        return {**base, "outcome": "error", "why": f"no answer: {failed}" if failed else "Gemma gave no answer"}
    parts = thread_parts(thread)
    texts = {
        "asker": [t for who, t in parts if who == "asker"],
        "replies": [t for who, t in parts if who != "asker"],
        "team": [t for who, t in parts if who == "team"],
        "all": [t for _who, t in parts],
    }
    quotes, rejected = base["quotes"], base["rejected"]

    def keep(name: str, where: str) -> str:
        value = getattr(answer, name)
        if not value:
            return ""
        if found_in(value, texts[where]):
            quotes[name] = value
            return value
        rejected.append(name)
        return ""

    keep("design_quote", "replies")
    keep("cost_quote", "all")
    asked = keep("asked_in_docs_quote", "asker")
    signs = base["signs"]
    if keep("invited_pr_quote", "team"):
        signs.append("invited_pr")
    if keep("pointed_to_docs_quote", "replies"):
        signs.append("pointed_to_docs")
    if asked:
        signs.append("asked_in_docs")
    if any(ASKING_LABEL.search(label) for label in thread.get("labels_added") or []):
        signs.append("docs_label")
    missing = keep("docs_missing_quote", "all")

    path, entry = files.entry(answer.spec_file, answer.spec_entry) if answer.spec_entry else (None, None)
    if answer.spec_entry and entry is None:
        rejected.append("spec_entry")
    docs_where = None
    if answer.docs_state_it == "yes" and answer.docs_quote:
        if entry is not None and found_in(answer.docs_quote, [entry.description, " ".join(entry.values)]):
            docs_where = "spec"
        elif files.in_spec_descriptions(answer.docs_quote, found_in):
            docs_where = "spec"
        elif found_in(answer.docs_quote, list(files.guides().values())):
            docs_where = "guide"
        else:
            rejected.append("docs_quote")
    if docs_where:
        quotes["docs_quote"] = answer.docs_quote

    result = {**base, "needed": answer.needed, "fact": answer.fact, "gemma": {"kind": answer.kind, "docs_state_it": answer.docs_state_it,
              "worked_as_designed": answer.worked_as_designed}}  # fmt: skip
    if entry is not None:
        result["entry"] = {"file": path, "name": entry.name, "documented_now": entry.documents(answer.fact)}
    if answer.kind != "docs_question":
        return {**result, "outcome": "no", "why": f"not a docs question: {answer.kind.replace('_', ' ')}"}
    if answer.worked_as_designed == "no":
        return {**result, "outcome": "no", "why": "something was broken: it didn't work as designed"}
    # A guide that states it meets the demand, unless the asker wanted it in the spec (decision 1).
    if docs_where == "spec" or (docs_where == "guide" and not asked):
        return {**result, "outcome": "met", "why": f"the {'spec' if docs_where == 'spec' else 'guides'} state it now"}

    # Point 4: the thread counts when code confirms the reference lacked the fact then and still
    # does, or the project confirms the docs lack it; otherwise it's "some" at most.
    agrees = _project_agrees(signs, missing, texts["team"])
    created = str(thread.get("created") or "")
    if entry is not None:
        what = _what(answer.fact)
        sha, before = files.spec_before(path, created)
        then = before.find(entry.name) if before else None
        result["entry"]["then"] = {"commit": sha, "state": "no spec" if before is None else "absent" if then is None else
                                   "documented" if then.documents(answer.fact) else "undocumented"}  # fmt: skip
        if not entry.documents(answer.fact):  # the entry lacks that kind of fact now
            if before is None:  # but its spec came after the thread, so what was lacking then can't be checked
                return _by_project(result, agrees, path, False, f"{entry.name} lacks a {what}, but {path} came after the thread")
            if then is not None and then.documents(answer.fact):
                return {**result, "outcome": "no", "why": f"the spec had a {what} for {entry.name} when the thread was opened"}
            return {**result, "outcome": "counts", "why": f"{entry.name} lacked a {what} then and still does"}
        if answer.docs_state_it != "no":
            return {**result, "outcome": "some", "why": f"{entry.name} has a {what}, and whether it states the fact couldn't be checked"}
        return _by_project(result, agrees, path, sha is not None, f"{entry.name} has a {what}, which Gemma says leaves the fact out")
    if files.readable():
        if answer.docs_state_it != "no":
            return {**result, "outcome": "some", "why": "whether the docs state it couldn't be checked"}
        docs = files.api_docs(answer.spec_file)
        existed = files.existed_before(docs, created) if agrees and docs else None
        return _by_project(result, agrees, docs, existed, "Gemma found no answer in the docs DocScout can read")
    if agrees:  # docs DocScout can't read, so when they were added can't be checked either
        return {**result, "outcome": "counts", "why": f"DocScout can't read the docs, and {agrees}"}
    if missing:
        return {**result, "outcome": "some", "why": "the thread says the docs don't cover it, but no one from the project does, and DocScout can't read them"}
    return {**result, "outcome": "some", "why": "DocScout can't read the docs, and the thread doesn't say they lack it"}


def _project_agrees(signs: list[str], missing: str, team: list[str]) -> str:
    """How someone from the project's team confirmed the docs lack the fact, or "" if no one did."""
    if "invited_pr" in signs:
        return "someone from the project invited the pull request"
    if missing and found_in(missing, team):
        return "someone from the project said the docs don't cover it"
    return ""


def _by_project(result: dict[str, Any], agrees: str, docs: str | None, existed: bool | None, unchecked: str) -> dict[str, Any]:
    """A thread code can't check counts only when the project agrees the docs lack the fact, about
    API docs that already existed when the thread was opened; after them, it's history."""
    if not agrees:
        return {**result, "outcome": "some", "why": f"{unchecked}, and no one from the project says the docs lack it"}
    if existed is None:
        return {**result, "outcome": "some", "why": f"{unchecked}, and {agrees}, but when the API docs were added couldn't be checked"}
    if not existed:
        return {**result, "outcome": "met", "why": f"{docs} was added after the thread was opened"}
    return {**result, "outcome": "counts", "why": f"{unchecked}, and {agrees}"}


def _what(fact: str) -> str:
    return {"example": "example", "values": "list of values or a description"}.get(fact, "description")


def decide(results: list[dict[str, Any]], outside_fix: dict[str, Any] | None) -> dict[str, Any]:
    """The pick's verdict from its threads' outcomes (point 5)."""
    counting = [r for r in results if r.get("outcome") == "counts"]
    signs = sorted({s for r in counting for s in r.get("signs") or []})
    if len({r.get("asker") or r.get("number") for r in counting}) >= 2:
        signs.append("second_issue")
    if counting and outside_fix:
        signs.append("outside_docs_fix")
    if counting and any(s in STRONG_SIGNS for s in signs):
        verdict = "strong"
    elif counting or any(r.get("outcome") == "some" for r in results):
        verdict = "some"
    elif any(r.get("outcome") == "met" for r in results):
        verdict = "history"
    elif results and all(r.get("outcome") == "error" for r in results):
        verdict = "not_checked"
    else:
        verdict = "none"
    return {"verdict": verdict, "signs": signs, "counting": [r.get("number") for r in counting]}
