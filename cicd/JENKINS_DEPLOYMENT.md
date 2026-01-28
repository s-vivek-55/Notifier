# Jenkins Deployment Guide for SN-Notifier

This guide explains how to set up and deploy the SN-Notifier application to Rancher using Jenkins CI/CD.

## Prerequisites

- Jenkins server with Docker and kubectl installed
- Access to Docker registry
- Rancher kubeconfig file
- ServiceNow credentials

## Jenkins Setup

### 1. Install Required Jenkins Plugins

Install the following plugins:

- **Docker Pipeline**: For Docker operations
- **Kubernetes CLI**: For kubectl commands
- **Credentials Binding**: For secure credential handling
- **Pipeline**: For Jenkinsfile support

### 2. Configure Jenkins Credentials

#### Docker Registry Credentials

1. Go to **Jenkins → Manage Jenkins → Credentials**
2. Add new credential:
   - **Kind**: Username with password
   - **ID**: `docker-registry-credentials`
   - **Username**: Your Docker registry username
   - **Password**: Your Docker registry password

#### Rancher Kubeconfig

1. Go to **Jenkins → Manage Jenkins → Credentials**
2. Add new credential:
   - **Kind**: Secret file
   - **ID**: `rancher-kubeconfig-tag-dev`
   - **File**: Upload `tag.ranch.kubeconfig`

#### ServiceNow Credentials

1. Add new credential:
   - **Kind**: Username with password
   - **ID**: `servicenow-credentials`
   - **Username**: Tenant ID
   - **Password**: Client ID

2. Add secret text for Client Secret:
   - **Kind**: Secret text
   - **ID**: `servicenow-client-secret`
   - **Secret**: Your ServiceNow client secret

### 3. Update Jenkinsfile Configuration

Edit the `Jenkinsfile` and update these values:

```groovy
environment {
    DOCKER_REGISTRY = 'your-docker-registry.com'  // Your registry URL
    IMAGE_NAME = 'sn-notifier'
    KUBECONFIG_CREDENTIAL_ID = 'rancher-kubeconfig-tag-dev'
}
```

### 4. Create Jenkins Pipeline Job

1. **New Item** → **Pipeline** → Name: `SN-Notifier-Deploy`

2. **Configure Pipeline**:
   - **Definition**: Pipeline script from SCM
   - **SCM**: Git
   - **Repository URL**: Your repository URL
   - **Script Path**: `cicd/Jenkinsfile`

3. **Build Triggers** (Optional):
   - Poll SCM: `H/15 * * * *` (Check every 15 minutes)
   - Or configure webhook for automatic builds

## Deployment Process

### Option 1: Manual Deployment via Jenkins UI

1. Go to Jenkins → **SN-Notifier-Deploy**
2. Click **Build with Parameters**
3. Select options:
   - **ENVIRONMENT**: `tag-dev` or `tag-test`
   - **CLEAR_CACHE**: Check to force cache refresh
   - **CACHE_TTL**: Cache duration in seconds (default: 14400)
4. Click **Build**

### Option 2: Automated Deployment (Git Push)

If webhook is configured:

```bash
git add .
git commit -m "Update SN-Notifier"
git push origin main
```

Jenkins will automatically build and deploy.

### Option 3: Jenkins CLI

```bash
java -jar jenkins-cli.jar -s http://your-jenkins:8080/ \
    build SN-Notifier-Deploy \
    -p ENVIRONMENT=tag-dev \
    -p CLEAR_CACHE=false
```

## Pipeline Stages Explained

### 1. **Checkout**

- Pulls latest code from repository

### 2. **Build Docker Image**

- Builds Docker image from Dockerfile
- Tags with build number and 'latest'

### 3. **Push to Registry**

- Pushes image to Docker registry
- Makes it available for Kubernetes

### 4. **Update Kubernetes Manifests**

- Updates image tag in CronJob
- Updates namespace if needed
- Updates cache TTL if changed

### 5. **Deploy to Rancher**

- Applies PVC, ConfigMap, Secret, and CronJob
- Uses kubeconfig from credentials

### 6. **Update Secrets**

- Updates ServiceNow credentials from Jenkins secrets
- Keeps sensitive data secure

### 7. **Verify Deployment**

- Checks CronJob status
- Verifies PVC creation
- Shows deployment details

### 8. **Clear Cache** (Optional)

- Only runs if CLEAR_CACHE parameter is true
- Removes cached data to force refresh

### 9. **Trigger Manual Run** (Optional)

- Runs job immediately after deployment
- Shows logs for verification

## Monitoring Deployment

### View Build Logs

1. Go to Jenkins → **SN-Notifier-Deploy** → **Build #X**
2. Click **Console Output**

### View Kubernetes Logs

After deployment, check application logs:

```bash
kubectl --kubeconfig=tag.ranch.kubeconfig -n tag-dev logs -l app=sn-notifier --tail=100
```

## Configuration Updates

### Update Application Properties

**Method 1: Via ConfigMap (No rebuild needed)**

```bash
kubectl --kubeconfig=tag.ranch.kubeconfig edit configmap sn-notifier-config -n tag-dev
```

**Method 2: Edit in Repository and Redeploy**

1. Edit `cicd/k8s/configmap.yaml`
2. Commit and push
3. Trigger Jenkins build

### Update ServiceNow Credentials

Update Jenkins credentials:

1. **Manage Jenkins → Credentials**
2. Update `servicenow-credentials`
3. Rebuild pipeline

## Troubleshooting

### Build Fails at Docker Build

**Issue**: Docker daemon not accessible

```bash
# On Jenkins agent, ensure Docker is running
sudo systemctl status docker
sudo usermod -aG docker jenkins
sudo systemctl restart jenkins
```

### Build Fails at Push to Registry

**Issue**: Authentication failed

- Verify Docker registry credentials in Jenkins
- Test login manually:
  ```bash
  docker login your-docker-registry.com
  ```

### Deployment Fails at Kubectl

**Issue**: Kubeconfig not found or invalid

- Verify credential ID matches in Jenkinsfile
- Test kubeconfig manually:
  ```bash
  kubectl --kubeconfig=tag.ranch.kubeconfig get nodes
  ```

### CronJob Not Running

**Issue**: Schedule not triggering

```bash
kubectl --kubeconfig=tag.ranch.kubeconfig -n tag-dev describe cronjob sn-notifier
```

Check for:

- Suspended status
- Schedule syntax
- Recent job history

## Advanced Configuration

### Multi-Environment Deployment

To deploy to multiple environments in sequence:

```groovy
stage('Deploy to All Environments') {
    parallel {
        stage('Deploy to Dev') {
            steps {
                build job: 'SN-Notifier-Deploy', parameters: [
                    string(name: 'ENVIRONMENT', value: 'tag-dev')
                ]
            }
        }
        stage('Deploy to Test') {
            steps {
                build job: 'SN-Notifier-Deploy', parameters: [
                    string(name: 'ENVIRONMENT', value: 'tag-test')
                ]
            }
        }
    }
}
```

### Scheduled Builds

Configure Jenkins to rebuild weekly:

1. **Configure** → **Build Triggers**
2. **Build periodically**: `0 2 * * 0` (2 AM every Sunday)

### Notifications

Add email notifications in Jenkinsfile:

```groovy
post {
    success {
        emailext (
            subject: "SN-Notifier Deployed Successfully - Build #${BUILD_NUMBER}",
            body: "Deployment to ${params.ENVIRONMENT} completed successfully.",
            to: "team@example.com"
        )
    }
    failure {
        emailext (
            subject: "SN-Notifier Deployment Failed - Build #${BUILD_NUMBER}",
            body: "Deployment to ${params.ENVIRONMENT} failed. Check Jenkins logs.",
            to: "team@example.com"
        )
    }
}
```

## Best Practices

1. **Version Control**: Always commit manifest changes before deployment
2. **Test First**: Deploy to tag-dev before tag-test/production
3. **Cache Management**: Clear cache when updating business logic
4. **Monitor Logs**: Check first run after deployment
5. **Rollback Plan**: Keep previous image tags for quick rollback

## Rollback

If deployment fails, rollback to previous version:

```bash
# Via Jenkins
# 1. Find previous successful build number
# 2. Rebuild that specific build

# Via kubectl
kubectl --kubeconfig=tag.ranch.kubeconfig -n tag-dev \
    set image cronjob/sn-notifier \
    sn-notifier=your-registry/sn-notifier:PREVIOUS_BUILD_NUMBER
```

## Security Best Practices

1. ✅ Store credentials in Jenkins Credentials Store
2. ✅ Use separate kubeconfigs per environment
3. ✅ Limit Jenkins agent access to registry
4. ✅ Use service accounts with minimal permissions
5. ✅ Rotate secrets regularly
6. ✅ Enable audit logging in Jenkins

## Support

For issues:

1. Check Jenkins build logs
2. Verify kubectl connectivity
3. Check Kubernetes pod logs
4. Verify credentials and secrets
