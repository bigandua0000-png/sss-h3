from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from utils import parse_json_fallback
import os
import glob
import json
import re


class BaseStrategy(ABC):
    """Base class for context preparation strategies."""

    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.name = self.__class__.__name__
        self.last_prompt = None
        self.last_system_prompt = None
        self.last_llm_response = None
        self.last_llm_usage = None

    @abstractmethod
    def prepare_context(self, target_dir: str) -> Dict[str, Any]:
        """
        Prepare code context from target directory.

        Returns:
            {
                'context': str,  # Prepared code
                'metadata': dict  # Optional metadata
            }
        """
        pass

    @abstractmethod
    def detect_vulnerabilities(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Analyze context and detect vulnerabilities.

        Returns:
            [
                {
                    'cwe_type': 'CWE-XXX',
                    'description': str,
                    'location': {'file': str, 'line': int},
                    'severity': 'HIGH/MEDIUM/LOW'
                }
            ]
        """
        pass

    def analyze(self, target_dir: str) -> Dict[str, Any]:
        """Run complete analysis: prepare context + detect vulnerabilities."""
        context = self.prepare_context(target_dir)
        vulnerabilities = self.detect_vulnerabilities(context)
        return {
            'vulnerabilities': vulnerabilities,
            'context': context,
            'strategy': self.name,
            'llm': {
                'system_prompt': self.last_system_prompt,
                'prompt': self.last_prompt,
                'response': self.last_llm_response,
                'usage': self.last_llm_usage,
            },
        }

    def parse_vulnerabilities_from_llm(self, text: str) -> List[Dict[str, Any]]:
        if not text:
            return []

        parsed = parse_json_fallback(text)
        if not parsed:
            return []

        if isinstance(parsed, dict) and isinstance(parsed.get('vulnerabilities'), list):
            return [v for v in parsed['vulnerabilities'] if isinstance(v, dict)]

        if isinstance(parsed, list):
            return [v for v in parsed if isinstance(v, dict)]

        return []

    # Helper methods

    def get_c_cpp_files(self, target_dir: str) -> List[str]:
        """Get all C/C++ source files in directory."""
        extensions = ['*.c', '*.cpp', '*.cc', '*.cxx', '*.h', '*.hpp']
        files = []
        for ext in extensions:
            pattern = os.path.join(target_dir, '**', ext)
            files.extend(glob.glob(pattern, recursive=True))
        return files

    def read_file(self, filepath: str) -> str:
        """Read file content."""
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        except:
            return ""
