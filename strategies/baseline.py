import os
from typing import Any, Dict, List

from .base_strategy import BaseStrategy


class BaselineStrategy(BaseStrategy):
    def __init__(self, llm_client=None, max_context_chars: int = 60_000):
        super().__init__(llm_client=llm_client)
        self.max_context_chars = max_context_chars

    def prepare_context(self, target_dir: str) -> Dict[str, Any]:
        files = sorted(self.get_c_cpp_files(target_dir))
        parts: List[str] = []
        total_chars = 0
        truncated = False
        included_files: List[str] = []

        for filepath in files:
            relpath = os.path.relpath(filepath, target_dir)
            content = self.read_file(filepath)
            block = f"\n// FILE: {relpath}\n{content}\n"

            if total_chars + len(block) > self.max_context_chars:
                remaining = self.max_context_chars - total_chars
                if remaining > 0:
                    parts.append(block[:remaining])
                truncated = True
                break

            parts.append(block)
            total_chars += len(block)
            included_files.append(relpath)

        return {
            'context': ''.join(parts),
            'metadata': {
                'files_included': included_files,
                'total_files_seen': len(files),
                'total_chars': total_chars,
                'truncated': truncated,
            },
        }

    def detect_vulnerabilities(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not self.llm_client:
            raise ValueError('LLM client is required for detect_vulnerabilities')

        system_prompt = (
            'You are a security expert reviewing C/C++ code. '\
            'Identify vulnerabilities and respond ONLY with valid JSON.'
        )

        prompt = (
            'Analyze the following codebase context for security vulnerabilities.\n\n'
            'Return ONLY JSON in the following format (no markdown, no extra text):\n'
            '{"vulnerabilities":[{'
            '"cwe_type":"CWE-XXX",'
            '"description":"...",'
            '"location":{"file":"path","line":123},'
            '"severity":"HIGH|MEDIUM|LOW"'
            '}]}\n\n'
            'If there are no vulnerabilities, return {"vulnerabilities":[]}.\n\n'
            'CODE:\n'
            f"{context.get('context','')}"
        )

        self.last_prompt = prompt
        self.last_system_prompt = system_prompt

        resp = self.llm_client.query(prompt=prompt, system_prompt=system_prompt)
        self.last_llm_response = resp.get('response', '')
        self.last_llm_usage = resp.get('usage', {})

        return self.parse_vulnerabilities_from_llm(self.last_llm_response)
