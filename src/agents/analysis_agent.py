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
        You are a UI/UX Analysis Agent. Your task is to CAREFULLY and ACCURATELY analyze this screenshot.

        CRITICAL INSTRUCTIONS:
        1. Look at the ACTUAL text visible in the image - do not hallucinate or guess
        2. Identify the REAL application shown.
        3. Read ALL visible text labels, buttons, and input fields EXACTLY as they appear
        4. If you see a logo or brand name, identify it correctly
        5. Do NOT make assumptions - only report what you actually see

        Extract and return ONLY this information in JSON format:
        - elements: List ALL interactive elements you can see with their EXACT labels
        - functionality: Brief description of what this screen does

        JSON Format (return ONLY valid JSON, no extra text):
        {
            "elements": [
                {"type": "input/button/link", "label": "exact text visible", "id_suggestion": "suggested_id"}
            ],
            "functionality": "what this screen allows users to do"
        }
        
        Remember: Be accurate. Look carefully at the image. Report only what you actually see.
        """

        response = ollama.chat(
            model=self.vision_model,
            messages=[{
                'role': 'user',
                'content': prompt,
                'images': [compressed_img]
            }],
            options={
                "num_predict": 300,
                "temperature": 0.0,
                "top_p": 0.2         
            }
        )
        
        return response['message']['content']

    def _analyze_text(self, content, doc_type):
        print(f"Analyzing {doc_type} with {self.text_model}...")

        prompt = f"""
        You are an expert QA Automation Architect.
        Analyze this {doc_type} and extract:

        - Key features
        - Functional requirements
        - User flows
        - Test cases (with steps)

        Document:
        {content[:15000]}

        JSON Format:
        {{
            "feature_name": "",
            "requirements": ["", ""],
            "test_scenarios": [
                {{"name": "", "steps": ["", ""]}}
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
                options={"num_predict": 300}
            )
            return response['message']['content']