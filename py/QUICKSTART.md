# Quick Start - Deploy to Rancher

This guide will help you deploy the SN-Notifier to Rancher in the tag-dev namespace.

## Prerequisites

- Docker installed
- Access to Rancher cluster with kubeconfig
- kubectl installed

## Step-by-Step Deployment

### 1. Update Configuration

Edit `k8s/secret.yaml` with your ServiceNow credentials:

```yaml
SN_TENANT_ID: 'your-tenant-id'
SN_CLIENT_ID: 'your-client-id'
SN_CLIENT_SECRET: 'your-client-secret'
```

### 2. Build Docker Image

```bash
cd c:\Project\UseCase\Notifier\py
docker build -t your-registry/sn-notifier:v1.0 .
docker push your-registry/sn-notifier:v1.0
```

Update `k8s/cronjob.yaml` with your image:

```yaml
image: your-registry/sn-notifier:v1.0
```

### 3. Deploy to Rancher

```bash
export KUBECONFIG=c:\Project\UseCase\Notifier\tag.ranch.kubeconfig
kubectl config use-context tag-dev

# Deploy all resources
kubectl apply -f k8s/pvc.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secret.yaml
kubectl apply -f k8s/cronjob.yaml
```

### 4. Verify

```bash
kubectl get cronjob,pvc -n tag-dev
kubectl describe cronjob sn-notifier -n tag-dev
```

## How to Update Properties

### Change any configuration without rebuilding:

```bash
kubectl edit configmap sn-notifier-config -n tag-dev
```

Common changes:

- `DEFAULT_CUID`: Change target CUID
- `CACHE_TTL`: Adjust cache duration (seconds)
- `ASSIGNMENT_GROUPS`: Update group IDs
- `DEBUG_MODE`: Enable/disable debugging

Changes take effect on next scheduled run (within 1 hour).

## View Logs

```bash
kubectl logs -n tag-dev -l app=sn-notifier --tail=100
```

## Manual Run

```bash
kubectl create job --from=cronjob/sn-notifier manual-$(date +%s) -n tag-dev
```

For detailed documentation, see [DEPLOYMENT.md](DEPLOYMENT.md)
