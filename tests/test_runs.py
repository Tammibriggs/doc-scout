"""Runs you start: one at a time, carrying on after a cut-off run or a lost connection, the search
cursors that continue from one run to the next, ``docscout status``, and removing the daily timer
that versions before 13 Dec 2026 could install (stage M3's schedule, removed then)."""

import os
import subprocess
import sys
from datetime import timedelta, timezone

import httpx
import pytest
from test_report_pipeline import RunGitHub, fake_sources

from docscout.run import lock, old_timer, pipeline
from docscout.run.status import status_report
from docscout.settings.config import Config, load_defaults
from docscout.run.db import Store
from docscout.find.sources import code_search, repo_search

UTC = timezone.utc


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setenv("DOCSCOUT_GITHUB_TOKEN", "test-token")
    values = load_defaults()
    values["report"]["dir"] = str(tmp_path / "reports")
    values["report"]["min_effort_units"] = 1  # the sample spec has 4 operations; the size cutoff has its own test
    return Config(values=values, path=None, secrets_path=tmp_path / "secrets.env")


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "docscout.db")
    yield s
    s.close()


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The user folders in tmp_path (config, with the systemd units, and data), and a token."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setenv("DOCSCOUT_GITHUB_TOKEN", "test-token")
    return tmp_path


def add_run(store, when, *, status, analyzed, run_limit=60, started_by="you"):
    run_id = store.start_run(when, run_limit=run_limit, started_by=started_by)
    store.finish_run(run_id, when, status=status, analyzed=analyzed, new_items=0, api_calls=0)


# ---------------------------------------------------------------------- carrying on after a run that stopped


def test_a_cut_off_run_is_marked_by_the_next_one_and_its_findings_still_reported(cfg, store, tmp_path, now, monkeypatch):
    monkeypatch.setattr(pipeline, "source_candidates", fake_sources("org/spec-app"))
    real_render = pipeline.render
    monkeypatch.setattr(pipeline, "render", lambda *a: (_ for _ in ()).throw(SystemExit("power cut")))
    with pytest.raises(SystemExit):
        pipeline.run(RunGitHub(), cfg, store, now, limit=60, sources=["repo_search"])
    cut = store.recent_runs(1)[0]
    assert cut["status"] == "running" and cut["analyzed"] == 1  # progress was saved as it went

    monkeypatch.setattr(pipeline, "render", real_render)
    later = now + timedelta(minutes=30)
    assert store.close_stale_runs(later) == 1  # what docscout run does first, holding the lock
    result = pipeline.run(RunGitHub(), cfg, store, later, limit=60, sources=["repo_search"])
    earlier = store.recent_runs(2)[1]
    assert earlier["status"] == "partial" and "stopped before finishing" in earlier["error"]
    assert [f.full_name for f in result.findings] == ["org/spec-app"]
    assert "org/spec-app" in (tmp_path / "reports" / "latest.md").read_text()


def test_losing_the_connection_mid_run_stops_it_without_skipping_repos(cfg, store, now, monkeypatch):
    class Drops(RunGitHub):
        def list_closed_pulls(self, name):
            if name == "org/second":
                raise httpx.ConnectError("network is unreachable")
            return super().list_closed_pulls(name)

    monkeypatch.setattr(pipeline, "source_candidates", fake_sources("org/spec-app", "org/second", "org/third"))
    result = pipeline.run(Drops(), cfg, store, now, limit=60, sources=["repo_search"])
    assert result.status == "partial" and result.summary.stopped_early == pipeline.CONNECTION_LOST
    assert store.repo("org/second") is None and store.repo("org/third") is None  # the next run checks them
    assert [f.full_name for f in result.findings] == ["org/spec-app"]  # what it found is still reported


# ---------------------------------------------------------------------- docscout status


def test_status_lists_the_recent_runs_in_plain_words(cfg, store, now, monkeypatch):
    assert status_report(store, cfg, now, running=False, tz=UTC) == "No runs yet."
    add_run(store, now, status="partial", analyzed=20)
    assert status_report(store, cfg, now, running=False, tz=UTC) == "Recent runs:\n  12 Oct 12:00  you       partial   20 repos   0 new"
    store.start_run(now)  # a run left behind by a killed process
    assert status_report(store, cfg, now, running=False, tz=UTC).splitlines()[1] == "  12 Oct 12:00  you       cut off    0 repos   0 new"
    monkeypatch.setattr(store, "count_waiting", lambda now, min_score: 3)
    assert status_report(store, cfg, now, running=True, tz=UTC).splitlines()[:5] == [
        "A run is in progress right now.",
        "Waiting for Gemma's review: 3 projects. `docscout run --limit 0` reviews them.",
        "",
        "Recent runs:",
        "  12 Oct 12:00  you       running    0 repos   0 new",
    ]


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the user folders come from the XDG variables on Linux")
def test_status_says_when_an_earlier_versions_timer_is_still_installed(home, capsys):
    from docscout import cli

    assert cli.main(["status"]) == 0
    first = capsys.readouterr().out
    assert "No runs yet." in first and "timer" not in first
    units = home / "config" / "systemd" / "user"
    units.mkdir(parents=True)
    (units / old_timer.TIMER).write_text("[Unit]\n")
    assert cli.main(["status"]) == 0
    assert "The daily timer of an earlier version is still installed" in capsys.readouterr().out


# ---------------------------------------------------------------------- the daily timer of earlier versions


def test_run_if_due_from_an_earlier_versions_timer_does_nothing(home, capsys):
    from docscout import cli

    assert cli.main(["--config", str(home / "config.toml"), "run", "--if-due"]) == 0
    assert "DocScout no longer runs by itself" in capsys.readouterr().err
    assert not (home / "data").exists()  # no run and no database


def test_schedule_uninstall_removes_the_timer_of_an_earlier_version(tmp_path):
    units, calls = tmp_path / "units", []
    assert old_timer.uninstall(directory=units, systemctl=calls.append) == ["No daily timer is installed; there's nothing to remove."]
    units.mkdir()
    for name in (old_timer.TIMER, old_timer.SERVICE):
        (units / name).write_text("[Unit]\n")
    preview = old_timer.uninstall(dry_run=True, directory=units, systemctl=calls.append)
    assert preview[0] == "Would run: systemctl --user disable --now docscout.timer" and len(preview) == 4
    assert calls == [] and len(old_timer.installed(units)) == 2  # a dry run changes nothing
    assert old_timer.uninstall(directory=units, systemctl=calls.append) == ["Removed docscout.timer and docscout.service. Your reports and history are kept."]
    assert calls == [["disable", "--now", "docscout.timer"], ["daemon-reload"]] and old_timer.installed(units) == []


def test_schedule_uninstall_from_the_command_line(home, capsys):
    from docscout import cli

    units = home / "config" / "systemd" / "user"
    units.mkdir(parents=True)
    (units / old_timer.TIMER).write_text("[Unit]\n")
    assert cli.main(["--config", str(home / "config.toml"), "schedule", "uninstall", "--dry-run"]) == 0
    assert f"Would delete {units / old_timer.TIMER}" in capsys.readouterr().out and (units / old_timer.TIMER).exists()
    with pytest.raises(SystemExit):
        cli.main(["schedule", "install"])  # only uninstall is left


# ---------------------------------------------------------------------- the lock


def test_only_one_run_at_a_time(tmp_path):
    path = tmp_path / "run.lock"
    with lock.hold(path):
        assert lock.is_held(path)
        with pytest.raises(lock.Busy):
            with lock.hold(path):
                pass
    assert not lock.is_held(path)


@pytest.mark.skipif(os.name == "nt", reason="kill -9 is tested on Unix; Windows comes in M5")
def test_a_killed_run_never_blocks_the_next_one(tmp_path):
    path = tmp_path / "run.lock"
    holder = "import sys, time\nfrom pathlib import Path\nfrom docscout.run import lock\nheld = lock.hold(Path(sys.argv[1]))\nheld.__enter__()\nprint('held', flush=True)\ntime.sleep(60)\n"
    proc = subprocess.Popen([sys.executable, "-c", holder, str(path)], stdout=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip() == "held"
        assert lock.is_held(path)
    finally:
        proc.kill()  # SIGKILL: no cleanup code runs
        proc.wait()
    assert not lock.is_held(path)


# ---------------------------------------------------------------------- the search cursor


class SearchGitHub:
    def __init__(self, results):
        self.results = results  # query word -> repo names
        self.searched = []

    def search_repos(self, query, *, page=1, per_page=100, sort="updated"):
        word = query.split()[0]
        self.searched.append((word, page, sort))
        names = self.results[word]
        items = names[(page - 1) * per_page : page * per_page]
        return len(names), [{"full_name": n} for n in items]


def test_repo_search_moves_on_through_pages_and_slices_across_days(store, now, monkeypatch):
    monkeypatch.setattr(repo_search, "PER_PAGE", 2)
    gh = SearchGitHub({"topic:a": ["a1", "a2", "a3", "a4", "a5"], "topic:b": ["b1"]})
    slices = repo_search.all_slices(["topic:a", "topic:b"], [[20, 200]])

    def day(n, take):
        stream = repo_search.sweep(gh, slices, store, per_run=1, pushed_within_days=60, today=now.date(), now=now + timedelta(days=n))
        return [c.full_name for _, c in zip(range(take), stream)]

    assert day(0, 3) == ["a1", "a2", "a3"]  # page 1 handed out in full, page 2 started
    assert store.slice_position(slices[0].key)[:2] == (2, 0)
    assert day(1, 5) == ["b1"]  # the least recently used slice comes next
    assert day(2, 9) == ["a3", "a4", "a5"]  # continues from page 2, then starts over
    assert store.slice_position(slices[0].key)[:2] == (1, 1)
    assert {sort for _, _, sort in gh.searched} == {"stars"}  # stable pages from one day to the next


def test_each_run_uses_the_cursor(cfg, store, now, monkeypatch):
    from docscout.analyze import apitypes
    from docscout.find.discover import source_candidates

    seen = []
    monkeypatch.setattr(repo_search, "sweep", lambda *a, **k: iter(seen.append(k["per_run"]) or []))
    monkeypatch.setattr(code_search, "sweep", lambda gh, names, bands, cursor, **k: iter(seen.append((len(names), len(bands), k["per_run"])) or []))
    for source in ("repo_search", "code_search"):
        list(source_candidates(source, None, cfg, None, now.date(), apitypes.enabled_types(cfg["api_types"]), cursor=store, now=now))
    assert seen == [4, (4, 4, 8)]  # 4 file names in 4 size bands to start from, 8 bands a run


class CodeSearchGitHub:
    """Code search over files of known sizes, plus the batched GraphQL look-up of each page's repos."""

    def __init__(self, files, gone=(), fail_batches=False):
        self.files, self.gone, self.fail_batches = files, set(gone), fail_batches  # file name -> [(repo, size)]
        self.searched = []

    def search_code(self, query, *, page=1, per_page=100):
        import re

        name = re.search(r"filename:(\S+)", query).group(1)
        low, high = map(int, re.search(r"size:(\d+)\.\.(\d+)$", query).groups())
        self.searched.append((name, low, high, page))
        repos = [repo for repo, size in self.files[name] if low <= size <= high]
        items = repos[(page - 1) * per_page : page * per_page]
        return len(repos), [{"repository": {"full_name": n.lstrip("~"), "fork": n.startswith("~")}} for n in items]

    def graphql_batch(self, query):
        import re

        from docscout.find.github import GitHubError

        if self.fail_batches:
            raise GitHubError(502, "Bad gateway")
        data, missing = {}, set()
        for alias, owner, name in re.findall(r'(r\d+): repository\(owner: "([^"]+)", name: "([^"]+)"\)', query):
            if f"{owner}/{name}" in self.gone:
                data[alias] = None
                missing.add(alias)
            else:
                data[alias] = {"stargazerCount": 42, "isArchived": False, "isFork": False, "pushedAt": "2026-11-01T00:00:00Z", "licenseInfo": {"spdxId": "MIT"}}
        return data, missing


def bands(store):
    import json

    return [tuple(b) for b in json.loads(store.get_state(code_search.STATE_KEY))["bands"]]


def test_code_search_size_bands():
    assert code_search.size_range("<5000") == (0, 4999)
    assert code_search.size_range("5000..20000") == (5000, 20000)
    assert code_search.size_range(">100000") == (100001, 393216)  # nothing bigger is indexed
    assert code_search.start_bands(["a.yaml"], ["<10"])[0].query == "filename:a.yaml size:0..9"
    start = code_search.start_bands(["a.yaml", "b.json"], ["<10", "10..20"])
    assert [(b.filename, b.low) for b in start] == [("a.yaml", 10), ("b.json", 10), ("a.yaml", 0), ("b.json", 0)]  # largest first


def test_code_search_works_through_its_bands_in_turn(store, now, monkeypatch):
    monkeypatch.setattr(code_search, "PER_PAGE", 2)
    gh = CodeSearchGitHub({"a.yaml": [("o/a1", 5), ("~o/fork", 5), ("o/a2", 5), ("o/gone", 5), ("o/a3", 5)], "b.yaml": [("o/b1", 5)]}, gone={"o/gone"})

    def run(n, take):
        stream = code_search.sweep(gh, ["a.yaml", "b.yaml"], ["<10"], store, per_run=1, now=now + timedelta(days=n))
        return [c for _, c in zip(range(take), stream)]

    first = run(0, 2)
    assert [c.full_name for c in first] == ["o/a1", "o/a2"]  # the fork is skipped; page 2 started
    assert first[0].meta["stargazers_count"] == 42 and first[0].meta["license"] == {"spdx_id": "MIT"}  # in REST's field names
    assert store.slice_position("code:filename:a.yaml size:0..9")[:2] == (2, 0)
    assert [c.full_name for c in run(1, 9)] == ["o/a2", "o/a3"]  # a band being read stays first (the gone repo is dropped)
    assert bands(store) == [("b.yaml", 0, 9), ("a.yaml", 0, 9)] and store.slice_position("code:filename:a.yaml size:0..9")[:2] == (1, 1)
    assert [c.full_name for c in run(2, 9)] == ["o/b1"]  # a finished band goes to the back
    assert [c.full_name for c in run(3, 1)] == ["o/a1"]  # and starts over


def test_a_band_with_more_results_than_a_search_returns_is_split_until_each_part_can_be_read(store, now, monkeypatch):
    monkeypatch.setattr(code_search, "PER_PAGE", 2)
    monkeypatch.setattr(code_search, "MAX_RESULTS", 4)
    gh = CodeSearchGitHub({"a.yaml": [(f"o/r{size}", size) for size in range(7)]})

    def run(per_run=1):
        return [c.full_name for c in code_search.sweep(gh, ["a.yaml"], ["<8"], store, per_run=per_run, now=now)]

    assert run() == ["o/r0", "o/r1", "o/r2", "o/r3"]  # 7 results in 0..7: split, and the lower half read
    assert bands(store) == [("a.yaml", 4, 7), ("a.yaml", 0, 3)]  # the upper half waits its turn
    assert run() == ["o/r4", "o/r5", "o/r6"]
    gh.files["a.yaml"] += [(f"o/s{k}", 6) for k in range(4)]  # a band grows past what a search returns
    assert run(per_run=2) == ["o/r0", "o/r1", "o/r2", "o/r3", "o/r4", "o/r5"]
    assert bands(store)[-2:] == [("a.yaml", 0, 3), ("a.yaml", 4, 5)] and bands(store)[0] == ("a.yaml", 6, 7)
    list(code_search.sweep(gh, ["a.yaml"], ["<16"], store, per_run=1, now=now))  # new settings start the queue again
    assert bands(store) == [("a.yaml", 4, 7), ("a.yaml", 8, 15), ("a.yaml", 0, 3)]  # 0..15 split twice


def test_code_search_carries_on_when_github_cant_answer_the_look_up(store, now):
    gh = CodeSearchGitHub({"a.yaml": [("o/a1", 5), ("o/a2", 5)]}, fail_batches=True)
    found = list(code_search.sweep(gh, ["a.yaml"], ["<10"], store, per_run=1, now=now))
    assert [c.full_name for c in found] == ["o/a1", "o/a2"]
    assert "stargazers_count" not in found[0].meta  # so the run fetches each repo, as before
