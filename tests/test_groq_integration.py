import pytest
from unittest.mock import MagicMock, patch
import sys
import os
import json

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from agents.test_gen_agent import TestGenerationAgent
from agents.script_gen_agent import ScriptGenerationAgent

@pytest.fixture
def mock_groq():
    with patch('agents.test_gen_agent.Groq') as mock1, \
         patch('agents.script_gen_agent.Groq') as mock2:
        mock_client = MagicMock()
        mock1.return_value = mock_client
        mock2.return_value = mock_client
        mock_client.chat.completions.create.return_value.choices[0].message.content = "Feature: Test\nScenario: Test Scenario"
        yield mock_client

@pytest.fixture
def mock_genai():
    with patch('agents.script_gen_agent.genai') as mock:
        mock_model = MagicMock()
        mock.GenerativeModel.return_value = mock_model
        mock_model.generate_content.return_value.text = "def test_scenario(): pass"
        yield mock

def test_test_gen_agent_groq(mock_groq):
    with patch.dict(os.environ, {"GROQ_API_KEY": "fake_key"}):
        with patch('builtins.open', create=True) as mock_open:
            mock_open.return_value.__enter__.return_value.read.return_value = '{"groq_config": {"model": "llama-3.1-8b-instant"}}'
            
            agent = TestGenerationAgent()
            result = agent.generate_test_cases('{"req": "test"}')
            
            assert "Feature: Test" in result
            mock_groq.chat.completions.create.assert_called_once()
            args = mock_groq.chat.completions.create.call_args[1]
            assert args['model'] == 'llama-3.1-8b-instant'
            assert 'QA-GherkinBot' in args['messages'][0]['content']

def test_script_gen_agent_gherkin(mock_groq):
    with patch.dict(os.environ, {"GROQ_API_KEY": "fake_key"}):
        with patch('builtins.open', create=True) as mock_open:
            mock_open.return_value.__enter__.return_value.read.return_value = '{"groq_config": {"model": "llama-3.1-8b-instant"}}'
            
            agent = ScriptGenerationAgent()
            result = agent.generate_script("Feature: Test\nScenario: Test Scenario")
            
            assert "Feature: Test" in result # Mock returns the same content structure
            mock_groq.chat.completions.create.assert_called() # Called once in this test, but fixture is shared? No, fixture is per test.
            # Actually, since we run tests sequentially, it should be fine.
            # But wait, assert_called_once might fail if the mock is reused? 
            # Pytest fixtures are function-scoped by default, so it's a new mock each time.
            args = mock_groq.chat.completions.create.call_args[1]
            assert "Gherkin Scenarios" in args['messages'][0]['content']
