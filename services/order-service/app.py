import os
import time
from decimal import Decimal
from flask import Flask, Response, g, jsonify, request
from prometheus_client import Counter, Histogram, CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST
import psycopg2
import requests
from psycopg2.extras import RealDictCursor

app = Flask(__name__)

SERVICE_NAME = "order-service"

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

USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:5001")
PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5002")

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

def valid_order_ids(user_id, product_id, quantity):
    try:
        return int(user_id) > 0 and int(product_id) > 0 and int(quantity) > 0
    except (ValueError, TypeError):
        return False

@app.get("/health")
def health():
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return jsonify(status="healthy", service="order-service"), 200
    except Exception:
        return jsonify(status="unhealthy", service="order-service"), 503

@app.post("/orders")
def create_order():
    data = request.get_json(silent=True) or {}
    user_id, product_id, quantity = data.get("user_id"), data.get("product_id"), data.get("quantity", 1)
    if not valid_order_ids(user_id, product_id, quantity):
        return jsonify(error="Positive user_id, product_id and quantity are required"), 400

    try:
        user_response = requests.get(f"{USER_SERVICE_URL}/users/{int(user_id)}", timeout=4)
        if user_response.status_code == 404:
            return jsonify(error="User not found"), 404
        user_response.raise_for_status()
        product_response = requests.get(f"{PRODUCT_SERVICE_URL}/products/{int(product_id)}", timeout=4)
        if product_response.status_code == 404:
            return jsonify(error="Product not found"), 404
        product_response.raise_for_status()
        product = product_response.json()
        if int(product["stock"]) < int(quantity):
            return jsonify(error="Insufficient product stock"), 409

        unit_price = Decimal(str(product["price"]))
        total_price = unit_price * int(quantity)
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO orders (user_id, product_id, quantity, unit_price, total_price)
                       VALUES (%s, %s, %s, %s, %s)
                       RETURNING id, user_id, product_id, quantity, unit_price, total_price, created_at""",
                    (int(user_id), int(product_id), int(quantity), unit_price, total_price),
                )
                order = dict(cur.fetchone())
        order["unit_price"] = float(order["unit_price"])
        order["total_price"] = float(order["total_price"])
        return jsonify(order), 201
    except requests.RequestException:
        return jsonify(error="A dependent service is unavailable"), 503
    except Exception:
        app.logger.exception("Could not create order")
        return jsonify(error="Internal server error"), 500

@app.get("/orders/<int:order_id>")
def get_order(order_id):
    try:
        with connect_with_retry() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, user_id, product_id, quantity, unit_price, total_price, created_at FROM orders WHERE id = %s", (order_id,))
                order = cur.fetchone()
        if not order:
            return jsonify(error="Order not found"), 404
        order = dict(order)
        order["unit_price"] = float(order["unit_price"])
        order["total_price"] = float(order["total_price"])
        return jsonify(order), 200
    except Exception:
        app.logger.exception("Could not retrieve order")
        return jsonify(error="Internal server error"), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003)
