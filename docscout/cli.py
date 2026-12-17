"""Command-line entry points.

- Setup: ``init``, ``set``, ``profile``.
- Daily use: ``run`` (find projects and write a report), ``draft`` (a first message to the
  maintainers of a project you picked), ``done`` / ``ignore`` (hide a project from future
  reports), ``score`` (analyze one spec file or repo).
- ``status``: a run in progress, the projects waiting for the model, and the recent runs.
- ``evidence``: whether a pick's issues show that its docs gap costs users something (M8 step
  8d), on demand: Gemma reads them with tools, and code checks its answers and decides.
  ``--trial`` checks the trial's 23 projects as they were on 19 Nov 2026.
- Until the next release: ``schedule uninstall`` removes the daily timer that versions before
  13 Dec 2026 could install, and ``run --if-due``, which that timer starts, does nothing.
- Stage M0 checks: ``discover``, ``eval``, ``bench-llm``.
"""

from __future__ import annotations

import argparse
import logging
import random
import signal
import sys
from pathlib import Path
from typing import Any

from docscout import __version__
from docscout.settings.config import Config, data_dir, load_config, user_config_path
from docscout.errors import ConfigError

log = logging.getLogger("docscout")


def _cmd_init(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.settings import setup_wizard

    path = args.config or user_config_path()
    if args.yes:
        answers = setup_wizard.answers_from_config(cfg)
    else:
        # Settings given as flags are answers already, so their questions are skipped.
        fixed = frozenset(profile_overrides(args)) | frozenset(f"llm.{k}" for k in llm_overrides(args))
        try:
            answers = setup_wizard.ask_interactively(cfg, fixed=fixed)
        except (KeyboardInterrupt, EOFError):
            print("\nSetup cancelled; nothing was saved.", file=sys.stderr)
            return 130
    _save_and_show(cfg, answers, path)
    print("\nEverything else uses a default. To change languages, project sizes or the model:")
    print('  docscout set --languages "python, go"     (see "Changing other settings" in the README)')
    print("\nNext:")
    print("  docscout run    a first report now (about 10 minutes), and again whenever you want new projects")
    return 0


def _cmd_set(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.settings import setup_wizard

    if not profile_overrides(args) and not llm_overrides(args):
        print('Nothing to change. For example: docscout set --languages "python, go" --sizes small,medium', file=sys.stderr)
        return 2
    path = args.config or user_config_path()
    _save_and_show(cfg, setup_wizard.answers_from_config(cfg), path)
    llm = cfg["llm"]
    if llm_overrides(args) and llm["provider"] == "ollama":
        installed = setup_wizard.list_ollama_models(llm["base_url"])
        if installed is None:
            print(f"\nNote: Ollama isn't running at {llm['base_url']}, so the model couldn't be checked.")
        elif llm["model"] not in installed:
            print(f"\nNote: {llm['model']} isn't downloaded yet. Run: ollama pull {llm['model']}")
            print(f"Downloaded models: {', '.join(installed) or 'none'}")
    return 0


def _save_and_show(cfg: Config, answers, path: Path) -> None:
    from docscout.settings import setup_wizard
    from docscout.analyze.apitypes import enabled_types
    from docscout.settings.profile import describe

    print()
    for message in setup_wizard.save(answers, cfg, path):
        print(message)
    saved = load_config(path)
    print()
    print(describe(saved.values, enabled_types(saved["api_types"]), has_token=bool(saved.github_token), config_path=str(path)))


def _cmd_profile(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.analyze.apitypes import enabled_types
    from docscout.settings.profile import describe

    path = str(cfg.path) if cfg.path else None
    print(describe(cfg.values, enabled_types(cfg["api_types"]), has_token=bool(cfg.github_token), config_path=path))
    print('\nChange these with docscout set, e.g. docscout set --languages "python, go"')
    return 0


def _cmd_discover(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.find.discover import LABELS, draw_sample, write_rejected, write_sample
    from docscout.find.github import GitHub
    from docscout.find.health import utcnow

    token = cfg.github_token
    sources = args.sources.split(",") if args.sources else list(cfg["discovery"]["sources"])
    if not token:
        print(
            "No GitHub token found (set GITHUB_TOKEN). Without one GitHub allows only 60 requests an hour,\n"
            "so the sample will be small. Create a fine-grained token with read-only access to public repos.",
            file=sys.stderr,
        )
        if "code_search" in sources:
            sources.remove("code_search")
            print("code_search needs a token; skipping it.", file=sys.stderr)

    out = Path(args.csv)
    rng = random.Random(args.seed)
    with GitHub(token) as gh:
        sample = draw_sample(gh, cfg, sources, args.sample, rng=rng, now=utcnow(), progress=lambda m: print(m, file=sys.stderr))
        calls = dict(gh.calls)

    write_sample(out, sample.passed)
    rejected_path = out.with_name(out.stem + ".rejected.csv")
    write_rejected(rejected_path, sample.rejected)

    print(f"\n{len(sample.passed)} repos passed the health gate -> {out}")
    print(f"{len(sample.rejected)} rejected (for reference, no need to label) -> {rejected_path}")
    for s in sample.summaries:
        reasons = ", ".join(f"{k}: {v}" for k, v in sorted(s.rejections.items(), key=lambda kv: -kv[1])[:4])
        print(f"  {s.source:<20} tried {s.tried:>3}, passed {s.passed:>3}  {reasons}")
    print(f"GitHub API calls: {calls}")
    if sample.stopped_early:
        print(f"Stopped early: {sample.stopped_early}", file=sys.stderr)
    for note in sample.notes:
        print(f"Note: {note}", file=sys.stderr)
    print(f"\nNext: open {out}, fill the 'label' column with one of: {', '.join(LABELS)}")
    print(f"Then run: docscout eval {out}")
    return 0 if sample.passed else 1


def store_path() -> Path:
    return data_dir() / "docscout.db"


def open_store(cfg: Config):
    """DocScout's memory: a SQLite file in your data folder, or MongoDB Atlas collections
    (``[storage] backend = "atlas"``, the hosted version, which needs the MONGODB_URI secret)."""
    from docscout.run.db import Store

    backend = cfg["storage"]["backend"]
    if backend == "atlas":
        uri = cfg.secret("MONGODB_URI")
        if not uri:
            raise ConfigError('[storage] backend = "atlas" needs the MONGODB_URI secret, as an environment variable or in secrets.env.')
        from docscout.hosted.atlas_store import AtlasStore

        from docscout.hosted import atlas_database

        return AtlasStore.connect(uri, atlas_database())
    if backend != "sqlite":
        raise ConfigError(f'unknown [storage] backend {backend!r} (use "sqlite" or "atlas")')
    return Store(store_path())


def lock_path() -> Path:
    return data_dir() / "run.lock"


def _stop_on_sigterm() -> None:
    """A shutdown, or Render stopping the website's job, ends a run with SIGTERM: end it like Ctrl+C, keeping its results."""

    def handler(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, handler)


def _github(cfg: Config):
    from docscout.find.github import GitHub

    if not cfg.github_token:
        print("No GitHub token found, so GitHub allows only 60 requests an hour. Run `docscout init` to add one.", file=sys.stderr)
    return GitHub(cfg.github_token)


def _cmd_run(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.run import pipeline
    from docscout.find.github import AuthError
    from docscout.find.health import utcnow

    from docscout.run import lock

    if args.if_due:  # what the daily timer of versions before 13 Dec 2026 starts every 15 minutes
        print("DocScout no longer runs by itself, so this does nothing. Remove the timer with: docscout schedule uninstall", file=sys.stderr)
        return 0
    sources = args.sources.split(",") if args.sources else list(cfg["discovery"]["sources"])
    if not cfg.github_token and "code_search" in sources:
        sources.remove("code_search")
    _stop_on_sigterm()
    limit = int(cfg["discovery"]["daily_repo_budget"]) if args.limit is None else max(0, args.limit)
    store = open_store(cfg)
    try:
        with lock.hold(lock_path()), _github(cfg) as gh:
            now = utcnow()
            # Holding the lock, no other run is going on this computer, so a run still marked as
            # running was cut off. Not on the website: its runs are on separate machines, and its
            # job goes by a run's age instead (docs/PLAN.md, section 20).
            if cfg["storage"]["backend"] == "sqlite" and store.close_stale_runs(now):
                print("An earlier run was cut off; this one carries on from it.", file=sys.stderr)
            print(f"Checking up to {limit} repos...", file=sys.stderr)
            result = pipeline.run(gh, cfg, store, now, limit=limit, sources=sources, progress=lambda m: print("  " + m, file=sys.stderr))
    except lock.Busy:
        print("DocScout is already running. Try again when it's done; `docscout status` shows progress.", file=sys.stderr)
        return 1
    except AuthError:
        print("GitHub rejected the token (it may have expired). Run `docscout init` to add a new one.", file=sys.stderr)
        return 1
    finally:
        store.close()
    s = result.summary
    print(f"\nChecked {s.evaluated} repos: {s.passed} passed the health checks, {s.with_gaps} have docs gaps.")
    if s.model:
        print(f"{s.model} reviewed {s.reviewed} ({s.accepted} accepted).")
    if s.stopped_early:
        print(f"Stopped early: {s.stopped_early}")
    for note in s.notes:
        print(f"Note: {note}")
    if result.report_path:
        print(f"Report with {len(result.findings)} new projects: {result.report_path}")
    else:
        print("Nothing new scored high enough for a report this time.")
    return 0


def _cmd_status(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.find.health import utcnow
    from docscout.run import lock, old_timer
    from docscout.run.status import status_report

    warnings = []
    if not cfg.github_token:
        warnings.append("⚠️  No GitHub token, so GitHub allows only 60 requests an hour. Add one with: docscout init")
    if old_timer.installed():
        warnings.append("⚠️  The daily timer of an earlier version is still installed, and does nothing now. Remove it with: docscout schedule uninstall")
    if warnings:
        print("\n".join(warnings) + "\n")
    store = open_store(cfg)
    try:
        print(status_report(store, cfg, utcnow(), running=lock.is_held(lock_path())))
    finally:
        store.close()
    print(f"\nReports: {cfg.reports_dir} (latest.md is the newest)")
    return 0


def _cmd_schedule(cfg: Config, args: argparse.Namespace) -> int:
    """``schedule uninstall``: remove the daily timer that versions before 13 Dec 2026 could install."""
    from docscout.run import old_timer

    print("\n".join(old_timer.uninstall(dry_run=args.dry_run)))
    return 0


def _cmd_mark(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.find.health import utcnow
    from docscout.find.sources import github_full_name

    name = github_full_name(args.repo) or args.repo.strip().strip("/")
    if name.count("/") != 1:
        print(f"Expected OWNER/REPO or a GitHub URL, got {args.repo!r}", file=sys.stderr)
        return 2
    store = open_store(cfg)
    try:
        store.set_status(name, args.status, utcnow(), getattr(args, "reason", None))
    finally:
        store.close()
    word = "done" if args.status == "done" else "ignored"
    print(f"Marked {name} as {word}; it won't appear in future reports.")
    return 0


def _cmd_score(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.analyze.apitypes.openapi import score_spec
    from docscout.analyze.apitypes.rest_prose import analyze_docs

    target = Path(args.target)
    if target.is_file():
        content = target.read_bytes()
        report = score_spec(content, str(target))
        if report is not None:
            print(f"{target}: {report.version}, {report.operations} operations, {'generated' if report.generated else 'hand-written'}")
            print(f"Gap score: {report.gap:.0f}/100 (higher = worse docs)")
            for check, points in report.points.items():
                print(f"  +{points:g} {check}")
            _print_findings(report.findings)
            return 0
        prose = analyze_docs([(str(target), content.decode("utf-8", "replace"))])
        if prose.endpoints:
            print(f"{target}: {len(prose.endpoints)} endpoints, {prose.completeness:.0%} complete")
            _print_findings(prose.findings())
            return 0
        print(f"{target}: not an OpenAPI/Swagger spec (with at least 3 operations), and no endpoints found in it.")
        return 1
    return _score_repo(cfg, args.target)


def _print_findings(findings) -> None:
    for f in findings:
        examples = f" (e.g. {', '.join(f.examples)}{f', +{f.more} more' if f.more else ''})" if f.examples else ""
        print(f"  - {f.text}{examples}")


def _score_repo(cfg: Config, target: str) -> int:
    from docscout.analyze import apitypes
    from docscout.run.db import StoredFinding
    from docscout.find.health import utcnow
    from docscout.run.report import render_item
    from docscout.find.sources import github_full_name

    name = github_full_name(target) or target.strip().strip("/")
    if name.count("/") != 1:
        print(f"Expected a spec file, OWNER/REPO or a GitHub URL, got {target!r}", file=sys.stderr)
        return 2
    types = apitypes.enabled_types(cfg["api_types"])
    now = utcnow()
    with _github(cfg) as gh:
        result = _check_repo(cfg, gh, name, types, now, show=True)
        if result is not None and cfg["checks"]["claim_and_policy"]:
            from docscout.analyze.checks import Checks, requirement_checks

            d = result.details
            checks = requirement_checks(gh, name, Checks(**d["checks"]), d["check_paths"], d["head_sha"])
            d["checks"] = checks.as_dict()
    if result is None:
        print(f"Not reported: not enough evidence of an API with docs gaps, or fewer than {cfg['report']['min_effort_units']} operations or endpoints need work.")
        return 0
    finding = StoredFinding(name, result.score.total, result.details, 0)
    verdict = _review_one_repo(cfg, finding, {t.key: t for t in types})
    if verdict is None:
        return 1
    finding, accepted = verdict
    if accepted and cfg["checks"]["claim_and_policy"]:
        from docscout.llm import LLMError, claims, review

        client = review.open_reviewer(cfg)
        try:
            with _github(cfg) as gh:
                claims.check(gh, client, finding, now)
        except LLMError as exc:
            print(f"Couldn't check whether anyone is already on it: {exc}", file=sys.stderr)
        finally:
            client.unload()
            client.close()
    print()
    print("\n\n".join(render_item(1, finding, now)))
    if not accepted:
        print(f"\nNot reported: {finding.details['review']['project_type']}, according to the review.")
    return 0


def _check_repo(cfg: Config, gh, name: str, types, now, *, show: bool):
    """Health checks and docs analysis for one repo, as in a run; None if it wouldn't be reported."""
    from docscout.find.discover import evaluate
    from docscout.run.pipeline import analyze
    from docscout.find.sources import Candidate

    ev = evaluate(gh, Candidate(name, "manual", {"full_name": name}), cfg, now, types)
    if show:
        print(f"{name}: {ev.classification.project_type} ({ev.classification.api_type} {ev.classification.api_confidence:.2f})")
        for reason in ev.classification.reasons:
            print(f"  - {reason}")
    if ev.rejected:
        print(f"Not reported: {ev.rejected}")
        return None
    return analyze(gh, ev, cfg, {t.key: t for t in types})


def _cmd_draft(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.analyze import apitypes
    from docscout.llm import review
    from docscout.run.db import StoredFinding
    from docscout.llm.draft import NEW_ISSUE, write_draft
    from docscout.find.health import utcnow
    from docscout.llm import LLMError, LLMUnavailable, memory
    from docscout.find.sources import github_full_name

    name = github_full_name(args.repo) or args.repo.strip().strip("/")
    if name.count("/") != 1:
        print(f"Expected OWNER/REPO or a GitHub URL, got {args.repo!r}", file=sys.stderr)
        return 2
    store = open_store(cfg)
    try:
        finding = store.latest_finding(name)
    finally:
        store.close()
    types = apitypes.enabled_types(cfg["api_types"])
    by_key = {t.key: t for t in types}
    label = review.model_label(str(cfg["llm"]["model"]))
    with _github(cfg) as gh:
        if finding is None:
            print(f"{name} isn't in your reports, so DocScout checks it first...", file=sys.stderr)
            result = _check_repo(cfg, gh, name, types, utcnow(), show=False)
            if result is None:
                print("No API docs gaps found to write about.", file=sys.stderr)
                return 1
            finding = StoredFinding(name, result.score.total, result.details, 0)
        api_type = by_key.get(finding.details.get("api_type", ""))
        if api_type is None:
            print(f"{name} was found for an API type that's switched off now.", file=sys.stderr)
            return 1
        short = memory.shortage(cfg["llm"])
        if short:
            print(f"{label} can't write a draft now: {short}. Close some apps and try again.", file=sys.stderr)
            return 1
        print(f"Asking {label} for a draft (under a minute on most laptops)...", file=sys.stderr)
        client = review.open_reviewer(cfg)
        try:
            draft = write_draft(client, gh, finding, api_type.label)
        except (LLMUnavailable, LLMError) as exc:
            print(f"{label} couldn't write a draft: {exc}", file=sys.stderr)
            return 1
        finally:
            client.unload()
            client.close()
    print(f"\nPost it as a {'new issue' if draft.where == NEW_ISSUE else draft.where}:\n  {draft.url}")
    if draft.where == NEW_ISSUE:
        print(f"Title: {draft.title}")
    print("\n" + "-" * 60 + "\n" + draft.message + "\n" + "-" * 60)
    for warning in draft.warnings:
        print(f"⚠️  {warning}")
    print("\nEdit it so it sounds like you, then post it yourself. DocScout never posts anything.")
    return 0


def _review_one_repo(cfg: Config, finding, types_by_key) -> tuple | None:
    """The model's review of one finding, as in a run: (finding with the review, accepted), or None."""
    from docscout.llm import review
    from docscout.run.db import StoredFinding
    from docscout.llm import LLMError, LLMUnavailable, memory

    label = review.model_label(str(cfg["llm"]["model"]))
    short = memory.shortage(cfg["llm"])
    if short:
        print(f"\n{label} can't review it now: {short}. Close some apps and try again.", file=sys.stderr)
        return None
    print(f"\nAsking {label} to review it (under a minute on most laptops)...", file=sys.stderr)
    client = review.open_reviewer(cfg)
    try:
        assessed = review.assess(client, cfg, finding, types_by_key[finding.details["api_type"]])
    except LLMUnavailable as exc:
        print(f"{label} isn't available: {exc}", file=sys.stderr)
        return None
    except LLMError as exc:
        print(f"{label} didn't give a valid answer: {exc}", file=sys.stderr)
        return None
    finally:
        client.unload()
        client.close()
    return StoredFinding(finding.full_name, assessed.score, assessed.details, finding.run_id), assessed.accepted


def _cmd_eval(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.measure.evaluate import TARGET_PRECISION, evaluate_rows, format_report, read_rows

    rows = read_rows(Path(args.csv))
    report = evaluate_rows(rows)
    if args.with_llm:
        args.reclassify = True  # the model reviews the repo data reclassify caches
    if args.reclassify:
        from docscout.analyze import apitypes
        from docscout.find.health import utcnow
        from docscout.measure.reclassify import reclassify

        before = report.overall.precision
        types = apitypes.enabled_types(cfg["api_types"])
        with _github(cfg) as gh:
            rows, changed, missing = reclassify(rows, gh, data_dir() / "eval_cache.json", utcnow(), types, cfg["classify"]["min_confidence"])
        report = evaluate_rows(rows)
        print(f"Precision when sampled: {before:.0%}. With the current classifier:\n" if before is not None else "")
        print(format_report(report))
        if changed:
            print(f"\nPredictions that changed ({len(changed)}):")
            for c in changed:
                verdict = "now right" if c.after == c.label else ("now wrong" if c.before == c.label else "still wrong")
                print(f"  {c.full_name:<45} label {c.label:<12} {c.before} -> {c.after} ({c.confidence_after:.2f}) {verdict}")
        for m in missing:
            print(f"  couldn't fetch {m}")
    else:
        print(format_report(report))
    if args.with_llm:
        return _eval_llm(cfg, args, rows)
    precision = report.overall.precision
    return 0 if precision is not None and precision >= TARGET_PRECISION else 1


def _cmd_look(cfg: Config, args: argparse.Namespace) -> int:
    """The website's shorter runs between main runs (M6): look at every listed pick and act on what
    changed, within the smaller caps. Nothing new is searched for."""
    from docscout.analyze import apitypes
    from docscout.find.health import utcnow
    from docscout.llm import review
    from docscout.run import keep_open

    if not cfg["picks"].get("keep_open"):
        print("Nothing to look at: [picks] keep_open is off. It's the website's setting; on a laptop, each run writes a report instead.")
        return 0
    store = open_store(cfg)
    now = utcnow()
    run_id = store.start_run(now, run_limit=0, started_by="look")
    types = {t.key: t for t in apitypes.enabled_types(cfg["api_types"])}
    status, error, outcome = "failed", None, None
    try:
        with _github(cfg) as gh:
            try:
                outcome = keep_open.step(gh, store, cfg, now, lambda: review.open_reviewer(cfg), types, keep_open.caps_for(cfg, daily=False), progress=print)
                status = "ok"
            except Exception as exc:
                error = repr(exc)[:300]
                raise
            finally:
                store.finish_run(run_id, utcnow(), status=status, analyzed=0, new_items=0, api_calls=sum(gh.calls.values()), error=error)
    finally:
        store.close()
    if outcome.skipped:
        print(f"Gemma's questions wait for a later run: {outcome.skipped}")
    for repo, why in outcome.left:
        print(f"{repo} left the list: {why}")
    return 0


def _cmd_eval_claims(cfg: Config, args: argparse.Namespace) -> int:
    """Measure Gemma's M6 questions on the labeled test set (live; see docscout.measure.claims_eval)."""
    import json

    from docscout.llm import memory, review
    from docscout.measure import claims_eval

    short = memory.shortage(cfg["llm"])
    if short:
        print(f"Can't ask the model: {short}.")
        return 1
    ok = True
    if args.part in ("all", "claims"):
        from docscout.find.health import utcnow

        data = json.loads(Path(args.claims).read_text(encoding="utf-8"))
        with _github(cfg) as gh:
            measured = claims_eval.measure_flagged_prs(gh, data)
        print(claims_eval.format_flagged_prs(measured) + "\n")
        ok = ok and not any(r.get("fixed") or r.get("fixed_fields") for _, _, r in measured)
    client = review.open_reviewer(cfg)
    try:
        if args.part in ("all", "claims"):
            answers = claims_eval.measure_claims(client, data, utcnow().date().isoformat())
            print(claims_eval.format_claims(answers) + "\n")
            ok = ok and claims_eval.claims_passed(answers)
        if args.part in ("all", "help"):
            results = claims_eval.measure_help(client, json.loads(Path(args.path).read_text(encoding="utf-8")), list(cfg["discovery"]["issue_label_denylist"]))
            print(claims_eval.format_help(results))
            ok = ok and claims_eval.passed(results)
    finally:
        client.unload()
        client.close()
    return 0 if ok else 1


def _eval_llm(cfg: Config, args: argparse.Namespace, rows: list) -> int:
    from docscout.analyze import apitypes
    from docscout.measure import llm_eval
    from docscout.llm import review
    from docscout.llm import memory
    from docscout.measure.reclassify import load_cache

    label = review.model_label(str(cfg["llm"]["model"]))
    short = memory.shortage(cfg["llm"])
    if short:
        print(f"\n{label} can't run now: {short}. Close other apps and try again.", file=sys.stderr)
        return 1
    api_type = apitypes.enabled_types(cfg["api_types"])[0]
    floor = float(cfg["classify"]["drop_below"])
    count = sum(1 for r in rows if (r.get("label") or "").strip() and float(r.get("api_confidence") or 0) >= floor)
    think = args.think or str(cfg["llm"]["think"])
    print(
        f"\nReviewing {count} labeled repos with {label} (thinking: {think}). Reviews already cached are reused;\n"
        f"new ones take about 45 s each on a small laptop. Ctrl+C stops, keeping what's done.",
        file=sys.stderr,
    )
    client = review.open_reviewer(cfg)
    try:
        result = llm_eval.run(
            rows, load_cache(data_dir() / "eval_cache.json"), client, cfg, api_type,
            think=think, cache_path=data_dir() / "llm_eval_cache.json", progress=lambda m: print(m, file=sys.stderr),
        )  # fmt: skip
    except KeyboardInterrupt:
        print("\nStopped. The reviews so far are cached; run the same command to continue.", file=sys.stderr)
        return 130
    finally:
        client.close()
    before, after = llm_eval.compare(rows, result)
    print()
    print(llm_eval.format_result(result, before, after))
    return 0 if not result.stopped else 1


def _cmd_evidence(cfg: Config, args: argparse.Namespace) -> int:
    """M8 step 8d on demand: Gemma reads each pick's candidate issues with its tools; code checks the
    answers and decides whether they show the docs gap costs users something."""
    import re
    from datetime import date, datetime, timezone

    from docscout import tracing
    from docscout.analyze import apitypes
    from docscout.analyze.evidence_inputs import FileCache, cache_root
    from docscout.find.sources import github_full_name
    from docscout.llm import make_chat_client
    from docscout.llm.base import LLMUnavailable
    from docscout.llm.pacing import Pacer
    from docscout.run import evidence

    trial = args.trial is not None
    if trial == bool(args.repos):
        print("Name the projects to check (OWNER/REPO), or use --trial for the trial's 23 projects.", file=sys.stderr)
        return 2
    if trial:
        fixture = Path(args.trial) if args.trial else evidence.TRIAL_FIXTURE
        if not fixture.is_file():
            print(f"There's no trial file at {fixture}", file=sys.stderr)
            return 2
        repos: list[tuple[str, str | None]] = list(evidence.trial_projects(fixture, args.only))
        if not repos:
            print(f"None of {', '.join(args.only or [])} is in the trial.", file=sys.stderr)
            return 2
    else:
        repos = []
        for given in args.repos:
            name = github_full_name(given) or given.strip().strip("/")
            if not re.fullmatch(r"[\w.-]+/[\w.-]+", name):
                print(f"Expected OWNER/REPO or a GitHub URL, got {given!r}", file=sys.stderr)
                return 2
            repos.append((name, None))
    parallel = args.parallel if args.parallel is not None else int(cfg["evidence"].get("parallel", 2))
    if parallel < 1:
        print(f"--parallel takes 1 or more projects at a time, got {parallel}", file=sys.stderr)
        return 2
    as_of = args.as_of or (evidence.TRIAL_AS_OF if trial else None)
    if as_of:
        try:
            past = date.fromisoformat(as_of) < datetime.now(timezone.utc).date()
        except ValueError:
            past = False
        if not past:
            print(f"--as-of takes a day that's over, as YYYY-MM-DD; got {as_of!r}", file=sys.stderr)
            return 2
    rest = next((t for t in apitypes.enabled_types(cfg["api_types"]) if t.key == "rest"), None)
    if rest is None:
        raise ConfigError('the evidence step reads REST API docs: add "rest" to [profile] api_types')

    llm_cfg = dict(cfg["llm"])
    now = datetime.now(timezone.utc)
    settings = evidence.Settings(as_of=as_of, max_threads=args.max_threads or int(cfg["evidence"].get("max_threads", 12)),
                                 max_rounds=args.max_rounds or int(cfg["evidence"].get("max_rounds", 6)), run_id=evidence.new_run_id(now),
                                 label=args.label or "", fresh=args.fresh)  # fmt: skip
    provider = tracing.provider_name(llm_cfg)
    about = {"trial": trial, "model": llm_cfg["model"], "fallback_model": llm_cfg.get("fallback_model") or None, "provider": provider}
    pacer = Pacer()  # one for the run: the provider's limit is for all the projects together

    def new_client() -> Any:  # one per project checked at the same time
        return make_chat_client(llm_cfg, api_key=cfg.secret(llm_cfg["api_key_env"]), pacer=pacer)

    client = new_client()
    tracer = tracing.setup(cfg.secret("SENTRY_DSN"), environment="eval" if trial else "local", release=f"docscout@{__version__}")
    data_root = data_dir() / "evidence"
    at_once = min(parallel, len(repos))
    print(f"Run {settings.run_id}{' (' + settings.label + ')' if settings.label else ''}: {len(repos)} project{'s' if len(repos) != 1 else ''}"
          f"{' as of ' + as_of if as_of else ''}{f', {at_once} at a time' if at_once > 1 else ''}, with {llm_cfg['model']}"
          f"{', traced in Sentry' if tracer.enabled else ''}\n", file=sys.stderr)  # fmt: skip
    try:
        with _github(cfg) as gh:
            record, path = evidence.run(gh, rest, client, tracer, repos, settings=settings, provider=provider, now=now, data_root=data_root,
                                        files=FileCache(cache_root()), about=about, say=evidence.print_err, parallel=parallel,
                                        make_client=new_client)  # fmt: skip
    except LLMUnavailable as exc:
        print(f"Stopped: {exc}\nWhat was done is saved in {data_root / 'runs' / (settings.run_id + '.json')}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(f"\nInterrupted. What was done is saved in {data_root / 'runs' / (settings.run_id + '.json')}", file=sys.stderr)
        return 130
    finally:
        client.close()
    lines = (evidence.trial_lines(record["picks"]) if trial else []) + evidence.totals_lines(record["totals"])
    print("\n".join([*lines, f"Saved: {path}"]))
    return 0


def _cmd_bench_llm(cfg: Config, args: argparse.Namespace) -> int:
    from docscout.measure import bench
    from docscout.llm import make_client

    llm_cfg = dict(cfg["llm"])
    if args.provider:
        llm_cfg["provider"] = args.provider
    if args.model:
        llm_cfg["model"] = args.model
    if args.base_url:
        llm_cfg["base_url"] = args.base_url
    client = make_client(llm_cfg, api_key=cfg.secret(llm_cfg["api_key_env"]))
    print(f"Benchmarking {client.name} with {args.runs} sample reviews...", file=sys.stderr)
    try:
        result = bench.run(client, runs=args.runs, readme_chars=int(llm_cfg.get("readme_chars", 1500)))
    finally:
        client.close()
    print(bench.format_result(result, client.name))
    return 0 if result.seconds else 1


def _add_profile_flags(p: argparse.ArgumentParser) -> None:
    group = p.add_argument_group("profile overrides (for this command only; `init` saves them)")
    group.add_argument("--languages", help='languages you know, comma-separated, e.g. "python, go" ("any" to clear)')
    group.add_argument("--only-these-languages", action="store_true", help="exclude projects in other languages")
    group.add_argument("--sizes", help="project sizes: small, medium, large, huge (comma-separated)")
    group.add_argument("--llm", choices=["ollama", "openai_compatible"], help="the model that reviews projects: local (ollama) or hosted")
    group.add_argument("--model", dest="llm_model", help="LLM model name")
    group.add_argument("--base-url", dest="llm_base_url", help="LLM API address, e.g. https://api.groq.com/openai/v1")


def profile_overrides(args: argparse.Namespace) -> dict:
    overrides: dict = {}
    languages = getattr(args, "languages", None)
    if languages is not None:
        overrides["languages"] = [] if languages.strip().lower() == "any" else [x for x in languages.split(",") if x.strip()]
    if getattr(args, "only_these_languages", False):
        overrides["language_filter"] = "require"
    sizes = getattr(args, "sizes", None)
    if sizes:
        overrides["project_sizes"] = [x.strip().lower() for x in sizes.split(",") if x.strip()]
    return overrides


def llm_overrides(args: argparse.Namespace) -> dict:
    overrides: dict = {}
    if getattr(args, "llm", None):
        overrides["provider"] = args.llm
    if getattr(args, "llm_model", None):
        overrides["model"] = args.llm_model
    if getattr(args, "llm_base_url", None):
        overrides["base_url"] = args.llm_base_url
    return overrides


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docscout", description="Find open-source APIs with documentation gaps you can fix (REST first)."
    )
    parser.add_argument("--version", action="version", version=f"docscout {__version__}")
    parser.add_argument("--config", type=Path, help="path to a config.toml (default: the user config folder)")
    parser.add_argument("-v", "--verbose", action="store_true", help="show debug logging")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="set up DocScout (at most 3 questions)")
    p.add_argument("-y", "--yes", action="store_true", help="don't ask; save the current values plus any flags below")
    _add_profile_flags(p)
    p.set_defaults(func=_cmd_init)

    p = sub.add_parser("set", help="change settings without questions, e.g. set --languages go")
    _add_profile_flags(p)
    p.set_defaults(func=_cmd_set)

    p = sub.add_parser("profile", help="show what DocScout is looking for, in plain words")
    p.set_defaults(func=_cmd_profile)

    p = sub.add_parser("run", help="find projects with API docs gaps and write a report")
    p.add_argument("--limit", type=int, help="repos to check this time (default: [discovery] daily_repo_budget); 0 only reviews the projects waiting for the model")
    p.add_argument("--sources", help="comma-separated sources (default: [discovery] sources)")
    p.add_argument("--if-due", action="store_true", help=argparse.SUPPRESS)  # started by an earlier version's daily timer: does nothing
    _add_profile_flags(p)
    p.set_defaults(func=_cmd_run)

    p = sub.add_parser("status", help="a run in progress, the projects waiting for the model, and recent runs")
    p.set_defaults(func=_cmd_status)

    p = sub.add_parser("schedule", help="remove the daily timer that versions before 13 Dec 2026 could install")
    p.add_argument("action", choices=["uninstall"])
    p.add_argument("--dry-run", action="store_true", help="show what would change, without changing anything")
    p.set_defaults(func=_cmd_schedule)

    p = sub.add_parser("draft", help="a first message to the maintainers of a project you picked, for you to edit and post")
    p.add_argument("repo", help="OWNER/REPO or a GitHub URL")
    p.set_defaults(func=_cmd_draft)

    p = sub.add_parser("done", help="mark a project as done; it won't be reported again")
    p.add_argument("repo", help="OWNER/REPO or a GitHub URL")
    p.set_defaults(func=_cmd_mark, status="done")

    p = sub.add_parser("ignore", help="hide a project from future reports")
    p.add_argument("repo", help="OWNER/REPO or a GitHub URL")
    p.add_argument("--reason", help="why, e.g. \"not a REST API\" (kept for tuning DocScout)")
    p.set_defaults(func=_cmd_mark, status="ignored")

    p = sub.add_parser("score", help="analyze one OpenAPI spec file, Markdown file or repo (OWNER/REPO)")
    p.add_argument("target")
    _add_profile_flags(p)
    p.set_defaults(func=_cmd_score)

    p = sub.add_parser("discover", help="draw a sample of repos to label (stage M0)")
    _add_profile_flags(p)
    p.add_argument("--sample", type=int, default=60, help="how many gate-passing repos to collect (default 60)")
    p.add_argument("--csv", default="sample.csv", help="output CSV (default sample.csv)")
    p.add_argument("--sources", help="comma-separated sources (default: [discovery] sources)")
    p.add_argument("--seed", type=int, default=None, help="random seed, to reproduce a sample")
    p.set_defaults(func=_cmd_discover)

    p = sub.add_parser("eval", help="measure classifier accuracy on a labeled sample CSV")
    p.add_argument("csv")
    p.add_argument("--reclassify", action="store_true", help="re-run the current classifier on the labeled repos (data is cached after the first run)")
    p.add_argument("--llm", dest="with_llm", action="store_true", help="also measure the model's review on the labeled repos (about 45 s per repo on a small laptop; cached)")
    p.add_argument("--think", choices=["off", "borderline", "on"], help="thinking for --llm (default: [llm] think)")
    p.set_defaults(func=_cmd_eval)

    p = sub.add_parser("look", help="look at every listed pick and act on what changed (the website's runs between main runs)")
    p.set_defaults(func=_cmd_look)

    p = sub.add_parser("eval-claims", help="measure Gemma's help-request and claim answers on the labeled test set (live)")
    p.add_argument("path", nargs="?", default="tests/fixtures/m6/help_requests.json", help="the labeled help requests (default: the M6 test set)")
    p.add_argument("--claims", default="tests/fixtures/m6/claims.json", help="the labeled claims (default: the M6 test set)")
    p.add_argument("--part", choices=["all", "help", "claims"], default="all", help="which questions to measure (default: all)")
    p.set_defaults(func=_cmd_eval_claims)

    p = sub.add_parser("evidence", help="whether a pick's issues show its API docs gap costs users something (Gemma with tools; code decides)")
    p.add_argument("repos", nargs="*", metavar="OWNER/REPO", help="the projects to check")
    p.add_argument("--trial", nargs="?", const="", metavar="FILE", help="check the trial's projects, whose verdicts were settled by hand, as of 19 Nov 2026")
    p.add_argument("--only", action="append", metavar="OWNER/REPO", help="with --trial: only this project (repeatable)")
    p.add_argument("--as-of", metavar="YYYY-MM-DD", help="check the projects as they were at the end of that day; their inputs are saved and reused")
    p.add_argument("--fresh", action="store_true", help="with --as-of: gather the inputs again instead of reusing the saved ones")
    p.add_argument("--label", help='a name for the run, e.g. "before"')
    p.add_argument("--max-threads", type=int, help="threads to read at most for each project (default: [evidence] max_threads)")
    p.add_argument("--max-rounds", type=int, help="model calls at most for each thread (default: [evidence] max_rounds)")
    p.add_argument("--parallel", type=int, metavar="N", help="projects checked at a time (default: [evidence] parallel, 2); together they stay under the provider's tokens a minute")
    p.set_defaults(func=_cmd_evidence)

    p = sub.add_parser("bench-llm", help="measure LLM speed and memory on this machine")
    p.add_argument("--runs", type=int, default=3, choices=[1, 2, 3])
    p.add_argument("--provider", choices=["ollama", "openai_compatible"])
    p.add_argument("--model")
    p.add_argument("--base-url")
    p.set_defaults(func=_cmd_bench_llm)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        cfg = load_config(args.config, profile_overrides(args))
        if llm := llm_overrides(args):
            cfg.values["llm"].update(llm)
        return args.func(cfg, args)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
