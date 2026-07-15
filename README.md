# ExceptionDesk AI

A governed AI procurement exception workbench that reconciles purchase orders, supplier invoices,
goods receipts, and supplier master data. It combines deterministic controls, policy grounding,
Nebius Token Factory explanations, human approval, auditability, LLM evaluation, and production-style
operability.

This is intentionally **not** a generic document chatbot. The workflow investigates a business
exception and produces an accountable decision package. All included records are synthetic.

![Governed procurement exception analysis](docs/assets/case-analysis.png)

## Product walkthrough

1. Open one of six seeded procurement cases.
2. Compare the order, invoice, receipt, and supplier payment details.
3. Run the governed analysis.
4. Inspect every tool call, policy citation, risk signal, and prompt version.
5. Approve, reject, or escalate with a required human comment.
6. Review the application audit history and operations dashboard.

The deterministic controls set the recommendation. Nebius explains the facts but cannot override
the rules or execute ERP writes. Critical blocks cannot be approved, and a final human decision
cannot be overwritten or silently reopened.

![Operations and governance dashboard](docs/assets/operations.png)

## Stack

- React 19, TypeScript, Vite
- Python 3.13, FastAPI, Pydantic
- Nebius Token Factory via its OpenAI-compatible API
- SQLite for the portable demo repository
- Prometheus and Grafana
- Docker Compose and GitHub Actions with Playwright and dependency-security gates
- Azure Container Apps, ACR, Key Vault, Azure Files, Log Analytics, and Bicep

## Local development

Prerequisites: Python 3.11+, Node.js 22+, and optionally Docker, [k6](https://grafana.com/docs/k6/latest/set-up/install-k6/), and a Nebius Token Factory project API key.

```bash
git clone <your-repository-url>
cd exceptiondesk-ai

cp .env.example .env
# Put a new project-scoped NEBIUS_API_KEY in .env. Never commit it.

cd backend
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). API documentation is available at
[http://localhost:8000/docs](http://localhost:8000/docs).

Without `NEBIUS_API_KEY`, every workflow remains usable in rules-only fallback mode. With the key,
the backend uses the official Token Factory endpoint and the configured model. See the
[Nebius quickstart](https://docs.tokenfactory.nebius.com/quickstart).

## Containers and monitoring

With Docker installed:

```bash
cp .env.example .env
docker compose up --build
```

- Workbench: [http://localhost:8080](http://localhost:8080)
- API: [http://localhost:8000/docs](http://localhost:8000/docs)
- Prometheus: [http://localhost:9090](http://localhost:9090)
- Grafana: [http://localhost:3000](http://localhost:3000)

The default local Grafana login is `admin` / `exceptiondesk`. Set `GRAFANA_ADMIN_PASSWORD` before
running anything beyond a local demo.

## Azure deployment

The account-safe Azure release path is disabled by default. Once explicitly enabled, GitHub Actions
uses OIDC to provision Bicep infrastructure, stores the Nebius key in Key Vault, publishes
commit-SHA-tagged images to ACR, deploys a public frontend and private backend to Container Apps,
and smoke-tests the live revision. Azure Files persists the demo database and Log Analytics receives
runtime logs.

See [infra/azure/README.md](infra/azure/README.md) for the architecture, required GitHub environment
configuration, cost warning, and teardown procedure. Pushing this repository alone does not create
resources or incur Azure charges.

## Tests and evaluation

```bash
make test
make e2e
make evaluate
make performance  # with the backend running and k6 installed
make audit
```

The golden evaluation suite covers:

- clean three-way match;
- excessive unit price;
- invoice quantity above receipt;
- partial delivery;
- unverified supplier bank-account change;
- late delivery.

CI requires a 100% golden-case pass rate and at least 85% backend coverage. Nebius is deliberately
not called in CI, so tests remain deterministic and do not consume credentials or credits. A
Playwright journey proves analysis, policy evidence, critical-control enforcement, human
escalation, audit persistence, operations metrics, and the evaluation screen together.

CI also runs a k6 read-path budget: fewer than 1% HTTP failures, more than 99% semantic checks, and
p95 below 250 ms for the case queue and operations endpoints under a short five-user regression
load. See [docs/runbook.md](docs/runbook.md) for systematic triage, measurement, rollback, and
maintenance procedures.

## Security and governance

- Read-only, allowlisted workflow tools
- Deterministic recommendation boundary
- Strict response parsing and fail-closed fallback
- Required human approval comment
- Immutable final case decisions and non-overridable critical blocks
- Audit events with actor and prompt version
- Explicit CORS and security headers
- Request size and rate limits
- Environment-only secrets
- Python and npm dependency vulnerability audits
- Non-root backend container
- OIDC-based Azure deployment with managed identities and Key Vault references

See [SECURITY.md](SECURITY.md) for the threat model and the controls still required before any real
enterprise deployment.

## API surface

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/cases` | Prioritized exception queue |
| `GET` | `/api/cases/{id}` | Case, analysis, evidence, and audit detail |
| `POST` | `/api/cases/{id}/analyze` | Run governed agentic analysis |
| `POST` | `/api/cases/{id}/decision` | Record human approval, rejection, or escalation |
| `GET` | `/api/operations` | Runtime, risk, and LLMOps summary |
| `POST` | `/api/evaluation/run` | Run the golden control suite |
| `GET` | `/metrics` | Prometheus metrics |

## Roadmap

- Add an optional read-only SAP S/4HANA OData adapter.
- Replace demo identity with OIDC and role-based authorization.
- Replace SQLite/Azure Files with PostgreSQL and an externally immutable audit sink.
- Add private Azure networking, alert routing, and application-level SSO before real data use.
