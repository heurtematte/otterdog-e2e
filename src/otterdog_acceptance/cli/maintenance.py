"""``otterdog-acceptance report``, ``compare-runs``, ``targets``, ``scrub-artifacts`` and ``cache prune`` (SPEC 16):
local maintenance of the run artifacts, the target instances and the harness cache; none of them contacts GitHub.

scrub-artifacts registers the secret values of its environment first (register_environment_secrets: a separate scrub
process knows no secret of the session); cache prune never removes an entry whose lock a running session, export,
install or image build holds.
"""

from __future__ import annotations

import dataclasses
import logging
import os
import shutil
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import click

from otterdog_acceptance.cli.common import _echo, _echo_json, _handled, _settings, config_home, main
from otterdog_acceptance.redact import REDACTOR

if TYPE_CHECKING:
    from otterdog_acceptance.batch import InstanceInfo
    from otterdog_acceptance.redact import Redactor
    from otterdog_acceptance.shards import ShardLoad

logger = logging.getLogger(__name__)

PRUNABLE_CACHE_DIRS = ("run", "build", "src", "http-cache", "pycache")
# private exports of untrusted SUTs (removed by their session): cache prune only removes their unheld image locks
UNTRUSTED_CACHE_DIR = "untrusted"


# --- reports and cache ----------------------------------------------------------------------------------------------
@main.command()
@click.argument("directory", type=click.Path(file_okay=False, exists=True))
@_handled
def report(directory: str) -> None:
    """Print the summary of a run artifacts directory."""
    from otterdog_acceptance import report as report_module

    _echo(report_module.build_summary(Path(directory)))


@main.command("digest")
@click.argument("directories", metavar="DIRECTORY...", nargs=-1, type=click.Path(file_okay=False))
@click.option("--instance", default="", help="the instance of the session")
@click.option("--shard", default="", help="its shard (E2E_SHARD)")
@click.option("--lane", default="", help="the lane (E2E_LANE)")
@click.option("--sut", default="", help="the SUT spec, used when no run.json names the SUT")
@click.option("--session", default="", help="the outcome of the session step (success, failure, cancelled)")
@click.option("--github-notice", is_flag=True, help="print it as the GitHub Actions notice the dashboard reads")
@_handled
def digest_command(
    directories: tuple[str, ...],
    instance: str,
    shard: str,
    lane: str,
    sut: str,
    session: str,
    github_notice: bool,
) -> None:
    """Print the results digest of the run directories of one session (docs/nightly.md): the outcome counts, the SUT,
    the failed, errored and xpassed node ids with their known bugs, the known bugs of the xfailed items; never a
    failure text. Then its timings: the time of each tier, of the preparation and of each live or differential
    scenario. A missing directory counts nothing (a session that never started)."""
    from otterdog_acceptance import digest as digest_module

    meta = {"instance": instance, "shard": shard, "lane": lane, "sut": sut, "session": session}
    built = digest_module.build([Path(directory) for directory in directories], meta)
    if github_notice:
        _echo("\n".join(built.notices()))
        return
    timings = built.timings.lines() if built.timings else []
    _echo("\n".join([built.message(), *(["", *timings] if timings else [])]))


@main.command("compare-runs")
@click.argument("baseline", type=click.Path(file_okay=False, exists=True))
@click.argument("run_dir", metavar="RUN", type=click.Path(file_okay=False, exists=True))
@click.option("--json", "as_json", is_flag=True, help="print the comparison as JSON")
@_handled
def compare_runs(baseline: str, run_dir: str, as_json: bool) -> None:
    """Compare the outcome of every item of two runs of the same SUT: the check of a harness change.

    BASELINE and RUN are run artifacts directories, typically the same tier run by two harness revisions
    (``make harness-check``). With one otterdog on both sides, an item whose outcome changed can only come from the
    harness. Exit 0 when every item run by both has the same outcome, 1 when an outcome changed, 2 when the runs are
    not comparable (different SUTs or targets).
    """
    from otterdog_acceptance import compare_runs as compare_module

    comparison = compare_module.compare_runs(Path(baseline), Path(run_dir))
    if as_json:
        _echo_json(comparison.to_json())
    else:
        _echo(compare_module.render(comparison).rstrip("\n"))
    if not comparison.comparable:
        sys.exit(2)
    if comparison.changes:
        sys.exit(1)


def render_instances(instances: Sequence[InstanceInfo]) -> str:
    """Table of ``otterdog-acceptance targets``: instance, profile, shard, org and env file, a ``problem:`` line under
    the instances whose target cannot be loaded."""
    if not instances:
        return f"no target instance: no {config_home()}/<instance>.env file and no targets/<profile>.yaml"
    header = ("INSTANCE", "PROFILE", "SHARD", "ORG", "ENV FILE")
    rows = [
        (info.name, info.profile or "-", info.shard or "-", info.org or "-", info.env_file or "-") for info in instances
    ]
    widths = [max(len(row[index]) for row in (header, *rows)) for index in range(4)]
    lines = []
    for row, info in zip((header, *rows), (None, *instances), strict=True):
        lines.append(
            "  ".join(value.ljust(width) for value, width in zip(row[:4], widths, strict=True)) + f"  {row[4]}"
        )
        if info is not None and info.problem:
            lines.append(f"  problem: {info.problem}")
    return "\n".join(lines)


@main.command("targets")
@click.option("--json", "as_json", is_flag=True, help="print the instances as JSON")
@_handled
def targets_command(as_json: bool) -> None:
    """List the target instances: the env files ~/.config/otterdog-acceptance/<instance>.env and the profiles of
    targets/ (instance, profile, org, env file; read-only, nothing is contacted)."""
    from otterdog_acceptance.batch import list_instances

    instances = list_instances(_settings(), os.environ)
    if as_json:
        _echo_json([dataclasses.asdict(info) for info in instances])
    else:
        _echo(render_instances(instances))


def render_shards(loads: Sequence[ShardLoad], instances: Mapping[str, list[str]]) -> str:
    """Table of ``otterdog-acceptance shards``: per shard its profile, YAML scenarios and steps, live test functions,
    the instances that select it, then what it runs."""
    header = ("SHARD", "PROFILE", "SCENARIOS", "STEPS", "TESTS", "INSTANCES")
    rows = [
        (
            load.shard.name + (" (default)" if load.shard.default else ""),
            load.shard.profile,
            str(load.scenarios),
            str(load.steps),
            str(load.tests),
            ", ".join(instances.get(load.shard.name, [])) or "-",
        )
        for load in loads
    ]
    widths = [max(len(row[index]) for row in (header, *rows)) for index in range(len(header))]
    lines = [
        "  ".join(value.ljust(width) for value, width in zip(row, widths, strict=True)).rstrip()
        for row in (header, *rows)
    ]
    for load in loads:
        lines += ["", f"{load.shard.name}: {load.shard.description}"]
        domains = sorted({item.facts.domain for item in load.items if item.facts.domain})
        modules = sorted(item.name for item in load.items if item.tests)
        if domains:
            lines.append(f"  scenario domains: {', '.join(domains)}")
        if modules:
            lines.append(f"  test modules: {', '.join(modules)}")
    return "\n".join(lines)


@main.command("shards")
@click.option("--json", "as_json", is_flag=True, help="print the shards as JSON")
@_handled
def shards_command(as_json: bool) -> None:
    """Show the shards of scenarios/shards.yaml: which live items each test organization runs (the YAML scenarios and
    the live test modules), their sizes, and the instances whose env file selects each one (E2E_SHARD); read-only."""
    from otterdog_acceptance.batch import list_instances
    from otterdog_acceptance.shards import SHARDS_FILE, ShardError, load_shards, shard_loads, static_items

    settings = _settings()
    try:
        shards = load_shards(settings.project_root)
    except ShardError as exc:
        raise click.ClickException(str(exc)) from None
    if shards is None:
        raise click.ClickException(f"no {SHARDS_FILE} in {settings.project_root}")
    loads = shard_loads(shards, static_items(settings.project_root))
    instances: dict[str, list[str]] = {}
    for info in list_instances(settings, os.environ):
        if info.shard:
            instances.setdefault(info.shard, []).append(info.name)
    if as_json:
        _echo_json(
            [
                {
                    "shard": load.shard.name,
                    "profile": load.shard.profile,
                    "default": load.shard.default,
                    "description": load.shard.description,
                    "instances": instances.get(load.shard.name, []),
                    "scenarios": sorted(item.name for item in load.items if item.steps),
                    "steps": load.steps,
                    "modules": sorted(item.name for item in load.items if item.tests),
                    "tests": load.tests,
                }
                for load in loads
            ]
        )
    else:
        _echo(render_shards(loads, instances))


def register_environment_secrets(environ: Mapping[str, str], redactor: Redactor | None = None) -> int:
    """Register with the redactor (default REDACTOR) the values of the variables whose name matches SECRET_KEY_RE
    (``*_TOKEN``, ``*_SECRET``, ``*_PASSWORD``, ``*_TOTP_SEED``, ``*_PRIVATE_KEY``); returns how many were long enough
    to register. A separate scrub process (the CI scrub step) knows no secret of the session: without this, a leaked
    value that has no token shape (the web-UI password, a TOTP seed, a webhook secret) would pass the scan. A vault
    reference is resolved first (vaults.py): the scan needs the value, and fails closed when it cannot be read."""
    from otterdog_acceptance.redact import MIN_SECRET_LENGTH, SECRET_KEY_RE
    from otterdog_acceptance.vaults import VaultError, is_reference, resolve

    values = []
    for key, value in environ.items():
        if not SECRET_KEY_RE.search(key):
            continue
        if is_reference(value):
            try:
                value = resolve(value, environ)
            except VaultError as exc:
                raise click.ClickException(f"{key}: {exc} (the scan needs the value to find it)") from None
        if len(value) >= MIN_SECRET_LENGTH:
            values.append(value)
    (REDACTOR if redactor is None else redactor).add(*values)
    return len(values)


@main.command("scrub-artifacts")
@click.argument("directory", type=click.Path(file_okay=False))
@_handled
def scrub_artifacts(directory: str) -> None:
    """Scrub a run artifacts directory (exit 1 when leaks were found and removed).

    The secret values of the process environment (SECRET_KEY_RE names) are registered first, so the scan also finds
    leaked secrets that have no token shape.
    """
    from otterdog_acceptance import report as report_module

    logger.info("scrub: %d secret value(s) of the environment registered", register_environment_secrets(os.environ))
    leaks = report_module.scrub_artifacts(Path(directory), REDACTOR)
    for leak in leaks:
        _echo(f"removed file leaking a secret: {leak}", err=True)
    if leaks:
        sys.exit(1)
    _echo("no leak found")


def cache_sidecars(base: Path, name: str) -> list[Path]:
    """The sidecar files of the cache entry ``base/name``: its file lock ``<name>.lock`` (run scratch, source export,
    ``build/<label>-cli`` install), the image build lock ``<name>.image.lock`` and the export marker
    ``<name>.e2e-export.json`` (exact names: ``v1.2`` never owns the files of ``v1.2.1``)."""
    from otterdog_acceptance.sut.image import BUILD_LOCK_SUFFIX
    from otterdog_acceptance.sut.spec import EXPORT_MARKER_SUFFIX

    return [base / f"{name}{suffix}" for suffix in (".lock", BUILD_LOCK_SUFFIX, EXPORT_MARKER_SUFFIX)]


def prune_cache_dirs(cache_dir: Path, *, keep: int) -> list[Path]:
    """Keep the ``keep`` newest entries of run/, build/, src/, http-cache/ and pycache/ (their exact sidecar files,
    cache_sidecars, go too); an entry whose ``<name>.lock`` or ``<name>.image.lock`` is held right now (a running
    session, an export, an install or an image build) is never removed. The image build locks of untrusted SUTs
    (``untrusted/<label>.image.lock``) that nobody holds are removed as well."""
    from otterdog_acceptance.context import lock_held
    from otterdog_acceptance.sut.image import BUILD_LOCK_SUFFIX

    removed: list[Path] = []
    for sub in PRUNABLE_CACHE_DIRS:
        base = cache_dir / sub
        if not base.is_dir() or base.is_symlink():
            continue
        entries = [entry for entry in base.iterdir() if entry.is_dir() and not entry.is_symlink()]
        entries.sort(key=lambda entry: entry.stat().st_mtime, reverse=True)
        for entry in entries[keep:]:
            sidecars = cache_sidecars(base, entry.name)
            held = [path for path in sidecars if path.name.endswith(".lock") and lock_held(path)]
            if held:
                logger.warning("not pruning %s: %s is held (a running session or build)", entry, held[0].name)
                continue
            shutil.rmtree(entry)
            for sidecar in sidecars:
                if sidecar.is_file() or sidecar.is_symlink():
                    sidecar.unlink()
            removed.append(entry)
    untrusted = cache_dir / UNTRUSTED_CACHE_DIR
    if untrusted.is_dir() and not untrusted.is_symlink():
        for lock in sorted(untrusted.glob(f"*{BUILD_LOCK_SUFFIX}")):
            if (lock.is_file() and not lock.is_symlink()) and not lock_held(lock):
                lock.unlink()
                removed.append(lock)
    return removed


def prune_images(*, keep: int) -> list[str]:
    """Remove all but the ``keep`` newest images of the trusted and untrusted harness repositories."""
    from otterdog_acceptance import procs
    from otterdog_acceptance.sut.image import TRUSTED_IMAGE_REPO, UNTRUSTED_IMAGE_REPO, docker_available

    if not docker_available():
        return []
    removed = []
    for repository in (TRUSTED_IMAGE_REPO, UNTRUSTED_IMAGE_REPO):
        listing = procs.run(
            ["docker", "image", "ls", "--format", "{{.Repository}}:{{.Tag}}", repository], keep_home=True, timeout=60
        )
        tags = [line.strip() for line in listing.stdout.splitlines() if line.strip() and not line.endswith(":<none>")]
        for tag in tags[keep:]:  # docker lists the newest images first
            if procs.run(["docker", "image", "rm", tag], keep_home=True, timeout=120).returncode == 0:
                removed.append(tag)
    return removed


@main.group()
def cache() -> None:
    """Manage the harness cache."""


@cache.command("prune")
@click.option(
    "--keep", default=3, show_default=True, type=click.IntRange(min=0), help="number of recent builds/runs to keep"
)
@_handled
def cache_prune(keep: int) -> None:
    """Remove old builds, venvs, images and run scratch directories (never an entry whose lock a running session or
    build holds) and the unheld image build locks of untrusted SUTs."""
    removed = prune_cache_dirs(_settings().cache_dir, keep=keep)
    images = prune_images(keep=keep)
    for path in removed:
        _echo(f"removed {path}")
    for image in images:
        _echo(f"removed image {image}")
    _echo(f"pruned {len(removed)} cache entr{'y' if len(removed) == 1 else 'ies'} and {len(images)} image(s)", err=True)
