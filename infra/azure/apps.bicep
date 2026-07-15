targetScope = 'resourceGroup'

@description('Short lowercase prefix used for Container App names.')
param namePrefix string = 'exceptiondesk'

@description('Immutable image tag, normally the Git commit SHA.')
param imageTag string

param location string = resourceGroup().location
param registryName string
param environmentName string
param identityName string
param keyVaultName string
param storageLinkName string = 'exceptiondesk-data'

var backendName = '${namePrefix}-api'
var frontendName = '${namePrefix}-web'

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: registryName
}

resource environment 'Microsoft.App/managedEnvironments@2025-01-01' existing = {
  name: environmentName
}

resource runtimeIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: identityName
}

resource keyVault 'Microsoft.KeyVault/vaults@2025-05-01' existing = {
  name: keyVaultName
}

resource backend 'Microsoft.App/containerApps@2025-01-01' = {
  name: backendName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${runtimeIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        allowInsecure: false
        external: false
        targetPort: 8000
        traffic: [
          {
            latestRevision: true
            weight: 100
          }
        ]
        transport: 'http'
      }
      registries: [
        {
          identity: runtimeIdentity.id
          server: registry.properties.loginServer
        }
      ]
      secrets: [
        {
          identity: runtimeIdentity.id
          keyVaultUrl: '${keyVault.properties.vaultUri}secrets/nebius-api-key'
          name: 'nebius-api-key'
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'api'
          image: '${registry.properties.loginServer}/exceptiondesk-api:${imageTag}'
          env: [
            {
              name: 'ENVIRONMENT'
              value: 'production'
            }
            {
              name: 'DATABASE_PATH'
              value: '/app/data/exceptiondesk.db'
            }
            {
              name: 'CORS_ORIGINS'
              value: 'https://${frontendName}.${environment.properties.defaultDomain}'
            }
            {
              name: 'NEBIUS_API_KEY'
              secretRef: 'nebius-api-key'
            }
            {
              name: 'NEBIUS_BASE_URL'
              value: 'https://api.tokenfactory.nebius.com/v1/'
            }
            {
              name: 'NEBIUS_MODEL'
              value: 'Qwen/Qwen3-30B-A3B-fast'
            }
          ]
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/health'
                port: 8000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 10
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/health'
                port: 8000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 5
              periodSeconds: 10
            }
          ]
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          volumeMounts: [
            {
              mountPath: '/app/data'
              volumeName: 'data'
            }
          ]
        }
      ]
      scale: {
        maxReplicas: 1
        minReplicas: 1
        rules: [
          {
            name: 'http-concurrency'
            http: {
              metadata: {
                concurrentRequests: '50'
              }
            }
          }
        ]
      }
      volumes: [
        {
          name: 'data'
          storageName: storageLinkName
          storageType: 'AzureFile'
        }
      ]
    }
  }
}

resource frontend 'Microsoft.App/containerApps@2025-01-01' = {
  name: frontendName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${runtimeIdentity.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        allowInsecure: false
        external: true
        targetPort: 80
        traffic: [
          {
            latestRevision: true
            weight: 100
          }
        ]
        transport: 'http'
      }
      registries: [
        {
          identity: runtimeIdentity.id
          server: registry.properties.loginServer
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'web'
          image: '${registry.properties.loginServer}/exceptiondesk-web:${imageTag}'
          env: [
            {
              name: 'BACKEND_URL'
              value: 'http://${backend.name}'
            }
          ]
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/healthz'
                port: 80
                scheme: 'HTTP'
              }
              initialDelaySeconds: 5
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/healthz'
                port: 80
                scheme: 'HTTP'
              }
              initialDelaySeconds: 3
              periodSeconds: 10
            }
          ]
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
        }
      ]
      scale: {
        maxReplicas: 3
        minReplicas: 0
        rules: [
          {
            name: 'http-concurrency'
            http: {
              metadata: {
                concurrentRequests: '50'
              }
            }
          }
        ]
      }
    }
  }
}

output frontendUrl string = 'https://${frontend.properties.configuration.ingress.fqdn}'
output backendInternalUrl string = 'http://${backend.name}'
