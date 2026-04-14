import os
from dataclasses import dataclass

import importlib
import agents.analysis_agent
import agents.script_gen_agent
import agents.test_gen_agent

importlib.reload(agents.analysis_agent)
importlib.reload(agents.script_gen_agent)
importlib.reload(agents.test_gen_agent)

from agents.analysis_agent import AnalysisAgent
from agents.script_gen_agent import ScriptGenerationAgent
from agents.test_gen_agent import TestGenerationAgent


@dataclass
class PipelineResult:
    analysis: str
    test_cases: str
    script_content: str
    script_path: str


class AutomationPipeline:
    def __init__(self, output_dir: str = "output"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.analyst = AnalysisAgent()
        self.qa_engineer = TestGenerationAgent()
        self.automation_engineer = ScriptGenerationAgent()

    def generate_test_cases_only(self, source: str, previous_scenarios=None) -> tuple[str, str]:
        analysis = self.analyst.analyze_source(source)
        test_cases = self.qa_engineer.generate_test_cases(analysis, previous_scenarios=previous_scenarios)
        return analysis, test_cases

    def regenerate_rejected(self, analysis_json: str, rejected_cases: str, rejection_reasons: dict | None = None) -> str:
        """Takes full analysis and rejected cases, returning newly regenerated alternative test cases."""
        new_test_cases = self.qa_engineer.regenerate_rejected_cases(analysis_json, rejected_cases, rejection_reasons=rejection_reasons)
        return new_test_cases

    def generate_script_only(
        self,
        test_cases: str,
        base_url: str,
        framework: str = "Pytest",
        script_name: str = "test_generated.py",
    ) -> tuple[str, str]:
        script_content = self.automation_engineer.generate_script(
            test_cases, framework=framework, base_url=base_url
        )
        script_path = os.path.join(self.output_dir, script_name)
        with open(script_path, "w", encoding="utf-8") as file:
            file.write(script_content)
        return script_content, script_path

    def run(
        self,
        source: str,
        base_url: str,
        framework: str = "Pytest",
        script_name: str = "test_generated.py",
        previous_scenarios=None,
    ) -> PipelineResult:
        analysis = self.analyst.analyze_source(source)
        test_cases = self.qa_engineer.generate_test_cases(analysis, previous_scenarios=previous_scenarios)
        script_content = self.automation_engineer.generate_script(
            test_cases, framework=framework, base_url=base_url
        )

        script_path = os.path.join(self.output_dir, script_name)
        with open(script_path, "w", encoding="utf-8") as file:
            file.write(script_content)

        return PipelineResult(
            analysis=analysis,
            test_cases=test_cases,
            script_content=script_content,
            script_path=script_path,
        )
