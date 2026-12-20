import json
import os
import uuid

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.getenv("BASE_URL", "http://localhost:8088")
REMOTE_URL = os.getenv("SELENIUM_REMOTE_URL", "http://localhost:4444/wd/hub")


@pytest.fixture
def browser():
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    driver = webdriver.Remote(command_executor=REMOTE_URL, options=options)
    driver.set_window_size(1440, 1000)
    yield driver
    driver.quit()


def wait_for_result(driver, element_id, expected_text='"id"'):
    WebDriverWait(driver, 20).until(
        lambda d: expected_text in d.find_element(By.ID, element_id).text
    )
    return driver.find_element(By.ID, element_id).text


def test_store_page_and_forms_load(browser):
    browser.get(BASE_URL)
    assert browser.title == "Microservices Store"
    assert browser.find_element(By.ID, "user-form").is_displayed()
    assert browser.find_element(By.ID, "product-form").is_displayed()
    assert browser.find_element(By.ID, "order-form").is_displayed()


def test_create_user_product_and_place_order(browser):
    browser.get(BASE_URL)
    unique = uuid.uuid4().hex[:10]

    browser.find_element(By.ID, "user-name").send_keys("Selenium Test User")
    browser.find_element(By.ID, "user-email").send_keys(f"selenium-{unique}@example.com")
    browser.find_element(By.ID, "create-user").click()
    user_result = wait_for_result(browser, "user-result")
    user_id = json.loads(user_result)["id"]
    assert user_id > 0

    browser.find_element(By.ID, "product-name").send_keys(f"Selenium Product {unique}")
    browser.find_element(By.ID, "product-price").send_keys("125.50")
    browser.find_element(By.ID, "product-stock").send_keys("8")
    browser.find_element(By.ID, "create-product").click()
    product_result = wait_for_result(browser, "product-result")
    product_id = json.loads(product_result)["id"]
    assert product_id > 0

    # The page automatically fills these IDs after successful creation.
    assert browser.find_element(By.ID, "order-user-id").get_attribute("value") == str(user_id)
    assert browser.find_element(By.ID, "order-product-id").get_attribute("value") == str(product_id)

    browser.find_element(By.ID, "order-quantity").clear()
    browser.find_element(By.ID, "order-quantity").send_keys("2")
    browser.find_element(By.ID, "create-order").click()
    order_result = wait_for_result(browser, "order-result")
    order = json.loads(order_result)

    assert order["user_id"] == user_id
    assert order["product_id"] == product_id
    assert order["quantity"] == 2
    assert order["total_price"] == 251.0


def test_user_form_rejects_missing_required_fields(browser):
    browser.get(BASE_URL)
    browser.find_element(By.ID, "create-user").click()
    name_is_valid = browser.execute_script("return document.getElementById('user-name').checkValidity()")
    email_is_valid = browser.execute_script("return document.getElementById('user-email').checkValidity()")
    assert name_is_valid is False
    assert email_is_valid is False
    assert browser.find_element(By.ID, "user-result").text == "User result will appear here."
