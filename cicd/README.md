# Change Automation SMTP - CI/CD Deployment Guide

## Overview

This directory contains all CI/CD configuration files for deploying the Change Automation SMTP Flask application to Rancher/Kubernetes.

## Directory Structure

```
cicd/
├── conf/
│   └── sonarqube/
│       └── sonar-project.properties    # SonarQube code quality configuration
├── helm/
│   └── change-automation-smtp/
│       ├── Chart.yaml                  # Helm chart metadata
│       ├── values.yaml                 # Default values (dev/test)
│       ├── values-prod.yaml            # Production values
│       └── templates/                  # Kubernetes manifest templates
│           ├── _helpers.tpl            # Template helpers
│           ├── deployment.yaml         # Deployment configuration
│           ├── service.yaml            # Service configuration
│           ├── ingress.yaml            # Ingress configuration
│           ├── serviceaccount.yaml     # Service account
│           └── NOTES.txt               # Post-install notes
├── jenkins/
│   └── Jenkinsfile                     # Jenkins CI/CD pipeline
└── k8s-rbac/
    ├── rbac.yaml                       # RBAC roles and bindings
    ├── configmap.yaml                  # ConfigMap for app config
    └── image-pull-secret.yaml          # Docker registry secret
```

## Prerequisites

### 1. Docker Registry Access

- Ensure you have access to `nexusprod.corp.intranet:4567`
- Create docker registry secret:
  ```bash
  kubectl create secret docker-registry nexus-reg-secret \
    --docker-server=nexusprod.corp.intranet:4567 \
    --docker-username=<your-username> \
    --docker-password=<your-password> \
    --namespace=change-automation
  ```

### 2. Kubernetes/Rancher Cluster

- Access to Rancher cluster
- kubectl configured with proper context
- Helm 3.x installed

### 3. Jenkins Setup

- Jenkins instance with Docker support
- Required Jenkins credentials configured:
  - `GITHUB_APP_CREDENTIALS`: GitHub token
  - `nexus-secrets-file`: Docker registry credentials
  - `sonarcicdent`: SonarQube token
  - `qg-creds`: Quality gate credentials
  - `teams-secret`: MS Teams webhook (optional)

## Deployment Workflows

### Branch Strategy

- **development** → Deploys to DEV environment
- **release** → Deploys to TEST environment
- **main/master** → Deploys to PROD environment (requires authorization)

### Environment Configuration

Update the following in `values.yaml` and `values-prod.yaml`:

1. **Domain Configuration**

   ```yaml
   domain: your-rancher-domain.com
   ```

2. **Docker Registry Credentials**

   ```yaml
   imageCredentials:
     username: your-username
     password: your-password
   ```

3. **SMTP Configuration** (if different per environment)
   ```yaml
   env:
     - name: SMTP_SERVER
       value: 'mailgate.uswc.uswest.com'
   ```

### Jenkins Pipeline Customization

Update in `cicd/jenkins/Jenkinsfile`:

1. **Application Properties** (stage: 'Application Specific Properties')

   ```groovy
   env.INGRESS_DOMAIN_DEV_TEST = 'your-rancher-nonprod-domain.com'
   env.INGRESS_DOMAIN_PROD = 'your-rancher-prod-domain.com'
   ```

2. **Docker Registry**
   ```groovy
   env.DOCKER_REGISTRY = 'nexusprod.corp.intranet:4567'
   env.DOCKER_REPO = 'change-automation/smtp'
   ```

## Manual Deployment Steps

### 1. Build Docker Image

```bash
docker build -t nexusprod.corp.intranet:4567/change-automation/smtp:dev-latest .
docker push nexusprod.corp.intranet:4567/change-automation/smtp:dev-latest
```

### 2. Create Namespace

```bash
kubectl create namespace change-automation-dev
```

### 3. Apply RBAC Configuration

```bash
kubectl apply -f cicd/k8s-rbac/rbac.yaml
kubectl apply -f cicd/k8s-rbac/configmap.yaml
```

### 4. Deploy with Helm

```bash
# For DEV environment
helm upgrade --install change-automation-smtp-dev \
  ./cicd/helm/change-automation-smtp \
  --namespace change-automation-dev \
  --values ./cicd/helm/change-automation-smtp/values.yaml \
  --set image.version=dev-latest \
  --set environment=dev

# For PROD environment
helm upgrade --install change-automation-smtp-prod \
  ./cicd/helm/change-automation-smtp \
  --namespace change-automation-prod \
  --values ./cicd/helm/change-automation-smtp/values-prod.yaml \
  --set image.version=prod-latest \
  --set environment=prod
```

### 5. Verify Deployment

```bash
# Check pods
kubectl get pods -n change-automation-dev

# Check service
kubectl get svc -n change-automation-dev

# Check ingress
kubectl get ingress -n change-automation-dev

# View logs
kubectl logs -f deployment/change-automation-smtp-dev -n change-automation-dev
```

## Monitoring and Troubleshooting

### View Application Logs

```bash
kubectl logs -f -l app.kubernetes.io/name=change-automation-smtp -n change-automation-dev
```

### Check Pod Status

```bash
kubectl describe pod <pod-name> -n change-automation-dev
```

### Access Application Shell

```bash
kubectl exec -it <pod-name> -n change-automation-dev -- /bin/sh
```

### Port Forward for Local Testing

```bash
kubectl port-forward svc/change-automation-smtp-dev 5000:5000 -n change-automation-dev
```

## Configuration Management

### Environment Variables

Key environment variables can be configured in:

- `values.yaml` - Default/Dev/Test
- `values-prod.yaml` - Production
- `configmap.yaml` - Kubernetes ConfigMap

### Secrets Management

For sensitive data (passwords, tokens):

```bash
kubectl create secret generic change-automation-smtp-secrets \
  --from-literal=SENDER_PASSWORD='<password>' \
  --namespace=change-automation-dev
```

Then reference in deployment:

```yaml
env:
  - name: SENDER_PASSWORD
    valueFrom:
      secretKeyRef:
        name: change-automation-smtp-secrets
        key: SENDER_PASSWORD
```

## Scaling

### Manual Scaling

```bash
kubectl scale deployment change-automation-smtp-dev --replicas=3 -n change-automation-dev
```

### Auto-scaling (HPA)

```bash
kubectl autoscale deployment change-automation-smtp-dev \
  --cpu-percent=70 \
  --min=2 \
  --max=10 \
  -n change-automation-dev
```

## Rollback

### Helm Rollback

```bash
# List releases
helm list -n change-automation-dev

# View history
helm history change-automation-smtp-dev -n change-automation-dev

# Rollback to previous version
helm rollback change-automation-smtp-dev -n change-automation-dev

# Rollback to specific revision
helm rollback change-automation-smtp-dev 2 -n change-automation-dev
```

## Health Checks

The deployment includes:

- **Liveness Probe**: Checks if app is running (restarts if fails)
- **Readiness Probe**: Checks if app is ready to serve traffic

Both probes hit the `/` endpoint on port 5000.

## Resource Limits

### Development/Test

- CPU: 250m (request), 500m (limit)
- Memory: 256Mi (request), 512Mi (limit)

### Production

- CPU: 500m (request), 1000m (limit)
- Memory: 512Mi (request), 1024Mi (limit)

## Support

For issues or questions:

1. Check application logs
2. Review Kubernetes events: `kubectl get events -n <namespace>`
3. Verify configuration in values files
4. Check Jenkins pipeline logs for CI/CD issues

## Security Notes

1. **Always use secrets** for sensitive data (passwords, tokens)
2. **Enable RBAC** to limit service account permissions
3. **Use TLS/SSL** for ingress (configured in ingress.yaml)
4. **Scan images** for vulnerabilities before deployment
5. **Rotate credentials** regularly
