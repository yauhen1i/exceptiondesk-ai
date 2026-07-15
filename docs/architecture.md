# Architecture and control flow

## Analysis sequence

```mermaid
sequenceDiagram
    actor Analyst
    participant UI as React workbench
    participant API as FastAPI
    participant Rules as Control engine
    participant Policy as Policy retriever
    participant LLM as Nebius Token Factory
    participant Audit as SQLite audit store

    Analyst->>UI: Select procurement case
    UI->>API: POST /cases/{id}/analyze
    API->>Rules: Compare PO, invoice, receipt, supplier master
    Rules-->>API: Differences + governed recommendation
    API->>Policy: Retrieve applicable control sections
    Policy-->>API: Exact citations
    API->>LLM: Normalized facts + citations + locked recommendation
    alt Valid structured response
        LLM-->>API: Concise explanation and rationale
    else Provider or parsing failure
        API->>API: Generate deterministic explanation
    end
    API->>Audit: Persist trace, prompt version and result
    API-->>UI: Analysis with evidence and tool trace
    Analyst->>UI: Approve, reject or escalate with comment
    UI->>API: POST /cases/{id}/decision
    alt Critical control blocks approval
        API-->>UI: 409; reject or escalate only
    else Permitted final decision
        API->>Audit: Persist accountable human decision
        Note over API,Audit: Finalized case cannot be reopened or overwritten
    end
```

## Components

- **React/TypeScript:** operational queue, case comparison, agent trace, policy evidence,
  decisions, audit history, and operations view.
- **FastAPI:** validated HTTP boundary and orchestration endpoints.
- **Control engine:** deterministic three-way matching and supplier-master checks.
- **Nebius adapter:** OpenAI-compatible Token Factory client used only for grounded explanation.
- **SQLite repository:** local demo persistence with WAL mode and transactions.
- **Prometheus/Grafana:** analysis counts, provider/recommendation labels, latency histogram, and
  open-case gauge.
- **GitHub Actions:** lint, unit and Playwright tests, 85% coverage gate, golden evaluation,
  dependency audits, k6 latency budget, TypeScript build, and container builds.
- **Azure reference:** Bicep-provisioned Container Apps, ACR, Key Vault, managed identity, Azure
  Files, and Log Analytics with an OIDC release pipeline that remains disabled until explicitly
  configured.

## SAP-adjacent extension seam

`get_purchase_order` represents the ERP adapter boundary. The demo reads synthetic normalized data.
The next integration can implement an SAP S/4HANA OData reader behind the same interface using the
Purchase Order API from SAP Business Accelerator Hub. Write operations remain out of scope.
