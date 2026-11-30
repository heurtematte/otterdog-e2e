---
# the grid of the dashboard takes the width of the navigation sidebar
hide:
  - navigation
---

# Nightly dashboard

Every night, [`nightly.yml`](../.github/workflows/nightly.yml) runs one session per test organization with
`release:latest`, then one with `branch:main` and a differential against `release:latest`, two organizations at a
time, then the web-UI tier with each of these two SUTs. On the [documentation site](https://heurtematte.github.io/otterdog-e2e/nightly/), this page shows a run
of the nightly as it goes, and the history of the previous runs; the runs are also listed under
[Actions](https://github.com/heurtematte/otterdog-e2e/actions/workflows/nightly.yml).

<!-- site:nightly -->

## Reading the dashboard

- **A cell** is one lane on one shard (the organization that runs it, see
  [Organizations and shards](architecture.md#organizations-and-shards)): `release:latest` or `branch:main` (named
  `branch:main vs release:latest` in Actions). The web-UI tier of each lane is a cell of that lane too, in a column
  of its own (`web-UI org-level`: the web-UI session on the shard `org-level`, a job named `web-UI tier <SUT>` in
  Actions). A waiting cell has no job yet: the nightly runs two organizations at a time, `branch:main` starts once
  every `release:latest` session is done, and the web-UI sessions come last. A cell links to its job, which has the
  job summary, the logs and the artifact name.
- **The counts** of a finished session (passed, failed, errors, xpassed, xfailed, skipped) and its SUT come from the
  notice its digest step prints (`otterdog-acceptance digest`, [reference](reference.md)), which GitHub keeps as an
  annotation of the job. Only counts, the SUT, durations and the node ids of the failed, errored and xpassed items
  with their known bugs are published that way, never a failure text or a command output: those stay in the scrubbed
  artifacts. An xfailed item is a [known otterdog issue](known-issues.md) that showed as expected.
- **Live**: the page reads the runs and their jobs from the GitHub API in your browser. Without a token GitHub allows
  60 requests per hour per IP address, shared with every page and tool behind that address (an office, a VPN): the page
  refreshes the jobs of a run in progress every 3 minutes, the list of runs every 10 minutes, never while the tab is
  hidden, and stops until the limit resets when fewer than 8 requests are left. `?run=<id>` in the address shows
  another run of the last ten. It uses no token and cannot use your github.com session: the API reads no browser
  cookie, and signing in with GitHub needs a server to exchange its code, which a static site has not.
- **Timeline**: the session jobs of the run shown on one time axis (UTC), from the start of the run to the end of its
  last session: when each lane and shard started, how long it ran, and what waited for what. Hovering a bar shows its
  times and, once the session is over, the time of each tier and of the preparation of the SUTs (the timings notices
  of the digest step).
- **History**: after every nightly, the documentation workflow rebuilds the site with the runs of the nightly on
  `main` and the digests of their jobs (`docs_nightly.py`, at most the 60 newest runs). A failure is new when the run
  before it on the same lane and shard did not have it.
- **Typical durations**: per lane and shard, the median of the finished sessions of the history, with the median time
  of each tier; and the median run, from its creation to the end of its last session.
- **Durations of the scenarios**: the digest step also prints the time of each live and differential scenario. The
  [scenario explorer](scenarios/index.md) shows their median over the 10 newest runs that have them (the Measured
  column and the context of a scenario page); offline scenarios take a second or two each.

## How a night runs

```mermaid
flowchart TB
  T(["schedule, 02:23 UTC, or Run workflow"]) --> R
  subgraph R["release:latest: one job per instance of E2E_TARGETS, two at a time"]
    direction LR
    R1["classify the SUT<br/>no secrets"] --> R2["e2e session of the shard<br/>offline and live tiers"]
  end
  R -->|"once every release:latest session is done"| M
  subgraph M["branch:main vs release:latest: two at a time"]
    direction LR
    M1["classify the SUT"] --> M2["e2e session of the shard<br/>plus the differential tier"]
  end
  M -->|"E2E_WEB_UI_ENABLED, once every branch:main session is done"| W
  subgraph W["web-UI tier: instances of E2E_WEB_UI_TARGETS, one session at a time"]
    direction LR
    W1["release:latest"] --> W2["branch:main"]
  end
  W --> D["docs.yml, when the nightly completes<br/>history and site rebuilt"]
```

- [`nightly.yml`](../.github/workflows/nightly.yml) calls [`e2e.yml`](../.github/workflows/e2e.yml) once per instance
  and lane; each call classifies the SUT without secrets, then runs the session in the environment of the instance.
  Two instances run at a time (`max-parallel: 2`): their sessions share the requests per hour of the accounts they
  have in common. `branch:main` waits for the whole `release:latest` lane, so the longest shard of a lane delays the
  next one: the timeline shows it.
- The web-UI tier ([web-ui-testing.md](web-ui-testing.md)) runs last through
  [`e2e-webui.yml`](../.github/workflows/e2e-webui.yml), in the `e2e-<instance>-webui` environment (the only one
  holding the bot's password and TOTP seed): one session per SUT of the lanes and instance of `E2E_WEB_UI_TARGETS`,
  `release:latest` first, one at a time, since every session logs the bot in about a dozen times. On the dashboard
  each one is a cell of the lane of its SUT.
- A session job runs the session, sweeps its run (`janitor --run-id`), scrubs and uploads the artifacts, then prints
  the digest and the timings notices. The sessions of one instance never overlap: the nightly, the dispatched runs of
  `e2e.yml` and `e2e-webui.yml` and the janitor share the concurrency group `e2e-<instance>`, and the org lease
  also holds a local session off ([A live session](architecture.md#a-live-session)).
- GitHub starts a scheduled run when it has room, sometimes hours after 02:23 UTC: the timeline starts when the run
  did.

## Running it locally

`python docs_nightly.py collect` writes the history to `docs/assets/nightly/history.json` (ignored by git), which
`make docs-serve` then serves: set `GITHUB_REPOSITORY=heurtematte/otterdog-e2e`, and `GITHUB_TOKEN` to raise the
API limit of the collection (without it, keep `--max-new` low: about 12 requests per run).
