"""``docscout evidence``: check whether users' issues show that a project's API docs cost them
something (M8 step 8d, docs/PLAN.md section 23), on demand, for one pick or several, or for the
trial's 23 projects, whose verdicts were settled by hand (``--trial``).

For each pick, code gathers its threads and files (:mod:`docscout.analyze.evidence_inputs`), Gemma
reads the threads best first with its tools (:mod:`docscout.llm.evidence_agent`), and code checks
each answer and decides (:mod:`docscout.analyze.evidence_verdict`). It stops once the evidence is
strong. With Sentry on (:mod:`docscout.tracing`), each pick is one trace. Each run's results are
saved, so a run after a change can be compared with the one before.

Picks are checked 3 at a time by default (``[evidence] parallel``, 17 Dec; 2 before): nearly all of a
run's time is spent waiting for the model, one call at a time, and picks don't depend on each other.
Together they share the provider's limit of tokens a minute (:mod:`docscout.llm.pacing`).
"""

from __future__ import annotations

import json
import logging
import queue
import re
import statistics
import sys
import threading
import time
import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from docscout.analyze import evidence_verdict as verdicts
from docscout.analyze.evidence_inputs import FileCache, PickFiles, load_or_gather
from docscout.find.github import GitHub, GitHubError
from docscout.llm import evidence_agent
from docscout.llm.base import LLMUnavailable
from docscout.tracing import Tracer

log = logging.getLogger(__name__)

TRIAL_FIXTURE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "m8" / "evidence.json"
TRIAL_AS_OF = "2026-11-19"  # the trial's last day: its verdicts are about the projects as they were then


@dataclass
class Settings:
    as_of: str | None  # YYYY-MM-DD, or None for today
    max_threads: int
    max_rounds: int
    run_id: str
    label: str = ""
    fresh: bool = False  # gather again even if a snapshot was saved


def new_run_id(now: datetime) -> str:
    return f"{now.strftime('%Y%m%d-%H%M')}-{uuid.uuid4().hex[:4]}"


def conversation_id(run_id: str, full_name: str, thread: dict[str, Any]) -> str:
    """Short and opaque, as Sentry asks: letters, digits, dashes and underscores."""
    raw = f"ev-{run_id}-{full_name}-{str(thread.get('kind') or 'x')[0]}{thread.get('number')}"
    return re.sub(r"[^A-Za-z0-9_-]+", "-", raw).lower()[:120]


def _summary(run: evidence_agent.ThreadRun) -> dict[str, Any]:
    return {"answer": run.answer.model_dump() if run.answer else None, "error": run.error, "seconds": run.seconds,
            "broken_answers": run.broken_answers, "text_answers": run.text_answers,
            "calls": [asdict(c) for c in run.calls], "tools": [asdict(t) for t in run.tools]}  # fmt: skip


def check_pick(gh: GitHub, rest: Any, client: Any, tracer: Tracer, full_name: str, *, settings: Settings, files: FileCache, data_root: Path,
               provider: str, now: datetime, expected: str | None = None, say: Callable[[str], None] = print,
               reconnect: evidence_agent.Reconnect | None = None) -> dict[str, Any]:  # fmt: skip
    """One pick's evidence, as saved with the run. Raises LLMUnavailable, which ends the command;
    any other failure is recorded (and sent to Sentry), and the run goes on to the next pick.
    ``reconnect`` waits out a dropped connection, once the model has answered in the run."""
    started = time.monotonic()
    out: dict[str, Any] = {"repo": full_name, "expected": expected, "as_of": settings.as_of, "verdict": "not_checked", "signs": [], "threads": []}
    with tracer.trace(f"evidence {full_name}", "docscout.evidence", {
        "docscout.repo": full_name, "docscout.as_of": settings.as_of or "today", "docscout.run_id": settings.run_id,
        "docscout.label": settings.label, "docscout.expected": expected,
    }) as root:  # fmt: skip
        try:
            _check(gh, rest, client, tracer, full_name, out, settings=settings, files=files, data_root=data_root, provider=provider, now=now, say=say,
                   reconnect=reconnect)  # fmt: skip
        except LLMUnavailable as exc:
            tracer.failed(root, type(exc).__name__, str(exc))
            raise
        except GitHubError as exc:  # GitHub failed while gathering or checking: the pick can't be read now
            out["error"] = str(exc)[:300]
            tracer.failed(root, type(exc).__name__, str(exc))
        except Exception as exc:  # a bug, or an answer nothing expected: kept, and the run goes on
            out["error"] = repr(exc)[:300]
            log.warning("checking %s failed", full_name, exc_info=True)
            tracer.failed(root, type(exc).__name__, str(exc))
            tracer.capture(exc)
        if out.get("error") and out["verdict"] not in ("strong", "some"):
            out["verdict"] = "not_checked"  # threads went unread, and one of them might count
        out["threads_read"] = len(out["threads"])
        out["seconds"] = round(time.monotonic() - started, 1)
        totals = pick_totals(out)
        tracer.set(root, {
            "docscout.verdict": out["verdict"], "docscout.signs": ",".join(out["signs"]), "docscout.threads_read": out["threads_read"],
            "docscout.match": None if expected is None else out["verdict"] == expected,
            "docscout.model_calls": totals["model_calls"], "docscout.tool_calls": totals["tool_calls"], "docscout.tool_errors": totals["tool_errors"],
            "docscout.input_tokens": totals["input_tokens"], "docscout.output_tokens": totals["output_tokens"],
            "docscout.thinking_tokens": totals["thinking_tokens"], "docscout.quotes_rejected": totals["quotes_rejected"],
        })  # fmt: skip
    say(_pick_line(out))
    return out


def _check(gh: GitHub, rest: Any, client: Any, tracer: Tracer, full_name: str, out: dict[str, Any], *, settings: Settings, files: FileCache,
           data_root: Path, provider: str, now: datetime, say: Callable[[str], None], reconnect: evidence_agent.Reconnect | None = None) -> None:  # fmt: skip
    """Gather the pick, then read its threads best first until the evidence is strong, filling ``out``."""
    with tracer.span("gather the pick's threads and files", "docscout.gather", {"docscout.repo": full_name}) as span:
        pick, saved = load_or_gather(gh, rest, full_name, as_of=settings.as_of, max_threads=settings.max_threads, files=files, now=now,
                                     data_root=data_root, fresh=settings.fresh)  # fmt: skip
        tracer.set(span, {"docscout.from_snapshot": saved, "docscout.commit": pick.commit, "docscout.threads_found": pick.found,
                          "docscout.threads_kept": len(pick.threads), "docscout.specs": len(pick.specs), "docscout.guides": len(pick.guides)})  # fmt: skip
    out.update({"commit": pick.commit, "from_snapshot": saved, "gap": pick.gap, "specs": [s["path"] for s in pick.specs], "guides": len(pick.guides),
                "threads_found": pick.found, "threads_kept": len(pick.threads), "outside_fix": pick.outside_fix})  # fmt: skip
    when = f" as of {settings.as_of}" if settings.as_of else ""
    say(f"{full_name}{when}: {_n(len(pick.threads), 'thread')} to read (of {pick.found} found), {_n(len(pick.specs), 'spec file')}, "
        f"{len(pick.guides)} Markdown docs" + (" (saved inputs)" if saved else ""))  # fmt: skip
    pick_files = PickFiles(gh, pick, files)
    results: list[dict[str, Any]] = out["threads"]
    out.update(verdicts.decide(results, pick.outside_fix))
    for thread in pick.threads:
        holder: dict[str, Any] = {}

        def after(answer: Any, error: str = "", thread: dict[str, Any] = thread, holder: dict[str, Any] = holder) -> dict[str, Any]:
            with tracer.span("check the answer", "docscout.check", {"docscout.thread": f"#{thread.get('number')}"}) as span:
                try:
                    result = verdicts.check(answer, thread, pick_files, error=error)
                except GitHubError as exc:  # the docs' history couldn't be fetched
                    result = {"kind": thread.get("kind"), "number": thread.get("number"), "url": thread.get("url"), "title": thread.get("title"),
                              "asker": thread.get("asker"), "signs": [], "quotes": {}, "rejected": [], "outcome": "some",
                              "why": f"couldn't fetch the docs' history: {exc}"[:200]}  # fmt: skip
                    tracer.failed(span, type(exc).__name__, str(exc))
                tracer.set(span, {"docscout.outcome": result["outcome"], "docscout.why": result["why"], "docscout.quotes_rejected": len(result["rejected"]),
                                  "docscout.rejected": ",".join(result["rejected"]), "docscout.signs": ",".join(result["signs"])})  # fmt: skip
            holder["result"] = result
            return {"docscout.outcome": result["outcome"], "docscout.quotes_rejected": len(result["rejected"]), "docscout.signs": ",".join(result["signs"])}

        run = evidence_agent.ask(client, pick_files, thread, tracer=tracer, provider=provider, max_rounds=settings.max_rounds, after=after,
                                 reconnect=reconnect, conversation_id=conversation_id(settings.run_id, full_name, thread))  # fmt: skip
        results.append({**holder["result"], "run": _summary(run)})
        say(_thread_line(results[-1], run))
        out.update(verdicts.decide(results, pick.outside_fix))
        if out["verdict"] == "strong":
            break


def _n(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def _thread_line(result: dict[str, Any], run: evidence_agent.ThreadRun) -> str:
    lookups = sum(1 for t in run.tools if t.name != "submit_answer")
    extra = []
    if result.get("signs"):
        extra.append("signs: " + ", ".join(result["signs"]))
    if result.get("rejected"):
        extra.append("dropped: " + ", ".join(result["rejected"]))
    if run.broken_answers or run.text_answers:
        extra.append(f"answers code couldn't read: {run.broken_answers + run.text_answers}")
    tail = f" ({'; '.join(extra)})" if extra else ""
    return (f"  {result.get('kind')} #{result.get('number')} {result['outcome']}: {result['why']}{tail}"
            f" [{_n(len(run.calls), 'model call')}, {_n(lookups, 'lookup')}, {run.seconds:.0f} s]")  # fmt: skip


def _pick_line(out: dict[str, Any]) -> str:
    expected = f" (the trial: {out['expected']})" if out.get("expected") else ""
    signs = f", signs: {', '.join(out['signs'])}" if out.get("signs") else ""
    error = f"; stopped: {out['error']}" if out.get("error") else ""
    read = f"{out.get('threads_read', 0)} of {out.get('threads_kept', 0)} threads read"
    return f"=> {out['repo']}: {out.get('verdict')}{expected}{signs}; {read}, {_duration(out.get('seconds', 0))}{error}\n"


def _duration(seconds: float) -> str:
    seconds = int(seconds)
    return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m" if seconds >= 3600 else f"{seconds // 60}m{seconds % 60:02d}s"


def pick_totals(out: dict[str, Any]) -> dict[str, Any]:
    threads = out.get("threads") or []
    runs = [t.get("run") or {} for t in threads]
    calls = [c for r in runs for c in r.get("calls") or []]
    lookups = [x for r in runs for x in r.get("tools") or [] if x.get("name") != "submit_answer"]
    return {
        "model_calls": len(calls),
        "failed_calls": sum(1 for c in calls if c.get("error")),
        "retried_calls": sum(1 for c in calls if len(c.get("attempts") or []) > 1),  # the failed ones too
        "reconnects": sum(int(c.get("reconnects") or 0) for c in calls),  # dropped connections waited out
        "rate_limited": sum((c.get("attempts") or []).count(429) for c in calls),  # times the provider answered 429
        "waited_seconds": round(sum(float(c.get("waited") or 0) for c in calls), 1),  # for the provider's limit; part of model_seconds
        "tool_calls": len(lookups),
        "tool_errors": sum(1 for x in lookups if x.get("error")),
        "answers": sum(1 for r in runs if r.get("answer")),
        "broken_answers": sum(int(r.get("broken_answers") or 0) for r in runs),
        "text_answers": sum(int(r.get("text_answers") or 0) for r in runs),
        "quotes_kept": sum(len(t.get("quotes") or {}) for t in threads),
        "quotes_rejected": sum(len(t.get("rejected") or []) for t in threads),
        "input_tokens": sum(int(c.get("input_tokens") or 0) for c in calls),
        "output_tokens": sum(int(c.get("output_tokens") or 0) for c in calls),
        "thinking_tokens": sum(int(c.get("thinking_tokens") or 0) for c in calls),
        "model_seconds": round(sum(float(c.get("seconds") or 0) for c in calls), 1),
        "call_seconds": [float(c.get("seconds") or 0) for c in calls if not c.get("error")],
        "models": dict(Counter(str(c.get("model")) for c in calls if c.get("model"))),  # a second model means the fallback answered
    }


def run_totals(picks: list[dict[str, Any]], run_seconds: float | None = None, parallel: int = 1) -> dict[str, Any]:
    """The run's totals. ``run_seconds`` is how long the run took; without it, the picks' times
    added up, which is the same one at a time. Several at a time, the picks' times add up to more."""
    each = [pick_totals(p) for p in picks]
    total: dict[str, Any] = {}
    for t in each:
        for key, value in t.items():
            if isinstance(value, (int, float)):
                total[key] = round(total.get(key, 0) + value, 1)
    seconds = sorted(s for t in each for s in t["call_seconds"])
    total["call_seconds_median"] = round(statistics.median(seconds), 1) if seconds else None
    total["call_seconds_p95"] = round(seconds[max(0, -(-len(seconds) * 95 // 100) - 1)], 1) if seconds else None
    total["models"] = dict(sum((Counter(t["models"]) for t in each), Counter()))
    total["threads_read"] = sum(int(p.get("threads_read") or 0) for p in picks)
    total["picks"] = len(picks)
    total["picks_failed"] = sum(1 for p in picks if p.get("error"))
    total["pick_seconds"] = round(sum(float(p.get("seconds") or 0) for p in picks), 1)
    total["seconds"] = total["pick_seconds"] if run_seconds is None else round(run_seconds, 1)
    total["parallel"] = parallel
    return total


def trial_projects(path: Path, only: list[str] | None = None) -> list[tuple[str, str]]:
    """(repo, the verdict expected, in the plan's words) for each trial project, or the ``only`` ones:
    the trial's, unless ``expected`` says what the project is expected to get now."""
    data = json.loads(path.read_text(encoding="utf-8"))
    wanted = {o.lower() for o in only or []}
    return [(p["repo"], verdicts.TRIAL_NAMES.get(p.get("expected") or p["verdict"], p.get("expected") or p["verdict"]))
            for p in data["projects"] if not wanted or p["repo"].lower() in wanted]  # fmt: skip


def trial_lines(picks: list[dict[str, Any]]) -> list[str]:
    """How the verdicts compare with the trial's, against the plan's exit check: the projects
    expected "strong" get it, and none of the others does."""
    strong = [p for p in picks if p.get("expected") == "strong"]
    others = [p for p in picks if p.get("expected") != "strong"]
    missed = [p["repo"] for p in strong if p.get("verdict") != "strong"]
    false_strong = [p["repo"] for p in others if p.get("verdict") == "strong"]
    table = Counter((str(p.get("expected")), str(p.get("verdict"))) for p in picks)
    return [
        f"Strong found: {len(strong) - len(missed)} of {len(strong)}" + (f" (missed: {', '.join(missed)})" if missed else ""),
        f'"Strong" among the {len(others)} others: {len(false_strong)}' + (f" ({', '.join(false_strong)})" if false_strong else ""),
        "The trial's verdict -> DocScout's: " + "; ".join(f"{e} -> {g}: {n}" for (e, g), n in sorted(table.items())),
    ]


def totals_lines(t: dict[str, Any]) -> list[str]:
    if not t.get("picks"):
        return []
    models = ", ".join(f"{m} {n}" for m, n in sorted(t.get("models", {}).items(), key=lambda x: -x[1])) or "none"
    failed = f", {t['picks_failed']} stopped by an error" if t.get("picks_failed") else ""
    at_once = int(t.get("parallel") or 1)
    took = _duration(t.get("seconds", 0)) + (f", {at_once} at a time (the picks took {_duration(t.get('pick_seconds', 0))} in all)" if at_once > 1 else "")
    return [
        f"{_n(t['picks'], 'pick')}{failed}; {_n(t.get('threads_read', 0), 'thread')} read in {took}",
        f"Model calls: {t.get('model_calls', 0)} ({models}): {t.get('retried_calls', 0)} needed more than one try, {t.get('failed_calls', 0)} failed"
        + (f", {_n(int(t['reconnects']), 'dropped connection')} waited out" if t.get("reconnects") else "")
        + (f"; a call took {t['call_seconds_median']} s (median), {t['call_seconds_p95']} s (95th percentile)" if t.get("call_seconds_median") is not None else ""),
        *([f"The provider's limit: {int(t.get('rate_limited') or 0)} answers of 429; calls waited {_duration(t.get('waited_seconds') or 0)} in all, counted in their times"]
          if t.get("rate_limited") or t.get("waited_seconds") else []),
        f"Lookups: {t.get('tool_calls', 0)}, {t.get('tool_errors', 0)} failed. Answers: {t.get('answers', 0)}; "
        f"submit_answer calls code couldn't read: {t.get('broken_answers', 0)}; answers in text: {t.get('text_answers', 0)}",
        f"Quotes: {t.get('quotes_kept', 0)} found where they had to be, {t.get('quotes_rejected', 0)} dropped",
        f"Tokens: {int(t.get('input_tokens', 0)):,} in, {int(t.get('output_tokens', 0)):,} out, {int(t.get('thinking_tokens', 0)):,} thinking",
    ]


def save_run(root: Path, record: dict[str, Any]) -> Path:
    path = root / "runs" / f"{record['run_id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return path


def run(gh: GitHub, rest: Any, client: Any, tracer: Tracer, repos: list[tuple[str, str | None]], *, settings: Settings, provider: str,
        now: datetime, data_root: Path, files: FileCache, about: dict[str, Any], say: Callable[[str], None] = print,
        reconnect: evidence_agent.Reconnect | None = None, parallel: int = 1,
        make_client: Callable[[], Any] | None = None) -> tuple[dict[str, Any], Path]:  # fmt: skip
    """Check each (repo, expected verdict or None), ``parallel`` at a time, and save the run, even a
    stopped one, under ``data_root/runs``, with the picks in the order given. ``about`` describes the
    run (the model, the trial). One at a time, the picks use ``client``. Several at a time, each
    worker needs a client of its own, since a client keeps the attempts of its last call:
    ``make_client`` makes them. A dropped connection is waited out once the model has answered
    (``reconnect``, one for the run by default). Raises LLMUnavailable."""
    reconnect = reconnect or evidence_agent.Reconnect()
    started = time.monotonic()
    workers = max(1, min(parallel, len(repos)))
    if workers > 1 and make_client is None:
        raise ValueError("checking picks in parallel needs make_client, for a model client per worker")
    record: dict[str, Any] = {"run_id": settings.run_id, "label": settings.label, "started": now.isoformat(timespec="seconds"), "as_of": settings.as_of,
                              **about, "prompt_version": evidence_agent.PROMPT_VERSION, "max_rounds": settings.max_rounds,
                              "max_threads": settings.max_threads, "parallel": workers, "traced": tracer.enabled, "picks": []}  # fmt: skip

    def check(with_client: Any, full_name: str, expected: str | None, print_line: Callable[[str], None]) -> dict[str, Any]:
        return check_pick(gh, rest, with_client, tracer, full_name, settings=settings, files=files, data_root=data_root,
                          provider=provider, now=now, expected=expected, say=print_line, reconnect=reconnect)  # fmt: skip

    try:
        if workers == 1:
            for full_name, expected in repos:
                record["picks"].append(check(client, full_name, expected, say))
        else:
            clients = [make_client() for _ in range(workers)]  # type: ignore[misc]
            _in_parallel(repos, clients, check, record["picks"], say)
            for each in clients:  # after a stop, workers may still be on a pick: theirs go when the command ends
                each.close()
    except LLMUnavailable as exc:
        record["stopped"] = f"the model couldn't be used: {exc}"[:300]
        raise
    except KeyboardInterrupt:
        record["stopped"] = "interrupted"
        raise
    finally:
        record["totals"] = run_totals(record["picks"], time.monotonic() - started, workers)
        record["finished"] = datetime.now(now.tzinfo).isoformat(timespec="seconds")
        path = save_run(data_root, record)
        tracer.flush()
    return record, path


def _in_parallel(repos: list[tuple[str, str | None]], clients: list[Any], check: Callable[..., dict[str, Any]], picks: list[dict[str, Any]],
                 say: Callable[[str], None]) -> None:  # fmt: skip
    """Check ``repos`` with a worker thread per client, each taking the next repo when it's free,
    and keep the finished picks in ``picks``, in the order of ``repos``. Lines are printed whole, and
    a thread's line names its repo. A model that can't be used (LLMUnavailable) stops the run: no
    worker takes another pick, and the picks still being checked are left unfinished, as one at a
    time the pick being checked is. With Sentry on, each worker's spans stay in their own traces,
    since the SDK keeps a scope for each thread."""
    todo: queue.SimpleQueue[tuple[int, tuple[str, str | None]]] = queue.SimpleQueue()
    for item in enumerate(repos):
        todo.put(item)
    results: queue.SimpleQueue[tuple[int, dict[str, Any] | None, BaseException | None] | None] = queue.SimpleQueue()
    stop, printing = threading.Event(), threading.Lock()

    def lines_for(full_name: str) -> Callable[[str], None]:
        def print_line(text: str) -> None:
            with printing:
                say(f"  [{full_name}] {text[2:]}" if text.startswith("  ") else text)

        return print_line

    def work(client: Any) -> None:
        try:
            while not stop.is_set():
                try:
                    index, (full_name, expected) = todo.get_nowait()
                except queue.Empty:
                    return
                results.put((index, check(client, full_name, expected, lines_for(full_name)), None))
        except BaseException as exc:  # LLMUnavailable ends the run; anything else check_pick didn't keep is a bug
            results.put((-1, None, exc))
        finally:
            results.put(None)  # this worker is done

    for number, client in enumerate(clients, start=1):
        threading.Thread(target=work, args=(client,), name=f"evidence-{number}", daemon=True).start()
    finished: dict[int, dict[str, Any]] = {}
    working = len(clients)
    try:
        while working:
            try:
                item = results.get(timeout=0.5)  # not forever, so Ctrl-C stops the run
            except queue.Empty:
                continue
            if item is None:
                working -= 1
                continue
            index, out, exc = item
            if exc is not None:
                raise exc
            finished[index] = out  # type: ignore[assignment]
            picks[:] = [finished[i] for i in sorted(finished)]
    finally:
        stop.set()


def print_err(text: str) -> None:
    print(text, file=sys.stderr, flush=True)
