# Known otterdog issues

This page mirrors [`scenarios/known_bugs.yaml`](../scenarios/known_bugs.yaml): suspected or confirmed otterdog
defects found while building the e2e harness, each with precise evidence. `tests/unit/test_yaml_cli.py` checks that
the two stay in sync.

How the registry is used:

- A scenario that exercises a bug declares it (`known_bug: KB-nnn` in YAML, or `@pytest.mark.known_bug("KB-nnn")` on a
  Python test), and the bug lists the scenario in `scenarios`. Each such test asserts the **correct** behaviour. At
  collection the plugin marks it `xfail`, scoped to the exception that reports the bug (`KnownBugReproduced` for a YAML
  scenario, `AssertionError` for a Python test, so harness errors stay failures): it reports XFAIL while the bug exists
  and XPASS once it is fixed. For a `confirmed` bug the xfail is strict outside the live and differential tiers: the bug
  was reproduced, so an XPASS (or a step-level bug's step that passes) fails the item, since either otterdog fixed it or
  the harness no longer detects it; `make harness-check` (the same SUT with the previous harness) tells the two apart. A
  `suspected` bug's XPASS is only reported. On an XPASS, set `status: fixed` and `fixed_in: <X.Y.Z>` (the first release
  with the fix; while it is unreleased, the release main's dev builds lead to) and update this page. From then on the
  plugin no longer adds the xfail: the test guards against a regression. Only [SUTs](glossary.md#systems-under-test)
  whose release predates `fixed_in` keep it (1.6.1 for `fixed_in: 1.7.0`; a dev build counts as the release it leads to,
  so 1.7.0.dev21 does not), with "SUT ... predates the fix" in the reason. `fixed_in` is a release `X.Y.Z`, never a dev
  version or `pr-N`.
- Evidence entries prefixed `e2e:` point at a file of this project that detects the bug. Offline scenarios that
  detect a bug themselves (pytest.xfail when detected) are cited there instead of in `scenarios`, which would xfail
  them on every SUT.
- `status: confirmed` means the claim was reproduced **offline**, with the commands given in the bug's
  "Reproduction" section. `status: suspected` means it is established from the source code and the GitHub docs but
  needs a live org (or a running webapp) to reproduce.
- Evidence paths are relative to the otterdog repository at `main` 9bdeb75 (after v1.6.1). `chart:` refers to the
  Helm chart `otterdog-1.5.4` (eclipse-csi/helm-charts). `openapi:` refers to GitHub's REST OpenAPI description.
- KB-028 to KB-040 are the findings F-01 to F-13 of the coverage matrix (`scenarios/coverage.yaml`,
  [coverage-matrix.md](coverage-matrix.md)), KB-041 the finding of the web-UI tier
  ([web-ui-testing.md](web-ui-testing.md)), KB-042 to KB-077 the findings of the test battery, KB-078 to KB-080 those of the fine-grained token support
  ([setup-free-org.md](setup-free-org.md#fine-grained-personal-access-tokens)). The matrix features
  they affect list them in `known_bugs`. A bug that only one step of a YAML scenario exercises is declared by that
  step (`known_bug` of the step) and is not listed in `scenarios`: its section names the step, its evidence the file.
- `otterdog-acceptance assist triage` pre-classifies the failures of a run, and the `triage-e2e-run` skill drafts new
  entries and sections in this format with an AI agent ([ai-assistance.md](ai-assistance.md)); a human checks the
  evidence and the reproduction before an entry is merged.

## Reproducing offline

The reproductions ran with otterdog 1.7.0.dev19. Its CLI code is byte-identical to `main` 9bdeb75 for every file
involved (`models/`, `operations/`, `providers/`, `credentials/`, `resources/`, `utils.py`, `config.py`, `cli.py`).
Every command ran inside `unshare -rn`, a new network namespace with no network at all, so none of them reached
GitHub. A minimal workspace is enough. The org configs contain no team, because validation lists the org members as
soon as a team is defined (KB-037 replaces that one read with a constant). The webapp reproduction (KB-040) ran in
the webapp image the harness built from `main` 9bdeb75 (`otterdog-e2e/otterdog:sha-9bdeb75`, `docker run --network
none`), whose `otterdog/webapp` is identical to the source.

```text
otterdog.json
orgs/e2e-test-org/e2e-test-org.jsonnet        # HEAD (the configuration under test)
orgs/e2e-test-org/e2e-test-org.jsonnet-BASE   # BASE (local-plan only: the "current" side)
orgs/e2e-test-org/vendor/template/*.libsonnet  # copy of otterdog's examples/template/*.libsonnet
```

```json
{
  "defaults": {"jsonnet": {"base_template": "https://github.com/e2e-offline/template#otterdog-defaults.libsonnet@offline",
                           "config_dir": "orgs"}},
  "organizations": [{"name": "e2e-test-org", "github_id": "e2e-test-org",
                     "credentials": {"provider": "env", "api_token": "E2E_OTTERDOG_API_TOKEN",
                                     "username": "E2E_OTTERDOG_USERNAME", "password": "E2E_OTTERDOG_PASSWORD",
                                     "twofa_seed": "E2E_OTTERDOG_TOTP_SEED"}}]
}
```

```console
$ cd <workspace>
$ env -u OTTERDOG_CONFIG_ROOT COLUMNS=4096 NO_COLOR=1 PYTHON_DOTENV_DISABLED=1 \
      E2E_OTTERDOG_API_TOKEN=offline-dummy-token E2E_OTTERDOG_USERNAME=unset \
      E2E_OTTERDOG_PASSWORD=unset E2E_OTTERDOG_TOTP_SEED=unset \
      unshare -rn otterdog <command> -c otterdog.json --local e2e-test-org
```

Every HEAD file below starts with `local orgs = import 'vendor/template/otterdog-defaults.libsonnet';`. Outputs are
shortened to the relevant lines.

## Summary

| id | title | status | area | linked scenarios |
|----|-------|--------|------|------------------|
| KB-001 | apply exits 0 (webapp reports success) when validation fails | fixed (#923, 1.8.0) | CLI, webapp | `cli.kb.apply-exit-code`, `O-LOCAL-APPLY-VALIDATION-ERRORS` |
| KB-002 | install-app/uninstall-app: token-only credentials but a web login | suspected | CLI | `webui.cmd.install-app` |
| KB-003 | variables read without pagination (10 per page) | suspected | provider | `cli.kb.variables-pagination` |
| KB-004 | webhook URL change through `aliases` never applied | confirmed | model | `cli.kb.webhook-url-alias`, `H-ORG-HOOK-ALIAS` |
| KB-005 | one-way dict diffs (team_permissions/custom_properties removals) | fixed (#842, 1.7.0) | model | `cli.kb.team-permissions-removal` |
| KB-006 | org cache storage-limit on `/orgs/...` instead of `/organizations/...` | suspected | provider | - |
| KB-007 | cache storage-limit PUT although the GET said unavailable | suspected | provider | - |
| KB-008 | org ruleset validation AttributeError (#790) | fixed (#891, main) | model | `enterprise.org-ruleset.missing-strict` |
| KB-009 | org rulesets rejected unless plan enterprise (#776) | confirmed | model | - |
| KB-010 | canonical-diff labels inverted | confirmed | CLI | - |
| KB-011 | check-status always exits 0 | confirmed | CLI | `cli.kb.check-status-exit-code` |
| KB-012 | Helm chart sets WEBHOOK_ENDPOINT | confirmed | deployment | - |
| KB-013 | GITHUB_ADMIN_TEAMS entries not stripped | confirmed | webapp | `W-RT-ADMIN-TEAMS-SPACES` |
| KB-014 | FetchAllPullRequestsTask hard-codes `main` | suspected | webapp | - |
| KB-015 | otterdog.json not reloaded on App push deliveries | fixed (#906, 1.8.0) | webapp | `W-BP-GLOBAL-PUSH` |
| KB-016 | `_` in a custom property name forbids multi_select values | confirmed | schema | `cli.kb.custom-property-underscore` |
| KB-017 | author_association FIRST_TIMER drops the event | confirmed | webapp | - |
| KB-018 | stale snapshot overwrites a merged PR status (#792) | fixed (#792, 1.7.0) | webapp | - |
| KB-019 | sync status `success` even when out of sync | suspected | webapp | - |
| KB-020 | ruleset status check `any:<ctx>` never converges | confirmed | model | `cli.kb.ruleset-any-status-check` |
| KB-021 | ruleset with the default empty newStatusChecks() never converges | confirmed | model | `cli.kb.ruleset-default-status-checks` |
| KB-022 | org variable selecting a repo created by the same apply fails | suspected | apply order | `cli.kb.org-variable-same-apply` |
| KB-023 | org ruleset repo-name patterns after the first warn spuriously | confirmed | model | `enterprise.kb.org-ruleset-repo-patterns` |
| KB-024 | imported Free org fails validation (members_can_create_private_pages) | fixed (#925, 1.8.0) | import | `cli.import.validate` |
| KB-025 | secret value with two or more `:` crashes (ValueError) | fixed (#923, 1.8.0) | model | `O-KB-SECRET-WITH-COLONS` |
| KB-026 | plain secret values echoed in output and PR comments | confirmed | model, webapp | - |
| KB-027 | auto-merge eligibility compares team names with slugs | suspected | webapp | - |
| KB-028 | organization variables are never validated (F-01) | confirmed | model | - |
| KB-029 | invalid `workflows.allowed_actions` crashes validation with a KeyError (F-02) | fixed (#878, 1.7.0) | model | - |
| KB-030 | required custom property without default crashes loading (F-03) | confirmed | model | - |
| KB-031 | missing `required_pull_request` / `required_merge_queue` keys unreported, apply crashes (F-04) | confirmed | model | - |
| KB-032 | `team_permissions` values: uncaught schema error, dead model check (F-05) | confirmed | schema | - |
| KB-033 | org-dependent repository rules never fire (coerced at load) (F-06) | confirmed | model | - |
| KB-034 | validate/plan exit with the error count (256 errors exit 0) (F-07) | confirmed | CLI | `O-KB-EXIT-STATUS-ERROR-COUNT` |
| KB-035 | docs use `newEnvironmentSecret` / `newEnvironmentVariable` (F-08) | fixed (#878, 1.7.0) | docs | - |
| KB-036 | template comment of `deployment_branch_policy` lists invalid values (F-09) | fixed (#878, 1.7.0) | template | - |
| KB-037 | team privacy error lists `('secret' \| 'closed')` (F-10) | fixed (#878, 1.7.0) | model | step of `cli.kb.team-privacy-message` |
| KB-038 | set-ordered values in two validation messages (F-11) | fixed (#878, 1.7.0) | model | - |
| KB-039 | unknown `#role` bypass actor validates, apply crashes with a KeyError (F-12) | confirmed | model | - |
| KB-040 | crashing sync check: misleading `failure` status (F-13) | confirmed | webapp | `W-SYNC-FAILURE` |
| KB-041 | `two_factor_requirement` never read through the web UI | confirmed | web UI | `webui.kb.import-two-factor` |
| KB-042 | list-blueprints/approve-blueprints need the webapp package and its dependencies | confirmed | CLI, packaging | `cli.kb.blueprint-commands-without-webapp` |
| KB-043 | delete-file UnboundLocalError on a refused deletion | fixed (1.9.0) | CLI | `cli.kb.delete-file-refused` |
| KB-044 | delete-file reports 'succeeded' for a missing file | fixed (1.9.0) | CLI | `cli.kb.delete-file-missing` |
| KB-045 | dispatch-workflow exits 0 when the dispatch fails | fixed (1.9.0) | CLI | `cli.kb.dispatch-workflow-exit-code` |
| KB-046 | push-config of an invalid configuration exits 0 | confirmed | CLI | `cli.kb.push-config-invalid-exit-code` |
| KB-047 | install-deps exits 0 when the installation fails | confirmed | CLI | `webui.kb.install-deps-exit-code` |
| KB-048 | re-import drops the secret of a masked webhook | confirmed | import | `cli.kb.import-masked-webhook-secret` |
| KB-049 | fetch-config -r reports the default branch | confirmed | CLI | `cli.kb.fetch-config-ref-message` |
| KB-050 | free text printed as rich markup (list-advisories, show --markdown, validation messages, canonical form, import) | confirmed | CLI | `cli.kb.list-advisories-markup`, `O-KB-SHOW-MARKDOWN-LINKS`, `O-KB-VALIDATION-MARKUP`, `cli.import.plan`, steps of `O-CANON` and `O-VAL-ACTIONS-POLICIES` |
| KB-051 | App installations read without pagination | suspected | provider | - |
| KB-052 | bypass actor `<actor>:always` never converges | confirmed | model | step of `cli.ruleset.bypass` |
| KB-053 | `merge_commit_message` sent without `merge_commit_title` | suspected | model | step of `cli.repo.merge-messages` |
| KB-054 | app status checks in a spelling otterdog does not read back never converge | confirmed | model | steps of `cli.ruleset.status-checks`, `cli.protection.app-checks` |
| KB-055 | nested ruleset messages name the repository twice | fixed (#891, main) | model | - |
| KB-056 | local-plan diffs and forces dummy-secret objects that every apply skips | confirmed | CLI, webapp | `O-KB-LPLAN-DUMMY-SECRETS` |
| KB-057 | webhook secrets: unknown providers validate, several `:` crash the apply | confirmed | model | - |
| KB-058 | topics of an archived repository planned and sent | suspected | model | step of `cli.repo.archive-side-requests` |
| KB-059 | /myprojects answers 500 without OAuth configuration | confirmed | webapp | `O-KB-WEB-LOGIN-REQUIRED` |
| KB-060 | form-encoded delivery without `payload` answers 500 | confirmed | webapp | `O-KB-WEB-FORM-WITHOUT-PAYLOAD` |
| KB-061 | a refused boot configuration exits 0 | confirmed | webapp | `O-KB-WEB-BOOT-EXIT-STATUS` |
| KB-062 | custom property value type `url` refused | confirmed | model | - |
| KB-063 | list replacements printed inconsistently | confirmed | CLI | - |
| KB-064 | clearing a value sends JSON null | suspected | provider | - |
| KB-065 | settings the create endpoint ignores are never re-applied | suspected | provider | - |
| KB-066 | copied sync status always 'completed successfully' | suspected | webapp | `W-SYNC-PROPAGATION-DRIFT` |
| KB-067 | sync check of an invalid main reports in sync | confirmed | webapp | `W-SYNC-INVALID-MAIN` |
| KB-068 | wildcard webhook PATCHed with the pattern as its url | confirmed | model, webapp | `W-MERGE-TEAM-HOOK` |
| KB-069 | one unreadable definition file fails the blueprint or policy fetch | confirmed | webapp | `W-BP-LOAD-YAML`, `W-POL-LOAD-MALFORMED` |
| KB-070 | multi-field definition change stored one field per fetch | fixed (#864, 1.7.0) | webapp | `W-BP-UPDATE` |
| KB-071 | a second fetch drops a pending blueprint recheck | fixed (#864, 1.7.0) | webapp | `W-BP-RECHECK-LOST` |
| KB-072 | blueprint type change breaks /internal/check | confirmed | webapp | `W-BP-TYPE-CHANGE` |
| KB-073 | pin_workflow skips workflows with docker:// actions | confirmed | webapp | `W-BP-PIN` |
| KB-074 | /internal/init marks every merged PR completed | suspected | webapp | `W-RT-INIT-APPLY-STATUS` |
| KB-075 | blueprint status updated_at never refreshed | suspected | webapp | - |
| KB-076 | global blueprints de-duplicated by type | suspected | webapp | - |
| KB-077 | local-plan/local-apply ignore -r for repositories only in the other configuration | confirmed | CLI | step of `O-LPLAN-FILTER` |
| KB-078 | check-token-permissions reports every classic scope missing for a fine-grained token | confirmed | CLI | `cli.kb.check-token-permissions-fine-grained` |
| KB-079 | 403 with X-Accepted-OAuth-Scopes aborts a fine-grained session (InsufficientPermissionsException) | suspected | provider | - |
| KB-080 | reads refused for lack of a permission taken as absent configuration | suspected | provider | - |
| KB-081 | org ruleset requiring deployments: AttributeError 'environments' | confirmed | model | step of `O-VAL-ORG-RULESETS` |
| KB-082 | archiving with a topics change: requests sent after the archiving PATCH | suspected | provider | step of `cli.repo.archive-side-requests` |
| KB-083 | default branch of an archived repository planned and sent | suspected | model | step of `cli.repo.archive-side-requests` |
| KB-084 | organization entry with `base_template: null`: TypeError at load (since #917) | confirmed | config | step of `O-VAL-LOCAL-BASE-TEMPLATE` |
| KB-085 | branch protection pattern `default`: canonical-diff and import crash (KeyError 'pattern') | fixed (1.9.0) | model | step of `O-CANON` |
| KB-086 | pass / bitwarden lookups through a shell: injected commands run (CVE-2026-123717) | fixed (GHSA-886p-g538-rcmp, 1.8.0) | credentials | `O-KB-CREDENTIAL-SHELL` |
| KB-087 | custom property definition and its repository value removed in one apply: 422 'Unexpected property' | confirmed | model | steps of `cli.kb.custom-property-definition-with-value`, `cli.custom-property.required` |
| KB-088 | making a repository private with `allow_forking: false`: 422, the repository stays public | suspected | provider | steps of `cli.environment.private`, `cli.neg.private-ruleset`, `cli.repo.visibility`, `enterprise.env-reviewers-private`, `enterprise.private-bpr`, `enterprise.ruleset-merge-queue-private` |
| KB-089 | merge queue method the repository disables: validates, then 422 at apply | suspected | model | - |
| KB-090 | immutable releases policy: GitHub's 204 fails the apply | suspected | provider | step of `cli.org.immutable-releases` |
| KB-091 | new repository naming a code security configuration: the attachment wait fails, settings not applied | fixed (1.9.0) | provider | step of `cli.code-security.configuration` |
| KB-092 | display name never managed on an organization that has none | suspected | provider | step of `cli.org.profile` |
| KB-093 | organization workflow permissions relaxed to write: repositories need a second apply | suspected | model | step of `cli.repo.org-coerced` |
| KB-094 | web apply of `default_branch_name` reports done, GitHub keeps the old name | suspected | web UI | `webui.kb.default-branch-name` |
| KB-095 | code scanning default setup with `javascript-typescript` never converges | suspected | provider, model | step of `cli.repo.code-scanning-languages` |
| KB-096 | org variable selection updated right after its PATCH: GitHub's PUT answers 404 one time in two | suspected | provider | step of `cli.org.variable` |
| KB-097 | several code security attachments in one apply: the 10 s wait of the later ones runs out | suspected | provider | steps of `regression.code-security-attach-several-repositories` |

## Issues

### KB-001 — apply exits 0 (and the webapp reports success) when validation fails

Status: **fixed** (1.8.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/923 · Scenarios: `cli.kb.apply-exit-code`
(tests/cli/test_known_bugs.py), `O-LOCAL-APPLY-VALIDATION-ERRORS` (tests/offline/test_cli_local_apply.py)

Fixed by #923 (a196494, after v1.7.1; "return the validation errors from apply"): `ApplyOperation.handle_finish`
returns the validation error count when validation fails (`otterdog/operations/apply.py:102-104` at main a196494),
so `apply` exits non-zero and the webapp's ApplyChangesTask no longer reports success. `local-apply` shares
`handle_finish`, which `O-LOCAL-APPLY-VALIDATION-ERRORS` asserts offline (exit 1, no 'No changes required.').
`cli.kb.apply-exit-code` and `O-LOCAL-APPLY-VALIDATION-ERRORS` run strict on SUTs from 1.8.0 (their dev builds
included) and stay expected failures on older ones. The text below describes the defect as it was.

Evidence: `otterdog/operations/plan.py:121-126`, `otterdog/operations/plan.py:128-139`,
`otterdog/operations/apply.py:97-108`, `otterdog/webapp/tasks/apply_changes.py:139-143`,
`otterdog/webapp/tasks/apply_changes.py:209-211`.

When validation fails, `PlanOperation.handle_validation_status` prints "Planning aborted due to validation errors."
and the live org is never loaded. `plan` then returns the error count, but `ApplyOperation.handle_finish` sees an
empty diff, prints "No changes required." and returns 0. The webapp's ApplyChangesTask calls the same operation
(`LocalApplyOperation`), takes exit 0 as `apply_success`, sets `apply_status` to `completed` and posts "The following
changes have been applied successfully". The merged changes are never applied, and only the live state shows it. The
harness never trusts the exit code: the scenario engine classifies an apply as `validation_error` from its output.

#### Reproduction

HEAD:

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [orgs.newRepo('repo') { topics: ['Invalid_Topic'] }],
}
```

```console
$ otterdog apply -c otterdog.json --local -f -n e2e-test-org        # exit code 0
│ Error:   repository[name="repo"] has defined an invalid topic 'Invalid_Topic'. Only lower-case, numbers and '-' are allowed characters.
  Planning aborted due to validation errors.
  No changes required.
```

The same configuration with `validate` or `plan` exits 1. The golden sample `tests/unit/data/apply-validation-error.txt`
shows the same output.

### KB-002 — install-app/uninstall-app resolve token-only credentials but need a web login

Status: **suspected** · Upstream: none · Scenarios: `webui.cmd.install-app` (tests/web_ui/test_web_commands.py)

Evidence: `otterdog/operations/install_app.py:55`, `otterdog/operations/install_app.py:71`,
`otterdog/operations/uninstall_app.py:55`, `otterdog/operations/uninstall_app.py:68`,
`otterdog/credentials/env_provider.py:113-116`, `otterdog/credentials/__init__.py:39-41`,
`otterdog/providers/github/web.py:600`.

Since #693/#699 (v1.4.0) both operations request `only_token=True` credentials, so the username, password and TOTP
seed are `None`. They then log in to the GitHub web UI through Playwright (`web_client.install_github_app` and
`uninstall_github_app`). Typing the login reads `credentials.username`, which raises "username not available". Not
reproduced offline: the operations read the installations through REST and the login opens github.com before the
username is read. The token tiers never run these commands (every live command uses `-n`, the e2e App is installed
through the GitHub UI). The web-UI tier does: `webui.cmd.install-app` installs and uninstalls a harmless probe App
(`web_ui.probe_app_slug`) and verifies both through `GET /orgs/{org}/installations`; it is a non-strict xfail of this
bug, so an XPASS reveals the fix ([web-ui-testing.md](web-ui-testing.md)).

### KB-003 — organization, repository and environment variables are read without pagination

Status: **suspected** · Upstream: none · Scenarios: `cli.kb.variables-pagination`

Evidence: `otterdog/providers/github/rest/org_client.py:386-390`, `otterdog/providers/github/rest/repo_client.py:1109-1116`,
`otterdog/providers/github/rest/repo_client.py:868-877`, openapi: `GET /repos/{owner}/{repo}/actions/variables`
(`per_page` default 10, max 30; the org and environment listings are the same).

The three listings are single GETs without `per_page` (`request_json` and `request_raw`, not `request_paged_json`).
With more than 10 variables in one scope, the plan sees only the first page, wants to add the rest again, and the
apply then fails with 409/422 "already exists". The live scenario creates 12 repository variables in one apply (a new
repository has no live variables to read) and asserts convergence. The oracle pages with `per_page=30`. Workaround:
keep at most 10 variables per org, repository or environment.

### KB-004 — a webhook URL change through `aliases` is never applied

Status: **confirmed** · Upstream: none · Scenarios: `H-ORG-HOOK-ALIAS` (tests/webhooks/test_managed_org_hook.py); step `rename-url` of `cli.kb.webhook-url-alias`

Evidence: `otterdog/models/webhook.py:65-70`, `docs/userguide/renaming.md:29-50`, `docs/reference/organization/webhook.md:7`.

The user guide documents `aliases` as the way to change a webhook URL "without re-creating the webhook as a whole".
The alias does let otterdog match the live hook, so there is no add or remove. But
`Webhook.include_field_for_diff_computation` excludes `url` and `aliases` from the diff, so no change is planned and
the URL stays the old one, unless another field of the hook changes in the same apply.

#### Reproduction

BASE and HEAD (local-plan treats BASE as the live side):

```jsonnet
// BASE
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [orgs.newRepo('repo') { webhooks: [orgs.newRepoWebhook('https://hooks.example.org/before') {}] }],
}
// HEAD
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [orgs.newRepo('repo') { webhooks: [orgs.newRepoWebhook('https://hooks.example.org/after')
                                                    { aliases: ['https://hooks.example.org/before'] }] }],
}
```

```console
$ otterdog local-plan -c otterdog.json --local e2e-test-org       # exit code 0
  Plan: 0 to add, 0 to change, 0 to delete.
```

Also reproduced offline by the step `webhook-alias-url` of `O-LPLAN-RENAME`
(`scenarios/offline/plan/lplan-rename.yaml`, a step-level known bug); `H-ORG-HOOK-ALIAS` checks the organization hook
side live.

### KB-005 — dict values diff one way only

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/842 · Scenarios: step
`remove-permission` of `cli.kb.team-permissions-removal`, steps `team-permission-removed` and `custom-property-removed`
of `O-LPLAN-DICT-ONE-WAY`

Fixed by #842 (c1cdc54, in v1.7.0): `is_different_ignoring_order` reports a difference as soon as the two dicts have
different keys (`otterdog/utils.py:131-133` at main d9dac78), so the removal is planned as a change of the repository
(`~ team_permissions = {` with a `-` line for the removed team) and applied without `--delete-resources`. The steps
that declare the bug are strict again on SUTs from 1.7.0 and stay expected failures on older ones. The text
below describes the defect as it was.

Evidence: `otterdog/utils.py:105-124`, `otterdog/models/__init__.py:437-475`.

`is_different_ignoring_order(value, other)` iterates only the keys of its first argument. `get_difference_from` calls
it with the EXPECTED value first (`models/__init__.py:472`), so a key that exists live but was removed from the
configuration is never seen. Removing a team from a repository's `team_permissions` therefore keeps the team's access,
and removing a value from a repository's `custom_properties` keeps the value. The removal only goes through when
another key of the same dict changes too, because the whole dict is then compared. Since #623 the repository's team
permissions are reconciled from `from`/`to` dicts (`repository.py:1379-1450`), so a detected change would remove the
team; the bug is the detection. The harness's custom property scenario never removes a value for this reason.

#### Reproduction

```jsonnet
// BASE
  _repositories+: [orgs.newRepo('repo') { team_permissions: { 'team-a': 'push', 'team-b': 'pull' } }],
// HEAD
  _repositories+: [orgs.newRepo('repo') { team_permissions: { 'team-a': 'push' } }],
```

```console
$ otterdog local-plan -c otterdog.json --local e2e-test-org       # exit code 0
  Plan: 0 to add, 0 to change, 0 to delete.
```

The same holds for repository `custom_properties`: BASE `{a: 'x', b: 'y'}`, HEAD `{a: 'x'}` gives 0 changes.

### KB-006 — the organization Actions cache storage-limit endpoint is called on the wrong path

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/providers/github/rest/org_client.py:562-569`, `otterdog/providers/github/rest/org_client.py:581-591`,
openapi: only `/organizations/{org}/actions/cache/storage-limit` (GET, PUT) and the repository and enterprise variants
exist.

otterdog reads and writes `/orgs/{org}/actions/cache/storage-limit`, a path GitHub's REST description does not
contain. The GET answers 404, which `_get_optional_json` turns into "not available" (warning only), so the org-level
`workflows.max_cache_size_gb` is never compared. The PUT of KB-007 then fails. The harness probe
(`capabilities.probe_capabilities`) uses otterdog's path on purpose, records the status in
`Capabilities.probes['org_cache_storage_limit']` and normally leaves `actions_cache_limit` absent. The renderer then
hides `max_cache_size_gb` at org and repository level (OC-06). The documented path is probed too and only recorded
(`Capabilities.probes['org_cache_storage_limit_documented']`): 200 there and 404 on otterdog's path is the evidence of
this bug on a target. Scenarios read both through the check kinds `org_cache_storage_limit` (documented path) and
`org_cache_storage_limit_orgs_path` (otterdog's path).

### KB-007 — the cache storage-limit PUT is sent although the GET reported the feature unavailable

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/providers/github/rest/__init__.py:156-181`, `otterdog/models/repository.py:1493-1509`,
`otterdog/models/repository.py:1531-1536`, `otterdog/providers/github/rest/repo_client.py:1227-1229`,
`otterdog/providers/github/rest/repo_client.py:1252-1262`, `otterdog/providers/github/rest/org_client.py:557-558`.

A 402/403/404 on the GET only logs a warning, but the configured value is still sent. On a repository ADD, the whole
workflow settings, including `max_cache_size_gb` (10 in the template), go to `update_repo_workflow_settings`
before the team permissions are reconciled. A non-204 answer to `PUT .../actions/cache/storage-limit` raises
RuntimeError, so the patch fails, the repository stays without its team permissions, and apply exits 1. Any later
change of the workflow settings resends the PUT. Not reproduced: it needs an org where the endpoint is unavailable.
The harness avoids it by hiding the field when `actions_cache_limit` is missing. A scenario that wants the field must
write `max_cache_size_gb::: <n>` and require the capability.

### KB-008 — org ruleset validation raises AttributeError for incomplete nested rules (#790)

Status: **fixed** (1.8.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/891 (introduced by #790) ·
Scenarios: `enterprise.org-ruleset.missing-strict`

Fixed by #891 (d6f14f4, main after v1.7.1): nested ruleset rules are validated with their ruleset as parent object, so
the missing `strict` of an organization ruleset is reported (`Error: org_ruleset[name="<name>"] has not set required
parameter 'required_status_checks.strict'.`) instead of crashing. v1.7.0 and v1.7.1 still crash. The text below
describes the defect as it was. The deployment rule crash, once part of this entry, is not fixed: KB-081.

Evidence: `otterdog/models/ruleset.py:128-136`, `otterdog/models/ruleset.py:57-65`, `otterdog/models/ruleset.py:240-247`,
`otterdog/models/ruleset.py:451-458`, `otterdog/models/github_organization.py:84-85`,
`otterdog/models/github_organization.py:226-227`, `otterdog/models/__init__.py:566`.

PR #790 (9bdeb75) made `Ruleset.validate` call `StatusCheckSettings.validate`. That method builds its error with
`parent_object.get_model_header(parent_object)`. For an ORGANIZATION ruleset the parent is `GitHubOrganization`, a
plain dataclass without `get_model_header` (only `ModelObject` has one). A missing `strict` or `status_checks`
therefore crashes validation with AttributeError instead of producing an error. The CLI exits 2, and the webapp
posts the generic "Validation failed while evaluating the configuration". The validators of `required_pull_request`
and `required_merge_queue` (any unset parameter) use the same call, but they never report a missing parameter
(KB-031), so only their range and enum checks can reach it. Only reachable with
`settings.plan: enterprise`, because other plans reject org rulesets first (KB-009). Repository rulesets are fine and
get the intended error (`regression.repo-ruleset-without-strict`).

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'enterprise' },
  rulesets+: [
    orgs.newOrgRuleset('org-rules') {
      include_refs+: ['~DEFAULT_BRANCH'],
      required_status_checks: { status_checks: ['ci'] },
    },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   'GitHubOrganization' object has no attribute 'get_model_header'
```

Offline evidence in this project: `O-VAL-ORG-RULESET-STRICT` (`scenarios/offline/rulesets/val-org-ruleset-strict.yaml`, checked by
`tests/offline/test_scenarios.py`) renders exactly this case on the e2e offline organization. On SUTs containing #790
(9bdeb75, d0d3b08) `validate --local` exits 2 with the AttributeError and the test reports it as an xfail. On SUTs
without #790 (v1.6.1, b5f7bb1) the org ruleset validates and the test passes. The scenario is deliberately not
listed under `scenarios` in `known_bugs.yaml`: that would add an xfail on every SUT, and SUTs without #790 would then
show XPASS. In the #790 differential (`--change 790`: the references of O-VAL-RULESET-STRICT and O-VAL-ORG-RULESET-STRICT) the
crash is the one *unexpected* delta.

### KB-009 — organization rulesets are rejected unless settings.plan is enterprise (#776)

Status: **confirmed** · Upstream: https://github.com/eclipse-csi/otterdog/issues/776 · Scenarios: none

Evidence: `otterdog/models/github_organization.py:219-227`.

The validation refuses any organization ruleset when the configured plan is not `enterprise`. GitHub Team supports
organization rulesets since 2025-06-16 (FACTS plans.json). Only otterdog's side is reproduced here; that GitHub
offers the feature on Team comes from GitHub's changelog. The harness gates its org ruleset scenarios on
`otterdog_org_rulesets` (Enterprise only) for this reason.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'team' },
  rulesets+: [orgs.newOrgRuleset('org-rules') { include_refs+: ['~DEFAULT_BRANCH'] }],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 1
│ Error:   use of organization rulesets requires an 'enterprise' plan, while this organization is currently on a 'team' plan.
  Validation failed: 0 info(s), 0 warning(s), 1 error(s)
```

Reproduced offline by the step `org-rulesets-on-team` of `O-VAL-PLAN-GATES-TEAM`
(`scenarios/offline/org-settings/val-plan-gates-team.yaml`, a step-level known bug: a Team plan configuration with an
organization ruleset is expected to validate).

### KB-010 — canonical-diff labels are inverted

Status: **confirmed** · Upstream: none · Scenarios: step `labels` of `O-CANON` (scenarios/offline/template/canonical-diff.yaml)

Evidence: `otterdog/operations/canonical_diff.py:73-74`, `otterdog/operations/canonical_diff.py:86-100`.

`_diff(a=canonical, b=original, "canonical", "original")` writes `a` to a temporary file and pipes `b` on stdin, then
runs `diff --label canonical --label original -u -w - <file>`. The first operand, stdin, is the ORIGINAL file, yet it
is labelled "canonical", and the canonical file is labelled "original". Read the output the other way round: `-`
lines are in the user's file, `+` lines are the canonical form. Like a report, it exits 0 whatever the diff shows
(1 only when the configuration is missing or does not load).

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  // a comment line
  _repositories+: [orgs.newRepo('repo')],
}
```

```console
$ otterdog canonical-diff -c otterdog.json --local e2e-test-org   # exit code 0
--- canonical
+++ original
-orgs.newOrg('e2e-test-org') {
-  // a comment line
+orgs.newOrg('e2e-test-org', 'e2e-test-org') {
+  _repositories+:: [
```

The comment and the one-argument `newOrg` only exist in the user's file, yet they appear on the "canonical" side.
The golden sample `tests/unit/data/canonical-diff.txt` shows the same.

### KB-011 — check-status exits 0 even when the configuration is invalid or out of sync

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.check-status-exit-code`
(tests/cli/test_commands_check_status.py)

Evidence: `otterdog/operations/check_status.py:50-78`, `otterdog/operations/check_status.py:80-81`.

`CheckStatusOperation.handle_finish` always returns 0. With validation errors the live org is not loaded,
`handle_finish` still runs and the JSON says `is_valid: false`, yet the exit code is 0. Only a missing or unloadable
configuration (1) and exceptions such as a network failure (2) exit non-zero. This may be intended for a reporting command, but scripts must read the JSON. The
harness does: C-BASELINE asserts `validation_status` and `sync_status.in_sync`.

#### Reproduction

Use the KB-001 HEAD, which contains an invalid topic. check-status needs one GitHub read after a failed validation,
`GET /orgs/{org}` (archived?), so this reproduction replaces only that read with a constant:

```console
$ unshare -rn python - <<'EOF'      # run in the otterdog venv, inside the workspace, same environment as above
import sys
from otterdog.providers.github.rest import org_client
async def is_archived(self, org_id):
    return False
org_client.OrgClient.is_archived = is_archived
from otterdog.cli import cli
sys.argv = ["otterdog", "check-status", "-c", "otterdog.json", "--local", "-n", "-j", "status.json", "e2e-test-org"]
cli()
EOF
│ Error:   repository[name="repo"] has defined an invalid topic 'Invalid_Topic'. ...
  Validation status: False
  Synchronization status: False
# exit code 0; status.json: [{"org_id": "e2e-test-org", "validation_status": {"is_valid": false, ..., "errors": 1}, ...}]
```

### KB-012 — the Helm chart sets WEBHOOK_ENDPOINT, the webapp reads GITHUB_WEBHOOK_ENDPOINT

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: chart: `templates/deployment.yaml:125-126`, chart: `values.yaml:90`, `otterdog/webapp/config.py:87`,
`otterdog/webapp/webhook/github_webhook.py:33`.

The chart passes `github.webhookEndpoint` as the env var `WEBHOOK_ENDPOINT`, which the app never reads. The app always
falls back to its default `/github-webhook/receive`. The chart default value is also malformed: values.yaml has
`/github-webhook/receive""`. The chart sets no `GITHUB_APPROVAL_TEAMS` either (default `project-leads$`). The
harness's compose stack sets `GITHUB_WEBHOOK_ENDPOINT` itself.

#### Reproduction

```console
$ unshare -rn helm template e2e otterdog-1.5.4.tgz | grep -A1 'name: WEBHOOK_ENDPOINT'    # offline render
            - name: WEBHOOK_ENDPOINT
              value: "/github-webhook/receive\"\""
```

### KB-013 — GITHUB_ADMIN_TEAMS entries are not stripped

Status: **confirmed** · Upstream: none · Scenarios: `W-RT-ADMIN-TEAMS-SPACES` (tests/webapp/test_runtime.py)

Evidence: `otterdog/webapp/utils.py:315-334`, `otterdog/webapp/utils.py:337-338`, `otterdog/webapp/utils.py:342`,
`otterdog/webapp/utils.py:366`, `otterdog/webapp/tasks/__init__.py:280-284`.

`get_admin_teams` returns `teams_config.split(",")`. The approval team patterns are stripped (line 366) and so is
the human-readable description (line 342), but the admin team slugs used for the membership checks
(`tasks/__init__.py:282-284`, apply and done commands) keep their spaces. `"otterdog-admins, e2e-admins"` therefore
yields `" e2e-admins"`, which never matches, while the comment text shows the team correctly. The same applies to a
per-org `admin_teams` string in otterdog.json. Workaround: no spaces in the value (the harness writes a single team).

#### Reproduction

Snapshot webapp code with the dependencies of the otterdog development venv, a bare Quart app context and no
MongoDB. The installation lookup is replaced by "no override", so the global setting applies:

```console
$ PYTHONPATH=<otterdog checkout> unshare -rn python - <<'EOF'
import asyncio
from quart import Quart
from otterdog.webapp.db import service
from otterdog.webapp.utils import get_admin_teams, get_full_admin_team_slugs, get_approval_team_patterns
async def no_installation(github_id):
    return None
service.get_installation_by_github_id = no_installation
app = Quart("kb013")
app.config.update(GITHUB_ADMIN_TEAMS="otterdog-admins, e2e-admins", GITHUB_APPROVAL_TEAMS="project-leads$, e2e-leads$")
async def main():
    async with app.app_context():
        print(await get_admin_teams(), await get_full_admin_team_slugs("org"), await get_approval_team_patterns())
asyncio.run(main())
EOF
['otterdog-admins', ' e2e-admins'] ['org/otterdog-admins', 'org/ e2e-admins'] ['project-leads$', 'e2e-leads$']
```

### KB-014 — FetchAllPullRequestsTask only imports pull requests targeting `main`

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/webapp/tasks/fetch_all_pull_requests.py:39-41`.

`/internal/init` imports existing pull requests with `base_ref="main"`, whatever the config repository's default
branch is. Config repositories with another default branch get no PR history in the database, and their merged PRs
are not marked as applied. The harness requires `main` (baseline repos use the template's `default_branch: main`).
Webapp scenarios belong to the webapp tier (tests/webapp).

### KB-015 — otterdog.json is not reloaded when the push arrives as an App delivery

Status: **fixed** (1.8.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/906 · Scenarios:
`W-BP-GLOBAL-PUSH` (tests/webapp/test_blueprints.py)

Fixed by #906 ("Fix/installation before config", b79c7b9, after v1.7.1): `on_push_received` checks the push to the
default branch of the otterdog config repository first and schedules the refresh of otterdog.json, the global
policies and blueprints and the installations, before the branch of the pushes delivered through an installation
(`otterdog/webapp/webhook/__init__.py:260-275` at main a196494). `W-BP-GLOBAL-PUSH` runs strict on SUTs from 1.8.0
(its dev builds included) and stays an expected failure on older ones; it has not run live against the fix yet (it
needs the instance where the App is installed). The text below describes the defect as it was.

Evidence: `otterdog/webapp/webhook/__init__.py:262-317`, `otterdog/webapp/webhook/__init__.py:319-334`.

The push handler returns inside the `event.installation is not None and event.organization is not None` branch. The
global otterdog.json refresh (`refresh_otterdog_config`, `update_installations_from_config`) only runs for pushes
without an installation, that is a plain repository webhook. If the configs repository lives in an org where the App
is installed, which is the e2e setup, committing otterdog.json changes nothing until `/internal/init`. The harness
calls `/internal/init` after every otterdog.json write (webapp fixture, SPEC 15).

### KB-016 — a custom property whose name contains `_` cannot hold a multi_select value

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.custom-property-underscore`

Evidence: `otterdog/resources/schemas/types.json:32-41`, `otterdog/resources/schemas/repository.json:58`.

The repository schema types `custom_properties` as an object whose keys matching `^.*_` must be strings, so the list
value of a multi_select property named with an underscore is rejected. The uncaught jsonschema error makes validate
exit 2. GitHub allows `_` in property names. The harness names its properties with `-` (`naming.prop`, OC-05).

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free', custom_properties+: [orgs.newCustomProperty('my_tags') { value_type: 'multi_select', allowed_values: ['a', 'b'] }] },
  _repositories+: [orgs.newRepo('repo') { custom_properties: { my_tags: ['a', 'b'] } }],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   {'my_tags': ['a', 'b']} is not valid under any of the given schemas
│          Failed validating 'anyOf' in schema['properties']['repositories']['items']['properties']['custom_properties']:
│              {'anyOf': [{'type': 'object', 'patternProperties': {'^.*_': {'type': 'string'}}}, {'type': 'null'}]}
```

### KB-017 — GitHub's author_association FIRST_TIMER is not accepted

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/webapp/webhook/github_models.py:134-145`, `otterdog/webapp/webhook/github_models.py:81`,
`otterdog/webapp/webhook/github_models.py:156`.

`AuthorAssociation.FIRST_TIMER = "FIRST_TIME"`, but GitHub sends the value `FIRST_TIMER`, so a pull request or issue
comment from a first-time author fails pydantic validation and the whole event is dropped. The receiver still answers
204. Test accounts must have prior public activity (docs/setup-free-org.md).

#### Reproduction

```console
$ PYTHONPATH=<otterdog checkout> unshare -rn python -c "
from otterdog.webapp.webhook.github_models import AuthorAssociation
print(sorted(m.value for m in AuthorAssociation)); AuthorAssociation('FIRST_TIMER')"
['COLLABORATOR', 'CONTRIBUTOR', 'FIRST_TIME', 'FIRST_TIME_CONTRIBUTOR', 'MANNEQUIN', 'MEMBER', 'NONE', 'OWNER']
ValueError: 'FIRST_TIMER' is not a valid AuthorAssociation
```

### KB-018 — a stale webhook snapshot can overwrite the status of a merged pull request

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/792 · Scenarios: none

Fixed by #792 (837d799, in v1.7.0); never reproduced live by this harness: W-PR-STALE-SNAPSHOT guards it on a live
webapp run. The text below describes the defect as it was.

Evidence: `otterdog/webapp/db/service.py:505-564`, `otterdog/webapp/tasks/check_sync.py:73-133`.

`update_or_create_pull_request` writes the lifecycle fields (draft, status, timestamps) from the task's snapshot
unconditionally. CheckConfigurationInSyncTask sleeps at least 60 s (backoff) while holding the snapshot of the open
PR, so it can turn a merged PR back to `open`. Upstream incident: osgi/.eclipsefdn#25. PR #792 makes the update
conditional and atomic. Once it is merged, set `fixed_in` to the first release that contains it. The deterministic e2e check (injecting a stale
`converted_to_draft` snapshot after the merge) belongs to the webapp tier (W-PR-STALE-SNAPSHOT, whose reference to
#792 declares the expected delta).

### KB-019 — the sync status is `success` even when the configuration is out of sync

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/webapp/tasks/check_sync.py:236-257`.

`_update_final_status` posts `success` in both branches; only the description changes, to "otterdog sync check
failed, check comment history". The code comment says this is deliberate: the check is informational and must not
block merges. It is listed so that tests assert the description and the check-sync comment, never the state
(W-DRIFT-CHECKSYNC, OC-11). An exception gives `failure` with "otterdog detected out of sync changes, but they will
not prevent a successful merge" (KB-040).

### KB-020 — a ruleset status check written as `any:<context>` never converges

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.ruleset-any-status-check`

Evidence: `otterdog/models/ruleset.py:141-160`, `otterdog/models/ruleset.py:163-224`, `otterdog/models/__init__.py:248-272`,
`docs/reference/organization/repository/status-check.md:10-13`.

The docs say that for rulesets `any:` "is not needed ... and will give the same result as omitting it". otterdog
sends `any:ci` as `{"context": "ci"}` (lines 197-207) but reads it back as plain `ci` (lines 145-151). The embedded
diff then compares `any:ci` with `ci` on every plan, and every apply re-sends the same rule. Branch protection rules
are not affected: their GraphQL read maps a null app back to `any:` (`branch_protection_rule.py:273-283`).

#### Reproduction

Model round trip, offline, with no network: a configured status check goes through otterdog's own payload
mapping, is wrapped as the rule GitHub stores (no rule for an empty payload) and is read back:

```console
$ unshare -rn python - <<'EOF'      # run in the otterdog venv
import asyncio
from otterdog.models.repo_ruleset import RepositoryRuleset
from otterdog.models.ruleset import StatusCheckSettings
class NoApps:                        # provider stub: no app slug needs resolving
    async def get_app_ids(self, slugs):
        return {}
async def main():
    for checks in (["any:e2e-ci"], ["e2e-ci"], []):
        data = {"do_not_enforce_on_create": False, "strict": True, "status_checks": checks}
        payload = await StatusCheckSettings.dict_to_provider_data("e2e-test-org", data, NoApps())
        rules = [{"type": "required_status_checks", "parameters": payload}] if payload else []
        live = {"name": "rs", "target": "branch", "enforcement": "active", "rules": rules}
        read = RepositoryRuleset.from_provider_data("e2e-test-org", live).required_status_checks
        print(checks, "->", payload, "->", None if read is None else read.status_checks)
asyncio.run(main())
EOF
['any:e2e-ci'] -> {..., 'required_status_checks': [{'context': 'e2e-ci'}]} -> ['e2e-ci']
['e2e-ci']     -> {..., 'required_status_checks': [{'context': 'e2e-ci'}]} -> ['e2e-ci']
[]             -> {} -> None
```

The diff that follows, with BASE holding the read-back value:

```jsonnet
// BASE
  _repositories+: [orgs.newRepo('repo') { rulesets: [orgs.newRepoRuleset('rs') { required_status_checks+: { status_checks+: ['ci'] } }] }],
// HEAD
  _repositories+: [orgs.newRepo('repo') { rulesets: [orgs.newRepoRuleset('rs') { required_status_checks+: { status_checks+: ['any:ci'] } }] }],
```

```console
$ otterdog local-plan -c otterdog.json --local e2e-test-org       # exit code 0
  ~ repo_ruleset[name="rs", repository=repo] {
    ~ required_status_checks     = {
      ~ status_checks              = [
        ~ "ci"   -> "any:ci"
  Plan: 0 to add, 1 to change, 0 to delete.
```

### KB-021 — a ruleset with the template's empty newStatusChecks() never converges

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.ruleset-default-status-checks`

Evidence: `otterdog/models/ruleset.py:171-173`, `otterdog/models/ruleset.py:584-588`, `otterdog/models/ruleset.py:714-728`,
`otterdog/models/__init__.py:457-473`, `examples/template/otterdog-defaults.libsonnet:166-170`.

`newRepoRuleset` defaults `required_status_checks` to `newStatusChecks()` =
`{do_not_enforce_on_create: false, strict: false, status_checks: []}`. Since #562 an empty list sends no rule at all
(lines 171-173 return `{}`, so no rule is added at 714-728). GitHub then has no `required_status_checks` rule, and
otterdog reads the field back as `null` (584-588). `get_difference_from` compares the configured object with `null`
and reports a change on every plan, so every ruleset built from the template default never converges. `import`
writes `required_status_checks: null` explicitly, which avoids it. The harness's own rulesets either set non-empty
checks or `null`. The #562 regression scenario asserts the apply but not convergence, so that it is not masked by
this bug.

#### Reproduction

The model round trip above, third line: `[] -> payload {} -> read back None`. The diff that follows:

```jsonnet
// BASE (what is read back)
  _repositories+: [orgs.newRepo('repo') { rulesets: [orgs.newRepoRuleset('rs') { required_status_checks: null }] }],
// HEAD (template default)
  _repositories+: [orgs.newRepo('repo') { rulesets: [orgs.newRepoRuleset('rs')] }],
```

```console
$ otterdog local-plan -c otterdog.json --local e2e-test-org       # exit code 0
  ~ repo_ruleset[name="rs", repository=repo] {
    ~ required_status_checks     = {
      + do_not_enforce_on_create   = false
      + status_checks              = [
      + ]
      + strict                     = false
  Plan: 0 to add, 1 to change, 0 to delete.
```

### KB-022 — an org variable or secret selecting a repository created by the same apply fails

Status: **suspected** · Upstream: none · Scenarios: `cli.kb.org-variable-same-apply`

Evidence: `otterdog/models/github_organization.py:529-545`, `otterdog/models/organization_variable.py:91-93`,
`otterdog/providers/github/__init__.py:477-482`, `otterdog/operations/apply.py:135-151`.

Live patches are generated, and applied, in a fixed order: roles, teams, settings, org webhooks, org secrets, org
variables, org rulesets, then repositories. apply only moves read-only patches last. Adding an org variable with
`visibility: selected` resolves the ids of its repositories with one GET each (`get_repo_ids`). A repository created
by the same apply does not exist yet, so the variable patch fails with "failed to apply patch" and apply exits 1. A
second apply succeeds. One configuration change, for example one webapp PR, cannot add both. Org secrets with
selected repositories and org workflow settings use the same id lookup. `cli.org.variable` creates the repository
in a first step for this reason.

### KB-023 — org ruleset repository-name patterns after the first one warn spuriously

Status: **confirmed** · Upstream: none · Scenarios: `enterprise.kb.org-ruleset-repo-patterns`

Evidence: `otterdog/models/organization_ruleset.py:45-69`.

`all_repo_names = (x.name for x in repositories)` is a generator, consumed by the first `fnmatch.filter`. Every
later `include_repo_names` or `exclude_repo_names` pattern sees an empty sequence and gets the warning "does not
match any existing repository". Warnings also make `check-status` report the org as not valid and not in sync.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'enterprise' },
  rulesets+: [orgs.newOrgRuleset('org-rules') { include_repo_names: ['repo-a', 'repo-b'] }],
  _repositories+: [orgs.newRepo('repo-a'), orgs.newRepo('repo-b')],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 0
│ Warning:   org_ruleset[name="org-rules"] has an 'include_repo_names' pattern 'repo-b' that does not match any existing repository
  Validation succeeded': 0 info(s), 1 warning(s), 0 error(s)
```

Only the second pattern is reported, although both repositories are declared. Swapping the patterns moves the
warning to `repo-a`.

### KB-024 — an imported Free organization can fail validation (members_can_create_private_pages)

Status: **fixed** (1.8.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/925 · Scenarios: `cli.import.validate`
(tests/cli/test_import.py)

Evidence: `otterdog/models/organization_settings.py:126-130`, `otterdog/resources/schemas/settings.json:74-77`.

Fixed by #925 (c0d9203, in v1.8.0; "ignore the private pages setting reported for non-enterprise plans"):
`OrganizationSettings.get_mapping_from_provider` leaves `members_can_create_private_pages` unset when GitHub names a
plan other than `enterprise`, so the reported value is neither compared nor imported; enterprise organizations, and
an unknown plan (only owners read it), keep the value. The validation that refuses `true` below Enterprise is kept.
`cli.import.validate` runs strict on SUTs from 1.8.0 and stays an expected failure on older ones; the template's
`false` no longer differs from a Free or Team organization, so the baseline needs no hidden key for it. The text below
describes the defect as it was.

The validation accepts `members_can_create_private_pages: true` only with plan `enterprise`. The GitHub API was seen
to report `true` for a Free org (the maintainer's imported config, FACTS cli R 19), so `import` then writes a
configuration that does not validate. The import round trip test is marked with this bug. If the live value cannot
be changed on Free, the baseline might not converge either: the template renders `false` and the setting is a
REST setting. In that case C-BASELINE reports `members_can_create_private_pages` as pending. The target cannot
declare `true`, because that is an error on non-enterprise plans. Report it, so that the baseline renderer can hide
the key.

### KB-025 — a secret value containing two or more `:` crashes validation and apply

Status: **fixed** (1.8.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/923 · Scenarios: `O-KB-SECRET-WITH-COLONS`
(tests/offline/test_cli_exit_codes.py)

Evidence: `otterdog/models/secret.py:50-53`, `otterdog/config.py:234-236`.

Fixed by #923 (a196494, after v1.7.1; "restrict the secrets that an organization can reference"): `Secret.validate`
and `CredentialResolver.get_secret` split the value at its first `:` only (`re.split(":", value, maxsplit=1)`), so
`pass:a:b` is provider `pass` with path `a:b`. `O-KB-SECRET-WITH-COLONS` and the step `two-colons` of `O-VAL-SECRETS`
run strict on SUTs from 1.8.0 (their dev builds included) and stay expected failures on older ones. The text below
describes the defect as it was.

`provider_type, _ = re.split(":", value)` unpacks into exactly two names. `a:b:c` raises ValueError "too many values
to unpack" and the command exits 2. `CredentialResolver.get_secret` has the same split, so an apply crashes too.
Offline scenarios may use the literal (`pass:a:b`, several `:`; live scenarios cannot): a step declaring
`known_bug: KB-025` with `validate: {ok: true}` reproduces it as an expected failure while the other steps stay strict
(writing-scenarios.md, "Known bugs"); since the bug is declared per step, it lists no scenario here.

#### Reproduction

```jsonnet
  _repositories+: [orgs.newRepo('repo') { secrets: [orgs.newRepoSecret('S') { value: 'a:b:c' }] }],
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   too many values to unpack (expected 2)
```

The step `two-colons` of `O-VAL-SECRETS` (`scenarios/offline/secrets/val-secrets.yaml`) asserts the same offline as a
step-level known bug. Webhook secrets with several `:` are not split at validation: they crash at apply time instead
(KB-057).

### KB-026 — plain secret values are echoed in validate/plan output and in the webapp's validation comments

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/models/secret.py:56-61`, `otterdog/models/webhook.py:85-95`,
`otterdog/webapp/tasks/validate_pull_request.py:157-181`, `otterdog/webapp/tasks/validate_pull_request.py:207-211`.

A secret or webhook secret that does not use a credential provider produces the warning "has a value
'&lt;value&gt;' that does not use a credential provider", which contains the value itself. The webapp renders the same
validation output into the PR comment, which is public on a public config repository. The harness only allows dummy
values (SPEC 5.8) and redacts every registered secret.

#### Reproduction

```jsonnet
  _repositories+: [orgs.newRepo('repo') { secrets: [orgs.newRepoSecret('S') { value: 'plain-value' }] }],
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 0
│ Warning:   repo_secret[name="S"] has a value 'plain-value' that does not use a credential provider.
  Validation succeeded': 0 info(s), 1 warning(s), 0 error(s)
```

Also visible in the golden sample `tests/unit/data/validate-warnings.txt`. In passing: the stray quote in
`Validation succeeded':` is a cosmetic bug of `operations/validate.py`.

### KB-027 — auto-merge eligibility compares GraphQL team names with the admin team slugs and approval patterns

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/webapp/tasks/retrieve_team_membership.py:86-89`, `otterdog/webapp/tasks/update_pull_request.py:62-70`,
`otterdog/webapp/tasks/__init__.py:280-297`, `otterdog/webapp/utils.py:384-392`,
`otterdog/resources/graphql/get-team-membership.gql:1-15`.

The GraphQL query returns both `name` and `slug` of the author's (and approvers') teams, but RetrieveTeamMembershipTask
and UpdatePullRequestTask keep only `team["name"]`. They compare those names with `GITHUB_ADMIN_TEAMS` and with the
approval patterns. Elsewhere the same settings are slugs: the admin checks of `/otterdog apply` and `/otterdog
done`, and `get_teams_matching_approval_pattern`, which matches `team_slugs`. The team links in the team-info comment
are built from the name too. A team whose display name differs from its slug, for example "Project Leads" with slug
`project-leads`, therefore never makes its members eligible for auto-merge, nor its approvals count. The harness
requires team names that equal their slugs (`^[a-z0-9][a-z0-9-]*$`, validated in the target file), so its webapp
tier does not hit this.


### KB-028 — organization variables are never validated

Status: **confirmed** · Upstream: none · Scenarios: none

Since #878 (v1.7.0) an unknown visibility is refused by the schema at load (step `invalid-visibility` of
`O-VAL-ORGVAR`, asserted per SUT by `ENUM_SCHEMA_STEPS` of `tests/offline/test_scenarios.py`); the lowercase and
`GITHUB_` names and the plan-gated visibility still pass.

Evidence: `otterdog/models/github_organization.py:196-234`, `otterdog/models/organization_variable.py:40-63`,
`otterdog/models/variable.py:29-42`.

Coverage finding F-01. `GitHubOrganization.validate` validates the settings, roles, teams, webhooks, secrets,
rulesets and repositories, but it has no loop over `self.variables`. So `OrganizationVariable.validate` (visibility
values, `private` on a free plan, `selected_repositories` without `selected`) and `Variable.validate` (the `GITHUB_`
prefix, uppercase names) never run for organization variables. Repository and environment variables are validated
by their parents. The errors otterdog defines for organization variables never print, and the configuration goes on
to the apply, where GitHub decides what happens.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  variables+: [
    orgs.newOrgVariable('lower_case') { value: 'x', visibility: 'private' },
    orgs.newOrgVariable('GITHUB_X') { value: 'x', visibility: 'nonsense', selected_repositories: ['a'] },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 0
  Validation succeeded
```

Four errors and one warning were expected. The same two objects declared with `orgs.newOrgSecret` (`value:
'********'`) are validated (secrets accept lowercase names), and so is a lowercase repository variable:

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # the org secrets: exit code 3
│ Error:   org_secret[name="lower_case"] has 'visibility' of value 'private', which is not available for an organization with free plan.
│ Error:   org_secret[name="GITHUB_X"] starts with prefix 'GITHUB_' which is not allowed for secrets.
│ Error:   org_secret[name="GITHUB_X"] has 'visibility' of value 'nonsense', while only values ('public' | 'private' | 'selected') are allowed.
│ Warning:   org_secret[name="GITHUB_X"] has 'visibility' set to 'nonsense', but 'selected_repositories' is set to '['a']', setting will be ignored.
  Validation failed: 2 info(s), 1 warning(s), 3 error(s)
$ otterdog validate -c otterdog.json --local e2e-test-org         # orgs.newRepoVariable('lower_case'): exit code 1
│ Error:   repo_variable[name="lower_case", repository=r1] has 'name' of value 'lower_case' which is not uppercase, while only uppercase names are allowed for variables.
```

### KB-029 — an invalid workflows.allowed_actions crashes validation with a KeyError

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/878 · Scenarios: none

Unreachable since #878 (a26b543, in v1.7.0): the workflow settings schemas enumerate `allowed_actions`, so an invalid
value is a load error (`failed to load configuration: invalid value at 'settings.workflows.allowed_actions': 'some' is
not one of ['all', 'local_only', 'selected']`, exit 1) before the model code that crashes. The steps that reproduce
the crash are asserted per SUT by `ENUM_SCHEMA_STEPS` of `tests/offline/test_scenarios.py`. The text below describes
the defect as it was.

Evidence: `otterdog/models/workflow_settings.py:94-99`, `otterdog/models/workflow_settings.py:101-106`,
`otterdog/models/repo_workflow_settings.py:99-105`, `otterdog/models/workflow_settings.py:115-123`,
`otterdog/cli.py:999-1001`.

Coverage finding F-02. The level of a value comes from a plain lookup, `_allowed_actions_level[allowed_actions]`.
The settings validation records the documented error ("settings has 'workflows.allowed_actions' of value ..."), but
the validation of every repository then compares its actions with the organization's
(`are_actions_more_restricted`), and the lookup raises KeyError for the invalid value. The exception discards the
whole validation result: the CLI prints only the key and exits 2. An invalid repository value crashes the same way,
because it is compared with the organization's value.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free', workflows+: { allowed_actions: 'some' } },
  _repositories+: [orgs.newRepo('r1')],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   'some'
```

Without the repository the documented error appears (exit code 1):
`settings has 'workflows.allowed_actions' of value 'some', while only values ('all' | 'local_only' | 'selected') are
allowed.` A repository with `workflows+: { allowed_actions: 'x' }` under the template's organization settings prints
`Error:   'x'` (exit code 2).

### KB-030 — a required custom property without default crashes loading when a repository exists

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/models/repository.py:296-303`, `otterdog/models/github_organization.py:349-351`,
`otterdog/models/custom_property.py:83-90`.

Coverage finding F-03. Repositories are coerced from the organization settings while the configuration loads. For a
required property that a repository does not set, the coercion copies the property's `default_value`, and it raises
`ValueError("unexpected None value")` when there is none. The validation error written for exactly this case ("has
'required' set to 'true', but no property 'default_value' is specified") is only printed when the organization has
no repository at all.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free', custom_properties+: [orgs.newCustomProperty('p') { required: true, default_value: null }] },
  _repositories+: [orgs.newRepo('r1')],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   unexpected None value
```

Without the repository (exit code 1):
`custom_property[name="p"] has 'required' set to 'true', but no property 'default_value' is specified.`

### KB-031 — missing keys of required_pull_request / required_merge_queue are never reported, the apply crashes

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/models/ruleset.py:57-65`, `otterdog/models/ruleset.py:240-248`,
`otterdog/models/__init__.py:329-350`, `otterdog/models/ruleset.py:128-136`, `otterdog/models/ruleset.py:698-712`,
`otterdog/models/ruleset.py:296-312`, `otterdog/models/ruleset.py:746-760`,
`otterdog/providers/github/rest/requester.py:123-125`, `otterdog/operations/apply.py:146-153`, openapi:
`repository-rule-pull-request` parameters require `required_approving_review_count` (and four more),
`repository-rule-merge-queue` requires all seven parameters.

Coverage finding F-04. `PullRequestSettings.validate` and `MergeQueueSettings.validate` look for unset parameters by
iterating `self.keys(False)`, but `keys()` skips unset keys by default (`exclude_unset_keys=True`). The error "has not
set required parameter 'required_pull_request.&lt;key&gt;'" can therefore never print. `StatusCheckSettings.validate`
iterates a fixed key list since #790 and works. The incomplete rule then reaches the apply. The pull request
parameters carry `UNSET`, which `json.dumps` in the REST requester cannot serialize (TypeError). The merge queue
mapping reads every key and raises jsonbender's BendingException. Neither is a RuntimeError, the only exception the
apply loop catches per patch: the apply stops at that patch, the patches after it are not applied, and the CLI exits
2.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [
    orgs.newRepo('r1') {
      rulesets: [
        orgs.newRepoRuleset('pr-only') {
          required_pull_request: { requires_code_owner_review: true },
          required_status_checks: null,
        },
        orgs.newRepoRuleset('mq-only') {
          required_pull_request: null,
          required_status_checks: null,
          required_merge_queue: { merge_method: 'MERGE' },
        },
      ],
    },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 0
  Validation succeeded
```

The same ruleset with `required_status_checks: { status_checks: ['ci'] }` gets the error (exit code 1):
`repository[name="r1", repository=r1] has not set required parameter 'required_status_checks.strict'.`

The payload an apply would send, built by the model (`RepositoryRuleset.to_provider_data`, the call of
`repo_ruleset.py:49-53`), offline:

```console
$ unshare -rn python - <<'EOF'      # run in the otterdog venv
import asyncio, json
from otterdog.models.repo_ruleset import RepositoryRuleset
ruleset = {"name": "rs", "target": "branch", "enforcement": "active", "bypass_actors": [],
           "include_refs": ["~DEFAULT_BRANCH"], "exclude_refs": [], "allows_creations": False,
           "allows_deletions": False, "allows_updates": True, "allows_force_pushes": False,
           "requires_commit_signatures": False, "requires_linear_history": False,
           "required_status_checks": None, "requires_deployments": False}
async def main():
    for nested in ({"required_pull_request": {"requires_code_owner_review": True}, "required_merge_queue": None},
                   {"required_pull_request": None, "required_merge_queue": {"merge_method": "MERGE"}}):
        model = RepositoryRuleset.from_model_data({**ruleset, **nested})
        try:  # the payload of an apply (repo_ruleset.py:49-53), then what the REST requester sends
            payload = await model.to_provider_data("e2e-test-org", None)
            print(payload["rules"][-1])
            json.dumps(payload)
        except Exception as exc:
            print(type(exc).__name__, exc)
asyncio.run(main())
EOF
{'type': 'pull_request', 'parameters': {'required_approving_review_count': <UNSET>, 'dismiss_stale_reviews_on_push': False, 'require_code_owner_review': True, 'require_last_push_approval': False, 'required_review_thread_resolution': False}}
TypeError Object of type _Unset is not JSON serializable
BendingException Error for key max_entries_to_build: 'build_concurrency'
```

### KB-032 — team_permissions values: an uncaught schema error, the model's check is dead code

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/resources/schemas/team-permission.json:1-11`, `otterdog/resources/schemas/repository.json:89-95`,
`otterdog/models/github_organization.py:285-296`, `otterdog/models/repository.py:194-205`,
`otterdog/models/repository.py:491-499`.

Coverage finding F-05. The repository schema restricts `team_permissions` values to `pull`, `triage`, `push`,
`maintain` and `admin`. A blocking schema error is raised as it is while the configuration loads, so the CLI prints
the jsonschema dump and exits 2. The model's own check, which also accepts the uppercase `READ`, `TRIAGE`, `WRITE`,
`MAINTAIN` and `ADMIN` and has a readable message ("invalid permission ... allowed values are ('read/pull' | 'triage'
| 'write/push' | 'maintain' | 'admin')"), is never reached.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [orgs.newRepo('r1') { team_permissions: { 'team-a': 'super' } }],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   'super' is not one of ['pull', 'triage', 'push', 'maintain', 'admin']
│
│          Failed validating 'enum' in schema['properties']['repositories']['items']['properties']['team_permissions']['patternProperties']['.*']:
```

`'WRITE'`, accepted by the model, gives the same error.

### KB-033 — repository rules that depend on organization settings never fire

Status: **confirmed** · Upstream: none · Scenarios: none

Since #878 (v1.7.0) an invalid `gh_pages_visibility` is refused by the schema at load, before the coercion: the
step `pages-visibility-below-enterprise` is asserted per SUT by `ENUM_SCHEMA_STEPS` of `tests/offline/test_scenarios.py`
(this bug before #878, the load error since). The other three rules still never fire, and since #665 (v1.7.0) neither does the Info about
`immutable_releases_enabled` disabled while the organization enforces immutable releases (`repository.py:571-576` of
main d9dac78; the coercion unsets the field at `:374-375`): step `repository-setting-enforced` of
`O-VAL-IMMUTABLE-RELEASES` declares the bug.

Evidence: `otterdog/models/github_organization.py:349-351`, `otterdog/models/repository.py:284-316`,
`otterdog/models/repository.py:436-465`, `otterdog/models/repository.py:583-600`.

Coverage finding F-06. `GitHubOrganization.from_model_data` replaces every repository by its coerced copy while the
configuration loads, and validation runs on the copies. The coercion clears exactly the values that four documented
messages test:

- `has_projects` is unset when the organization disables `has_organization_projects`: the warning "has
  'has_projects' enabled, while the organization disables 'has_organization_projects'" never prints;
- `web_commit_signoff_required` is unset when the organization requires signoff: the warning "has
  'web_commit_signoff_required' disabled, while the organization requires it" never prints;
- `has_discussions` becomes `true` on the organization's discussion source repository: the error "has
  'has_discussions' disabled, while the organization uses this repo as source repository for discussions" never
  prints, and a configured `false` is silently managed as `true`;
- `gh_pages_visibility` is unset below the enterprise plan: a `private` value is ignored without a message.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: {
    plan: 'free',
    has_organization_projects: false,
    web_commit_signoff_required: true,
    has_discussions: true,
    discussion_source_repository: 'e2e-test-org/r3',
  },
  _repositories+: [
    orgs.newRepo('r1') { has_projects: true },
    orgs.newRepo('r2') { web_commit_signoff_required: false },
    orgs.newRepo('r3') { has_discussions: false },
    orgs.newRepo('r4') {
      gh_pages_build_type: 'workflow',
      gh_pages_visibility: 'private',
      environments: [orgs.newEnvironment('github-pages') { deployment_branch_policy: 'selected', branch_policies: ['main'] }],
    },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 0
  Validation succeeded
```

With `plan: 'enterprise'` only the Pages rule appears (exit code 1): `repository[name="r4"] has 'gh_pages_visibility'
set to value 'private', but this setting is only available for private repositories.` The three other messages never
print on any plan.

### KB-034 — validate and plan exit with the number of validation errors

Status: **confirmed** · Upstream: none · Scenarios: `O-KB-EXIT-STATUS-ERROR-COUNT` (tests/offline/test_cli_exit_codes.py)

Evidence: `otterdog/operations/validate.py:102`, `otterdog/operations/plan.py:121-139`, `otterdog/cli.py:993-997`,
`otterdog/cli.py:999-1001`.

Coverage finding F-07. `ValidateOperation.execute` and `PlanOperation.handle_finish` return the number of errors,
and the CLI exits with the largest value of its organizations (`sys.exit(exit_code)`). Two errors therefore exit 2,
like an uncaught exception (`cli.py:999-1001`). The exit status is that number modulo 256, so 256 errors exit 0, as
a success. `local-plan` behaves the same. Scripts and CI jobs must read the output. The harness never uses the exit
code alone (see also KB-001 and KB-011).

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [orgs.newRepo('r1') { squash_merge_commit_title: 'BAD' }],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
  Validation failed: 0 info(s), 0 warning(s), 2 error(s)
```

256 repositories with an invalid topic:

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [orgs.newRepo('r%d' % i) { topics: ['Bad'] } for i in std.range(1, 256)],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 0
  Validation failed: 0 info(s), 0 warning(s), 256 error(s)
$ otterdog local-plan -c otterdog.json --local e2e-test-org       # exit code 0 (BASE: the bare organization)
  Planning aborted due to validation errors.
```

### KB-035 — the environment docs use newEnvironmentSecret / newEnvironmentVariable

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/878 · Scenarios: none

Fixed by #878 (a26b543, in v1.7.0): the reference pages and guides use `orgs.newEnvSecret` and `orgs.newEnvVariable`.
The text below describes the defect as it was.

Evidence: `docs/reference/organization/repository/environment/index.md:45-54`,
`examples/template/otterdog-defaults.libsonnet:288-292`.

Coverage finding F-08. The example of the environment reference page calls `orgs.newEnvironmentSecret` and
`orgs.newEnvironmentVariable`. The template defines `newEnvSecret` and `newEnvVariable`, so the copied example does
not load.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [
    orgs.newRepo('r1') {
      environments: [
        orgs.newEnvironment('e1') { secrets+: [orgs.newEnvironmentSecret('TEST_SECRET') { value: '********' }] },
      ],
    },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 1
│ Error:   Validation failed
│          failed to load configuration: failed to evaluate jsonnet file: no such field: newEnvironmentSecret
│          There is fields with similar names present: newEnvironment, newEnvSecret, newEnvVariable
```

With `orgs.newEnvSecret` and `orgs.newEnvVariable` the configuration validates.

### KB-036 — the template comment of deployment_branch_policy lists values validation rejects

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/878 · Scenarios: none

Fixed by #878 (a26b543, in v1.7.0): the template comment reads `# Can be one of: all, protected, selected`, and the
environment schema refuses any other value at load. The text below describes the defect as it was.

Evidence: `examples/template/otterdog-defaults.libsonnet:281-282`, `otterdog/models/environment.py:128-135`,
`docs/reference/organization/repository/environment/index.md:9`.

Coverage finding F-09. The template documents `# Can be one of: all, protected_branches, branch_policies`. The
validation and the reference page accept `all`, `protected` or `selected`, so a value taken from the comment is an
error.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [
    orgs.newRepo('r1') {
      environments: [
        orgs.newEnvironment('e1') { deployment_branch_policy: 'protected_branches' },
        orgs.newEnvironment('e2') { deployment_branch_policy: 'branch_policies', branch_policies: ['main'] },
      ],
    },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   environment[name="e1", repository=r1] has 'deployment_branch_policy' of value 'protected_branches', while only values ('all' | 'protected' | 'selected') are allowed.
│ Error:   environment[name="e2", repository=r1] has 'deployment_branch_policy' of value 'branch_policies', while only values ('all' | 'protected' | 'selected') are allowed.
│ Warning:   environment[name="e2", repository=r1] has 'deployment_branch_policy' set to 'branch_policies', but 'branch_policies' is set to '['main']', setting will be ignored.
```

### KB-037 — the team privacy error lists ('secret' | 'closed')

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/878 · Scenarios: step
`privacy-message` of `cli.kb.team-privacy-message`

Fixed by #878 (a26b543, in v1.7.0; "Configuration guides playground"): the team schema gives `privacy` the enum
`['secret', 'visible']`, so a configuration with any other value fails to load ("failed to load configuration: invalid
value at 'teams[name=\"...\"].privacy': 'closed' is not one of ['secret', 'visible']", exit 1) before the model's
check runs, and the wrong list is never printed. The message itself is still in `otterdog/models/team.py`, unreachable
from a configuration. Seen live in the nightly 44545614854 (1.8.0 and main 144eae5): `cli.validate.teams` still
expected the model's message and failed, `cli.kb.team-privacy-message` was an expected failure for the wrong reason;
both now assert the load error. The text below describes the defect as it was.

Evidence: `otterdog/models/team.py:77-83`, `docs/reference/organization/team.md:7`,
`otterdog/resources/schemas/team.json:12` (enum since #878, v1.7.0).

Coverage finding F-10. The check accepts `secret` and `visible`, but its message names `('secret' | 'closed')`.
`closed` is the REST API's word for `visible` (the model maps it when reading), and it is exactly the value the
message suggests and the check rejects.

#### Reproduction

A team validation lists the organization members once, through REST. This reproduction replaces only that read with
a constant ("no members"):

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  teams+: [
    orgs.newTeam('team-closed') { privacy: 'closed' },
    orgs.newTeam('team-visible') { privacy: 'visible' },
  ],
}
```

```console
$ unshare -rn python - <<'EOF'      # run in the otterdog venv, inside the workspace, same environment as above
import sys
from otterdog.providers.github.rest import org_client
async def list_members(self, org_id, two_factor_disabled=False):
    return []                        # the one GitHub read of a team validation: no members
org_client.OrgClient.list_members = list_members
from otterdog.cli import cli
sys.argv = ["otterdog", "validate", "-c", "otterdog.json", "--local", "e2e-test-org"]
cli()
EOF
│ Error:   team[name="team-closed"] has 'privacy' of value 'closed', while only values ('secret' | 'closed') are allowed.
  Validation failed: 0 info(s), 0 warning(s), 1 error(s)
# exit code 1
```

### KB-038 — two validation messages print Python sets in a random order

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/878 · Scenarios: none

Unreachable since #878 (a26b543, in v1.7.0): `fork_pr_approval_policy` and `code_scanning_default_languages` are
schema enums, so an invalid value is a load error listing the allowed values in the schema order, before the two
messages that print a set. The text below describes the defect as it was.

Evidence: `otterdog/models/workflow_settings.py:30-34`, `otterdog/models/workflow_settings.py:143-150`,
`otterdog/models/repository.py:611-618`, `otterdog/models/repository.py:731-732`.

Coverage finding F-11. The `fork_pr_approval_policy` error formats the set `_FORK_PR_APPROVAL_POLICIES` directly,
and the code scanning language error joins the set `_valid_code_scanning_languages`. String hashing is randomized per
process (`PYTHONHASHSEED`), so the values come in a different order from one run to the next. Scenarios assert only
the stable prefix of these messages; otterdog could sort the values.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free', workflows+: { fork_pr_approval_policy: 'nobody' } },
}
```

```console
$ PYTHONHASHSEED=1 otterdog validate -c otterdog.json --local e2e-test-org | grep -o "while only values.*"
while only values {'all_external_contributors', 'first_time_contributors', 'first_time_contributors_new_to_github'} are allowed.
$ PYTHONHASHSEED=2 otterdog validate -c otterdog.json --local e2e-test-org | grep -o "while only values.*"
while only values {'first_time_contributors', 'first_time_contributors_new_to_github', 'all_external_contributors'} are allowed.
```

### KB-039 — an unknown role in ruleset bypass_actors validates, the apply crashes with a KeyError

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/models/ruleset.py:360-361`, `otterdog/models/ruleset.py:648-654`,
`otterdog/models/repo_ruleset.py:48-53`, `otterdog/operations/apply.py:146-153`.

Coverage finding F-12. A `#<role>` bypass actor is mapped with `cls._inverted_roles[role]`, which only knows
`RepositoryAdmin`, `Write`, `Maintain` and `OrganizationAdmin`. Validation does not check the role, so `#Admin` (or
a typo) validates and plans as a normal ruleset. Building the payload of the apply then raises KeyError, which is
not a RuntimeError: the apply stops at that patch, the patches after it are not applied, and the CLI exits 2.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [
    orgs.newRepo('r1') {
      rulesets: [orgs.newRepoRuleset('rs') { bypass_actors: ['#Admin'], required_status_checks: null }],
    },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 0
  Validation succeeded
```

The payload of the apply, built by the model, offline:

```console
$ unshare -rn python - <<'EOF'      # run in the otterdog venv
import asyncio
from otterdog.models.repo_ruleset import RepositoryRuleset
ruleset = {"name": "rs", "target": "branch", "enforcement": "active", "include_refs": ["~DEFAULT_BRANCH"],
           "exclude_refs": [], "allows_creations": False, "allows_deletions": False, "allows_updates": True,
           "allows_force_pushes": False, "requires_commit_signatures": False, "requires_linear_history": False,
           "required_pull_request": None, "required_status_checks": None, "requires_deployments": False,
           "required_merge_queue": None}
async def main():
    for actors in (["#Maintain"], ["#Admin"]):
        model = RepositoryRuleset.from_model_data({**ruleset, "bypass_actors": actors})
        try:  # '#role' actors need no provider call
            print(actors, "->", (await model.to_provider_data("e2e-test-org", None))["bypass_actors"])
        except Exception as exc:
            print(actors, "->", type(exc).__name__, exc)
asyncio.run(main())
EOF
['#Maintain'] -> [{'actor_id': 2, 'actor_type': 'RepositoryRole', 'bypass_mode': 'always'}]
['#Admin'] -> KeyError 'Admin'
```

### KB-040 — a crashing sync check posts a misleading failure status

Status: **confirmed** · Upstream: none · Scenarios: `W-SYNC-FAILURE` (tests/webapp/test_commands.py)

Evidence: `otterdog/webapp/tasks/check_sync.py:135-139`, `otterdog/webapp/tasks/check_sync.py:225-234`,
`otterdog/webapp/tasks/__init__.py:67-78`.

Coverage finding F-13. When the sync plan raises (a rate limit, an unloadable BASE configuration, a GitHub error),
`Task.execute` passes the exception to `_post_execute`. `CheckConfigurationInSyncTask` then posts the sync context as
`failure` with the description "otterdog detected out of sync changes, but they will not prevent a successful merge".
Nothing was detected: the task failed. A required sync context (branch protection or ruleset) then blocks the merge,
contrary to the description. An out-of-sync result without an exception is `success` (KB-019). The pull request is
not updated either (`in_sync`, auto-merge), because that only happens in `_update_final_status`.

Since otterdog 1.7.0 (#777) an unloadable BASE no longer raises: the plan reports the load error and the check ends
`success` (KB-067; seen live in the nightly 44545614854 on 1.8.0, where `W-SYNC-FAILURE` still broke main with a
schema error). `W-SYNC-FAILURE` therefore removes the org config from main: the check's read of
`otterdog/<org>.jsonnet` answers 404 and raises. The same nightly also showed a live raise: the webapp's GitHub App
lacked the organization Dependabot secrets permission, so every sync plan failed on `GET /orgs/{org}/dependabot/secrets`
(403 "Resource not accessible by integration").

#### Reproduction

The webapp code of the image the harness built from 9bdeb75, without network. GitHub REST and MongoDB are replaced
by recorders, and the sync plan raises:

```console
$ docker run --rm --network none --read-only -v "$PWD/kb040.py:/tmp/kb040.py:ro" \
      --entrypoint /app/.venv/bin/python otterdog-e2e/otterdog:sha-9bdeb75 /tmp/kb040.py 2>/dev/null
failure  otterdog-sync: otterdog detected out of sync changes, but they will not prevent a successful merge
success  otterdog-sync: otterdog sync check failed, check comment history
```

`kb040.py`:

```python
import asyncio
from types import SimpleNamespace as NS
from quart import Quart
import otterdog.webapp.webhook  # noqa: F401 - the app's import order (circular imports)
import otterdog.webapp.tasks as tasks
import otterdog.webapp.tasks.check_sync as check_sync

statuses = []


async def nothing(*args, **kwargs):
    return None


async def record_status(org_id, repo, sha, state, context, description):
    statuses.append(f"{state:8} {context}: {description}")


async def rest_api(installation_id):  # GitHub REST: records the commit statuses
    return NS(commit=NS(create_commit_status=record_status), statistics=tasks.RequestStatistics(), close=nothing)


async def pre_execute(self):  # the pre-checks passed: the sync plan starts
    self._pull_request = NS(number=1, head=NS(sha="0" * 40))
    return True


async def execute(self):  # any exception of the sync plan (rate limit, unloadable BASE, ...)
    raise RuntimeError("API rate limit exceeded")


async def pull_request_model(*args, **kwargs):
    return NS(can_be_automerged=lambda: asyncio.sleep(0, result=False))


tasks.get_rest_api_for_installation = rest_api
for name in ("create_task", "schedule_task", "fail_task", "finish_task"):  # MongoDB
    setattr(tasks, name, nothing)
check_sync.update_or_create_pull_request = pull_request_model
Task = check_sync.CheckConfigurationInSyncTask
Task._pre_execute, Task._execute = pre_execute, execute


async def main():
    app = Quart("kb040")
    app.config["GITHUB_WEBHOOK_SYNC_CONTEXT"] = "otterdog-sync"
    async with app.app_context():
        task = Task(1, "e2e-test-org", "otterdog-configs", 1)
        await task.execute()  # Task.execute: the exception goes to _post_execute
        await task._update_final_status(False)  # for comparison: the out-of-sync result without an exception
    print("\n".join(statuses))


asyncio.run(main())
```

### KB-041 — two_factor_requirement is never read through the web UI

Status: **confirmed** · Upstream: none · Scenarios: `webui.kb.import-two-factor` (tests/web_ui/test_web_settings.py)

Evidence: `otterdog/resources/github-web-settings.jsonnet:40-42`, `otterdog/resources/schemas/settings.json:102-105`,
`otterdog/providers/github/__init__.py:33-35`, `otterdog/providers/github/__init__.py:116-120`,
`otterdog/providers/github/web.py:93-99`, `otterdog/models/organization_settings.py:68`,
e2e: `src/otterdog_acceptance/webui/mapping.py` (the web-UI tier reads it through REST and never toggles it).

Found by the web-UI tier. The settings schema declares `two_factor_requirement` as a web setting, and the provider
requests it from the web client whenever `-n` is not given. The page definitions name it `two_factor_required`, and
the web client loads only the pages that define a requested name, so the security page is never loaded and the value
never comes back. `plan`, `import` and `show-live` without `-n` never see it (an imported configuration shows the
template's `true`, whatever GitHub has). The model marks it read-only, so otterdog never writes it either, and a drift
of this security setting goes unnoticed. REST reports it (`two_factor_requirement_enabled` of `GET /orgs/{org}`).

#### Reproduction

The page selection of the real web client, offline (no browser, no login):

```console
$ unshare -rn python - <<'EOF'      # run in the otterdog venv
from otterdog.providers.github import _SETTINGS_WEB_KEYS
from otterdog.providers.github.web import WebClient
web = WebClient(credentials=None)    # page selection only: no browser, no login
defined = {setting["name"] for page in web.web_settings_definition.values() for setting in page}
print("schema web keys without a page definition:", sorted(_SETTINGS_WEB_KEYS - defined))
for keys in ({"two_factor_requirement"}, {"members_can_delete_issues"}):
    print(sorted(keys), "-> pages loaded:", [url for url, _ in web._get_pages(keys)])
EOF
schema web keys without a page definition: ['discussion_source_repository_id', 'two_factor_requirement']
['two_factor_requirement'] -> pages loaded: []
['members_can_delete_issues'] -> pages loaded: ['settings/member_privileges']
```

`discussion_source_repository_id` is an internal key of the updates (`providers/github/__init__.py:34-35`).

### KB-042 — list-blueprints and approve-blueprints crash with ModuleNotFoundError without the webapp dependencies

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.blueprint-commands-without-webapp`

Evidence: `otterdog/operations/list_blueprints.py:17`, `otterdog/operations/approve_blueprints.py:16`,
`otterdog/cli.py:384`, `otterdog/cli.py:395`, `otterdog/webapp/__init__.py:18`.

Both operation modules import `otterdog.webapp.db.models` at module level. The published distribution excludes
`otterdog/webapp` (pyproject.toml `exclude`) and the webapp's dependencies (quart, quart-flask-patch, odmantic, ...) are
the optional `app` dependency group, so with the CLI alone the two commands die with a traceback (exit 1) before
anything else runs: `pip install otterdog` gives "No module named 'otterdog.webapp'", `poetry sync --only main` (the
harness's host install) "No module named 'quart_flask_patch'". Only the development setup (`make init`, every group)
and the webapp image can run them. The test asserts the documented refusal without `defaults.base_url` ("no base_url
set which is required when using operation '&lt;command&gt;'", exit 2).

#### Reproduction

```console
$ pip install <otterdog checkout>        # or: poetry sync --only main
$ otterdog list-blueprints -c otterdog.json e2e-test-org        # exit code 1, same for approve-blueprints
  File ".../otterdog/operations/list_blueprints.py", line 17, in <module>
    from otterdog.webapp.db.models import BlueprintStatusModel
ModuleNotFoundError: No module named 'otterdog.webapp'
```

### KB-043 — delete-file crashes with an UnboundLocalError when GitHub refuses the deletion

Status: **fixed** (1.9.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/961 · Scenarios:
`cli.kb.delete-file-refused`

Evidence: `otterdog/operations/delete_file.py:85-104`, `otterdog/providers/github/rest/content_client.py:145-149`.

Fixed by #961 ("fix(cli): report failures of delete-file and dispatch-workflow", squash 97bce29, 2026-11-19, after
v1.8.0, released in 1.9.0): a refused deletion now prints 'failed' and 'failure deleting file' with exit 1 (the
RuntimeError of the content client is caught before any read of the result). The scenario passed on main (XPASS, nightly
45395404229, automation shard) and still fails as expected on 1.8.0.

`DeleteFileOperation.execute` assigns `deleted_file` inside a `try` whose `except RuntimeError` only records the error;
when the DELETE of the contents API fails (a protected default branch, missing permissions) the next line reads the
unbound variable. The intended 'failure deleting file' message and exit code 1 are unreachable: the command prints
"cannot access local variable 'deleted_file' where it is not associated with a value" and exits 2.

#### Reproduction

The DELETE answer is replaced by the RuntimeError the content client raises for a refused deletion (409); run in the
otterdog venv inside a workspace whose configuration declares the repository:

```python
# unshare -rn python repro.py
from otterdog import cli
from otterdog.providers.github.rest.content_client import ContentClient


async def delete_content(self, org_id, repo_name, path, message=None):
    raise RuntimeError(f"failed deleting content '{path}' in repo '{repo_name}':\n(status=409)")


ContentClient.delete_content = delete_content
cli.cli.main(["delete-file", "-c", "otterdog.json", "--local", "-r", "repo", "--path", "E2E.md", "e2e-test-org"])
```

```console
  Deleting file 'E2E.md' in repository 'e2e-test-org/repo': ╷
│ Error:   cannot access local variable 'deleted_file' where it is not associated with a value
╵                                                                     # exit code 2
```

### KB-044 — delete-file reports 'succeeded' for a file that does not exist

Status: **fixed** (1.9.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/961 · Scenarios:
`cli.kb.delete-file-missing`

Evidence: `otterdog/operations/delete_file.py:96-99`, `otterdog/providers/github/rest/content_client.py:130-139`.

Fixed by #961 ("fix(cli): report failures of delete-file and dispatch-workflow", squash 97bce29, 2026-11-19, after
v1.8.0, released in 1.9.0): the content client returns False only for a 404, and delete-file prints 'not found, nothing
to delete' instead of 'succeeded'. The scenario passed on main (XPASS, nightly 45395404229, automation shard) and still
fails as expected on 1.8.0.

`ContentClient.delete_content` returns False when the file is not found (no sha), and the operation prints
"succeeded" for both outcomes (only the color differs, green or red, invisible with NO_COLOR and in logs), exit 0.

#### Reproduction

As for KB-043, with the GET of the file answering 404:

```python
from otterdog import cli
from otterdog.providers.github.rest.content_client import ContentClient


async def get_content_object(self, org_id, repo_name, path, ref=None):
    raise RuntimeError("failed retrieving content: (status=404)")


ContentClient.get_content_object = get_content_object
cli.cli.main(["delete-file", "-c", "otterdog.json", "--local", "-r", "repo", "--path", "missing.md", "e2e-test-org"])
```

```console
  Deleting file 'missing.md' in repository 'e2e-test-org/repo': succeeded           # exit code 0
```

### KB-045 — dispatch-workflow exits 0 when GitHub refuses the dispatch

Status: **fixed** (1.9.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/961 · Scenarios:
`cli.kb.dispatch-workflow-exit-code`

Evidence: `otterdog/operations/dispatch_workflow.py:61-69`, `otterdog/providers/github/rest/repo_client.py:1361-1366`.

Fixed by #961 ("fix(cli): report failures of delete-file and dispatch-workflow", squash 97bce29, 2026-11-19, after
v1.8.0, released in 1.9.0): the repository client raises with the status and body of a refused dispatch, and
dispatch-workflow prints 'failed to dispatch workflow' and exits 1. The scenario passed on main (XPASS, nightly
45395404229, automation shard) and still fails as expected on 1.8.0.

`RepoClient.dispatch_workflow` returns False for any answer other than 204 (unknown workflow, a workflow without
`workflow_dispatch`, missing permissions); the operation prints "failed to dispatch workflow '&lt;wf&gt;' for repo
'&lt;repo&gt;'" and still returns 0. An unknown repository, by contrast, raises and exits 2.

#### Reproduction

```python
from otterdog import cli
from otterdog.providers.github.rest.repo_client import RepoClient


async def dispatch_workflow(self, org_id, repo_name, workflow_name):
    return False  # GitHub answered 404 / 422


RepoClient.dispatch_workflow = dispatch_workflow
cli.cli.main(
    ["dispatch-workflow", "-c", "otterdog.json", "--local", "-r", "repo", "--workflow", "missing.yml", "e2e-test-org"]
)
```

```console
  failed to dispatch workflow 'missing.yml' for repo 'repo'                          # exit code 0
```

### KB-046 — push-config of an invalid configuration prints 'no changes, nothing pushed' and exits 0

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.push-config-invalid-exit-code`

Evidence: `otterdog/operations/push_config.py:186-192`, `otterdog/operations/push_config.py:138-141`.

push-config validates the local configuration through the local-plan diff against the current definition; with
validation errors `_display_diff` returns False and the operation reports "no changes, nothing pushed" with exit 0,
even with `-f`. Nothing invalid is pushed, but scripts cannot tell a refused push from an unchanged configuration.

#### Reproduction

The HEAD has a repository with `topics: ["Invalid_Topic"]`, `base.jsonnet` is a valid current definition:

```python
from otterdog import cli
from otterdog.providers.github import GitHubProvider
from otterdog.providers.github.rest.repo_client import RepoClient


async def default_branch(self, org_id, repo_name):
    return "main"


async def get_content(self, org_id, repo_name, path, ref=None):
    return open("base.jsonnet").read()


RepoClient.get_default_branch = default_branch
GitHubProvider.get_content = get_content
cli.cli.main(["push-config", "-c", "otterdog.json", "--local", "-f", "-m", "x", "e2e-test-org"])
```

```console
│ Error:   repository[name="repo"] has defined an invalid topic 'Invalid_Topic'. ...
    Planning aborted due to validation errors.
  no changes, nothing pushed                                                          # exit code 0
```

### KB-047 — install-deps exits 0 when the Playwright browser installation fails

Status: **confirmed** · Upstream: none · Scenarios: `webui.kb.install-deps-exit-code`

Evidence: `otterdog/cli.py:953-969`.

`install_deps` runs `<python> -m playwright install firefox`, prints "could not install required dependencies:
&lt;status&gt;" for a non-zero status and returns normally, so the command exits 0 and a setup script goes on without a
browser; every later web-UI command then fails.

#### Reproduction

```console
$ PLAYWRIGHT_BROWSERS_PATH=$(mktemp -d) unshare -rn otterdog install-deps     # no network: the download fails
Failed to install browsers
Error: Failed to download Firefox 155.0 (playwright firefox v1543), caused by
│ Error:   could not install required dependencies: 1
$ echo $?
0
```

### KB-048 — a re-import drops the secret of a webhook whose URL is masked

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.import-masked-webhook-secret`

Evidence: `otterdog/operations/import_configuration.py:103-117`, `otterdog/models/repository.py:1044-1049`,
`otterdog/models/github_organization.py:365-369`.

`import` over an existing configuration copies the secrets of the previous file (`copy_secrets`) and then masks the
webhook URLs that end with `*`. The webhook secrets are looked up by the exact URL of the LIVE webhook, which never
equals the masked URL of the previous file, and the masking only happens afterwards: the masked webhook comes out with
the dummy secret GitHub returns (`********`) while every other webhook keeps its secret.

#### Reproduction

`load_from_provider` returns a "live" org read from `live.jsonnet` (secrets `********`, webhook
`.../import/masked-token`); the existing file has the literal secrets and the masked URL `.../import/masked*`:

```python
from otterdog import cli
from otterdog.models.github_organization import GitHubOrganization


async def load_from_provider(cls, project_name, github_id, jsonnet_config, provider, *args, **kwargs):
    return GitHubOrganization.load_from_file(github_id, "live.jsonnet")


GitHubOrganization.load_from_provider = classmethod(load_from_provider)
cli.cli.main(["import", "-c", "otterdog.json", "--local", "-f", "-n", "e2e-test-org"])
```

```console
  Copying secrets from previous configuration.
  Masking webhooks from previous configuration... 1 URLs have been masked.
# the new file: repo secret 'e2e-dummy-x', webhook .../import/plain secret 'e2e-dummy-x',
#               webhook .../import/masked* secret '********'
```

### KB-049 — fetch-config -r reports that it fetched from the default branch

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.fetch-config-ref-message`

Evidence: `otterdog/operations/fetch_config.py:80-91`, `otterdog/operations/fetch_config.py:104-109`.

With `-r <ref>` the content of the ref is fetched, but the message only distinguishes pull requests from everything
else: "organization definition fetched from default branch to '&lt;file&gt;'".

#### Reproduction

```python
from otterdog import cli
from otterdog.providers.github import GitHubProvider


async def get_content(self, org_id, repo_name, path, ref=None):
    print(f"(content of ref {ref!r})")
    return "// fetched\n"


GitHubProvider.get_content = get_content
cli.cli.main(["fetch-config", "-c", "otterdog.json", "--local", "-f", "-r", "e2e/branch", "-s", "-REF", "e2e-test-org"])
```

```console
(content of ref 'e2e/branch')
  organization definition fetched from default branch to './orgs/e2e-test-org/e2e-test-org.jsonnet-REF'
```

### KB-050 — free text is printed as rich markup (list-advisories, show --markdown, validation messages, canonical form)

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.list-advisories-markup` (tests/cli/test_commands_read.py),
`O-KB-SHOW-MARKDOWN-LINKS` (tests/offline/test_cli_basics.py), `O-KB-VALIDATION-MARKUP` (tests/offline/test_cli_markup.py),
`cli.import.plan` (tests/cli/test_import.py), step `bracketed-description` of `O-CANON`
(scenarios/offline/template/canonical-diff.yaml), step `bot-actor-in-canonical-form` of `O-VAL-ACTIONS-POLICIES`
(scenarios/offline/workflows/val-actions-policies.yaml)

Evidence: `otterdog/operations/list_advisories.py:140-146`, `otterdog/operations/show.py:177-182`,
`otterdog/operations/show.py:207`, `otterdog/utils.py:301-315`, `otterdog/logging.py:174-198`,
`otterdog/utils.py:173-221`, `otterdog/models/github_organization.py:394-395`, `otterdog/operations/canonical_diff.py:68`,
`otterdog/operations/import_configuration.py:122`.

otterdog prints through rich, whose console interprets `[word]`, `[/]` and `[link=...]` as markup. #440 (v1.1.0)
escapes the values of the plan and show printers (`regression.440-rich-escaping`, `O-LPLAN-ESCAPING`), but other
outputs still hand free text to the console unescaped (follow-up of #440):

- `list-advisories` joins its CSV row and prints it with `IndentingPrinter.println` (only `print_dict`, used for `-d`,
  escapes): a summary `[draft] x` loses `[draft]`, and `[/]` raises a MarkupError (the command exits 2). Advisory
  summaries are free text of repository maintainers.
- `show --markdown` writes its pages through the same printer: the link texts `[<repo>]` of the repository page title
  and of the Repositories table of `configuration.md` are swallowed as style tags.
- validation messages are rich table cells (`_print_message`): a message quoting a value with markup loses it.
- the errors that stop a command (`print_exception` prints `str(exc)` through `print_error`): since #923 (1.8.0) a
  malformed `secrets` entry of an organization of otterdog.json is reported as `invalid 'organizations.secrets':
  unexpected keys ['mode']` instead of `invalid 'organizations[<name>].secrets': ...` (`otterdog/config.py:172` at
  main a196494): the organization name, the only clue to the faulty entry, is read as a style tag (step
  `mode-of-an-organization` of `O-VAL-SECRET-ACCESS-POLICY`, offline on main a196494).
- the canonical form of a configuration: `GitHubOrganization.to_jsonnet` writes into a `StringIO` through an
  `IndentingPrinter`, i.e. a rich console, and `write_patch_object_as_json` prints the `json.dumps` of every value
  unescaped. A description `[e2e] canonical form` becomes `" canonical form"` in the canonical form, so
  `canonical-diff` of an already canonical file is not empty (found offline by `O-CANON`; same result on 1.6.0, 1.6.1
  and main at 9bdeb75 and b5f7bb1).
  A value holding `[/]` makes `canonical-diff` crash (`rich.errors.MarkupError: closing tag '[/]' ... has nothing to
  close`, checked offline on 1.6.1). `import` writes the same `to_jsonnet` output (`import_configuration.py:122`), so
  an imported configuration loses the bracketed words of its values (the next apply changes them on GitHub) and `[/]`
  makes the import crash (read from the code). Seen live in the nightly of 2026-11-18 (1.8.0, Free organization):
  the import of an organization whose description is the safety marker `[otterdog-e2e]` writes `description: ""`,
  and the plan right after it changes the description (`~ description = "[otterdog-e2e]" -> ""`). Every test
  organization carries the marker, so `cli.import.plan` expects that one difference
  (`known_bug("KB-050", raises=BracketedWordsLostError)`) and fails on any other.
  Since #947 (main after v1.8.0) it also changes who may run a workflow: the documented allowed actor `'@dependabot[bot]'` of an
  Actions policy is written `"@dependabot"` in the canonical form (offline, PR head c67a7f0), so an imported
  policy names the account `dependabot` instead of the bot, and the next apply replaces the actor on GitHub.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [orgs.newRepo('repo') { squash_merge_commit_title: '[bold]NOPE[/bold]' }],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org
│ Error:   repository[name="repo"] has 'squash_merge_commit_title' of value 'NOPE', while only values ('PR_TITLE' | 'COMMIT_OR_PR_TITLE') are allowed.
```

With `_repositories+: [orgs.newRepo('repo')]`:

```console
$ otterdog show -c otterdog.json --local --markdown --output-dir md e2e-test-org
$ grep -n '^# Repo' md/repo-repo.md
6:# Repo (https://github.com/e2e-test-org/repo)
$ grep -n 'repo-repo.md' md/configuration.md
64:    | (repo-repo.md)  [:octicons-link-external-16:](https://github.com/e2e-test-org/repo){:target='_blank'} | ...
```

```python
from otterdog.logging import CONSOLE_STDOUT
from otterdog.utils import IndentingPrinter

printer = IndentingPrinter(CONSOLE_STDOUT)
printer.println('"x","[draft] summary","y"', soft_wrap=True)  # prints "x"," summary","y"
printer.println('"x","a [/] b","y"', soft_wrap=True)  # rich.errors.MarkupError: closing tag '[/]' ... nothing to close
```

Canonical form (`scenarios/offline/template/files/canonical-form.jsonnet` with `repo_description: "[e2e] canonical form"`, the
labels of the diff are swapped, KB-010):

```console
$ otterdog canonical-diff -c otterdog.json --local e2e-offline
--- canonical
+++ original
@@ -3,7 +3,7 @@
 orgs.newOrg('e2e-offline', 'e2e-offline') {
   _repositories+:: [
     orgs.newRepo('e2e-spduo000-canon') {
-      description: "[e2e] canonical form"
+      description: " canonical form"
```

(the console prints the `-` line as `" canonical form"` too: the diff lines go through the same console.)

### KB-051 — GitHub App installations are read without pagination

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/providers/github/rest/org_client.py:484-491`, `otterdog/models/github_organization.py:574-578`,
`otterdog/operations/list_apps.py:66`, "openapi: GET /orgs/{org}/installations per_page default 30, max 100".

`OrgClient.get_app_installations` reads `GET /orgs/{org}/installations` with `request_json` (one page of 30, no
`per_page`). `list-apps` lists only those, and `load_from_provider` builds the integration id -> app slug map of the
ruleset status checks from them: a check of an app beyond the first 30 reads back as `<integration id>:<context>` and a
configuration written with the slug never converges (as in KB-054). Not reproducible on the test organizations (far
fewer than 30 installations); `cli.list-apps` compares the listing with the paginated oracle and would show it.

### KB-052 — a bypass actor written as `<actor>:always` never converges

Status: **confirmed** · Upstream: none · Scenarios: none (step `explicit-always` of `cli.ruleset.bypass` declares it)

Evidence: `otterdog/models/ruleset.py:565-567`, `otterdog/models/ruleset.py:636-645`,
`docs/reference/organization/repository/bypass-actor.md:20-30`.

The reference documents the explicit mode `<actor>:always` (example `#Maintain:always`). The write path accepts it,
but the read-back adds the `:<mode>` suffix only when the mode is not `always`, so the live ruleset reads `#Maintain`
and every plan shows the configured `#Maintain:always` as a change.

#### Reproduction

otterdog's own read-back of a live ruleset (no network):

```python
from otterdog.models.repo_ruleset import RepositoryRuleset
from otterdog.utils import is_different_ignoring_order

live = {
    "id": 1,
    "name": "r",
    "node_id": "n",
    "target": "branch",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
    "bypass_actors": [{"actor_id": 2, "actor_type": "RepositoryRole", "bypass_mode": "always"}],
    "rules": [],
}
ruleset = RepositoryRuleset.from_provider_data("org", live)
print(ruleset.bypass_actors)  # ['#Maintain']
print(is_different_ignoring_order(["#Maintain:always"], ruleset.bypass_actors))  # True: never converges
```

### KB-053 — merge_commit_message is sent without merge_commit_title

Status: **suspected** · Upstream: none · Scenarios: none (step `merge-message` of `cli.repo.merge-messages` declares it)

Evidence: `otterdog/models/repository.py:1330-1355`, `otterdog/models/repository.py:1514-1519`, "openapi: PATCH
/repos/{owner}/{repo} merge_commit_title: Required when using merge_commit_message".

`_include_squash_merge_patch_required_properties` completes the squash pair (title and message are always sent
together), but nothing completes the merge-commit pair. A change of `merge_commit_message` alone is PATCHed without
`merge_commit_title`, which GitHub's REST description marks as required with it. Whether GitHub refuses the PATCH
(422) or ignores the message needs a live org.

### KB-054 — ruleset status checks bound to an app spelled in a form otterdog does not read back never converge

Status: **confirmed** · Upstream: none · Scenarios: none (steps `actions-slug` of `cli.ruleset.status-checks` and
`app-id` of `cli.protection.app-checks` declare it)

Evidence: `otterdog/models/github_organization.py:810-816`, `otterdog/models/ruleset.py:145-151`,
`otterdog/models/ruleset.py:177-211`, `docs/reference/organization/repository/status-check.md:7`.

The write path resolves `<app-slug>:<context>` through `GET /apps/{slug}` (any public app), and accepts
`<integration id>:<context>`. The read-back adds the app slug only for apps INSTALLED in the organization (the slug
map of `load_from_provider`); otherwise it keeps the integration id. So the documented `github-actions:build` (GitHub
Actions is never an org installation) reads back as `15368:build`, and `<id of an installed app>:<context>` reads back
as `<slug>:<context>`: both plans never converge. `<installed slug>:<context>` and `<id of a non-installed
app>:<context>` converge (#491, #695, #700).

#### Reproduction

```python
from otterdog.models.repo_ruleset import RepositoryRuleset
from otterdog.utils import is_different_ignoring_order

checks = [
    {"context": "e2e/id", "integration_id": 123456, "app_slug": "e2e-app"},  # installed: slug added
    {"context": "build", "integration_id": 15368},  # GitHub Actions: id kept
]
live = {
    "id": 1,
    "name": "r",
    "node_id": "n",
    "target": "branch",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
    "bypass_actors": [],
    "rules": [
        {
            "type": "required_status_checks",
            "parameters": {
                "strict_required_status_checks_policy": True,
                "do_not_enforce_on_create": False,
                "required_status_checks": checks,
            },
        }
    ],
}
ruleset = RepositoryRuleset.from_provider_data("org", live)
print(ruleset.required_status_checks.status_checks)  # ['e2e-app:e2e/id', '15368:build']
print(
    is_different_ignoring_order(["123456:e2e/id", "github-actions:build"], ruleset.required_status_checks.status_checks)
)  # True
```

### KB-055 — nested ruleset messages name the repository twice

Status: **fixed** (1.8.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/891 · Scenarios: none
(`O-VAL-RULESET-NESTED` asserts the messages after the header)

Fixed by #891 (d6f14f4, main after v1.7.1): the messages name the ruleset, e.g. `Error: repo_ruleset[name="<rs>",
repository=<repo>] has 'required_pull_request.required_approving_review_count' of value '11' ...`. The text below
describes the defect as it was.

Evidence: `otterdog/models/ruleset.py:57-73`, `otterdog/models/ruleset.py:128-136`, `otterdog/models/ruleset.py:240-272`,
`otterdog/models/ruleset.py:451-458`.

`Ruleset.validate` passes its own parent (the repository) to the validators of `required_pull_request`,
`required_status_checks` and `required_merge_queue`, which build their header with
`parent_object.get_model_header(parent_object)`: the repository's header with the repository as parent, instead of
the ruleset's header. Same root cause as KB-008, where the organization parent of an org ruleset crashes instead.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  _repositories+: [
    orgs.newRepo('r') {
      rulesets: [orgs.newRepoRuleset('rs') { include_refs: ['~DEFAULT_BRANCH'],
                                             required_pull_request+: { required_approving_review_count: 11 } }],
    },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org
│ Error:   repository[name="r", repository=r] has 'required_pull_request.required_approving_review_count' of value '11' while only integers in the range [0, 10] are allowed.
```

### KB-056 — local-plan diffs objects whose secret is a dummy

Status: **confirmed** · Upstream: none · Scenarios: `O-KB-LPLAN-DUMMY-SECRETS` (tests/offline/test_cli_local_plan_flags.py); step `dummy-skipped` of `O-LPLAN-FORCED-SECRETS`

Evidence: `otterdog/operations/local_plan.py:82-87`, `otterdog/models/secret.py:69-72`, `otterdog/models/secret.py:87-88`,
`otterdog/models/secret.py:125-147`, `otterdog/models/webhook.py:80-81`, `otterdog/models/webhook.py:155-157`,
`otterdog/webapp/tasks/validate_pull_request.py:159`.

plan, apply and local-apply skip every secret and webhook whose configured value is the dummy `********`
(`include_for_live_patch`, "will be skipped" Info). local-plan first replaces the dummies by `<DUMMY>` on both sides
(`preprocess_orgs`), after which they no longer look like dummies: showing their addition and removal is intended
(#245, 46818e7), but local-plan also shows CHANGES of such webhooks (e.g. new events of one of the many hooks kept with
a dummy secret) and, with `--update-secrets` / `--update-webhooks`, forced updates `! value = "<DUMMY>" -> "<DUMMY>"`
that no apply performs. The webapp validates pull requests with local-plan, so a PR comment can announce changes the
merge never applies.

#### Reproduction

HEAD and BASE both contain `secrets+: [orgs.newOrgSecret('E2E_X') { value: '********' }]`:

```console
$ otterdog local-plan -c otterdog.json --local --update-secrets e2e-test-org
  ! org_secret[name="E2E_X"] {
    ! value                 = "<DUMMY>" -> "<DUMMY>"
  Plan: 0 to add, 4 to change, 0 to delete.
$ echo n | otterdog local-apply -c otterdog.json --local -n --update-secrets e2e-test-org
  No changes required.
```

A webhook with `secret: '********'` in both files whose events change (`['push']` -> `['push', 'pull_request']`):
local-plan prints `~ org_webhook[url="..."] { ~ events = [ + "pull_request" ] }` while `validate -v` says the hook
"will be skipped".

### KB-057 — webhook secrets get a weaker check than secrets

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/models/webhook.py:83-93`, `otterdog/models/secret.py:51-62`, `otterdog/config.py:230-243`.

Secrets warn "has a value '...' that does not use a credential provider." unless the value starts with a supported
provider (`pass`, `bitwarden`, `vault`). Webhook secrets only check that a `:` is present: an unknown prefix such as
`foo:e2e/b` validates silently and the apply then sends the literal value (`get_secret` returns it for an unknown
provider). A value with several `:` validates too and makes the apply crash on the unpacking of `re.split` (the
webhook side of KB-025, where secrets already crash at validation).

#923 (1.8.0) splits the value at its first `:` in `CredentialResolver.get_secret` (KB-025), which removes the apply
crash of a webhook secret with several `:` (read from the code: the apply resolves secrets through a provider, which
the offline tier cannot run). The unknown prefix still validates silently: since #923 a webhook secret with a `:` is
checked by the secret access policy, which ignores providers other than pass, vault and bitwarden.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free' },
  secrets+: [orgs.newOrgSecret('E2E_X') { value: 'foo:e2e/b' }],
  webhooks+: [orgs.newOrgWebhook('https://otterdog-e2e.invalid/x/h') { events+: ['push'], secret: 'foo:e2e/b' }],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org
│ Warning:   org_secret[name="E2E_X"] has a value 'foo:e2e/b' that does not use a credential provider.
  Validation succeeded': 0 info(s), 1 warning(s), 0 error(s)          # nothing for the webhook secret
```

### KB-058 — topics of an archived repository are planned and sent

Status: **suspected** · Upstream: none · Scenarios: step `archived-topics` of `cli.repo.archive-side-requests`

Evidence: `otterdog/models/repository.py:137-163`, `otterdog/models/repository.py:782-790`,
`otterdog/providers/github/rest/repo_client.py:119`, `otterdog/providers/github/rest/repo_client.py:139-140`.

While a repository stays archived, the diff ignores the fields of `_unavailable_fields_in_archived_repos`
(description, merge settings, security, has_wiki, ...). `topics` is not in that set: a topics change of an archived
repository is planned (`~ topics = [ ~ "a" -> "b" ]`, offline with local-plan) and the apply calls
`PUT /repos/{org}/{repo}/topics`, which GitHub presumably refuses for a read-only repository (403). `O-LPLAN-ARCHIVED`
leaves topics out; a live run must confirm GitHub's answer.

### KB-059 — /myprojects answers 500 without OAuth configuration

Status: **confirmed** · Upstream: none · Scenarios: `O-KB-WEB-LOGIN-REQUIRED` (tests/offline/test_webapp_contract.py)

Evidence: `otterdog/webapp/__init__.py:42-64`, `otterdog/webapp/home/routes.py:153-166`,
`otterdog/webapp/templates/home/page-401.html:3`.

QuartAuth is only initialized when `GITHUB_OAUTH_CLIENT_ID` is set. Without it, the `login_required` decorator of
`/myprojects` raises `KeyError: 'QUART_AUTH'` and the page answers the 500 page instead of 401. A deployment without
OAuth (the e2e offline stack, a webapp used only for its App) shows an error page for the "My Projects" link. Once
the 401 page renders, its `<title>` says "Error 403" (`page-401.html:3`) while its body says "Error 401 - Access
Denied" (cosmetic).

#### Reproduction

The offline webapp stack of the harness (dummy credentials, no OAuth variables), then:

```console
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:<port>/myprojects
500
$ docker compose logs webapp | grep QUART_AUTH
KeyError: 'QUART_AUTH'
```

### KB-060 — a form-encoded delivery without `payload` answers 500

Status: **confirmed** · Upstream: none · Scenarios: `O-KB-WEB-FORM-WITHOUT-PAYLOAD` (tests/offline/test_webapp_contract.py)

Evidence: `otterdog/webapp/webhook/github_webhook.py:83-87`.

The receiver reads `formdata["payload"]` without checking it: a correctly signed `application/x-www-form-urlencoded`
delivery without that field raises KeyError and answers 500, while every other malformed delivery gets a 400 that
names the problem (missing header, empty body, undecodable JSON).

#### Reproduction

Offline webapp stack, then with the harness injector (signed over the raw body):

```python
injector.deliver("ping", body=b"other=1", content_type="application/x-www-form-urlencoded").status_code  # 500
```

### KB-061 — a webapp that refuses its configuration at boot exits 0

Status: **confirmed** · Upstream: none · Scenarios: `O-KB-WEB-BOOT-EXIT-STATUS` (tests/offline/test_webapp_runtime.py)

Evidence: `otterdog/webapp/config.py:47-52`, `otterdog/webapp/config.py:115`.

Since #712 the webapp refuses empty required settings at import (`ValueError: <NAME> must not be empty`). The image
starts hypercorn with 4 workers (`docker/hypercorn-cfg.toml`); the refusal kills the workers and the process exits
with status 0, so a supervisor watching exit codes (`restart: on-failure`, CI smoke checks) sees a clean stop.
`test_required_setting_is_refused_at_boot` asserts the refusal itself, `O-KB-WEB-BOOT-EXIT-STATUS` the exit status
(`WebappStack.service_states`).

#### Reproduction

```console
$ docker run --rm --network none -e BASE_URL=http://localhost -e APP_ROOT=/tmp/approot -e GITHUB_APP_ID=1 \
      -e GITHUB_APP_PRIVATE_KEY=e2e-dummy -e DEPENDENCY_TRACK_URL=http://dtrack.invalid \
      -e DEPENDENCY_TRACK_TOKEN=e2e-dummy -e GITHUB_WEBHOOK_SECRET=e2e-dummy -e GITHUB_WEBHOOK_SYNC_CONTEXT= \
      otterdog-e2e/otterdog:sha-9bdeb75; echo "exit status: $?"
ValueError: GITHUB_WEBHOOK_SYNC_CONTEXT must not be empty
exit status: 0
```

Same with the v1.6.1 image.

### KB-062 — the custom property value type 'url' is refused

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/models/custom_property.py:52-58`, `otterdog/models/custom_property.py:32-46`, "openapi:
components/schemas/custom-property value_type enum [string, single_select, multi_select, true_false, url]".

GitHub's custom properties have five value types; otterdog validates against four and does not model
`require_explicit_values`. An organization that defines a `url` property (e.g. in the GitHub UI) cannot be validated:
an import writes the property and the next validation fails.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'free', custom_properties+: [orgs.newCustomProperty('link') { value_type: 'url', values_editable_by: 'org_actors' }] },
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org
│ Error:   custom_property[name="link"] has 'value_type' set to 'url', while only values ('string' | 'single_select' | 'multi_select' | 'true_false') are allowed.
```

### KB-063 — list replacements are printed inconsistently

Status: **confirmed** · Upstream: none · Scenarios: none

Evidence: `otterdog/operations/__init__.py:392-410`.

The list printer of plan output iterates `range(i1, min(diff_i, diff_j))` for a replaced block instead of
`range(min(diff_i, diff_j))`: a replacement is shown as `~ "x" -> "y"` only when it starts at the first element of the
sorted lists; anywhere else it becomes a removal and an addition (cosmetic, the change itself is right).

#### Reproduction

BASE topics `['a', 'b', 'x']` and `['x']`, HEAD topics `['a', 'b', 'y']` and `['y']` (two repositories):

```console
$ otterdog local-plan -c otterdog.json --local -s -BASE e2e-test-org
  ~ repository[name="r"] {
    ~ topics = [
      - "x"
      + "y"
  ~ repository[name="s"] {
    ~ topics = [
      ~ "x" -> "y"
```

### KB-064 — clearing a value sends JSON null

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/models/__init__.py:610-617`, `otterdog/models/webhook.py:126-141`, "openapi: PATCH /orgs/{org}
company, email, location, twitter_username, blog of type string", "openapi: components/schemas/webhook-config-secret
type string".

A key going back to null (an org profile field, a webhook secret removed from the configuration) is sent as JSON
`null`, where GitHub documents strings. If GitHub refuses or ignores null, the profile cannot be cleared and a webhook
secret is never removed (a perpetual `- secret` plan). The live steps `restore` of `cli.org.profile`,
`remove-secret` of `cli.repo.webhook-secret` and `H-ORG-HOOK-SECRET` assert the documented outcome and will show it.

### KB-065 — settings the create endpoint does not document are never re-applied

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/providers/github/rest/repo_client.py:254-265`, `otterdog/providers/github/rest/repo_client.py:286-296`,
"openapi: POST /orgs/{org}/repos request body has no allow_forking, allow_update_branch, has_discussions".

A new repository is created with `POST /orgs/{org}/repos` carrying every configured key; only the keys of
`update_keys` (security, topics, pages, custom properties, ...) are re-applied by a PATCH afterwards. `allow_forking`,
`allow_update_branch` and `has_discussions` are not documented by the create endpoint and not re-applied, so a new
repository may come up with GitHub's defaults and converge only at the next apply. The live create steps of
`cli.repo.features` and `cli.org.member-privileges` converge right after the creation and will show it.

### KB-066 — a copied sync status always reads 'completed successfully'

Status: **suspected** · Upstream: none · Scenarios: `W-SYNC-PROPAGATION-DRIFT` (tests/webapp/test_pr_validation.py)

Evidence: `otterdog/webapp/tasks/check_sync.py:100-124`, `otterdog/webapp/tasks/check_sync.py:236-257`.

For a commit pushed within an hour of the previous one, the sync check copies the previous non-pending sync status
instead of running: `_update_final_status(commit_status[0]["state"] == "success")`. Both final results have the state
`success` (in sync, and out of sync too, see KB-019), so the copy always posts "otterdog sync check completed
successfully" and records `in_sync: true`, even when the previous status said "otterdog sync check failed, check
comment history". Established from the source; the webapp test reproduces it live (drifted org, two commits).

### KB-067 — the sync check of an invalid main reports in sync

Status: **confirmed** · Upstream: none · Scenarios: `W-SYNC-INVALID-MAIN` (tests/webapp/test_commands.py)

Evidence: `otterdog/webapp/tasks/check_sync.py:163-169`, `otterdog/operations/plan.py:121-126`,
`otterdog/operations/diff_operation.py:160-176`, `otterdog/operations/diff_operation.py:225-230`.

`CheckConfigurationInSyncTask` starts with `config_in_sync = True` and lets the plan callback set it. When the
configuration of main fails validation, the plan aborts before reading GitHub and calls the callback with an empty diff
(in sync); when it fails to load, the callback is never called. Either way the sync status says "otterdog sync check
completed successfully" and `in_sync` is true although nothing was compared. The load failure was seen live in the
nightly 44545614854 (1.8.0, `otterdog-e2e-webapp`, PR #9 of the run torajz15): a main with a `team_permissions` value
outside the schema's enum got this `success` status.

#### Reproduction

otterdog's PlanOperation driven like the task (local mode, no network), on a configuration with validation errors and
then on one that does not evaluate:

```python
import asyncio, io
from otterdog.config import OtterdogConfig
from otterdog.operations.plan import PlanOperation
from otterdog.utils import IndentingPrinter

config = OtterdogConfig.from_file("otterdog.json", True)
calls = []
operation = PlanOperation(True, "*", False, False, False, "")
operation.set_callback(lambda org, diff, validation, patches: calls.append(diff.total_changes(True)))
operation.init(config, IndentingPrinter(io.StringIO()))
status = asyncio.run(operation.execute(config.get_organization_config("e2e-test-org")))
print(status, calls)  # validation errors: '2 [0]' (in sync); load failure: '1 []' (stays in sync)
```

### KB-068 — a changed wildcard webhook is PATCHed with the pattern as its url

Status: **confirmed** · Upstream: none · Scenarios: `W-MERGE-TEAM-HOOK` (tests/webapp/test_merge_apply.py)

Evidence: `otterdog/models/__init__.py:825-839`, `otterdog/models/repo_webhook.py:64-72`,
`otterdog/models/organization_webhook.py:58-65`, `otterdog/models/webhook.py:126-141`.

A webhook url ending with `*` matches a live hook by prefix (#84), which hides a token at the end of the url. A
change of such a hook (events, active, ...) is applied with `expected_object.to_provider_data(...)`: the whole
configured hook, whose `config.url` is the pattern itself and whose `config.secret` is null. The live url, and its
hidden part, is overwritten (or GitHub refuses the url and the patch fails). This affects the CLI apply and the
webapp's local-apply, for organization and repository hooks.

#### Reproduction

```console
$ python -c "
import asyncio
from otterdog.models.repo_webhook import RepositoryWebhook as W
w = W.from_model_data({'url': 'https://otterdog-e2e.invalid/x/hook-*', 'events': ['push'], 'active': True,
                       'content_type': 'json', 'insecure_ssl': '0', 'secret': None})
print(asyncio.run(w.to_provider_data('o', None)))"
{'events': ['push'], 'active': True, 'config': {'url': 'https://otterdog-e2e.invalid/x/hook-*', 'content_type': 'json', 'insecure_ssl': '0', 'secret': None}}
```

### KB-069 — one unreadable definition file fails the whole blueprint or policy fetch

Status: **confirmed** · Upstream: none · Scenarios: `W-BP-LOAD-YAML` (tests/webapp/test_blueprints.py),
`W-POL-LOAD-MALFORMED` (tests/webapp/test_policies.py)

Evidence: `otterdog/webapp/tasks/fetch_policies.py:70-85`, `otterdog/webapp/tasks/fetch_blueprints.py:78-93`,
`otterdog/webapp/policies/__init__.py:67-74`, `otterdog/webapp/blueprints/__init__.py:116-124`,
`otterdog/webapp/utils.py:249-263`, `otterdog/webapp/utils.py:294-310`.

The fetch loops catch only some exceptions per file: FetchPoliciesTask `(ValueError, RuntimeError)`, so a policy file
without `type` or `config` (KeyError in `read_policy`) fails the task; neither task catches `yaml.YAMLError` or a
document that is not a mapping (TypeError). One invalid file in `otterdog/blueprints` or `otterdog/policies` of a
config repository therefore keeps every org definition from (re)loading. The global loaders of `/internal/init` have
the same narrow `except`.

#### Reproduction

In the webapp image (`docker run --rm --network none --entrypoint /app/.venv/bin/python otterdog-e2e/otterdog:sha-9bdeb75`):

```python
from otterdog.webapp.policies import read_policy

try:
    read_policy("p", {"type": "macos_large_runners"})  # a policy file without 'config'
except (ValueError, RuntimeError):
    print("skipped like a bad file")
except Exception as ex:
    print("fails the task:", type(ex).__name__, ex)  # fails the task: KeyError 'config'
```

### KB-070 — a definition change of several fields is stored one field per fetch

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/864 · Scenarios: `W-BP-UPDATE`
(tests/webapp/test_blueprints.py)

Fixed by #864 (7b863ff, in v1.7.0): `update_or_create_blueprint` updates path, name, description and config without
short-circuiting (`otterdog/webapp/db/service.py:957-988` at main d9dac78). Not yet run live against the fix:
`W-BP-UPDATE` guards it from 1.7.0 on. The text below describes the defect as it was.

Evidence: `otterdog/webapp/db/service.py:943-958`.

`update_or_create_blueprint` chains `recheck = recheck or update_if_changed(blueprint_model, <attr>, ...)` over path,
name, description and config: the `or` short-circuits after the first changed attribute. A commit changing the name
and the repository selector of a definition is stored with the new name and the OLD config, which the next
`/internal/check` evaluates; the config follows only with the next fetch.

#### Reproduction

`update_or_create_blueprint` run in the webapp image with the MongoDB calls stubbed (the probe used for the e2e
test): after the fetch of a definition whose name and `repo_selector` changed, the stored model has the new name and
the previous `repo_selector`; a second identical fetch stores the selector.

### KB-071 — a second fetch drops the pending recheck of a changed definition

Status: **fixed** (1.7.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/864 · Scenarios:
`W-BP-RECHECK-LOST` (tests/webapp/test_blueprints.py)

Fixed by #864 (7b863ff, in v1.7.0): `recheck_needed = recheck_needed or any(changed)` keeps a pending recheck
(`otterdog/webapp/db/service.py:985-986` at main d9dac78). Not yet run live against the fix: `W-BP-RECHECK-LOST`
guards it from 1.7.0 on. The text below describes the defect as it was.

Evidence: `otterdog/webapp/db/service.py:958`, `otterdog/webapp/internal/routes.py:83-89`,
`otterdog/webapp/blueprints/__init__.py:84-91`.

Every FetchBlueprintsTask assigns `recheck_needed = <did this fetch change something>` instead of keeping a pending
`True` until `/internal/check` consumes it. A second fetch before the next check (an `/internal/init`, another push
touching the definitions) clears it, so repositories in status success, remediation_prepared or dismissed are not
re-evaluated: a changed strict required file is never rewritten.

#### Reproduction

Same probe as KB-070: a fetch changing the description sets `recheck_needed: True`, the next fetch of the unchanged
definition sets it back to `False` before any check ran.

### KB-072 — a blueprint whose type changes breaks /internal/check

Status: **confirmed** · Upstream: none · Scenarios: `W-BP-TYPE-CHANGE` (tests/webapp/test_blueprints.py)

Evidence: `otterdog/webapp/db/models.py:245-258`, `otterdog/webapp/db/service.py:925-961`,
`otterdog/webapp/internal/routes.py:61-93`, `otterdog/webapp/blueprints/__init__.py:173-181`.

`BlueprintId`, the primary key of `BlueprintModel`, includes the blueprint type, and `update_or_create_blueprint` looks
the model up by organization and id and never re-keys it. When a definition keeps its id and changes its type (an
edited file, or a global and an org definition sharing an id), the stored type stays the old one; once the config is
replaced, `create_blueprint_from_model` raises a pydantic ValidationError inside `/internal/check`, which has no
per-blueprint error handling: every call answers 500, the broken blueprint never gets `last_checked`, stays first, and
no blueprint of any organization is evaluated any more.

#### Reproduction

In the webapp image with a seeded database (offline, GitHub hosts pinned to 127.0.0.1): a `required_file` blueprint
whose stored config is replaced by an `append_configuration` one makes `create_blueprint_from_model` raise
`ValidationError: 1 validation error for RequiredFileBlueprint`, and `/internal/check` answers 500 on repeated calls.

### KB-073 — pin_workflow skips workflows that reference a docker:// action

Status: **confirmed** · Upstream: none · Scenarios: `W-BP-PIN` (tests/webapp/test_blueprints.py; the scoped xfail only
covers its last check)

Evidence: `otterdog/webapp/tasks/blueprints/pinning/actions.py:44-46`,
`otterdog/webapp/tasks/blueprints/pin_workflow.py:53-61`, `otterdog/webapp/tasks/blueprints/pin_workflow.py:99-110`,
`otterdog/webapp/tasks/blueprints/check_scorecard_integration.py:47-79`.

`ActionRef.of_pattern` calls `next()` over the subclasses without a default: for `docker://...` no subclass matches and
StopIteration escapes into the coroutine, which Python turns into `RuntimeError('coroutine raised StopIteration')`.
PinWorkflowTask skips the whole file on RuntimeError, so the other unpinned actions of that workflow stay unpinned while
the blueprint can report success; CheckScorecardIntegrationTask turns the same error into a failed check.

#### Reproduction

In the webapp image: pinning a workflow whose steps use `actions/checkout@v4` and `docker://alpine:3.19` raises
`RuntimeError coroutine raised StopIteration`, which `except RuntimeError` in `PinWorkflowTask` swallows.

### KB-074 — /internal/init records every merged pull request as completed

Status: **suspected** · Upstream: none · Scenarios: `W-RT-INIT-APPLY-STATUS` (tests/webapp/test_runtime.py)

Evidence: `otterdog/webapp/tasks/fetch_all_pull_requests.py:50-62`, `otterdog/webapp/db/service.py:538-539`,
`otterdog/webapp/tasks/complete_pull_request.py:60-66`, `otterdog/webapp/tasks/apply_changes.py:95-101`,
`otterdog/webapp/internal/routes.py:38-46`.

FetchAllPullRequestsTask (run by `/internal/init` and by the installation events `unsuspend` and `created`) passes
`apply_status=COMPLETED` for every merged pull request of the config repository, and
`update_or_create_pull_request` overwrites the stored status. Merged pull requests recorded `partially_applied`
(secrets, web UI settings, a failed patch) or `not_applied` (invalid) become `completed`; `/otterdog done` and
`/otterdog apply` then skip them as already applied.

### KB-075 — the updated_at of a blueprint status is never refreshed

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/webapp/db/models.py:280-285`, `otterdog/webapp/db/service.py:1021-1040`,
`otterdog/webapp/tasks/blueprints/update_blueprint_status.py:44-65`, `otterdog/webapp/db/service.py:1046-1052`.

`BlueprintStatusModel.updated_at` has a `default_factory` and is never assigned afterwards
(`update_or_create_blueprint_status` and UpdateBlueprintStatusTask save the model without touching it). The dashboard's
"Updated At" column and the default sort (`updated_at desc`) of `/api/blueprints/remediations` and
`/api/blueprints/dismissed` show the creation time of the row.

### KB-076 — global blueprints are de-duplicated by type

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/webapp/utils.py:303-308`, `docs/reference/blueprints/index.md:6-8`.

The docs define blueprints as additive: several blueprints of one type, told apart by their `id`. The loader of the
global blueprints keys them by TYPE and skips the next one of a type ("duplicate global blueprint with type ...,
skipping"), so a second global blueprint of a type is silently ignored (org blueprints are keyed by id). A live test
needs a BlueprintHelper option that writes two global definitions of one type.

### KB-077 — local-plan and local-apply ignore -r for repositories only in the other configuration

Status: **confirmed** · Upstream: none · Scenarios: none (step `removal-outside-the-filter` of `O-LPLAN-FILTER`
declares it)

Evidence: `otterdog/models/__init__.py:669-675`, `otterdog/models/__init__.py:827-839`,
`otterdog/models/github_organization.py:905-916`, `otterdog/operations/local_plan.py:68-80`,
`otterdog/models/repository.py:793-796`.

`-r/--repo-filter` restricts the repositories that are planned. The live `plan` reads only the matching repositories
from GitHub (`load_from_provider` filters the repository names), and the configured side is filtered by
`Repository.include_for_live_patch`. local-plan and local-apply load the other side from a file, entirely, and a
repository that exists only there goes through `include_existing_object_for_live_patch`, which ignores the filter: its
removal is planned whatever the filter, and `local-apply -r <pattern> -d` deletes it. The webapp always uses `*`.

#### Reproduction

BASE declares repositories `a` and `old`, HEAD only `a` (both with the same description):

```console
$ otterdog local-plan -c otterdog.json --local -s -BASE -r a e2e-test-org
  - remove repository[name="old"] {
  Plan: 0 to add, 0 to change, 1 to delete.
$ echo n | otterdog local-apply -c otterdog.json --local -n -s -BASE -r a -d e2e-test-org
  - remove repository[name="old"] {
  Do you want to perform these actions? (Only 'yes' or 'y' will be accepted to approve)
```

Same on v1.6.1 and main 9bdeb75.

### KB-078 — check-token-permissions reports every classic scope missing for a fine-grained token

Status: **confirmed** · Upstream: none · Scenarios: `cli.kb.check-token-permissions-fine-grained`
(tests/cli/test_commands_read.py; the smoke test of `cli.smoke` reports it as an expected failure too)

Evidence: `otterdog/operations/check_token_permissions.py:26`, `otterdog/operations/check_token_permissions.py:56-65`,
`otterdog/operations/check_token_permissions.py:71-78`, `otterdog/providers/github/rest/meta_client.py:21-28`,
`otterdog/providers/github/rest/requester.py:199`.

`check-token-permissions` reads the `X-OAuth-Scopes` header of `GET /rate_limit` (`MetaClient.get_scopes`; the
requester returns `""` when the header is absent) and compares it with `EXPECTED_SCOPES` (`admin:org`,
`admin:org_hook`, `delete_repo`, `repo`, `workflow`), which are classic scopes. A fine-grained personal access token
has no classic scopes, so the command prints `Missing scopes:` with all five and exits 1, whatever permissions the
token holds. Organizations that forbid classic PATs cannot use the command at all. A fix would recognise the token
kind and, for a fine-grained token, probe the permissions (for example from `X-Accepted-GitHub-Permissions`) instead.

#### Reproduction

`MetaClient.get_scopes` replaced by the answer for a fine-grained token (the empty header value), no network
(`unshare -rn`, otterdog 1.7.0.dev19, same code as `main` 9bdeb75):

```python
from otterdog.providers.github.rest import meta_client


async def get_scopes(self):
    return ""  # requester.py:199: response.headers.get("X-OAuth-Scopes", "") without the header


meta_client.MetaClient.get_scopes = get_scopes
```

```console
$ otterdog check-token-permissions -c otterdog.json e2e-test-org   # E2E_OTTERDOG_API_TOKEN=github_pat_...
Checking token permissions:
Project e2e-test-org[github_id=e2e-test-org] (1/1)
  Missing scopes: delete_repo, admin:org_hook, repo, admin:org, workflow
$ echo $?
1
```

### KB-079 — a 403 with X-Accepted-OAuth-Scopes aborts a fine-grained session

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/providers/github/rest/requester.py:186`, `otterdog/providers/github/rest/requester.py:238-245`,
`otterdog/providers/github/exception.py:65`, `otterdog/providers/github/rest/repo_client.py:377-386`,
`otterdog/providers/github/rest/org_client.py:736-744`.

Every response goes through `Requester._check_permissions`: on a 403 it subtracts the scopes of `X-OAuth-Scopes` from
those of `X-Accepted-OAuth-Scopes` and raises `InsufficientPermissionsException` when something is left. A
fine-grained token has no `X-OAuth-Scopes`, so any 403 whose answer names accepted scopes raises, with a misleading
"missing scopes" message. `InsufficientPermissionsException` is not a `GitHubException`, so the fallbacks that
tolerate expected 403s (rulesets of a private repository on GitHub Free, organization rulesets without a paid plan:
`except GitHubException` with `ex.status in (403, 404)`) never see it and the command aborts where a classic token
goes on.

Suspected because it depends on GitHub sending `X-Accepted-OAuth-Scopes` with the 403 answered to a fine-grained
token, which GitHub's docs do not state (they document `X-Accepted-GitHub-Permissions` for fine-grained tokens): to
confirm on the first live run with a fine-grained admin token on GitHub Free (plan of a private run repository with
rulesets). The otterdog side is reproduced offline (otterdog 1.7.0.dev19, `unshare -rn`):

```python
from otterdog.providers.github.rest.requester import Requester

headers = {"X-Accepted-OAuth-Scopes": "repo", "X-Accepted-GitHub-Permissions": "administration=read"}
Requester._check_permissions("/repos/e2e-test-org/private-repo/rulesets", 403, "{}", headers)
# InsufficientPermissionsException (not a GitHubException): missing scopes=['repo']
Requester._check_permissions(
    "/repos/e2e-test-org/private-repo/rulesets", 403, "{}", {**headers, "X-OAuth-Scopes": "repo, workflow, admin:org"}
)
# None: a classic token falls through to the 403 fallback
```

### KB-080 — reads refused for lack of a permission are taken as absent configuration

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/providers/github/rest/org_client.py:736-744`,
`otterdog/providers/github/rest/repo_client.py:377-386`, `otterdog/providers/github/rest/repo_client.py:1043-1051`,
`otterdog/providers/github/rest/repo_client.py:1109-1117`, `otterdog/providers/github/rest/repo_client.py:613-620`,
`otterdog/providers/github/rest/repo_client.py:487-490`.

Several reads turn a refusal into "nothing configured": organization and repository rulesets (403/404 -> `[]`, meant
for plans without rulesets), repository secrets and variables (any status but 200 -> `[]`), Dependabot alerts
(anything but 204 -> disabled), GitHub Pages (anything but 200 -> no Pages). With a classic token holding otterdog's
scopes these reads succeed. A fine-grained token is checked permission by permission: one missing permission (or one
granted read-only where GitHub wants write, as for `GET /orgs/{org}/rulesets`, which GitHub's fine-grained permission
tables list under organization Administration **write**) produces a plausible but wrong live configuration; plan then
proposes to add what exists, and apply fails or duplicates. Suspected: established from the source and GitHub's
permission tables, a live org with a deliberately incomplete fine-grained token reproduces it. The harness doctor
probes the read permissions of a fine-grained admin token to catch this before a session.

### KB-081 — an organization ruleset requiring deployments crashes validation

Status: **confirmed** · Upstream: none · Scenarios: step `deployment-rule` of `O-VAL-ORG-RULESETS`

Evidence: `otterdog/models/ruleset.py:475-479` (main d9dac78).

Reported with KB-008 until #891 fixed the other crash of that entry (`get_model_header`): this one is still there on
main d9dac78 (reproduced offline, exit 2).

`Ruleset.validate` also checks the environments of a deployment rule with `cast("Repository",
parent_object).environments` (`otterdog/models/ruleset.py:436-447` at 9bdeb75, `:475-479` at d9dac78). For an organization ruleset with
`requires_deployments: true` and environments the parent is the organization again, and validation crashes with
`'GitHubOrganization' object has no attribute 'environments'` (exit 2) on every version that has the check (v1.6.1
included), where the repository variant reports an undefined environment. GitHub's `org-rules` include the
`required_deployments` rule, so the configuration itself is valid. The step `deployment-rule` of `O-VAL-ORG-RULESETS`
(`scenarios/offline/rulesets/val-org-rulesets.yaml`) declares the bug.

#### Reproduction

```jsonnet
orgs.newOrg('e2e-test-org') {
  settings+: { plan: 'enterprise' },
  rulesets+: [
    orgs.newOrgRuleset('org-deploy') {
      include_refs+: ['~DEFAULT_BRANCH'],
      include_repo_names: ['~ALL'],
      requires_deployments: true,
      required_deployment_environments: ['prod'],
    },
  ],
}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   'GitHubOrganization' object has no attribute 'environments'
```

### KB-082 — archiving and a side request in one apply

Status: **suspected** · Upstream: none · Scenarios: step `archive-with-topics` of `cli.repo.archive-side-requests`

Evidence: `otterdog/providers/github/rest/repo_client.py:136-187`, `otterdog/models/repository.py:956-964`,
`otterdog/operations/apply.py:139-141`.

`apply` orders its patches so that the patch making an object read-only comes last (`changes_object_to_readonly`),
but inside the patch of one repository `update_repo` first sends `PATCH /repos/{owner}/{repo}` with every plain
setting, `archived: true` included, and only then the settings that have their own request: Dependabot alerts,
private vulnerability reporting, immutable releases, topics, custom property values, Pages, code scanning default
setup and the default branch. While a repository gets archived in this operation, the diff keeps every field
(`is_key_valid_for_diff_computation`), so archiving a repository together with a change of its topics sends
`PUT /repos/{owner}/{repo}/topics` to a repository that is already read-only, which GitHub presumably refuses (403
"Repository was archived so is read-only."): the apply fails after the repository was archived and the topics are
never changed. Same family as otterdog#924 (team permissions sent with the settings of an archived repository).
A live run of `cli.repo.archive-side-requests` must confirm GitHub's answer before the status becomes confirmed.

### KB-083 — the default branch of an archived repository is planned and sent

Status: **suspected** · Upstream: none · Scenarios: step `archived-default-branch` of `cli.repo.archive-side-requests`

Evidence: `otterdog/models/repository.py:156-182`, `otterdog/models/repository.py:956-964`,
`otterdog/providers/github/rest/repo_client.py:160`, `otterdog/providers/github/rest/repo_client.py:727-746`
(otterdog `a196494`).

While a repository stays archived, the diff ignores the fields of `_unavailable_fields_in_archived_repos`
(description, merge settings, security settings, code scanning default setup, has_wiki, ...). `default_branch` is not
in that set: a default branch change of an archived repository is planned, and the apply sends either
`PATCH /repos/{owner}/{repo}` with `default_branch` (the branch exists) or
`POST /repos/{owner}/{repo}/branches/{branch}/rename` (it does not), both writes GitHub presumably refuses on a
read-only repository (403 "Repository was archived so is read-only."). The correct behaviour the step asserts: a
default branch change of a repository that stays archived plans nothing, like the other read-only fields. Same
family as KB-058 (topics) and otterdog#924 (team permissions). A live run must confirm GitHub's answer before the
status becomes confirmed.

### KB-084 — an organization entry with `base_template: null` stops the loading with a TypeError

Status: **confirmed** · Upstream: none · Scenarios: step `organization-template-null` of `O-VAL-LOCAL-BASE-TEMPLATE`
(scenarios/offline/template/val-local-base-template.yaml)

Evidence: `otterdog/config.py:134-137`, `otterdog/utils.py:517-519` (main a196494).

Since #917 (local base templates, 1.8.0) `OrganizationConfig.from_dict` asks `is_local_template(base_template)`, which
tests `"://" not in base_template`. An organization entry with `"base_template": null` (the key present, its value
null) reaches it with `None`: the `TypeError` escapes and every command stops with `Error: argument of type
'NoneType' is not iterable` (Python 3.14: `... is not a container or iterable`), exit 2, without naming the entry or
the key. Before #917 the same entry was refused by the template URL parser, `only github.com is supported for template
urls: b''` (exit 2), not a good message either but one that points at the template. A configuration error naming
`base_template` and the organization is expected; found by the differential run of #917 (main a196494, offline).

#### Reproduction

```json
{"organizations": [{"name": "e2e-test-org", "github_id": "e2e-test-org", "base_template": null, "credentials": {"provider": "env", "api_token": "E2E_TOKEN"}}],
 "defaults": {"jsonnet": {"base_template": "https://github.com/eclipse-csi/otterdog#otterdog/resources/defaults/otterdog-defaults.libsonnet@main"}}}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org         # exit code 2
│ Error:   argument of type 'NoneType' is not iterable
```

### KB-085 — canonical-diff and import crash on a branch protection rule whose pattern is `default`

Status: **fixed** (1.9.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/947 · Scenarios: step
`key-equal-to-the-template-default` of `O-CANON` (scenarios/offline/template/canonical-diff.yaml)

Evidence: `otterdog/models/__init__.py:965-970` (main 44f2b7b, the base of #947).

Fixed by #947 (squash 639eaea, after v1.8.0, released in 1.9.0), which changed `ModelObject.to_jsonnet` while adding
the Actions policies: the canonical form of a keyed object is its patch against the template's default object, which
otterdog evaluates with the key `'default'` (`newBranchProtectionRule('default')`, `otterdog/jsonnet.py`). A key equal
to the default's is no patch entry, and `to_jsonnet` popped it with `patch.pop(self.get_key())`: a branch protection
rule with the pattern `default` stops `canonical-diff` with `Error: 'pattern'` (exit 2), and `import` writes its
configuration through the same `to_jsonnet`. Since #947 the key is popped with a default and the object's own key is
written. An environment and a repository ruleset named `default` were not affected (checked offline on 44f2b7b);
found by `O-CANON` while testing #947, which runs strict on SUTs from 1.9.0 (their dev builds included) and stays an
expected failure on older ones (release:latest 1.8.0). The text above describes the defect as it was.

#### Reproduction

```jsonnet
  _repositories+: [orgs.newRepo('repo') { branch_protection_rules: [orgs.newBranchProtectionRule('default')] }],
```

```console
$ otterdog canonical-diff -c otterdog.json --local e2e-test-org     # exit code 2 before #947
│ Error:   'pattern'
```

### KB-086 — pass and bitwarden lookups go through a shell, so injected commands run

Status: **fixed** (1.8.0) · Upstream: https://github.com/eclipse-csi/otterdog/security/advisories/GHSA-886p-g538-rcmp
(CVE-2026-123717) · Scenarios: `O-KB-CREDENTIAL-SHELL` (tests/offline/test_config_credentials.py)

Evidence: `otterdog/credentials/pass_provider.py:125-128`, `otterdog/credentials/bitwarden_provider.py:56`,
`otterdog/credentials/bitwarden_provider.py:100` (v1.7.1).

Fixed by the advisory's merge e3cc999 (main, 2026-11-10; released in 1.8.0): both providers run their CLI through
`run_command_sync`, an argument vector without a shell (`pass show <key>`, `bw get item <item_id>`), refuse a key or
item id starting with `-` (`invalid pass key '<key>'`, `invalid bitwarden item id '<id>'`) and report a missing CLI as
an inaccessible vault. `O-KB-CREDENTIAL-SHELL` runs strict on SUTs from 1.8.0 and stays an expected failure on older
ones. The text below describes the defect as it was.

`subprocess.getstatusoutput(f"pass {key} 2>/dev/null")` and `getstatusoutput(f"bw get item {item_id}")` hand the
command line to `/bin/sh -c`: a pass key or bitwarden item id from otterdog.json (an organization's `api_token`, a
`defaults.pass.*_pattern`, an `item_id`) or from a secret reference of an organization configuration
(`pass:<path>`, `bitwarden:<item>@<field>`) is parsed by the shell, so `;`, `$(...)` or backquotes run commands with
the rights of the otterdog process. The status is the shell's last command, so the injection can also hide a failed
lookup.

#### Reproduction

```json
{"organizations": [{"name": "e2e-test-org", "github_id": "e2e-test-org",
  "credentials": {"provider": "pass", "api_token": "e2e/x;touch /tmp/e2e-shell-ran"}}]}
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org   # 1.7.1: /tmp/e2e-shell-ran is created
```

### KB-087 — removing a custom property definition and its repository value in one apply fails

Status: **confirmed** · Upstream: none · Scenarios: step `remove-both` of
`cli.kb.custom-property-definition-with-value`, step `remove` of `cli.custom-property.required`

Evidence: `otterdog/models/github_organization.py:994-1000`, `otterdog/models/github_organization.py:1059-1061`,
`otterdog/models/organization_settings.py:328-335`, `otterdog/models/custom_property.py:236-238`,
`otterdog/models/repository.py:1512-1522`, `otterdog/providers/github/rest/repo_client.py:860-870`,
`otterdog/operations/apply.py:139-141` (v1.8.0; unchanged on main at 7f4235b).

Since KB-005 was fixed (1.7.0), removing a key from a repository's `custom_properties` is planned, and the repository
patch sends every removed key with the value `null` (`PATCH /repos/{owner}/{repo}/properties/values`). The custom
property definitions are patches of the organization settings, generated (and applied: `apply` only moves the patches
that make an object read-only) before the repositories. A configuration that drops a definition together with the
values of its repositories, the natural way to retire a property, is applied with `-d` as: `DELETE
/orgs/{org}/properties/schema/{name}` (GitHub drops the values of the deleted property), then the repository patch
with the value `null` of that property, which GitHub refuses: 422 `Unexpected property '<name>'`. The apply reports
`failed to apply patch: CHANGE - repository[...]` and exits 1, although the organization ends in the expected state
(the next plan has no change). Found by the nightly of 2026-11-18 (v1.8.0, step `remove-definition` of
`cli.custom-property.flag`, which now removes the value first; on the org-level instance the baseline reset after
`cli.custom-property.required` failed the same way, every repository holding the default of the required property).
otterdog should leave out the values of the properties the same apply deletes (or apply the repository patches
first).

#### Reproduction

The plan order, offline: a `-BASE` configuration with the definitions `e2e-flag` (true_false) and `e2e-note`
(string) and a repository holding a value for each; the configuration keeps `e2e-flag` and the repository value
`"e2e-flag": "false"` only (`otterdog-acceptance inject` with `--base`, run prefix left out below).

```console
$ otterdog local-plan -c otterdog.json -s -BASE --local e2e-offline
  - remove custom_property[name="e2e-note"] {
    ...
  - }
  ~ repository[name="e2e-flag-repo"] {
    ~ custom_properties   = {
      - e2e-note   = "otterdog-acceptance",
    ~ }
  ~ }
  Plan: 0 to add, 1 to change, 1 to delete.
```

The same change applied live with `apply -d` (nightly of 2026-11-18, otterdog 1.8.0):

```console
$ otterdog apply -f -n -r 'e2e-topfwoee-*' -d otterdog-e2e-automation   # exit code 1
Error: failed to apply patch: CHANGE - repository[name="e2e-topfwoee-flag-repo"]
       failed to update custom properties for repo 'otterdog-e2e-automation/e2e-topfwoee-flag-repo':
       {"message":"Unexpected property 'e2e-topfwoee-note'", ..., "status":"422"}
Executed plan: 0 added, 1 changed, 1 deleted.
```

### KB-088 — making a repository private sends allow_forking, which GitHub refuses

Status: **suspected** · Upstream: none · Scenarios: steps `selected` and `protected` of `cli.environment.private`,
step `create` of `cli.neg.private-ruleset`, steps `private` and `public-again` of `cli.repo.visibility`, steps
`create` and `update` of `enterprise.env-reviewers-private`, `enterprise.private-bpr` and
`enterprise.ruleset-merge-queue-private`

Evidence: `otterdog/models/repository.py:557-562`, `otterdog/providers/github/rest/repo_client.py:136-191`,
`otterdog/resources/defaults/otterdog-defaults.libsonnet:47`,
`otterdog/resources/defaults/otterdog-defaults.libsonnet:474` (v1.8.0, 89ab4ac).

The template disables `members_can_fork_private_repositories` for the organization and keeps `allow_forking: true` for
repositories, and the validation makes `allow_forking: true` an error on a private repository of such an organization.
A public repository that becomes private therefore changes `private` false -> true and `allow_forking` true -> false,
and `update_repo` sends both in one `PATCH /repos/{owner}/{repo}`. GitHub answers 422 "This organization does not allow
private repository forking" (even though the value is `false`): the repository stays public, while the nested objects
of the same apply (environments, branch protection rules, rulesets) are still created, on a public repository. A
private repository of such an organization cannot be forked anyway, so otterdog should leave `allow_forking` out of
that request (GitHub disables forking itself) instead of sending a value the organization's policy refuses.

Seen live in the nightly 44338402646 (2026-11-18, otterdog 1.8.0) on `otterdog-e2e-enterprise` (5 scenarios, one
`PATCH /repos/{owner}/{repo}` per failing apply) and on `otterdog-e2e-free` (`cli.neg.private-bpr`, a discovery scenario
that records the failed apply). Not an enterprise policy: both organizations only apply the template's
`members_can_fork_private_repositories: false`. Upstream main (7f4235b) sends the same request. The offline lint of the
same configurations passes ("Validation succeeded"): only GitHub refuses it. Every step after `public` of these
scenarios declares the bug: the step that makes the repository private fails, and the later ones plan that change again.
The nightly 44545614854 (2026-11-19) showed the same 422 on the step `private` of `cli.repo.visibility` (1.8.0 and main
144eae5, `otterdog-e2e-free`) and on the fork repository of `cli.org.member-privileges` (`otterdog-e2e-org-level`),
which since 2026-11-22 makes that repository private in the apply that allows private forks (no 422 expected there:
the organization no longer disables them when the repository PATCH comes).

#### Reproduction

```jsonnet
  // the organization keeps the template default members_can_fork_private_repositories: false
  _repositories+: [orgs.newRepo('repo') { has_wiki: false }],                                // apply 1: public
  _repositories+: [orgs.newRepo('repo') { private: true, allow_forking: false, has_wiki: false }],  // apply 2
```

```console
$ otterdog apply -f e2e-test-org     # apply 2
  ~ repository[name="repo"] {
    ~ allow_forking = true -> false
    ~ private       = false -> true
  ~ }
Error: failed to apply patch: CHANGE - repository[name="repo"]
failed to update settings for repo 'repo':
Exception while accessing 'https://api.github.com/repos/e2e-test-org/repo': (status=422,
  body={"message":"This organization does not allow private repository forking", ...})
```

### KB-089 — a merge queue method the repository disables validates, then GitHub refuses it

Status: **suspected** · Upstream: none · Scenarios: none

Evidence: `otterdog/models/ruleset.py:259-282`, `otterdog/resources/defaults/otterdog-defaults.libsonnet:27`,
`otterdog/resources/defaults/otterdog-defaults.libsonnet:235-243` (v1.8.0, 89ab4ac).

`MergeQueueSettings.validate` only checks that `merge_method` is one of `MERGE`, `SQUASH`, `REBASE`; it does not check
the method against the merge settings of the repository the ruleset belongs to. GitHub refuses a merge queue whose
method the repository does not allow: 422 "Invalid rule 'merge_queue': Invalid merge method 'merge'. Not allowed for
this repository." on `PUT /repos/{owner}/{repo}/rulesets/{id}` (and presumably on the creation). The template makes the
combination the default one: `orgs.newMergeQueue()` uses `merge_method: "MERGE"` while `orgs.newRepo()` sets
`allow_merge_commit: false`, so a template repository with a default merge queue passes `validate` and fails at
`apply`. otterdog should report it at validation (an error, like the other dependent settings), and the template's
default method could be one the template's repositories allow (`SQUASH`).

Seen live in the nightly 44338402646 (2026-11-18, otterdog 1.8.0) on `otterdog-e2e-enterprise`, step `update` of
`cli.ruleset.merge-queue` (SQUASH -> MERGE on a repository with the template's merge settings); the offline lint of
that step validated cleanly. The scenario now enables merge commits on its repository, so no scenario declares the bug.

#### Reproduction

```jsonnet
  _repositories+: [orgs.newRepo('repo') {
    rulesets: [orgs.newRepoRuleset('queue') {
      include_refs+: ['~DEFAULT_BRANCH'],
      required_merge_queue: orgs.newMergeQueue(),   // merge_method MERGE, allow_merge_commit false
    }],
  }],
```

```console
$ otterdog validate -c otterdog.json --local e2e-test-org
  Validation succeeded
$ otterdog apply -f e2e-test-org
failed to update repo ruleset ...: (status=422, body={"message":"Validation Failed",
  "errors":["Invalid rule 'merge_queue': Invalid merge method 'merge'. Not allowed for this repository."], ...})
```

### KB-090 — every change of the immutable releases policy fails the apply although GitHub applied it

Status: **suspected** · Upstream: none · Scenarios: steps `select-one` and `policy-none` of
`cli.org.immutable-releases`

Evidence: `otterdog/providers/github/rest/org_client.py:158-169` (v1.8.0, unchanged on main 7f4235b).

`_update_immutable_releases_settings` sends `PUT /orgs/{org}/settings/immutable-releases` and raises unless the
status is 200. GitHub answers 204 No Content, so every change of `immutable_releases_enforced_repositories` ends with
`failed updating immutable release settings for org '<org>'` and the status `204:`, apply exits 1, while the policy
is changed (the next plan has nothing left to do). The neighbouring
`_update_selected_repositories_for_immutable_releases` already expects 204. Seen live on the Free organization of
the org-level instance (nightly of 2026-11-18, v1.8.0); the baseline reset meets it too each time it brings the
policy back to `none`, and converges on its next pass.

### KB-091 — a new repository naming a code security configuration fails before its settings are applied

Status: **fixed** (1.9.0) · Upstream: https://github.com/eclipse-csi/otterdog/pull/972 · Scenarios: step
`attach-new-repository` of `cli.code-security.configuration`

Evidence: `otterdog/providers/github/rest/repo_client.py:330-341`,
`otterdog/providers/github/rest/repo_client.py:353-360`
(v1.8.0, unchanged on main 7f4235b).

Fixed by #972 ("fix(rest): wait for pending code security attachments and retry on 409", squash f342018, released in
1.9.0): the wait reads a 204 as "not attached yet" and keeps polling within its 10 tries, and an attachment that GitHub
refuses with 409 "Another enablement event is in progress" is sent again once per second, up to 30 times. The second
cause was not seen by the battery: after a failed wait, the attachment of the NEXT repository of the same apply reached
GitHub while the previous enablement was still running, so an apply attaching several repositories attached about
half of them (seen on an Eclipse organization with 7 repositories). `cli.code-security.configuration` attaches one new
repository per apply; `regression.code-security-attach-several-repositories` (fixed_in 1.9.0) attaches three existing
repositories, then creates two with the configuration, each time in one apply. The step `attach-new-repository` runs
strictly on SUTs from 1.9.0 and stays an expected failure on older ones.

After `POST /orgs/{org}/repos` otterdog attaches the configuration (`POST .../configurations/{id}/attach`) and then
waits for the attachment, up to 10 tries of `GET /repos/{owner}/{repo}/code-security-configuration`. The loop raises
on the first answer that is not a 200, so an empty answer while the attachment is pending (the nightly of 2026-11-18
printed no body after `failed retrieving the code security configuration of repo '<repo>':`) ends the creation at
once: the repository exists and is attached, but `_remove_not_configured_code_scanning` and `update_repo` never run,
so its settings wait for the next apply, and apply exits 1. The wait should go on while GitHub reports no
configuration yet. A timing issue: a run where the attachment is fast does not show it.

### KB-092 — the display name of an organization that has none is never managed

Status: **suspected** · Upstream: none · Scenarios: step `display-name` of `cli.org.profile`

Evidence: `otterdog/providers/github/rest/org_client.py:44-77`, `otterdog/models/__init__.py:659-660`,
`otterdog/models/__init__.py:474-492` (v1.8.0).

GitHub leaves `name` out of `GET /orgs/{org}` while the organization has no display name (the three Free test
organizations and the enterprise one: `curl https://api.github.com/orgs/otterdog-e2e-org-level` has no `name` key).
`get_settings` keeps only the keys GitHub returned, the model maps a missing key to UNSET, and `get_difference_from`
skips a field whose live value is UNSET: `settings.name: 'Foo'` then plans nothing, apply sends nothing and the
organization keeps no display name. The other profile keys (`blog`, `company`, `location`, ...) come back as `null`
and are planned (`null -> "..."`). Seen live in the plan of step `profile` of `cli.org.profile` (nightly of
2026-11-18): blog, company and location were planned, the name was not. otterdog should read a missing `name` as
`null`.

### KB-093 — relaxing the organization's workflow permissions needs a second apply for the repositories

Status: **suspected** · Upstream: none · Scenarios: step `relaxed` of `cli.repo.org-coerced`

Evidence: `otterdog/models/repo_workflow_settings.py:61-62`, `otterdog/models/repository.py:1503-1510` (v1.8.0).

While the organization's `default_workflow_permissions` is `read`, GitHub forces `read` on every repository and
otterdog coerces the repositories' value away. A configuration that moves the organization to `write` and keeps a
repository at `read` (the template's value) plans no repository change, since GitHub reports `read` for them before
the apply; once the organization allows `write`, GitHub moves those repositories to `write`, and the next plan wants
`"write" -> "read"` on each of them (four plans in a row in the nightly of 2026-11-18). otterdog handles the same
situation for `web_commit_signoff_required` by re-sending the repository's value when the organization stops
requiring it (`repository.py:1503-1510`, the `true -> true` lines of the plan); `default_workflow_permissions` gets
nothing like it, so one apply does not reach the configured state.
### KB-094 — a web-mode apply of default_branch_name reports the change done while GitHub keeps the old name

Status: **suspected** · Upstream: none · Scenarios: `webui.kb.default-branch-name` (tests/web_ui/test_web_settings.py)

Evidence: `otterdog/resources/github-web-settings.jsonnet:44-46`, `otterdog/providers/github/web.py:204-264`,
`otterdog/providers/github/web.py:246`, `otterdog/providers/github/web.py:257-258`,
`otterdog/providers/github/web.py:348-351` (otterdog v1.8.0, 89ab4ac; main 7f4235b changes only the login of this
file), e2e: `tests/web_ui/test_web_settings.py` (`webui.settings.round-trip`).

Found by the web-UI tier in the nightly of 2026-11-18 (run 44338402646, free organization `otterdog-e2e-org-level`,
otterdog 1.8.0). The round trip pinned `default_branch_name` to `e2e-<run>` together with nine other web settings. The
apply without `-n` planned `default_branch_name = "main" -> "e2e-<run>"`, exited 0 with "Executed plan: 0 added, 11
changed" and printed no warning. The nine other settings changed. The default branch name did not: after 120 s of
polling, `default_repository_branch` of `GET /orgs/{org}` and the trusted reader (`show-live` without `-n`) still
showed `main`, and the SUT's own `plan` planned the same change again. The nightly of 2026-11-19 (run 44522952856,
same organization and SUT) showed the same thing: verify read `main`, and the converge plan changed
`default_branch_name` again, while the other settings round-tripped. So did the nightly 44545614854 (run torrp8bd).

The web client fills the text input `default_branch_name` of `settings/repository-defaults`, clicks the submit button
of its form, and moves on to the next settings page without checking the result (`_update_settings`). It registers no
handler for JavaScript dialogs there, while its App installation and permission flows accept them
(`web.py:348-351`, `web.py:505-509`); Playwright dismisses an unhandled `confirm()`. A confirmation step on GitHub's
repository defaults page, or an asynchronous save that the next page load cancels, would both lose the change
silently. Which one applies is not known: the run kept no page dump (otterdog saves the HTML and a screenshot of each
page only at trace level, `-vvv`). Either way otterdog reports a change it did not make. The value it reads back is
right (the reader matches REST), so a plan after the apply shows the drift again.

The round trip records the differences of this setting in its report instead of failing (`mapping.KNOWN_BUGS`), and
`webui.kb.default-branch-name` asserts them without another login: an XPASS there means the change was saved.

#### Reproduction

Live only (a web login of an organization owner). From the web-UI tier, one round trip:

```console
$ otterdog-acceptance run --suite cli --target org-level --sut release:latest --allow-web-ui \
    --scenario 'webui.settings.round-trip,webui.kb.default-branch-name' tests/web_ui
```

By hand, in a scratch configuration whose settings pin `default_branch_name: "e2e-check"`, with trace logging so that
otterdog keeps the page of the repository defaults (`web_*settings_repository-defaults.html` and `.png` in the
working directory; keep them local, they hold the logged-in page):

```console
$ otterdog apply -vvv -c otterdog.json -f <org>          # exit 0, "default_branch_name = "main" -> "e2e-check""
$ gh api /orgs/<org> --jq .default_repository_branch     # still main
```

### KB-095 — a code scanning default setup with javascript-typescript never converges

Status: **suspected** · Upstream: none · Scenarios: steps `enable-javascript-typescript` and `add-language` of
`cli.repo.code-scanning-languages`

Evidence: `otterdog/providers/github/rest/repo_client.py:771-782`,
`otterdog/providers/github/rest/repo_client.py:784-812`, `otterdog/models/repository.py:218-229`,
`otterdog/models/repository.py:980-1027` (otterdog main 144eae5, after v1.8.0), e2e:
`scenarios/cli/repo/code-scanning-languages.yaml`.

Seen twice on the free organization `otterdog-e2e-free`, in the nightlies of 2026-11-19 (main 7f4235b, run tor42zdf;
main 144eae5, run torhidc2): the scenario only runs on main (`fixed_in: 1.9.0`, #922 and #941). The repository holds a
TypeScript file and a workflow. The configuration enables the default setup with
`code_scanning_default_languages: ["javascript-typescript"]`, loaded as `javascript` and `typescript` (#888). The plan
before the apply only shows `code_scanning_default_setup_enabled = false -> true`, the apply sends
`PATCH .../code-scanning/default-setup` and exits 0, and the oracle then reads the setup as `configured`. Four plans
over the next minute all still show:

```text
  ~ repository[name="e2e-<run>-code-lang"] {
    ~ code_scanning_default_languages = [
      + "javascript"
      + "typescript"
    ~ ]
  ~ }
```

Since #941 the configured languages are a minimum set: the change lists the configured languages that are not
analyzed yet, mapping `javascript` and `typescript` to `javascript-typescript`
(`Repository._get_code_scanning_analyzed_language`). The read of the live setup (`_fill_code_scanning_config`) drops
`javascript-typescript` from GitHub's answer ("filter invalid values returned by api", since #469). If GitHub
answers `["javascript-typescript", ...]` without `javascript` and `typescript`, otterdog sees no analyzed JavaScript and
the plan can never converge (and every apply sends the same PATCH again); `_get_analyzed_code_scanning_languages`, used
by the update, keeps that value. The other explanation is a delay: GitHub may report the languages only once the first
analysis of the new setup has run, later than the minute of the converge plans. The runs did not record the body of
`GET /repos/{owner}/{repo}/code-scanning/default-setup`, which would decide between the two: a read of that endpoint on
a repository whose default setup analyzes JavaScript or TypeScript shows which values GitHub returns.

A third run points to the delay (nightly 44760214930, main 6f3ab92, run toteendd, 2026-11-20). The converge plans of
`enable-javascript-typescript` again added `javascript` and `typescript` four times. The plan of the next step
(`add-language`, configured `["javascript-typescript", "actions"]`) added `actions`, `javascript` and `typescript`;
the apply that followed 7 s later, with the same configuration and no write in between, printed "No changes required"
and sent no request. Plan and apply compute the change with the same code (`Repository.get_difference_from`), so the
languages GitHub reported changed between the two reads, and `actions`, which no configuration had requested, became
analyzed: GitHub fills the languages of the default setup some time after its state reads `configured`. The
`javascript-typescript` filter cannot explain that run. If the delay is the whole story, this is no otterdog defect but
a race of the scenario: once GitHub analyzes every detected language (the repository holds a workflow, so `actions`
too), `add-language` plans nothing. The fix of the scenario waits until the setup lists the languages before the
converge plan and expects no change in `add-language`; it needs the body of the endpoint (`javascript` and
`typescript`, or `javascript-typescript`) to write that wait. Until then the step `add-language` declares the bug for
its plan and apply phases.

### KB-096 — updating the selected repositories of an organization variable fails one time in two

Status: **suspected** · Upstream: none · Scenarios: step `selected-two` of `cli.org.variable`

Evidence: `otterdog/providers/github/rest/org_client.py:648-660`, `otterdog/providers/github/rest/org_client.py:666-688`
(otterdog main fa01483; 644-656 and 662-684 in v1.8.0), e2e: `scenarios/cli/variables/org-variable.yaml`.

`update_variable` sends `PATCH /orgs/{org}/actions/variables/{name}` with the variable minus its name and repository
ids (value and visibility), then, when the visibility stays `selected`, `_set_selected_repositories_for_variable`
sends `PUT /orgs/{org}/actions/variables/{name}/repositories` at once. GitHub answers that PUT 404 about one time in
two, and the selection stays unchanged. otterdog raises "failed to update selected repositories for variable" without
the status or the body, and does not retry. The step `selected-two` of `cli.org.variable` (one repository selected,
then two) failed this way on 4 runs of 5 in the nightlies 44545614854 to 44760214930, and again in 45395404229
(2026-11-24) and 45807315316 (2026-11-26), on 1.8.0 and main. Neither the age of the added repository nor its id
explains it: the repository was created a step earlier and both ids resolve.

Two probes with the admin token of `otterdog-e2e-org-level` on 2026-11-27 replayed the requests with `gh api`,
without otterdog. GitHub's answer to the PUT is only `{"message":"Not Found"}`, with the scope it requires
(`admin:org`) granted. Variants from the selection `[A]`, 5 rounds each:

| Requests before the PUT `[A, X]` | 404 |
| --- | --- |
| PATCH `{value, visibility}`, then the PUT 0.4 s later, X never selected | 2 of 5 |
| the same, X selected and removed before (otterdog's sequence) | 3 of 5 |
| PATCH `{value}` only, then the PUT 0.4 s later | 2 of 5 |
| no PATCH | 0 of 5 |
| PATCH `{value, visibility}`, 5 s, then the PUT | 0 of 5 |

A PUT that does not change the selection always passed. A PUT that grows the selection right after a PATCH of the
variable fails about one time in two, whatever the PATCH changes; 5 s later it passes. The 404 is GitHub's, but
otterdog triggers it with two requests in a row and loses the answer (GitHub's REST description documents only 204
and 409 for the PUT); "Proposed fix" below says how otterdog could avoid it. The step `selected-two` declares the bug
for its apply phase: a pass there is the half of the runs where GitHub accepted the PUT, not a fix.

#### Reproduction (live)

```console
$ gh api -X POST /orgs/$ORG/actions/variables --input - <<<'{"name":"'$VAR'","value":"one","visibility":"selected","selected_repository_ids":['$ID_A']}'
$ gh api -X PATCH /orgs/$ORG/actions/variables/$VAR --input - <<<'{"value":"one","visibility":"selected"}' \
    && gh api -i -X PUT /orgs/$ORG/actions/variables/$VAR/repositories --input - <<<'{"selected_repository_ids":['$ID_A','$ID_B']}'
HTTP/2.0 404 Not Found
{"message":"Not Found","documentation_url":"https://docs.github.com/rest/actions/variables#set-selected-repositories-for-an-organization-variable","status":"404"}
```

Run the PATCH and PUT pair a few times (putting `[A]` back after each success): about one pair in two answers 404.

#### Proposed fix

Not filed upstream yet. Three changes to `OrgClient` (`otterdog/providers/github/rest/org_client.py` at fa01483), the
first one preferred:

1. **One request.** `update_variable` keeps `selected_repository_ids` in the body of the PATCH and no longer sends the
   PUT: with a single request there is nothing to race. GitHub documents the field for
   `PATCH /orgs/{org}/actions/variables/{name}` ("You can only provide a list of repository ids when the visibility is
   set to selected"), and `add_variable` already sends the ids in its POST, which GitHub honours (the probes created
   their variable that way). The condition stays the one of today's PUT: ids only when the visibility is `selected` or
   unchanged.

   ```python
   async def update_variable(self, org_id: str, variable_name: str, variable: dict[str, Any]) -> None:
       variable.pop("name", None)
       if variable.get("visibility") not in (None, "selected"):
           variable.pop("selected_repository_ids", None)  # GitHub takes ids only with the visibility 'selected'
       status, body = await self.requester.request_raw(
           "PATCH", f"/orgs/{org_id}/actions/variables/{variable_name}", json.dumps(variable)
       )
       if status != 204:
           raise RuntimeError(f"failed to update org variable '{variable_name}': {status} {body}")
   ```

   Not checked live yet: no probe has sent a PATCH with `selected_repository_ids`. Before proposing it, a probe should
   check that such a PATCH changes the selection (`GET .../variables/{name}/repositories` right after it) and never
   answers 404.
2. **Retry the PUT.** If GitHub ignores the ids of the PATCH, keep the two requests and retry the PUT on 404 a few
   times, a few seconds apart: in the probes a PUT 5 s after the PATCH always passed (5 of 5). A genuine 404 (the
   variable deleted meanwhile) only fails a few seconds later.
3. **Say what GitHub answered.** `_set_selected_repositories_for_variable` raises "failed to update selected
   repositories for variable ..." without the status and the body (`org_client.py:658-659`); with them the
   nightlies would have shown a 404 from the first failure instead of needing the probes.

Once otterdog ships a fix, the entry gets `status: fixed` and `fixed_in`. With the first change, the step `selected-two`
also stops expecting `PUT /orgs/{org}/actions/variables/{name}/repositories` in its `apply.api` and expects the PATCH
instead, from the fixed release on; the other two changes keep the requests the step expects.

### KB-097 — several code security attachments in one apply: the 10 s wait of the later ones runs out

Status: **suspected** · Upstream: none · Scenarios: steps `attach-existing` and `create-attached` of
`regression.code-security-attach-several-repositories`

Evidence: `otterdog/providers/github/rest/repo_client.py:37-39`, `otterdog/providers/github/rest/repo_client.py:362-394`,
`otterdog/providers/github/rest/org_client.py:499-512`, `otterdog/providers/github/rest/repo_client.py:345-348`,
`otterdog/models/repository.py:1726-1745` (otterdog v1.9.0 9053c11; the constants and the wait are the same on main
80736ac), e2e: `scenarios/cli/code-security/attach-several-repositories.yaml`.

#972 (v1.9.0, the fix of KB-091) made the wait of an attachment read GitHub's 204 as "not attached yet" and send an
attachment refused with 409 again. Each repository is still attached and waited for on its own: the patches of an apply
run one after another, `attach_code_security_configuration_by_name` sends `POST .../configurations/{id}/attach` for one
repository, then `wait_for_code_security_configuration` reads `GET /repos/{owner}/{repo}/code-security-configuration`
at most `_MAX_CODE_SECURITY_ATTACHMENT_CHECKS` (10) times, `_CODE_SECURITY_ATTACHMENT_CHECK_WAIT_SECONDS` (1 s) apart,
and raises `code security configuration not attached to repo '<repo>' after 10s`. The first attachment of an apply
completes in about 4 checks; the later ones can take more than 10 s, and the apply then reports a failed patch for
each of them (exit 1 or 2) although GitHub accepted the attachment.

On a new repository the wait runs between its creation and its other settings (`repo_client.py:345-348`): when it
raises, `update_repo` is never called and the repository keeps GitHub's defaults until the next apply. On an existing
repository the attachment comes first in the patch (`repository.py:1726-1745`), so its other changes are lost the same
way.

Nightly 46727686508 (2026-12-01, `otterdog-e2e-org-level`), first live run of the scenario, no 409 and no 5xx in either
apply (`api-usage.json`):

| SUT | Step | Checks of the wait | Result |
| --- | --- | --- | --- |
| v1.9.0 | `attach-existing` (3 repositories) | 12 | all attached, exit 0 |
| v1.9.0 | `create-attached` (2 new repositories) | 4, then 10 | `csa-5` "not attached after 10s", exit 1; the cleanup plan shows it unattached |
| main 80736ac | `attach-existing` (3 repositories) | 4, then 10 and 10 | `csa-2` and `csa-3` "not attached after 10s", exit 2; the cleanup plan, seconds later, shows them attached |

The two steps declare the bug for their apply phase: an apply that attaches every repository in time is a pass of the
step (a `KnownBugNotReproducedWarning`), not a fix. The scenario changes the configuration before it creates the new
repositories, so a repository the creation leaves unattached reaches only the `delete` step, whose plan ignores it (a
null reference never detaches).

#### Reproduction (live)

```console
$ make one SCENARIO=regression.code-security-attach-several-repositories TARGET=org-level SUT=release:latest
```

Without the harness: create a configuration and three repositories in one apply, then name the configuration on the
three repositories and apply again (or create two repositories naming it in one apply). The later repositories of
such an apply can fail with `code security configuration not attached to repo '<repo>' after 10s`: in nightly
46727686508 each SUT failed one of the two applies, not the same one.

#### Proposed fix

Not filed upstream yet. In `otterdog/providers/github/rest` (v1.9.0):

1. **Wait longer, with a backoff.** The 10 checks one second apart give GitHub 10 s per repository; a budget of about
   60 s with growing pauses (1, 2, 4, 8 s...) costs nothing when the attachment is fast and covers the later
   attachments of an apply.
2. **Attach once, wait once.** `attach_code_security_configuration` already takes a list of repository ids: the
   repositories of an apply that name the same configuration could be attached with one `POST .../attach` and waited
   for together (`GET /orgs/{org}/code-security/configurations/{id}/repositories?status=attaching`, the way
   `wait_for_code_security_configuration_repositories` waits after a PATCH), instead of one enablement event per
   repository.
3. **Do not drop the other settings.** A new repository whose attachment is still pending could get its settings
   (`update_repo`) anyway, and the pending attachment be reported as a warning, not a failed patch.

Once otterdog ships a fix, the entry gets `status: fixed` and `fixed_in`, and the two steps stay strict from that
release on.
