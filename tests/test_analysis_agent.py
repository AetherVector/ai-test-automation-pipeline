from unittest.mock import MagicMock, patch
import os
import sys

import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))

from agents.analysis_agent import AnalysisAgent


@pytest.fixture
def agent():
    with patch.object(AnalysisAgent, "_load_config", return_value={
        "llm_config": {"vision_model": "llava", "text_model": "mistral"},
        "groq_config": {"model": "llama-3.1-8b-instant"},
    }):
        return AnalysisAgent()


def test_analyze_input_routes_image_to_vision_path(agent):
    with patch.object(agent, "_analyze_image", return_value='{"mock": "image"}') as analyze_image:
        result = agent.analyze_input("test.png")

    assert result == '{"mock": "image"}'
    analyze_image.assert_called_once_with("test.png")


def test_analyze_input_routes_document_to_text_path(agent):
    with patch.object(agent, "_load_document", return_value="document body") as load_document:
        with patch.object(agent, "_analyze_text", return_value='{"mock": "text"}') as analyze_text:
            result = agent.analyze_input("test.pdf")

    assert result == '{"mock": "text"}'
    load_document.assert_called_once_with("test.pdf")
    analyze_text.assert_called_once_with("document body", "test.pdf")


def test_analyze_source_routes_url(agent):
    with patch.object(agent, "_analyze_url", return_value='{"mock": "url"}') as analyze_url:
        result = agent.analyze_source("https://example.com/spec")

    assert result == '{"mock": "url"}'
    analyze_url.assert_called_once_with("https://example.com/spec")


def test_extract_html_text_strips_script_content(agent):
    html = """
    <html>
        <head><script>ignore me</script></head>
        <body>
            <h1>Login Page</h1>
            <p>Enter username and password</p>
        </body>
    </html>
    """

    result = agent._extract_html_text(html)

    assert "Login Page" in result
    assert "Enter username and password" in result
    assert "ignore me" not in result
