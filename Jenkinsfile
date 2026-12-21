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
                      sh -c "pip install --quiet -r tests/unit/requirements.txt && pytest -v tests/unit"
                '''
            }
        }

        stage('Build Docker Images') {
            steps {
                sh 'docker compose build'
            }
        }

        stage('Selenium Functional Tests') {
            steps {
                sh '''
                    set -eu
                    docker compose --profile testing up -d db user-service product-service order-service frontend selenium
                    trap 'docker compose stop selenium >/dev/null 2>&1 || true' EXIT

                    echo "Waiting for Selenium Chrome..."
                    ready=0
                    for attempt in $(seq 1 60); do
                        if curl -fsS http://localhost:4444/status | grep -Eq '"ready"[[:space:]]*:[[:space:]]*true'; then
                            ready=1
                            break
                        fi
                        sleep 2
                    done
                    if [ "$ready" -ne 1 ]; then
                        docker compose logs selenium
                        echo "Selenium did not become ready in time."
                        exit 1
                    fi

                    echo "Waiting for frontend..."
                    for attempt in $(seq 1 30); do
                        if curl -fsS http://localhost:8088/ >/dev/null; then
                            break
                        fi
                        sleep 2
                    done
                    curl -fsS http://localhost:8088/ >/dev/null

                    docker run --rm \
                      --network "${COMPOSE_PROJECT_NAME}_default" \
                      -v "$WORKSPACE:/app" \
                      -w /app \
                      -e BASE_URL=http://frontend \
                      -e SELENIUM_REMOTE_URL=http://selenium:4444/wd/hub \
                      python:3.12-slim \
                      sh -c "pip install --quiet -r tests/functional/requirements.txt && pytest -v tests/functional"
                '''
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
            echo 'CI pipeline completed successfully: unit tests, Selenium functional tests, and Docker image publishing passed.'
        }
        failure {
            echo 'CI pipeline failed. Check the stage logs above.'
        }
        always {
            sh 'docker compose stop selenium >/dev/null 2>&1 || true'
        }
    }
}