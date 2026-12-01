"""Policies of the webapp (coverage area ``policies``): definitions and macos_large_runners.

Facts verified in otterdog main 9bdeb75 (identical in v1.6.1), the removal of dependency_track_upload in v1.9.0:

* definitions: global ``policies/*.yml`` of the configs repo (one per type, read by /internal/init and by the push
  handler of the org config repo) and org ``otterdog/policies/*.yml`` of the config repo, fetched by FetchPoliciesTask
  on /internal/init and on a push to config repo main touching that directory; an org policy is merged over the
  global one of its type (Policy.merge, policies/__init__.py:42-55): path from the org file, name and description from
  the org file when it sets them, macos ``allowed`` from the org config. FetchPoliciesTask only catches
  ValueError/RuntimeError (tasks/fetch_policies.py:70-85): a file without ``type`` or ``config`` (KeyError) fails the
  whole task (W-POL-LOAD-MALFORMED). The project page /projects/<project> lists the org's policies (tab
  ``policy-<n>`` named by the type: name, Reference link, config, the org's counters);
* macos_large_runners: a ``workflow_job`` ``queued`` delivery is evaluated inside the webhook handler
  (webhook/__init__.py:351-385): jobs whose labels start with ``macos`` and end with ``large`` are cancelled through
  the API unless ``allowed``; counters total_workflow_jobs (every queued job), permitted_on_restricted_runners and
  cancelled_on_restricted_runners are summed over the orgs on /admin/policies;
* eclipse-csi/otterdog#944 (squash ee60e69, v1.9.0) removed the dependency_track_upload policy (SBOM uploads to
  Dependency-Track), its UploadSBOMTask and the workflow_run hook: a dependency_track_upload file still lying in a
  configs or config repository "fails to parse, the error is logged" and the other policies load. The battery tested
  the upload itself (W-POL-SBOM, with a Dependency-Track mock) until v1.9.0 became release:latest.

W-POL-LOAD: global policies load on init, org policies on push and merge over them, removing the org file restores the
global values; on a webapp without the dependency_track_upload type, global and org files of that type are ignored (no
card) and never keep the macos policy from loading.
W-POL-LOAD-MALFORMED (KB-069): a policy file without ``type`` must not keep the valid policies from loading
(non-strict xfail, scoped to PolicyLoadingError).
W-POL-MACOS: a job on macos-latest-large is cancelled by the App while the policy disallows it and only counted while
it allows it (the harness cancels it then); never dispatched where larger runners exist (they would bill).

Definitions, workflow runs and run repositories are removed by the ``blueprints`` fixture and the webapp_case teardown.
"""

from __future__ import annotations

import json
import re
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from otterdog_acceptance import waiting
from otterdog_acceptance.blueprints import GLOBAL, POLICY, PolicyDefinition
from otterdog_acceptance.config_repo import DeliveryTimeoutError, check_forwarded
from otterdog_acceptance.webapp.api import HtmlNode, parse_html

if TYPE_CHECKING:
    from conftest import WebappScenario
    from otterdog_acceptance.blueprints import BlueprintHelper
    from otterdog_acceptance.webhooks.relay import DeliveryRelay, RelayedDelivery

pytestmark = [pytest.mark.webapp]

DATA_DIR = Path(__file__).resolve().parent / "data" / "policies"
MACOS = "macos_large_runners"
REMOVED = "dependency_track_upload"  # the policy type removed by otterdog#944 (v1.9.0)
FETCH_POLICIES = "FetchPoliciesTask"
TOTAL, PERMITTED, CANCELLED = (
    "total_workflow_jobs",
    "permitted_on_restricted_runners",
    "cancelled_on_restricted_runners",
)
# the policy type removed by eclipse-csi/otterdog#944 (squash ee60e69 in v1.9.0, and the head of the pull request): a
# webapp built from a source without this file has no dependency_track_upload policy
REMOVED_POLICY_SOURCE = "otterdog/webapp/policies/dependency_track_upload.py"
FEATURE_944 = ("ee60e6982a05ace344e02960d1d321fb4156e526", "bdcf4e5bb3d6d2f486f324088a2443cb85cfaa7d")
REFERENCES_944_LOAD = [
    {
        "pr": 944,
        "note": (
            "'chore(webapp): remove the dependency_track_upload policy' (squash ee60e69, v1.9.0): a global or org "
            "dependency_track_upload file no longer loads (unknown policy type, logged) and its card disappears; must "
            "not change: the macos_large_runners policy next to it loads and merges, the fetch finishes"
        ),
    }
]
CLOCK_SKEW = timedelta(seconds=60)
# budgets (seconds)
DELIVERY_TIMEOUT = 300.0
LOAD_TIMEOUT = 240.0
COUNTER_TIMEOUT = 180.0
LONG_TIMEOUT = 2700


class PolicyLoadingError(AssertionError):
    """One malformed policy file kept the valid policies of the org from loading (W-POL-LOAD-MALFORMED, KB-069)."""


# --- helpers --------------------------------------------------------------------------------------------------------
def _data(file_name: str, /, **values: str) -> str:
    """tests/webapp/data/policies/<name> with its ``@KEY@`` placeholders replaced."""
    text = (DATA_DIR / file_name).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace(f"@{key.upper()}@", value)
    leftover = re.findall(r"@[A-Z]+@", text)
    assert not leftover, f"unreplaced placeholders {leftover} in {file_name}"
    return text


def _skip_if_foreign_global(bp: BlueprintHelper, *types: str) -> None:
    """Skip when the configs repo holds a global policy of ``types`` that this test did not write (another owner's, or
    a leftover of an earlier test of this run): org policies merge over it, so its values would leak into this
    test."""
    for path, text in bp.listing(POLICY, GLOBAL).items():
        if (bp.configs_repo, path) in bp.written:
            continue
        try:
            document = yaml.safe_load(text)
        except yaml.YAMLError:
            continue
        if isinstance(document, dict) and document.get("type") in types:
            pytest.skip(f"{bp.configs_repo}/{path} defines a foreign global {document.get('type')} policy")


def _removed_type_ignored(s: WebappScenario) -> bool:
    """Whether the webapp under test no longer has the dependency_track_upload policy (#944): from the source the
    compose stack was built from, else from the ancestry of FEATURE_944; False when unknown."""
    has_source = s.webapp_source_has(REMOVED_POLICY_SOURCE)
    if has_source is not None:
        return not has_source
    return s.webapp_includes_any(FEATURE_944) is True


def _blob_url(org: str, repo: str, path: str) -> str:
    """URL of a definition file as otterdog records it (global paths always name main: utils.py:255)."""
    return f"https://github.com/{org}/{repo}/blob/main/{path}"


def _project_page(s: WebappScenario, bp: BlueprintHelper) -> str:
    """HTML of /projects/<project> (rendered from the webapp database)."""
    return s.api.get(f"/projects/{urllib.parse.quote(bp.project_name(), safe='')}").text


def _card(pane: HtmlNode | None) -> dict[str, str] | None:
    """name (first card title), path (the Reference link) and config text of a policy pane."""
    if pane is None:
        return None
    titles = [node.text() for node in pane.iter("h3") if node.has_class("card-title")]
    links = [
        node.attrs.get("href", "")
        for node in pane.iter("a")
        if node.attrs.get("target") == "_blank" and node.text() == node.attrs.get("href")
    ]
    configs = [node.text() for node in pane.iter("pre")]
    return {
        "name": titles[0] if titles else "",
        "path": links[0] if links else "",
        "config": configs[0] if configs else "",
    }


def _policy_cards(page: str) -> dict[str, dict[str, str]]:
    """{policy type: card} of the project page (tabs ``policy-<n>-tab`` named by the type)."""
    root = parse_html(page)
    cards: dict[str, dict[str, str]] = {}
    for link in root.iter("a"):
        match = re.fullmatch(r"(policy-\d+)-tab", link.attrs.get("id", ""))
        card = _card(root.find_id(match.group(1))) if match else None
        if card is not None:
            cards[link.text()] = card
    return cards


def _config(text: str) -> dict[str, Any] | None:
    """The config of a policy card as a dict: otterdog's PrettyFormatter prints repr() keys and json values
    (``{ 'allowed' : true }``); None when the text is not of that form."""
    try:
        value = json.loads(re.sub(r"'((?:[^'\\]|\\.)*)'\s*:", r'"\1":', text))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _wait_cards(
    s: WebappScenario, bp: BlueprintHelper, *, until: Any, what: str, timeout: float = LOAD_TIMEOUT
) -> dict[str, dict[str, str]]:
    """The policy cards of the project page once ``until(cards)`` holds (ReactionTimeoutError, SUT)."""
    cards: dict[str, dict[str, str]] = s.reaction(
        lambda: _policy_cards(_project_page(s, bp)), until=until, what=what, timeout=timeout
    )
    return cards


def _reload_cards(
    s: WebappScenario, bp: BlueprintHelper, *, until: Any, what: str, timeout: float = LOAD_TIMEOUT
) -> tuple[dict[str, Any], str, dict[str, dict[str, str]]]:
    """/internal/init again until the policy cards of the project page satisfy ``until(cards)``, or the fetch fails:
    (the FetchPoliciesTask, the page, its cards) of the last one. Just after a commit GitHub can still list the
    policies directory of the configs repo as it was before it: on nightly 45807315316 (1.8.0) the webapp loaded the
    first of two global policies committed a second apart, not the second (no cache in the e2e stack)."""

    def attempt() -> tuple[dict[str, Any], str, dict[str, dict[str, str]]]:
        """One reload and the page it leads to."""
        fetch = bp.reload(tasks=(FETCH_POLICIES,))[FETCH_POLICIES]
        page = _project_page(s, bp)
        return fetch, page, _policy_cards(page)

    return s.reaction(
        attempt, until=lambda found: found[0].get("status") != "finished" or until(found[2]), what=what, timeout=timeout
    )


def _wait_push(relay: DeliveryRelay, repo: str, sha: str, *, after: datetime) -> RelayedDelivery:
    """The relayed push delivery of ``repo`` at ``sha``, checked as forwarded (infra / SUT classification)."""

    def matches(delivery: RelayedDelivery) -> bool:
        """The push of exactly this commit."""
        return (
            delivery.event == "push"
            and delivery.repository_name == repo
            and delivery.head_sha == sha
            and delivery.delivered_at >= after - CLOCK_SKEW
        )

    try:
        delivery = relay.wait_for(matches, timeout=DELIVERY_TIMEOUT)
    except waiting.WaitTimeoutError:
        raise DeliveryTimeoutError(
            f"push delivery of {repo}@{sha[:12]} not observed within {DELIVERY_TIMEOUT:g} s (infra)"
        ) from None
    check_forwarded(delivery, f"push of {repo}@{sha[:12]}")
    return delivery


def _push_fetch(s: WebappScenario, bp: BlueprintHelper, relay: DeliveryRelay) -> dict[str, Any]:
    """After committing org policies: the push delivery of config repo main and the FetchPoliciesTask it scheduled."""
    pushed = bp.now()
    _wait_push(relay, s.repo, s.flow.main_sha(), after=pushed)
    return bp.wait_fetch(after=pushed, tasks=(FETCH_POLICIES,))[FETCH_POLICIES]


def _counter(counters: dict[str, int], name: str) -> int:
    """A policy counter (0 before the first event of the policy type)."""
    return int(counters.get(name, 0))


def _run_brief(run: dict[str, Any]) -> dict[str, Any]:
    """The fields of a workflow run that decide a check (a whole run is long enough for the report to cut the
    conclusion off)."""
    return {key: run.get(key) for key in ("id", "status", "conclusion", "created_at", "updated_at")}


# --- definitions ----------------------------------------------------------------------------------------------------
@pytest.mark.scenario("W-POL-LOAD", priority="P2", references=REFERENCES_944_LOAD)
@pytest.mark.tags("webapp", "webhooks-app")
def test_policy_definitions_are_loaded_and_merged(
    webapp_scenario: WebappScenario, blueprints: BlueprintHelper, relay: DeliveryRelay
) -> None:
    """Global policies load on /internal/init; org policies pushed to config repo main merge over them (path, name and
    allowed from the org, the description kept from the global one); removing the org macos policy restores the
    global values. On a webapp without the dependency_track_upload type (#944, v1.9.0) a global and an org file of that
    type are ignored: no card, and the macos policy loads and merges as before (older webapps: macos only)."""
    s, bp = webapp_scenario, blueprints
    _skip_if_foreign_global(bp, MACOS)
    leftovers = _removed_type_ignored(s)
    run = s.run_ctx.run_id
    global_description = f"e2e {run} global macos description"
    global_macos = PolicyDefinition.macos_large_runners(
        allowed=False, name=f"e2e {run} global macos", description=global_description
    )
    global_macos_path = bp.add_policy(global_macos, scope=GLOBAL)
    if leftovers:
        leftover = _data("removed-dependency-track-upload.yml", run=run, scope="global")
        bp.add_definition_text(POLICY, "dependency-track-leftover", leftover, scope=GLOBAL)
    fetch, page, cards = _reload_cards(
        s,
        bp,
        until=lambda found: (found.get(MACOS) or {}).get("name") == global_macos.name,
        what="the global policies of this test on the project page",
    )
    assert fetch.get("status") == "finished", f"{FETCH_POLICIES} after /internal/init failed (SUT): {fetch}"
    macos = cards.get(MACOS)
    assert macos is not None, f"the global macos policy is missing from the project page: {sorted(cards)}"
    assert macos["name"] == global_macos.name, f"global macos card: {macos}"
    assert macos["path"] == _blob_url(s.org, bp.configs_repo, global_macos_path), f"global macos card: {macos}"
    assert _config(macos["config"]) == {"allowed": False}, f"global macos config: {macos['config']!r}"
    assert global_description in page, "the global macos description is not shown"  # rendered by a script
    if leftovers:
        assert REMOVED not in cards, f"a webapp without the {REMOVED} policy shows it (#944): {cards[REMOVED]}"

    org_macos = PolicyDefinition.macos_large_runners(allowed=True, name=f"e2e {run} org macos")
    org_macos_path = bp.add_policy(org_macos)
    if leftovers:
        leftover = _data("removed-dependency-track-upload.yml", run=run, scope="org")
        bp.add_definition_text(POLICY, "dependency-track-leftover", leftover)
    fetch = _push_fetch(s, bp, relay)
    assert fetch.get("status") == "finished", f"push-triggered {FETCH_POLICIES} failed (SUT): {fetch}"
    org_macos_url = _blob_url(s.org, s.repo, org_macos_path)
    cards = _wait_cards(
        s,
        bp,
        until=lambda found: (found.get(MACOS) or {}).get("path") == org_macos_url,
        what="org policies merged over the global ones",
    )
    page = _project_page(s, bp)
    macos = cards[MACOS]
    assert macos["name"] == org_macos.name, f"merged macos card: {macos}"
    assert _config(macos["config"]) == {"allowed": True}, f"the org 'allowed' does not win: {macos['config']!r}"
    assert global_description in page, "the merged policy lost the global description (the org sets none)"
    if leftovers:
        assert REMOVED not in cards, f"a webapp without the {REMOVED} policy shows it (#944): {cards[REMOVED]}"

    bp.remove_policy(org_macos)
    _push_fetch(s, bp, relay)
    cards = _wait_cards(
        s,
        bp,
        until=lambda found: (
            (found.get(MACOS) or {}).get("path") == _blob_url(s.org, bp.configs_repo, global_macos_path)
        ),
        what="global macos policy back after the removal of the org one",
    )
    assert cards[MACOS]["name"] == global_macos.name and _config(cards[MACOS]["config"]) == {"allowed": False}
    if leftovers:
        assert REMOVED not in cards, f"a webapp without the {REMOVED} policy shows it (#944): {cards[REMOVED]}"


@pytest.mark.scenario("W-POL-LOAD-MALFORMED", priority="P2")
@pytest.mark.tags("webapp")
@pytest.mark.known_bug("KB-069", raises=PolicyLoadingError)
def test_malformed_policy_does_not_block_the_others(
    webapp_scenario: WebappScenario, blueprints: BlueprintHelper
) -> None:
    """A policy file without ``type`` is skipped and the valid org policy next to it loads (the malformed file is
    committed first, so no fetch can load the valid one before it exists)."""
    s, bp = webapp_scenario, blueprints
    run = s.run_ctx.run_id
    bp.add_definition_text(POLICY, f"{s.slug}-untyped", _data("definition-without-type.yml", run=run))
    valid = PolicyDefinition.macos_large_runners(allowed=False, name=f"e2e {run} valid macos")
    path = bp.add_policy(valid)
    fetch = bp.reload(tasks=(FETCH_POLICIES,))[FETCH_POLICIES]
    card = _policy_cards(_project_page(s, bp)).get(MACOS)
    s.write_evidence({"fetch": fetch, "macos_card": card})
    if fetch.get("status") != "finished" or card is None or card["path"] != _blob_url(s.org, s.repo, path):
        raise PolicyLoadingError(
            f"a policy file without 'type' kept {path} from loading: {FETCH_POLICIES} {fetch.get('status')} "
            f"({str(fetch.get('log'))[:300]!r}), macos card {card}"
        )
    assert card["name"] == valid.name and _config(card["config"]) == {"allowed": False}, f"macos card: {card}"


# --- macos_large_runners --------------------------------------------------------------------------------------------
@pytest.mark.scenario("W-POL-MACOS", priority="P2")
@pytest.mark.tags("webapp", "workflows", "webhooks-app")
@pytest.mark.timeout(LONG_TIMEOUT, func_only=True)
def test_macos_large_runner_jobs_are_cancelled_unless_allowed(
    webapp_scenario: WebappScenario, blueprints: BlueprintHelper
) -> None:
    """allowed false: the queued job is cancelled by the App (run cancelled, cancelled counter +1); allowed true: the
    job is only counted (permitted counter +1, the run still waits for a runner until the harness cancels it, unless
    GitHub already failed it: never cancelled)."""
    s, bp = webapp_scenario, blueprints
    if bp.larger_runners:
        pytest.skip("the org has larger runners: a job on macos-latest-large would run and be billed")
    run = s.run_ctx.run_id
    repo = s.run_repo("a")
    s.declare_live({repo: s.describe("macOS larger runner jobs")})
    workflow = bp.add_large_runner_workflow(repo)
    bp.add_policy(PolicyDefinition.macos_large_runners(allowed=False, name=f"e2e {run} deny macos"))
    bp.reload(tasks=(FETCH_POLICIES,))
    card = _policy_cards(_project_page(s, bp)).get(MACOS)
    assert card is not None and _config(card["config"]) == {"allowed": False}, f"deny policy not loaded: {card}"

    before = bp.policy_status(MACOS)
    denied = bp.dispatch(repo, workflow)
    queued = bp.wait_workflow_delivery(
        "workflow_job", repo=repo, action="queued", run_id=denied.run_id, after=denied.after
    )
    run_id = denied.run_id or queued.run_id
    cancelled = bp.wait_run(
        repo, workflow, after=denied.after, run_id=run_id, until=lambda r: r.get("status") == "completed"
    )
    if cancelled.get("conclusion") == "failure":
        # nightly 44760214930 (GitHub Free): the job was queued at 18:17:36 and completed as failure at 18:17:40,
        # before the webapp received the queued delivery; only the App cancels (conclusion cancelled)
        pytest.skip(
            f"GitHub failed run {run_id} on macos-latest-large by itself (no larger runner on this plan): "
            "no queued job is left for the App to cancel"
        )
    assert cancelled.get("conclusion") == "cancelled", (
        f"run {run_id} on a disallowed larger runner: {_run_brief(cancelled)}"
    )
    counters = bp.wait_policy_counter(
        MACOS, CANCELLED, at_least=_counter(before, CANCELLED) + 1, timeout=COUNTER_TIMEOUT
    )
    assert _counter(counters, TOTAL) >= _counter(before, TOTAL) + 1, f"total_workflow_jobs not counted: {counters}"
    assert _counter(counters, PERMITTED) == _counter(before, PERMITTED), (
        f"a denied job counted as permitted: {counters}"
    )

    bp.add_policy(PolicyDefinition.macos_large_runners(allowed=True, name=f"e2e {run} allow macos"))
    bp.reload(tasks=(FETCH_POLICIES,))
    card = _policy_cards(_project_page(s, bp)).get(MACOS)
    assert card is not None and _config(card["config"]) == {"allowed": True}, f"allow policy not loaded: {card}"
    middle = bp.policy_status(MACOS)
    permitted = bp.dispatch(repo, workflow)
    queued = bp.wait_workflow_delivery(
        "workflow_job", repo=repo, action="queued", run_id=permitted.run_id, after=permitted.after
    )
    run_id = permitted.run_id or queued.run_id
    assert run_id is not None, "neither the dispatch nor the workflow_job delivery names the run"
    counters = bp.wait_policy_counter(
        MACOS, PERMITTED, at_least=_counter(middle, PERMITTED) + 1, timeout=COUNTER_TIMEOUT
    )
    assert _counter(counters, CANCELLED) == _counter(middle, CANCELLED), (
        f"an allowed job counted as cancelled: {counters}"
    )
    waiting_run = s.oracle.workflow_run(repo, run_id) or {}
    if waiting_run.get("status") == "completed":
        # nightly 45807315316 (GitHub Free): the allowed run was created at 17:59:50 and completed as failure at
        # 17:59:54, by GitHub itself like the denied one above can; the counters already hold the App's decision,
        # only a cancelled conclusion is the App's
        conclusion = waiting_run.get("conclusion")
        assert conclusion != "cancelled", f"the App cancelled an allowed larger-runner job: {_run_brief(waiting_run)}"
        assert conclusion == "failure", f"allowed larger-runner run {run_id} completed: {_run_brief(waiting_run)}"
        return
    bp.cancel_run(repo, run_id)
    done = bp.wait_run(
        repo, workflow, after=permitted.after, run_id=run_id, until=lambda r: r.get("status") == "completed"
    )
    assert done.get("conclusion") == "cancelled", f"the harness could not cancel run {run_id}: {done}"
