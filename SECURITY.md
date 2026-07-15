# Security model

ExceptionDesk is a portfolio system built with synthetic procurement data. It demonstrates a
fail-closed architecture; it is not an authorization to process real invoices or connect to a
production ERP system.

## Control boundaries

- The LLM is explanatory. Deterministic code calculates mismatches, risk, and the governed
  recommendation.
- The available tools are read-only and allowlisted. The model cannot execute arbitrary code,
  send payments, or write to ERP data.
- Every final decision requires a human comment and is persisted in the audit history.
- A critical block cannot be approved, and finalized cases cannot be re-analyzed or given a second
  decision through the API.
- Provider errors fall back to a deterministic explanation instead of bypassing controls.
- Request-size limits, rate limiting, explicit CORS, security headers, schema validation, and
  non-root containers reduce the exposed application surface.
- Secrets are loaded only from environment variables. `.env` is ignored by Git.

## Threats covered by tests and design

| Threat | Mitigation |
| --- | --- |
| Hallucinated control decision | Rules remain authoritative; LLM output cannot set recommendation |
| Prompt injection in business data | The model receives normalized JSON, has no executable tools, and cannot write data |
| Changed supplier payment details | Critical control blocks the case for independent verification |
| Decision overwrite or case reopening | Final state transitions are rejected transactionally |
| Missing goods receipt | Three-way match places the invoice on hold |
| Provider outage or malformed output | Strict JSON parsing with deterministic fallback |
| Oversized or repeated requests | Body-size middleware and per-client rate limiting |
| Secret leakage | Environment-only configuration, `.gitignore`, and CI without credentials |
| Vulnerable dependencies | npm and Python package audits run locally and in CI |

## Before a real deployment

Add organizational identity (OIDC), role-based authorization, encrypted managed storage, a real
secrets manager, retention controls, immutable external audit storage, supplier-data privacy review,
and penetration testing. Replace the demo SQLite repository with a managed database. Do not enable
ERP write operations without a separate approval and authorization design.

## Reporting

Do not open public issues containing credentials or real procurement data. Rotate any key that has
been pasted into chat, logs, screenshots, or source control.
