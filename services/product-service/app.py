import os
import time
from decimal import Decimal
from flask import Flask, jsonify, request
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)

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
