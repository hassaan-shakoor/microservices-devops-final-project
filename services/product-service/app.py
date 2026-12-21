import os
import time
from decimal import Decimal
from flask import Flask, Response, g, jsonify, request
from prometheus_client import Counter, Histogram, CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)

SERVICE_NAME = "product-service"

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

def valid_product(name, price, stock):
    try:
        return bool(name.strip()) and Decimal(str(price)) >= 0 and int(stock) >= 0
    except (ValueError, TypeError, ArithmeticError):
        return False

@app.get("/health")
def health():
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return jsonify(status="healthy", service="product-service"), 200
    except Exception:
        return jsonify(status="unhealthy", service="product-service"), 503

@app.post("/products")
def create_product():
    data = request.get_json(silent=True) or {}
    name, price, stock = data.get("name", ""), data.get("price"), data.get("stock", 0)
    if not valid_product(str(name), price, stock):
        return jsonify(error="Valid name, non-negative price and stock are required"), 400
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO products (name, price, stock) VALUES (%s, %s, %s) RETURNING id, name, price, stock",
                    (str(name).strip(), price, int(stock)),
                )
                product = cur.fetchone()
        product["price"] = float(product["price"])
        return jsonify(dict(product)), 201
    except Exception:
        app.logger.exception("Could not create product")
        return jsonify(error="Internal server error"), 500

@app.get("/products")
def list_products():
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name, price, stock FROM products ORDER BY id")
                products = cur.fetchall()
        return jsonify([{**dict(p), "price": float(p["price"])} for p in products]), 200
    except Exception:
        app.logger.exception("Could not list products")
        return jsonify(error="Internal server error"), 500

@app.get("/products/<int:product_id>")
def get_product(product_id):
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name, price, stock FROM products WHERE id = %s", (product_id,))
                product = cur.fetchone()
        if not product:
            return jsonify(error="Product not found"), 404
        product["price"] = float(product["price"])
        return jsonify(dict(product)), 200
    except Exception:
        app.logger.exception("Could not retrieve product")
        return jsonify(error="Internal server error"), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)
