from typing import Any, Dict, Optional
from utils import parse_json_fallback


class Stage2Analysis:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.last_prompt = None
        self.last_system_prompt = None
        self.last_llm_response = None
        self.last_llm_usage = None

    def run(self, triage_results: Dict[str, Any], focused_context: str) -> Dict[str, Any]:
        if not self.llm_client:
            raise ValueError('LLM client is required for Stage2Analysis')

        system_prompt = (
            'You are a security expert performing deep vulnerability analysis of C/C++ code. '
            'Respond ONLY with valid JSON.'
        )

        prompt = (
            'You are given triage results (suspicious locations) and corresponding code excerpts.\n\n'
            'TRIAGE_RESULTS_JSON:\n'
            f"{triage_results}\n\n"
            'CODE_EXCERPTS:\n'
            f"{focused_context}\n\n"
            'Return ONLY JSON with this schema:\n'
            '{"confirmed_vulnerabilities":[{'
            '"cwe_type":"CWE-XXX",'
            '"file":"path",'
            '"line":123,'
            '"description":"...",'
            '"severity":"HIGH|MEDIUM|LOW"'
            '}]}\n\n'
            'If nothing is vulnerable, return {"confirmed_vulnerabilities":[]}.\n'
        )

        self.last_prompt = prompt
        self.last_system_prompt = system_prompt

        resp = self.llm_client.query(prompt=prompt, system_prompt=system_prompt)
        self.last_llm_response = resp.get('response', '')
        self.last_llm_usage = resp.get('usage', {})

        return {
            'confirmed_vulnerabilities': self._parse_vulns(self.last_llm_response),
            'llm': {
                'system_prompt': self.last_system_prompt,
                'prompt': self.last_prompt,
                'response': self.last_llm_response,
                'usage': self.last_llm_usage,
            },
        }

    def _parse_vulns(self, text: Optional[str]):
        if not text:
            return []

        parsed = parse_json_fallback(text)
        if not parsed:
            return []

        if isinstance(parsed, dict) and isinstance(parsed.get('confirmed_vulnerabilities'), list):
            return [x for x in parsed['confirmed_vulnerabilities'] if isinstance(x, dict)]

        return []
