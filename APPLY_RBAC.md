# Apply RBAC Configuration

Before running the Jenkins pipeline, apply the RBAC configuration to grant permissions:

```bash
# Apply RBAC configuration to allow Jenkins to deploy
kubectl apply -f cicd/k8s-rbac/rbac.yaml

# Verify the role was created
kubectl get role changenotifier-deploy-role -n changenotifier

# Verify the rolebinding was created
kubectl get rolebinding jenkins-cicd-deploy-binding -n changenotifier
```

This grants the Jenkins service account (`system:serviceaccount:qcvoice-test:cicd`) permission to:
- Create/update/delete deployments, services, secrets, configmaps
- Manage ingresses
- Deploy Helm charts in the changenotifier namespace
