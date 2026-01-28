# ServiceNow Notifier - Rancher Deployment Guide

## Overview

This application monitors ServiceNow for overdue change requests, incidents, and tasks, sending email notifications to relevant stakeholders. It runs as a Kubernetes CronJob in Rancher, executing every hour.

## Features

- **Hourly Execution**: Automatically runs every hour via Kubernetes CronJob
- **Smart Caching**: Caches user hierarchy and data for 4 hours to reduce API calls
- **Configurable**: Easy property updates via ConfigMap without redeploying
- **Persistent Storage**: Cache persists across pod restarts

## Deployment Steps

### 1. Build and Push Docker Image

```bash
# Navigate to the cicd directory
cd c:\Project\UseCase\SN-Notifier\cicd

# Build the Docker image
docker build -t your-registry/sn-notifier:latest .

# Push to your registry
docker push your-registry/sn-notifier:latest
```

### 2. Update Kubernetes Manifests

#### Update Secret with Credentials

Edit `cicd/k8s/secret.yaml` and replace the placeholder values:

```yaml
stringData:
  SN_TENANT_ID: 'your-actual-tenant-id'
  SN_CLIENT_ID: 'your-actual-client-id'
  SN_CLIENT_SECRET: 'your-actual-client-secret'
```

#### Update CronJob with Image

Edit `cicd/k8s/cronjob.yaml` and update the image reference:

```yaml
image: your-registry/sn-notifier:latest # Replace with your actual registry
```

### 3. Deploy to Rancher

Using kubectl with the kubeconfig:

```bash
# Set kubeconfig context to tag-dev
export KUBECONFIG=c:\Project\UseCase\Notifier\tag.ranch.kubeconfig
kubectl config use-context tag-dev

# Apply the manifests in order
kubectl apply -f cicd/k8s/pvc.yaml
kubectl apply -f cicd/k8s/configmap.yaml
kubectl apply -f cicd/k8s/secret.yaml
kubectl apply -f cicd/k8s/cronjob.yaml
```

### 4. Verify Deployment

```bash
# Check if CronJob is created
kubectl get cronjob -n tag-dev

# Check PVC
kubectl get pvc -n tag-dev

# Check ConfigMap and Secret
kubectl get configmap,secret -n tag-dev

# View CronJob schedule
kubectl describe cronjob sn-notifier -n tag-dev
```

## Updating Properties (Without Redeployment)

### Update Configuration Values

Edit the ConfigMap:

```bash
kubectl edit configmap sn-notifier-config -n tag-dev
```

Or apply an updated configmap.yaml:

```bash
kubectl apply -f cicd/k8s/configmap.yaml
```

**Available Configuration Options:**

- `DEFAULT_CUID`: Default CUID for queries
- `SN_BASE_URL`: ServiceNow instance URL
- `EMAIL_FROM`: Sender email address
- `SMTP_SERVER`: SMTP server address
- `SMTP_PORT`: SMTP port
- `ASSIGNMENT_GROUPS`: Comma-separated group sys_ids
- `DEBUG_MODE`: Enable debug logging (true/false)
- `CACHE_TTL`: Cache time-to-live in seconds (default: 14400 = 4 hours)

**Note**: Configuration changes will take effect on the next scheduled run.

### Update Secrets

```bash
kubectl edit secret sn-notifier-secret -n tag-dev
```

Or apply an updated secret.yaml:

```bash
kubectl apply -f cicd/k8s/secret.yaml
```

## Cache Management

### How Caching Works

- **User data** (by CUID, sys_id, name): Cached for 4 hours (configurable)
- **Hierarchy data**: Cached for 4 hours (configurable)
- **Cache location**: Persistent volume mounted at `/app/cache`
- **Automatic refresh**: Cache automatically refreshes after TTL expires

### Adjust Cache Duration

Update the `CACHE_TTL` in ConfigMap (value in seconds):

```yaml
CACHE_TTL: "14400"  # 4 hours
CACHE_TTL: "7200"   # 2 hours
CACHE_TTL: "28800"  # 8 hours
```

### Manual Cache Clearing

To force cache refresh, you can delete the cache files:

```bash
# Get the current job pod name
kubectl get pods -n tag-dev

# Delete cache directory contents (when job is running)
kubectl exec -n tag-dev <pod-name> -- rm -rf /app/cache/*.cache
```

Or delete the PVC to clear all cache:

```bash
# Delete the CronJob first
kubectl delete cronjob sn-notifier -n tag-dev

# Delete PVC
kubectl delete pvc sn-notifier-cache-pvc -n tag-dev

# Recreate PVC and CronJob
kubectl apply -f cicd/k8s/pvc.yaml
kubectl apply -f cicd/k8s/cronjob.yaml
```

## Manual Execution

To run the job manually (outside the schedule):

```bash
# Create a one-time job from the CronJob
kubectl create job --from=cronjob/sn-notifier manual-run-$(date +%s) -n tag-dev

# View logs
kubectl logs -n tag-dev job/manual-run-<timestamp>
```

## Monitoring

### View Logs

```bash
# Get recent jobs
kubectl get jobs -n tag-dev

# View logs of latest job
kubectl logs -n tag-dev -l app=sn-notifier --tail=100

# Follow logs in real-time
kubectl logs -n tag-dev -l app=sn-notifier -f
```

### Check Job History

```bash
# View CronJob details including last schedule time
kubectl describe cronjob sn-notifier -n tag-dev

# List all job executions
kubectl get jobs -n tag-dev -l app=sn-notifier
```

### Check Cache Status

```bash
# Get current pod
POD=$(kubectl get pods -n tag-dev -l app=sn-notifier -o jsonpath='{.items[0].metadata.name}')

# List cache files and their timestamps
kubectl exec -n tag-dev $POD -- ls -lh /app/cache/
```

## Troubleshooting

### Job Fails to Run

1. Check CronJob status:

   ```bash
   kubectl describe cronjob sn-notifier -n tag-dev
   ```

2. Check recent job logs:

   ```bash
   kubectl logs -n tag-dev -l app=sn-notifier --tail=200
   ```

3. Verify ConfigMap and Secret:
   ```bash
   kubectl get configmap sn-notifier-config -n tag-dev -o yaml
   kubectl get secret sn-notifier-secret -n tag-dev -o yaml
   ```

### PVC Issues

Check PVC status:

```bash
kubectl describe pvc sn-notifier-cache-pvc -n tag-dev
```

### Image Pull Errors

Ensure the image is accessible:

```bash
kubectl describe cronjob sn-notifier -n tag-dev | grep -A5 Events
```

## Schedule Customization

To change the execution schedule, edit the CronJob:

```bash
kubectl edit cronjob sn-notifier -n tag-dev
```

Update the `schedule` field (uses cron syntax):

```yaml
spec:
  schedule: "0 * * * *"  # Every hour at minute 0
  schedule: "*/30 * * * *"  # Every 30 minutes
  schedule: "0 */2 * * *"  # Every 2 hours
  schedule: "0 9-17 * * 1-5"  # Every hour from 9 AM to 5 PM, Mon-Fri
```

## Cleanup

To remove all resources:

```bash
kubectl delete cronjob sn-notifier -n tag-dev
kubectl delete pvc sn-notifier-cache-pvc -n tag-dev
kubectl delete configmap sn-notifier-config -n tag-dev
kubectl delete secret sn-notifier-secret -n tag-dev
```

## Support

For issues or questions:

1. Check application logs
2. Verify ConfigMap/Secret values
3. Check cache directory permissions
4. Review ServiceNow API connectivity
