from typing import Any, Dict, Optional
from utils import parse_json_fallback


class Stage3Verify:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.last_prompt = None
        self.last_system_prompt = None
        self.last_llm_response = None
        self.last_llm_usage = None

    def run(self, analysis_results: Dict[str, Any], code_context: str) -> Dict[str, Any]:
        if not self.llm_client:
            raise ValueError('LLM client is required for Stage3Verify')

        system_prompt = (
            'You are a security expert verifying vulnerabilities in C/C++ code by reconstructing '
            'a plausible execution path. Respond ONLY with valid JSON.'
        )

        prompt = (
            'You are given a list of confirmed vulnerabilities and relevant code context.\n\n'
            'VULNERABILITIES_JSON:\n'
            f"{analysis_results}\n\n"
            'CODE_CONTEXT:\n'
            f"{code_context}\n\n"
            'For each vulnerability, provide a plausible execution path from an entry point (e.g., main, '
            'public API, request handler) to the vulnerable line.\n\n'
            'Return ONLY JSON with this schema:\n'
            '{"verified_vulnerabilities":[{'
            '"cwe_type":"CWE-XXX",'
            '"file":"path",'
            '"line":123,'
            '"description":"...",'
            '"severity":"HIGH|MEDIUM|LOW",'
            '"execution_path":[{'
            '"step":1,'
            '"function":"name",'
            '"file":"path",'
            '"line":123'
            '}]}]}\n\n'
            'If none can be verified, return {"verified_vulnerabilities":[]}.\n'
        )

        self.last_prompt = prompt
        self.last_system_prompt = system_prompt

        resp = self.llm_client.query(prompt=prompt, system_prompt=system_prompt)
        self.last_llm_response = resp.get('response', '')
        self.last_llm_usage = resp.get('usage', {})

        return {
            'verified_vulnerabilities': self._parse_verified(self.last_llm_response),
            'llm': {
                'system_prompt': self.last_system_prompt,
                'prompt': self.last_prompt,
                'response': self.last_llm_response,
                'usage': self.last_llm_usage,
            },
        }

    def _parse_verified(self, text: Optional[str]):
        if not text:
            return []

        parsed = parse_json_fallback(text)
        if not parsed:
            return []

        if isinstance(parsed, dict) and isinstance(parsed.get('verified_vulnerabilities'), list):
            return [x for x in parsed['verified_vulnerabilities'] if isinstance(x, dict)]

        return []
