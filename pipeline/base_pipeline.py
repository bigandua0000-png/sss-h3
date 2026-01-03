from abc import ABC, abstractmethod
from typing import Dict, List, Any


class BasePipeline(ABC):
    """Base class for multi-stage vulnerability analysis pipeline."""

    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    @abstractmethod
    def stage1_triage(self, code: str) -> Dict[str, Any]:
        """
        Stage 1: Identify potentially vulnerable functions/files.

        Returns:
            {
                'suspicious_locations': [
                    {
                        'file': str,
                        'function': str,
                        'line_range': [int, int],
                        'reason': str
                    }
                ]
            }
        """
        pass

    @abstractmethod
    def stage2_analysis(self, triage_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Stage 2: Deep analysis on flagged locations.

        Returns:
            {
                'confirmed_vulnerabilities': [
                    {
                        'cwe_type': str,
                        'file': str,
                        'line': int,
                        'description': str,
                        'severity': str
                    }
                ]
            }
        """
        pass

    @abstractmethod
    def stage3_verification(self, analysis_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Stage 3: Verify with execution paths.

        Returns:
            {
                'verified_vulnerabilities': [
                    {
                        'cwe_type': str,
                        'file': str,
                        'line': int,
                        'description': str,
                        'severity': str,
                        'execution_path': [
                            {'step': int, 'function': str, 'file': str, 'line': int}
                        ]
                    }
                ]
            }
        """
        pass

    def run_pipeline(self, code: str) -> Dict[str, Any]:
        """Execute complete 3-stage pipeline."""
        stage1_results = self.stage1_triage(code)
        stage2_results = self.stage2_analysis(stage1_results)
        stage3_results = self.stage3_verification(stage2_results)

        return {
            'stage1_results': stage1_results,
            'stage2_results': stage2_results,
            'stage3_results': stage3_results,
            'final_vulnerabilities': stage3_results.get('verified_vulnerabilities', [])
        }
