# Azure deployment reference

This directory deploys ExceptionDesk to Azure Container Apps. It is intentionally disabled until
the repository variable `AZURE_DEPLOY_ENABLED` is set to `true`; merely pushing the repository
creates no Azure resources and incurs no cloud cost.

## Architecture

- Azure Container Registry stores commit-SHA-tagged backend and frontend images.
- A public frontend Container App proxies `/api` to a private backend Container App through
  environment-scoped service discovery.
- A user-assigned managed identity pulls images and reads the Nebius key from Azure Key Vault.
- Azure Files persists the portable SQLite demo database. The backend is fixed to one replica to
  preserve SQLite's single-writer boundary; its container also uses one Uvicorn process so the
  in-memory rate limiter and Prometheus registry remain coherent.
- Log Analytics receives Container Apps runtime logs; HTTP health probes and scaling rules are
  defined in Bicep.
- GitHub Actions authenticates with Azure using OIDC. No Azure client secret is stored in GitHub.

## One-time bootstrap

1. Create an Azure resource group and an Entra application or user-assigned identity with a
   federated GitHub credential for the `production` environment.
2. At resource-group scope, grant that deployment principal `Contributor` and `User Access
   Administrator`. The latter is needed only because the foundation template creates narrow data
   role assignments for ACR and Key Vault.
3. Create a protected GitHub environment named `production`.
4. Add these GitHub environment secrets:

   - `AZURE_CLIENT_ID`
   - `AZURE_TENANT_ID`
   - `AZURE_SUBSCRIPTION_ID`
   - `AZURE_PRINCIPAL_OBJECT_ID`
   - `NEBIUS_API_KEY`

5. Add these repository variables:

   - `AZURE_DEPLOY_ENABLED=true`
   - `AZURE_RESOURCE_GROUP=exceptiondesk-prod`
   - `AZURE_LOCATION=westeurope`
   - `AZURE_NAME_PREFIX=exceptiondesk`

The deployment runs after a successful `CI` workflow on `main`, or manually from the Actions tab.
It provisions the foundation, writes the Nebius key directly to Key Vault, builds and pushes both
images, deploys immutable revisions, and smoke-tests `/healthz` and `/api/cases` through the public
frontend URL.

## Cost and teardown

Azure Container Apps can scale the frontend to zero, but ACR, Log Analytics, Key Vault, storage,
and the single backend replica can still incur charges. Review Azure pricing before enabling the
workflow. To remove the portfolio environment, delete its dedicated resource group only after
confirming that it contains no unrelated resources:

```bash
az group delete --name exceptiondesk-prod
```

## Production boundary

This is a deployable portfolio reference, not authorization to process real invoices. Before real
enterprise use, replace SQLite/Azure Files with managed PostgreSQL, add private networking and
OIDC/RBAC for application users, send audit events to immutable storage, configure alert routing,
and complete a privacy and penetration review.

## Official references

- [GitHub Actions authentication with Azure OIDC](https://learn.microsoft.com/en-us/azure/developer/github/connect-from-azure-openid-connect)
- [Container Apps service discovery](https://learn.microsoft.com/en-us/azure/container-apps/connect-apps)
- [Key Vault secret references in Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets)
- [Azure Files mounts in Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/storage-mounts)
- [Container Apps health probes](https://learn.microsoft.com/en-us/azure/container-apps/health-probes)
