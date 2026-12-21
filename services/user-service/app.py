import os
import time
from flask import Flask, Response, g, jsonify, request
from prometheus_client import Counter, Histogram, CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)

SERVICE_NAME = "user-service"

METRICS_REGISTRY = CollectorRegistry()

REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["service", "method", "endpoint", "status"],
    registry=METRICS_REGISTRY
)

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request processing duration",
    ["service", "method", "endpoint"],
    registry=METRICS_REGISTRY
)

@app.before_request
def start_request_timer():
    if request.path != "/metrics":
        g.request_started_at = time.perf_counter()

@app.after_request
def record_request_metrics(response):
    if request.path != "/metrics":
        endpoint = request.endpoint or "unknown"
        REQUEST_COUNT.labels(
            SERVICE_NAME, request.method, endpoint, str(response.status_code)
        ).inc()
        REQUEST_DURATION.labels(
            SERVICE_NAME, request.method, endpoint
        ).observe(time.perf_counter() - g.request_started_at)
    return response

@app.get("/metrics")
def metrics():
    return Response(generate_latest(METRICS_REGISTRY), content_type=CONTENT_TYPE_LATEST)


def get_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "db"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "microservices_db"),
        user=os.getenv("POSTGRES_USER", "app_user"),
        password=os.getenv("POSTGRES_PASSWORD", "change_me_for_local_development"),
        cursor_factory=RealDictCursor,
        connect_timeout=3,
    )

def connect_with_retry(attempts=15):
    for attempt in range(attempts):
        try:
            return get_connection()
        except psycopg2.OperationalError:
            if attempt == attempts - 1:
                raise
            time.sleep(2)

@app.get("/health")
def health():
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return jsonify(status="healthy", service="user-service"), 200
    except Exception:
        return jsonify(status="unhealthy", service="user-service"), 503

@app.post("/users")
def create_user():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    if not name or not email or "@" not in email:
        return jsonify(error="A valid name and email are required"), 400
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO users (name, email) VALUES (%s, %s) RETURNING id, name, email, created_at",
                    (name, email),
                )
                user = cur.fetchone()
        return jsonify(dict(user)), 201
    except psycopg2.errors.UniqueViolation:
        return jsonify(error="Email already exists"), 409
    except Exception:
        app.logger.exception("Could not create user")
        return jsonify(error="Internal server error"), 500

@app.get("/users/<int:user_id>")
def get_user(user_id):
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name, email, created_at FROM users WHERE id = %s", (user_id,))
                user = cur.fetchone()
        if not user:
            return jsonify(error="User not found"), 404
        return jsonify(dict(user)), 200
    except Exception:
        app.logger.exception("Could not retrieve user")
        return jsonify(error="Internal server error"), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)
