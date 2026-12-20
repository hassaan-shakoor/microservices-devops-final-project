pipeline {
    agent any

    environment {
        COMPOSE_PROJECT_NAME = 'microservices-devops-final-project'
    }

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Validate Docker Compose') {
            steps {
                sh 'docker compose config >/dev/null'
                echo 'Docker Compose configuration is valid.'
            }
        }

        stage('Unit Tests') {
            steps {
                sh '''
                    docker run --rm \
                      -v "$WORKSPACE:/app" \
                      -w /app \
                      python:3.12-slim \
                      sh -c "pip install --quiet -r tests/unit/requirements.txt && pytest -v"
                '''
            }
        }

        stage('Build Docker Images') {
            steps {
                sh 'docker compose build'
            }
        }

        stage('Publish Docker Images') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'dockerhub-credentials',
                    usernameVariable: 'DOCKERHUB_USERNAME',
                    passwordVariable: 'DOCKERHUB_TOKEN'
                )]) {
                    sh '''
                        set -eu
                        printf '%s' "$DOCKERHUB_TOKEN" | docker login --username "$DOCKERHUB_USERNAME" --password-stdin

                        for service in user-service product-service order-service; do
                            local_image="${COMPOSE_PROJECT_NAME}-${service}:latest"
                            remote_image="${DOCKERHUB_USERNAME}/${service}"

                            docker tag "$local_image" "$remote_image:${BUILD_NUMBER}"
                            docker tag "$local_image" "$remote_image:latest"

                            docker push "$remote_image:${BUILD_NUMBER}"
                            docker push "$remote_image:latest"
                        done

                        docker logout
                    '''
                }
            }
        }
    }

    post {
        success {
            echo 'CI pipeline completed successfully and Docker images were published.'
        }
        failure {
            echo 'CI pipeline failed. Check the stage logs above.'
        }
    }
}
