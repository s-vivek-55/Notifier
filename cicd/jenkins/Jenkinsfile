pipeline {

    environment {
        /*
        Credentials:
        DOCKER_CREDENTIALS Docker access info, jenkins secret file credential with environment variables to export
        AUTHORIZED_USERS Authorized users for production deployment
        DEPLOY_AUTH_TOKEN Deploy authorization token
        */

        DOCKER_CREDENTIALS = 'nexus-secrets-file'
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
                    env.DOCKER_REPO = 'changenotifier/changenotifier'
                    env.PROJECT_NAME = 'changenotifier'
                    env.NAMESPACE = 'changenotifier'
                    env.INGRESS_DOMAIN = 'your-rancher-domain.com'
                    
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
            steps {
                script {
                    echo "Deploying to Rancher using Helm..."
                    
                    def helmReleaseName = "${env.PROJECT_NAME}"
                    def helmChartPath = "./cicd/helm/changenotifier"
                    def namespace = "${env.NAMESPACE}"
                    
                    sh """
                        # Update Helm dependencies if any
                        helm dependency update ${helmChartPath} || true
                        
                        # Deploy using Helm
                        helm upgrade --install ${helmReleaseName} ${helmChartPath} \
                            --namespace ${namespace} \
                            --create-namespace \
                            --values ${helmChartPath}/values.yaml \
                            --set image.version=${env.IMAGE_TAG} \
                            --set timestamp=\$(date +%s) \
                            --wait \
                            --timeout 5m
                    """
                    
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
                    docker rmi ${env.DOCKER_REGISTRY}/${env.DOCKER_REPO}:${env.APP_ACTIVE_PROFILE}-latest || true
                """
                cleanWs()
            }
        }
    }
}
