# Automated Microservices Deployment and Monitoring Platform

A DevOps final project demonstrating CI/CD, containerization, Kubernetes deployment, persistent storage, automated testing, autoscaling, and observability.

## Architecture

The application consists of three interdependent Flask services backed by PostgreSQL:

- **User Service** — manages users.
- **Product Service** — manages the product catalogue and inventory.
- **Order Service** — creates orders by validating users and products through the other services.

## Technology Stack

- Python / Flask
- PostgreSQL
- Docker and Docker Compose
- Jenkins Pipeline
- Kubernetes (Minikube)
- Pytest and Selenium
- Prometheus and Grafana
- Locust for load testing

## Planned CI/CD stages

1. Fetch source from GitHub
2. Install dependencies and build
3. Run unit tests
4. Build Docker images
5. Run functional tests
6. Push images to Docker Hub
7. Deploy and verify Kubernetes workloads
8. Monitor application and cluster metrics

## Repository Layout

```text
.
├── services/
│   ├── user-service/
│   ├── product-service/
│   └── order-service/
├── tests/
│   ├── unit/
│   └── functional/
├── database/
├── docker/
├── kubernetes/
├── monitoring/
├── load-test/
├── Jenkinsfile
├── docker-compose.yml
└── README.md
```

## Development Status

Initial repository scaffold. Implementation and deployment instructions will be added as each stage is built and verified.

## Security Notes

Do not commit passwords, API keys, Docker Hub credentials, SSH private keys, or other secrets. Configure credentials in Jenkins and Kubernetes Secrets instead.
