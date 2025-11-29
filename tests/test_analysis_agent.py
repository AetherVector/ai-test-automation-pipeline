import pytest
from unittest.mock import MagicMock, patch
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from agents.analysis_agent import AnalysisAgent

@pytest.fixture
def mock_ollama():
    with patch('agents.analysis_agent.ollama') as mock:
        mock.chat.return_value = {'message': {'content': '{"mock": "response"}'}}
        yield mock

@pytest.fixture
def agent():
    with patch('builtins.open', create=True) as mock_open:
        mock_open.return_value.__enter__.return_value.read.return_value = '{"llm_config": {"vision_model": "llava", "text_model": "mistral"}}'
        return AnalysisAgent()

@pytest.fixture
def mock_groq():
    with patch('agents.analysis_agent.Groq') as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        mock_client.chat.completions.create.return_value.choices[0].message.content = '{"mock": "response"}'
        yield mock

def test_analyze_image(agent, mock_ollama):
    with patch('os.path.splitext', return_value=('test', '.png')):
        result = agent.analyze_input('test.png')
        assert result == '{"mock": "response"}'
        mock_ollama.chat.assert_called_once()
        args = mock_ollama.chat.call_args[1]
        assert args['model'] == 'llava'
        assert 'images' in args['messages'][0]

def test_analyze_pdf(agent, mock_groq):
    with patch('os.path.splitext', return_value=('test', '.pdf')):
        with patch('agents.analysis_agent.PdfReader') as mock_pdf:
            mock_page = MagicMock()
            mock_page.extract_text.return_value = "PDF Content"
            mock_pdf.return_value.pages = [mock_page]
            
            # Ensure Groq client is initialized
            agent.groq_client = mock_groq.return_value
            
            result = agent.analyze_input('test.pdf')
            assert result == '{"mock": "response"}'
            # Should use Groq for text
            mock_groq.return_value.chat.completions.create.assert_called_once()

def test_analyze_txt(agent, mock_groq):
    with patch('os.path.splitext', return_value=('test', '.txt')):
        with patch('builtins.open', create=True) as mock_open:
            mock_open.return_value.__enter__.return_value.read.return_value = "TXT Content"
            
            agent.groq_client = mock_groq.return_value
            
            result = agent.analyze_input('test.txt')
            assert result == '{"mock": "response"}'
            mock_groq.return_value.chat.completions.create.assert_called_once()
