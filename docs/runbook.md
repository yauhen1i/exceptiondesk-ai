# Operations and debugging runbook

This runbook turns a vague “the AI is wrong or slow” report into a repeatable investigation. The
system deliberately separates deterministic control failures, provider failures, application
latency, and infrastructure health so that each has a distinct signal and remedy.

## First five minutes

1. Check `/health` and the frontend `/healthz` endpoint.
2. Open the Operations view and note provider mode, prompt version, recent run IDs, risk scores, and
   recommendation distribution.
3. Locate the case audit event and correlate its analysis ID, actor, prompt version, and timestamp.
4. Inspect the six-step tool trace to identify whether the exception came from invoice matching,
   supplier verification, receipt timing, policy retrieval, or narrative generation.
5. Check the Grafana dashboard for analysis p95 latency, throughput by provider, and open-case count.

## Symptom map

| Symptom | Evidence to collect | Likely boundary | Safe action |
| --- | --- | --- | --- |
| “Wrong recommendation” | Differences, policy IDs, golden evaluation | Deterministic rules | Reproduce with the fixture and add a regression case before changing thresholds |
| “Wrong explanation” | Provider, model, prompt version, normalized payload | Nebius narrative | Keep the governed decision; reproduce with a mocked response and revise the prompt contract |
| Rules fallback unexpectedly | `provider=rules`, backend warning, Nebius configuration status | Provider/API | Verify Key Vault or local env configuration; do not bypass the fallback |
| Slow analysis | Grafana p95, trace durations, provider mode | Provider or database | Compare rules-only and Nebius runs; retain the 20-second provider timeout |
| HTTP 429 | Request ID, caller pattern, rate-limit setting | API boundary | Confirm abusive/retrying traffic before changing the limit |
| Queue or audit inconsistency | Case state, audit order, SQLite WAL files | Repository | Stop writes, preserve the database, reproduce transactionally, and restore only from a known copy |
| New revision unhealthy | Container Apps probes and Log Analytics | Deployment | Roll traffic back to the prior commit-SHA revision; do not mutate the failed image tag |

## Reproduction commands

Run the deterministic correctness and provider-fallback tests:

```bash
make test
make evaluate
```

Run the complete browser journey with isolated temporary data:

```bash
make e2e
```

With the backend already running, exercise the read-path performance budget:

```bash
make performance
```

The k6 gate uses five virtual users for ten seconds. It requires fewer than 1% HTTP failures, more
than 99% successful semantic checks, and p95 below 250 ms for both the case queue and operations
summary. This is a regression budget for the demo workload—not a capacity claim for production.

## Debugging discipline

- Reproduce with synthetic data; never paste real invoice, supplier, or bank data into an issue.
- Record the failing case ID, request ID, analysis ID, prompt version, provider, and Git commit SHA.
- Change one control or prompt behavior at a time and add a failing test before the fix.
- Compare the deterministic recommendation before and after the change. The model is not an oracle
  for rule correctness.
- Use the Prometheus histogram and k6 output to show a measured latency change; avoid performance
  claims based on a single browser click.
- Never “fix” an outage by enabling ERP writes, approving a critical block, weakening final-state
  immutability, or logging credentials.

## Maintenance cadence

- Weekly: review Dependabot updates and both dependency-audit gates.
- Per change: lint, unit tests, 6/6 golden evaluation, Playwright journey, k6 budget, Bicep compile,
  container builds, and secret scan.
- Monthly in an enabled Azure environment: verify Key Vault access, probe history, Log Analytics
  retention, Azure cost, storage growth, and rollback of a disposable revision.
- On key rotation: create a new Nebius key, update the Key Vault secret, deploy a new revision, verify
  `provider=nebius`, and revoke the previous key.

## Escalation boundary

The portfolio deployment has no real organizational on-call owner. For real enterprise use, define
severity levels, paging and business ownership, recovery objectives, backup/restore tests, supplier
data incident handling, and an explicit change-approval process before processing real records.
