import pytest
from playwright.sync_api import sync_playwright, expect
from playwright.async_api import Locator

def test_sc002():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://shopping.com/login")
        page.fill("input[name='email']", "john.doe@company.com")
        page.fill("input[name='password']", "P@ssw0rd123")
        page.click("text=Login")
        expect(page.locator("text=Welcome, John Doe!")).to_be_visible()

def test_sc005():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://shopping.com/login")
        page.click("text=Forgot password?")
        expect(page.locator("text=Enter your email to reset password")).to_be_visible()

def test_sc006():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://shopping.com/login")
        page.fill("input[name='email']", "invalid_email")
        page.fill("input[name='password']", "wrong_password")
        page.click("text=Login")
        expect(page.locator("text=Invalid email or password")).to_be_visible()

@pytest.mark.parametrize("email, password, expected_result", [
    ("john.doe@", "P@ssw0rd", "Invalid email or password"),
    ("john.doe@company", "P@ssw0rd", "Valid login"),
    ("john.doe@company", "P@ssw0rd1234", "Invalid password"),
])
def test_sc007(email, password, expected_result):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://shopping.com/login")
        page.fill("input[name='email']", email)
        page.fill("input[name='password']", password)
        page.click("text=Login")
        expect(page.locator("text=" + expected_result)).to_be_visible()

@pytest.mark.parametrize("password, expected_result", [
    ("P@ssw0rd", "Valid login"),
    ("P@ssw0rd123", "Invalid password"),
    ("P@ssw0rd1234567", "Valid login"),
])
def test_sc008(password, expected_result):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://shopping.com/login")
        page.fill("input[name='email']", "john.doe@company.com")
        page.fill("input[name='password']", password)
        page.click("text=Login")
        expect(page.locator("text=" + expected_result)).to_be_visible()

def test_sc009():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://shopping.com/login")
        page.fill("input[name='email']", "")
        page.fill("input[name='password']", "")
        page.click("text=Login")
        expect(page.locator("text=Email and password are required")).to_be_visible()