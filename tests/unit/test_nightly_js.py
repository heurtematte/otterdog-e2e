"""docs/assets/nightly.js, the nightly dashboard of the site: it renders data of the GitHub API and of the published
history as text only, and parses job names and digest notices like docs_nightly.py (checked through node when it is
installed)."""

from __future__ import annotations

import importlib
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "docs" / "assets" / "nightly.js"
NAMES = [
    "release:latest (repos) / e2e repos (release:latest, trusted)",
    "branch:main vs release:latest (free) / e2e free (branch:main, trusted)",
    "web-UI tier (release:latest) (org-level) / web-UI org-level (release:latest)",
    "web-UI tier branch:main (org-level) / web-UI org-level (branch:main)",
    "release:latest (free) / classify the SUT (no secrets)",
    "branch:main vs release:latest",
]
NOTICE_LINES = (
    "766 passed, 1 failed, 2 errors, 61 skipped, 42 xfailed, 1 xpassed",
    "sut: v1.8.0 89ab4aca6d1f",
    "shard: org-level",
    "seconds: 4058",
    "failed: tests/cli/test_scenarios.py::test_cli_scenario[cli.org.variable] · KB-096 · infra",
    "error: tests/webapp/test_boot.py::test_webapp_boot",
    "xpassed: tests/cli/test_scenarios.py::test_cli_scenario[cli.kb.fixed] · KB-012",
    "known bugs: KB-090 KB-096",
)
NOTICE = "\n".join(NOTICE_LINES)


@pytest.fixture(scope="module")
def nightly() -> Iterator[Any]:
    """docs_nightly.py, at the root of the repository."""
    sys.path.insert(0, str(ROOT))
    try:
        yield importlib.import_module("docs_nightly")
    finally:
        sys.path.remove(str(ROOT))


def node(code: str) -> Any:
    """Run ``code`` in node with the module's API as ``api``; its JSON output."""
    binary = shutil.which("node")
    if binary is None:
        pytest.skip("node is not installed")
    program = f"const api = require({json.dumps(str(SCRIPT))});\nprocess.stdout.write(JSON.stringify(({code})));"
    result = subprocess.run([binary, "-e", program], capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_strings_are_rendered_as_text_only() -> None:
    """No HTML sink: API and history strings never become markup; links only to github.com."""
    script = SCRIPT.read_text(encoding="utf-8")
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert sink not in script, sink
    assert 'href.startsWith("https://github.com/")' in script


def test_the_page_sends_no_credential() -> None:
    """No token, no cookie: the API reads no browser session, the page reads it anonymously."""
    script = SCRIPT.read_text(encoding="utf-8")
    assert "Authorization" not in script and "credentials" not in script
    assert "token" not in script.split("\n", 4)[4].lower()


def test_the_page_polls_within_the_unauthenticated_limit() -> None:
    """At most one job list every 3 minutes and one run list every 10 (60 requests per hour per IP address)."""
    script = SCRIPT.read_text(encoding="utf-8")
    jobs = re.search(r"const JOBS_INTERVAL = (\d+) \* 1000;", script)
    runs = re.search(r"const RUNS_INTERVAL = (\d+) \* 1000;", script)
    assert jobs and runs and int(jobs.group(1)) >= 180 and int(runs.group(1)) >= 600
    assert "document.hidden" in script, "no polling in a hidden tab"


def test_job_names_parse_like_docs_nightly(nightly: Any) -> None:
    """parseJobName of nightly.js and parse_job_name of docs_nightly.py agree."""
    found = node(f"{json.dumps(NAMES)}.map((name) => api.parseJobName(name))")
    expected = [nightly.parse_job_name(name) for name in NAMES]
    assert [[item["lane"], item["label"], item["job"]] if item else None for item in found] == [
        list(item) if item else None for item in expected
    ]


def test_notices_parse_like_docs_nightly(nightly: Any) -> None:
    """parseNotice of nightly.js and parse_notice of docs_nightly.py read the same digest."""
    found = node(f"api.parseNotice({json.dumps(NOTICE)})")
    expected = nightly.parse_notice(NOTICE)
    assert found["counts"] == expected["counts"]
    assert found["problems"] == expected["problems"]
    assert found["known_bugs"] == expected["known_bugs"] == ["KB-090", "KB-096"]
    assert (found["sut"], found["shard"], found["seconds"]) == (expected["sut"], expected["shard"], 4058)
    assert node('api.parseNotice("no digest")') is None


def test_cells_prefer_the_session_job() -> None:
    """One cell per lane and shard: the session job over its classification, the instance mapped to its shard, a
    matrix job skipped as a whole marks its lane."""
    jobs = [
        {"name": "release:latest (free) / classify the SUT (no secrets)", "conclusion": "success"},
        {"name": "release:latest (free) / e2e free (release:latest, trusted)", "status": "in_progress"},
        {"name": "branch:main vs release:latest (${{ fromJSON(vars.X)[matrix.target] }})", "conclusion": "skipped"},
    ]
    found = node(
        f"(() => {{ const cells = api.cellsOf({json.dumps(jobs)}, {{free: 'repos'}});"
        " return {lanes: [...cells.lanes].map(([lane, row]) => [lane, [...row].map(([shard, job]) =>"
        " [shard, job.name, api.stateOf(job)])]), skipped: [...cells.skipped]}; })()"
    )
    assert found == {
        "lanes": [["release:latest", [["repos", jobs[1]["name"], "running"]]]],
        "skipped": ["branch:main vs release:latest"],
    }


def test_web_ui_sessions_are_cells_of_the_lane_of_their_sut() -> None:
    """The web-UI tier of a SUT ("web-UI tier branch:main") is a column of the lane of that SUT ("web-UI <shard>"),
    live and in the history (older runs included); a web-UI matrix skipped as a whole marks the web-UI columns."""
    jobs = [
        {"name": "release:latest (org-level) / e2e org-level (release:latest, trusted)", "conclusion": "success"},
        {"name": "web-UI tier release:latest (org-level) / web-UI org-level (release:latest)", "conclusion": "success"},
        {"name": "web-UI tier branch:main (org-level) / web-UI org-level (branch:main)", "status": "in_progress"},
        {"name": "web-UI tier ${{ matrix.sut }} (${{ fromJSON(vars.X)[matrix.target] }})", "conclusion": "skipped"},
    ]
    found = node(
        f"(() => {{ const cells = api.cellsOf({json.dumps(jobs)}, {{}});"
        " return {lanes: [...cells.lanes].map(([lane, row]) => [lane, [...row].map(([shard, job]) =>"
        " [shard, job.name])]), skipped: [...cells.skipped]}; })()"
    )
    assert found == {
        "lanes": [
            ["release:latest", [["org-level", jobs[0]["name"]], ["web-UI org-level", jobs[1]["name"]]]],
            ["branch:main vs release:latest", [["web-UI org-level", jobs[2]["name"]]]],
        ],
        "skipped": ["web-UI"],
    }
    runs = [
        {
            "id": 1,
            "jobs": [
                {"lane": "web-UI tier release:latest", "shard": "org-level", "job": "web-UI org-level (latest)"},
                {"lane": "release:latest", "shard": "repos", "job": "e2e repos (release:latest, trusted)"},
            ],
        }
    ]
    placed = node(f"api.placeRuns({json.dumps(runs)})")
    assert [(job["lane"], job["shard"], job["job"]) for job in placed[0]["jobs"]] == [
        ("release:latest", "web-UI org-level", "web-UI org-level (latest)"),
        ("release:latest", "repos", "e2e repos (release:latest, trusted)"),
    ]
    assert placed[0]["id"] == 1 and runs[0]["jobs"][0]["lane"] == "web-UI tier release:latest", "a copy"
    assert node('api.placeOf("web-UI tier tag:v1.7.0", "free")') == {"lane": "tag:v1.7.0", "shard": "web-UI free"}


def test_counts_and_durations() -> None:
    """The text of a cell."""
    found = node(
        "[api.countsText({passed: 766, failed: 1, error: 0, skipped: 61, xfailed: 42, xpassed: 0}),"
        " api.duration(4058), api.duration(65), api.duration(12), api.stateOf(null),"
        " api.stateOf({status: 'completed', conclusion: 'timed_out'})]"
    )
    assert found == [
        "766 passed · 1 failed · 42 xfailed · 61 skipped",
        "1h 07m",
        "1m 05s",
        "12 s",
        "waiting",
        "failure",
    ]


TIMINGS = "tier: offline 919 787\ntier: cli 3798 21\nprepare: 39\nscenario: 161 failed cli.org.secret\nmore: 2"


def test_timings_parse_like_docs_nightly(nightly: Any) -> None:
    """The title of the timings notices is digest.py's; parseTimings reads their tiers and preparation like
    parse_timings (the per-scenario lines are for the scenario explorer)."""
    from otterdog_acceptance import digest

    assert f'const TIMINGS_TITLE = "{digest.TIMINGS_TITLE}";' in SCRIPT.read_text(encoding="utf-8")
    found = node(f"api.parseTimings({json.dumps([TIMINGS, 'tier: <b> 1 1'])})")
    expected = nightly.parse_timings([TIMINGS])
    assert found["tiers"] == expected["tiers"] and found["prepare"] == expected["prepare"] == 39
    assert node(f"api.timingsText(api.parseTimings({json.dumps([TIMINGS])}))") == (
        "prepare 39 s · offline 15m 19s · cli 1h 03m"
    )
    assert node('api.parseTimings(["no timings", 3])') is None


def test_the_timeline_places_the_sessions_of_a_run() -> None:
    """Bars in percent of the span from the start of the run to the last end (now for a running job), hour marks on
    UTC; a job that never started has no bar."""
    entries = [
        {"started_at": "2026-11-29T10:00:00Z", "completed_at": "2026-11-29T12:00:00Z"},
        {"started_at": "2026-11-29T12:00:00Z", "completed_at": None},
        {"started_at": None, "completed_at": None},
    ]
    found = node(
        f"(() => {{ const g = api.ganttOf({json.dumps(entries)}, '2026-11-29T10:00:00Z',"
        " Date.parse('2026-11-29T14:00:00Z'));"
        " return {ticks: g.ticks, bars: g.bars.map((b) => [b.left, b.width, b.seconds])}; })()"
    )
    assert found["bars"] == [[0, 50, 7200], [50, 50, 7200]]
    assert [tick["label"] for tick in found["ticks"]] == [f"{h:02d}:{m:02d}" for h in range(10, 15) for m in (0, 30)][
        :-1
    ]
    assert found["ticks"][2] == {"left": 25, "label": "11:00"}, "at most 8 steps: every 30 minutes over 4 hours"
    assert node("api.ganttOf([{started_at: null}], null, 0)") is None


def test_typical_durations_are_medians_of_finished_sessions() -> None:
    """Per lane and shard the median of the finished sessions (a cancelled one does not count), per run the median
    span from its creation to its last end (cancelled runs left out)."""
    runs = [
        {
            "created_at": "2026-11-29T10:00:00Z",
            "conclusion": "failure",
            "jobs": [
                {
                    "lane": "release:latest",
                    "shard": "repos",
                    "conclusion": "success",
                    "started_at": "2026-11-29T10:00:00Z",
                    "completed_at": "2026-11-29T11:00:00Z",
                },
                {
                    "lane": "release:latest",
                    "shard": "webapp",
                    "conclusion": "cancelled",
                    "started_at": "2026-11-29T10:00:00Z",
                    "completed_at": "2026-11-29T13:00:00Z",
                },
            ],
        },
        {
            "created_at": "2026-11-28T10:00:00Z",
            "conclusion": "success",
            "jobs": [
                {
                    "lane": "release:latest",
                    "shard": "repos",
                    "conclusion": "failure",
                    "started_at": "2026-11-28T10:00:00Z",
                    "completed_at": "2026-11-28T12:00:00Z",
                },
            ],
        },
        {"created_at": "2026-11-27T10:00:00Z", "conclusion": "cancelled", "jobs": []},
    ]
    found = node(
        f"(() => {{ const t = api.typicalDurations({json.dumps(runs)});"
        " return {cells: [...t.cells], run: t.run}; })()"
    )
    assert found == {
        "cells": [["release:latest\nrepos", {"median": 5400, "count": 2}]],
        "run": {"median": 9000, "count": 2},
    }
    assert node("[api.median([3, 1, 2]), api.median([4, 1]), api.median([])]") == [2, 2.5, None]
