pipeline {

    environment {
        /*
        Credentials:
        DOCKER_CREDENTIALS Docker access info, jenkins secret file credential with environment variables to export
        AUTHORIZED_USERS Authorized users for production deployment
        DEPLOY_AUTH_TOKEN Deploy authorization token
        */

        GITHUB_TOKEN_CREDENTIALS = 'GITHUB_APP_CREDENTIALS'
        GITHUB_SSH_CREDENTIALS = 'SCMAUTO_SSH_DEVOPS_PIPELINE'
        DOCKER_CREDENTIALS = 'nexus-secrets-file'
        SONARQUBE_CREDENTIALS = 'sonarcicdent'
        QUALITY_GATE_CREDENTIALS = 'qg-creds'
        JIRA_CREDENTIALS = 'jira-credentials'
        SONAR_PROPERTIES_FILE = './cicd/conf/sonarqube/sonar-project.properties'
        MSTEAMS_CREDENTIALS = 'teams-secret'
        //AWX_CREDENTIALS = 'awx-cicd-prod'
        AUTHORIZED_USERS = 'authorized_users'
        DEPLOY_AUTH_TOKEN = 'deploy_auth_token'
        BUILD_DOCKER_CREDENTIALS = credentials('nexus-cicd-creds')

        BRANCH_NAME = GIT_BRANCH.split('/')[-1].trim().toLowerCase().replaceAll('_','-')
        COMMIT_ID = GIT_COMMIT.substring(0,7).trim().toLowerCase()
        BUILD_TIMESTAMP = new Date().format("yyMMddHHmmss", TimeZone.getTimeZone('UTC'))
    }
    agent {
        label 'Docker-enabled'
    }

    options {
        timestamps ()
        timeout(time: 1, unit: 'HOURS')
        buildDiscarder(logRotator(numToKeepStr:'10', daysToKeepStr: '30'))
        preserveStashes(buildCount: 10)
        disableConcurrentBuilds()
    }

    stages {

        stage('Application Specific Properties') {
            steps {
                script {
                    env.DOCKER_REGISTRY = 'nexusprod.corp.intranet:4567'
                    env.DOCKER_REPO = 'ad30994/changenotifier/changenotifier'
                    env.PROJECT_NAME = 'changenotifier'
                    env.NAMESPACE = 'tag-dev'
                    env.K8S_CONTEXT = 'tag-dev'
                    env.INGRESS_DOMAIN = 'rke-odc-test.corp.intranet'
                    
                    env.IMAGE_TAG = "latest-${env.BUILD_TIMESTAMP}"
                    
                    echo "Building ${env.PROJECT_NAME} with tag: ${env.IMAGE_TAG}"
                }
            }
        }
        
        stage('Build Docker Image') {
            steps {
                script {
                    echo "Building Docker image for Flask application..."
                    sh """
                        docker build -t ${env.DOCKER_REGISTRY}/${env.DOCKER_REPO}:${env.IMAGE_TAG} \
                                     -t ${env.DOCKER_REGISTRY}/${env.DOCKER_REPO}:latest \
                                     -f Dockerfile .
                    """
                    echo "Docker image build completed"
                }
            }
        }
        
        stage('Push Docker Image') {
            steps {
                script {
                    echo "Pushing Docker image to registry..."
                    sh """
                        echo '${BUILD_DOCKER_CREDENTIALS_PSW}' | docker login ${env.DOCKER_REGISTRY} -u ${BUILD_DOCKER_CREDENTIALS_USR} --password-stdin
                        docker push ${env.DOCKER_REGISTRY}/${env.DOCKER_REPO}:${env.IMAGE_TAG}
                        docker push ${env.DOCKER_REGISTRY}/${env.DOCKER_REPO}:latest
                        docker logout ${env.DOCKER_REGISTRY}
                    """
                    echo "Docker image pushed successfully"
                }
            }
        }
        
        stage('Deploy to Rancher') {
            agent {
                docker {
                    image 'nexusprod.corp.intranet:4567/jsl-docker-standard-images/helm_agent:latest'
                    label 'Docker-enabled'
                    reuseNode true
                }
            }
            steps {
                script {
                    echo "Deploying to Rancher using Helm..."
                    
                    def helmReleaseName = "${env.PROJECT_NAME}"
                    def helmChartPath = "./cicd/helm/changenotifier"
                    def namespace = "${env.NAMESPACE}"
                    
                    withCredentials([
                        file(credentialsId: "tag.ranch.kubeconfig", variable: 'KUBECONFIG')
                    ]) {
                        sh 'mkdir -p ~/.kube && cat $KUBECONFIG > ~/.kube/config'
                        
                        // Proactive pod cleanup (delete previous pods to free quota before Helm creates new ones)
                        sh """
                            echo 'Deleting existing pods for previous revision (RBAC-safe best effort)...'
                            kubectl get pods -n ${namespace} -l app.kubernetes.io/name=changenotifier -o name --context=${env.K8S_CONTEXT} 2>/dev/null | xargs -r kubectl delete -n ${namespace} --context=${env.K8S_CONTEXT} 2>/dev/null || echo 'Pod deletion skipped (RBAC or none found)'
                        """
                        
                        // Check for and cleanup any pending Helm releases
                        sh """
                            echo 'Checking Helm release status...'
                            helm list --kube-context=${env.K8S_CONTEXT} --namespace=${namespace} -a | grep ${helmReleaseName} || true
                            
                            # If a release is stuck in pending state, uninstall it
                            if helm status ${helmReleaseName} --kube-context=${env.K8S_CONTEXT} --namespace=${namespace} 2>/dev/null | grep -q 'STATUS: pending'; then
                                echo 'Found pending release, cleaning up...'
                                helm uninstall ${helmReleaseName} --kube-context=${env.K8S_CONTEXT} --namespace=${namespace} || true
                                sleep 5
                            fi
                        """
                        
                        // Update Helm dependencies if any
                        sh "helm dependency update ${helmChartPath} || true"
                        
                        // Deploy using Helm
                        sh """
                            helm upgrade --install ${helmReleaseName} ${helmChartPath} \
                                --kube-context=${env.K8S_CONTEXT} \
                                --namespace=${namespace} \
                                --values ${helmChartPath}/values.yaml \
                                --set image.version=${env.IMAGE_TAG} \
                                --set timestamp=${env.BUILD_TIMESTAMP} \
                                --set domain=${env.INGRESS_DOMAIN} \
                                --wait \
                                --timeout 5m
                        """
                    }
                    
                    echo "Deployment to Rancher completed successfully"
                }
            }
        }
    }
    
    post {
        success {
            script {
                echo "Pipeline completed successfully!"
            }
        }
        failure {
            script {
                echo "Pipeline failed!"
            }
        }
        always {
            script {
                // Cleanup
                sh """
                    docker rmi ${env.DOCKER_REGISTRY}/${env.DOCKER_REPO}:${env.IMAGE_TAG} || true
                    docker rmi ${env.DOCKER_REGISTRY}/${env.DOCKER_REPO}:latest || true
                """
                cleanWs()
            }
        }
    }
}
