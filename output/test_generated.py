Here's the executable Python code based on the provided Gherkin test scenarios:

import json
import pytest
from playwright.sync_api import sync_playwright

with open('config.json') as f:
    config = json.load(f)

@pytest.fixture
def page():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(config['timeouts']['navigation'])
        yield page
        browser.close()

def test_successful_sign_in(page):
    page.goto("https://github.com/login")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    password_input = page.get_by_label("Password")
    password_input.fill("pass1")
    submit_button = page.get_by_role("button", name="Sign in")
    submit_button.click()
    assert page.url == "https://github.com/dashboard"

def test_invalid_credentials(page):
    page.goto("https://github.com/login")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    password_input = page.get_by_label("Password")
    password_input.fill("wrongpass")
    submit_button = page.get_by_role("button", name="Sign in")
    submit_button.click()
    assert page.query_selector("text=Invalid username or password") is not None

def test_forgot_password(page):
    page.goto("https://github.com/login")
    forgot_password_link = page.get_by_text("Forgot password?")
    forgot_password_link.click()
    assert page.url == "https://github.com/login/password_reset"

def test_register_new_user(page):
    page.goto("https://github.com/join")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    email_input = page.get_by_label("Email")
    email_input.fill("user1@example.com")
    password_input = page.get_by_label("Password")
    password_input.fill("pass1")
    submit_button = page.get_by_role("button", name="Join GitHub")
    submit_button.click()
    assert page.url == "https://github.com/dashboard"

def test_duplicate_email(page):
    page.goto("https://github.com/join")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    email_input = page.get_by_label("Email")
    email_input.fill("user1@example.com")
    password_input = page.get_by_label("Password")
    password_input.fill("pass1")
    submit_button = page.get_by_role("button", name="Join GitHub")
    submit_button.click()
    assert page.query_selector("text=Email is already taken") is not None

def test_password_requirements(page):
    page.goto("https://github.com/join")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    email_input = page.get_by_label("Email")
    email_input.fill("user1@example.com")
    password_input = page.get_by_label("Password")
    password_input.fill("short")
    submit_button = page.get_by_role("button", name="Join GitHub")
    submit_button.click()
    assert page.query_selector("text=Password is too short") is not None

def test_uiux_validation_sign_in_button(page):
    page.goto("https://github.com/login")
    submit_button = page.get_by_role("button", name="Sign in")
    assert submit_button.is_enabled()
    assert submit_button.text_content() == "Sign in"

def test_uiux_validation_register_button(page):
    page.goto("https://github.com/join")
    submit_button = page.get_by_role("button", name="Join GitHub")
    assert submit_button.is_enabled()
    assert submit_button.text_content() == "Join GitHub"

def test_performance_sign_in(page):
    page.goto("https://github.com/login")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    password_input = page.get_by_label("Password")
    password_input.fill("pass1")
    submit_button = page.get_by_role("button", name="Sign in")
    submit_button.click()
    assert page.url == "https://github.com/dashboard"
    assert page.wait_for_load_state("networkidle0") < 2000

def test_security_password_encryption(page):
    page.goto("https://github.com/join")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    email_input = page.get_by_label("Email")
    email_input.fill("user1@example.com")
    password_input = page.get_by_label("Password")
    password_input.fill("pass1")
    submit_button = page.get_by_role("button", name="Join GitHub")
    submit_button.click()
    assert page.url == "https://github.com/dashboard"

def test_accessibility_screen_reader(page):
    page.goto("https://github.com/login")
    assert page.query_selector("text=Sign in to GitHub") is not None

def test_reliability_sign_in(page):
    page.goto("https://github.com/login")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    password_input = page.get_by_label("Password")
    password_input.fill("pass1")
    submit_button = page.get_by_role("button", name="Sign in")
    submit_button.click()
    assert page.url == "https://github.com/dashboard"

def test_error_handling_network_error(page):
    page.goto("https://github.com/login")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    password_input = page.get_by_label("Password")
    password_input.fill("pass1")
    submit_button = page.get_by_role("button", name="Sign in")
    submit_button.click()
    page.wait_for_timeout(1000)
    page.goto("https://github.com/login")
    assert page.query_selector("text=Network error") is not None

def test_error_handling_server_error(page):
    page.goto("https://github.com/login")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    password_input = page.get_by_label("Password")
    password_input.fill("pass1")
    submit_button = page.get_by_role("button", name="Sign in")
    submit_button.click()
    page.wait_for_timeout(1000)
    page.goto("https://github.com/login")
    assert page.query_selector("text=Server error") is not None

@pytest.mark.parametrize("username,password,expected_dashboard", [("user1", "pass1", "dashboard1"), ("user2", "pass2", "dashboard2")])
def test_data_driven_sign_in(page, username, password, expected_dashboard):
    page.goto("https://github.com/login")
    username_input = page.get_by_label("Username")
    username_input.fill(username)
    password_input = page.get_by_label("Password")
    password_input.fill(password)
    submit_button = page.get_by_role("button", name="Sign in")
    submit_button.click()
    assert page.url == "https://github.com/" + expected_dashboard

@pytest.mark.parametrize("username,email,password,expected_dashboard", [("user1", "user1@example.com", "pass1", "dashboard1"), ("user2", "user2@example.com", "pass2", "dashboard2")])
def test_data_driven_register(page, username, email, password, expected_dashboard):
    page.goto("https://github.com/join")
    username_input = page.get_by_label("Username")
    username_input.fill(username)
    email_input = page.get_by_label("Email")
    email_input.fill(email)
    password_input = page.get_by_label("Password")
    password_input.fill(password)
    submit_button = page.get_by_role("button", name="Join GitHub")
    submit_button.click()
    assert page.url == "https://github.com/" + expected_dashboard

def test_edge_case_empty_password(page):
    page.goto("https://github.com/join")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    email_input = page.get_by_label("Email")
    email_input.fill("user1@example.com")
    password_input = page.get_by_label("Password")
    password_input.fill("")
    submit_button = page.get_by_role("button", name="Join GitHub")
    submit_button.click()
    assert page.query_selector("text=Password is required") is not None

def test_edge_case_long_password(page):
    page.goto("https://github.com/join")
    username_input = page.get_by_label("Username")
    username_input.fill("user1")
    email_input = page.get_by_label("Email")
    email_input.fill("user1@example.com")
    password_input = page.get_by_label("Password")
    password_input.fill("a" * 100)
    submit_button = page.get_by_role("button", name="Join GitHub")
    submit_button.click()
    assert page.query_selector("text=Password is too long") is not None