import ollama
import json
import os
from groq import Groq
from langchain_community.document_loaders import (
    TextLoader,
    PyPDFLoader,
    Docx2txtLoader
)
from PIL import Image

class AnalysisAgent:
    def __init__(self):
        """Initialize the Analysis Agent with Ollama (Images) and Groq (Text)."""
        self.config = self._load_config()
        
        # Image Model
        self.vision_model = self.config['llm_config']['vision_model']

        # Text Model
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        if self.groq_api_key:
            self.groq_client = Groq(api_key=self.groq_api_key)
            self.text_model = self.config.get('groq_config', {}).get('model', 'llama-3.1-8b-instant')
        
        else:
            print("WARNING: GROQ_API_KEY not found. Falling back to local model for text.")
            self.groq_client = None
            self.text_model = self.config['llm_config']['text_model']

    def _load_config(self):
        with open('config.json', 'r') as f:
            return json.load(f)

    def analyze_input(self, input_path):
        """Analyzes an image or document to extract requirements."""
        ext = os.path.splitext(input_path)[1].lower()
        
        if ext in ['.png', '.jpg', '.jpeg', '.webp']:
            return self._analyze_image(input_path)
        elif ext in ['.pdf', '.docx', '.txt']:
            return self._analyze_text(self._load_document(input_path), os.path.basename(input_path))
        else:
            raise ValueError(f"Unsupported file format: {ext}")

    def analyze_source(self, source: str):
        """Compatibility wrapper for pipeline usage."""
        return self.analyze_input(source)

    def _load_document(self, file_path):
        """Load document using LangChain loaders."""
        ext = file_path.lower().split(".")[-1]

        if ext == "txt":
            loader = TextLoader(file_path, encoding="utf-8")
        elif ext == "pdf":
            loader = PyPDFLoader(file_path)
        elif ext == "docx":
            loader = Docx2txtLoader(file_path)
        else:
            raise ValueError("Unsupported file type! Use .txt, .pdf or .docx")

        docs = loader.load()
        return "\n".join([d.page_content for d in docs])

    def _compress_image(self, input_path):
        """Resize image to 1024px for better accuracy while keeping speed reasonable."""
        img = Image.open(input_path)
        img = img.convert("RGB")
        
        img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        
        temp_path = "compressed_temp.jpg"
        img.save(temp_path, format="JPEG", quality=90)
        return temp_path

    def _analyze_image(self, image_path):
        print(f"Analyzing image with {self.vision_model} (Local Ollama)...")

        compressed_img = self._compress_image(image_path)

        prompt = """
        You are a Lead UI/UX QA Architect. Perform a GRANULAR analysis of this screenshot for automation.

        1. ELEMENT HIERARCHY:
           - Identify exact labels, placeholders, and default values.
           - For buttons/links, describe their visual state (Enabled/Disabled).
           - Map input fields to their inferred data types (Alphanumeric, Numeric, Date).

        2. FUNCTIONAL FLOWS:
           - Describe the "Happy Path" visible on this screen.
           - Identify every navigation element and its likely target.

        3. TECHNICAL CONSTRAINTS:
           - Identify visible validation markers (*, red text).
           - List potential edge cases based on UI limits (e.g., "long text in header", "multiple selections").

        OUTPUT JSON (STRICTLY VALID):
        {
            "ui_context": "Deep functional description",
            "interactive_elements": [
                {
                    "type": "button|input|radio|select",
                    "label": "exact text",
                    "placeholder": "placeholder",
                    "rules": "required|optional|max_length",
                    "automation_hint": "id_based_on_label"
                }
            ],
            "complex_logic": ["Multi-step rule inferred from current UI state"],
            "failure_points": ["What can go wrong specifically on this screen"]
        }
        """

        response = ollama.chat(
            model=self.vision_model,
            messages=[{
                'role': 'user',
                'content': prompt,
                'images': [compressed_img]
            }],
            options={
                "num_predict": 1000,
                "temperature": 0.0,
                "top_p": 0.1         
            }
        )
        
        return response['message']['content']

    def _analyze_text(self, content, doc_type):
        print(f"Analyzing {doc_type} with {self.text_model}...")

        prompt = f"""
        You are a Senior Requirements Engineer and Lead QA Analyst. 
        Perform a DEEP-DIVE extraction of functional logic from this {doc_type}.

        CRITICAL: Ignore metadata or project summaries. Focus 100% on TESTABLE functional requirements.

        RULES:
        1. NO GENERIC FEATURES: Identify specific business logic and data rules.
        2. DATA CONSTRAINTS: Extract character limits, valid formats (regex), and boundary values.
        3. WORKFLOWS: Map specific "If-Then" logic described in the document.
        4. ERROR CODES: Identify exact error messages or status code expectations if mentioned.

        ANALYSIS SCOPE:
        {content[:15000]}

        OUTPUT JSON (STRICTLY VALID):
        {{
            "features": [
                {{
                    "module": "Feature Module Name",
                    "technical_rules": [
                        {{"id": "TR-1", "rule": "Detailed logic rule", "data_type": "string|int|...", "limit": "max 50"}}
                    ],
                    "workflow_sequences": [
                        {{"step": "Action", "expected": "Specific UI or DB change"}}
                    ],
                    "failure_scenarios": [
                        {{"input": "Invalid data", "expected_error": "Specific error message from BRD or logical inference"}}
                    ]
                }}
            ],
            "nfr_metrics": [
                {{"type": "Performance|Security", "threshold": "e.g. < 2 seconds", "action": "Exact verification step"}}
            ]
        }}
        """

        if self.groq_client:
            response = self.groq_client.chat.completions.create(
                model=self.text_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1
            )
            return response.choices[0].message.content
        
        else:
            response = ollama.chat(
                model=self.text_model,
                messages=[{'role': 'user', 'content': prompt}],
                options={"num_predict": 1500}
            )
            return response['message']['content']
