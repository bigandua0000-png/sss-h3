from typing import Any, Dict, Optional
from utils import parse_json_fallback


class Stage1Triage:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.last_prompt = None
        self.last_system_prompt = None
        self.last_llm_response = None
        self.last_llm_usage = None

    def run(self, code_context: str) -> Dict[str, Any]:
        if not self.llm_client:
            raise ValueError('LLM client is required for Stage1Triage')

        system_prompt = (
            'You are a security expert triaging a C/C++ codebase for potential vulnerabilities. '
            'Respond ONLY with valid JSON.'
        )

        prompt = (
            'Given the following C/C++ codebase context, identify up to 15 suspicious locations '
            '(functions or code regions) that deserve deeper security review.\n\n'
            'Return ONLY JSON with this schema:\n'
            '{"suspicious_locations":[{'
            '"file":"path",'
            '"function":"function_name_or_unknown",'
            '"line_range":[start,end],'
            '"reason":"short reason"'
            '}]}\n\n'
            'If nothing looks suspicious, return {"suspicious_locations":[]}.\n\n'
            'CODE:\n'
            f"{code_context}"
        )

        self.last_prompt = prompt
        self.last_system_prompt = system_prompt

        resp = self.llm_client.query(prompt=prompt, system_prompt=system_prompt)
        self.last_llm_response = resp.get('response', '')
        self.last_llm_usage = resp.get('usage', {})

        return {
            'suspicious_locations': self._parse_locations(self.last_llm_response),
            'llm': {
                'system_prompt': self.last_system_prompt,
                'prompt': self.last_prompt,
                'response': self.last_llm_response,
                'usage': self.last_llm_usage,
            },
        }

    def _parse_locations(self, text: Optional[str]) -> Any:
        if not text:
            return []

        parsed = parse_json_fallback(text)
        if not parsed:
            return []

        if isinstance(parsed, dict) and isinstance(parsed.get('suspicious_locations'), list):
            return [x for x in parsed['suspicious_locations'] if isinstance(x, dict)]

        return []
