pipeline {
    agent any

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
                    docker run --rm                       -v "$WORKSPACE:/app"                       -w /app                       python:3.12-slim                       sh -c "pip install --quiet -r tests/unit/requirements.txt && pytest -v"
                '''
            }
        }

        stage('Build Docker Images') {
            steps {
                sh 'docker compose build'
            }
        }
    }

    post {
        success {
            echo 'CI pipeline completed successfully.'
        }
        failure {
            echo 'CI pipeline failed. Check the stage logs above.'
        }
    }
}
