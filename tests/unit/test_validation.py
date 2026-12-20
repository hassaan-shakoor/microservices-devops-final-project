import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def load_module(relative_path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_product_validation_accepts_valid_values():
    module = load_module("services/product-service/app.py", "product_app")
    assert module.valid_product("Keyboard", "25.50", 10)

def test_product_validation_rejects_negative_price():
    module = load_module("services/product-service/app.py", "product_app")
    assert not module.valid_product("Keyboard", "-1", 10)

def test_product_validation_rejects_negative_stock():
    module = load_module("services/product-service/app.py", "product_app")
    assert not module.valid_product("Keyboard", "10", -1)

def test_order_validation_accepts_positive_values():
    module = load_module("services/order-service/app.py", "order_app")
    assert module.valid_order_ids(1, 2, 3)

def test_order_validation_rejects_zero_quantity():
    module = load_module("services/order-service/app.py", "order_app")
    assert not module.valid_order_ids(1, 2, 0)
